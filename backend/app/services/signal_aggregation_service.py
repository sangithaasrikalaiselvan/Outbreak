"""
Signal Aggregation Service — epidemiological signal pipeline.

This service transforms raw EpiEvent records (sourced via an abstract
repository) into aggregated, ML-ready SignalSnapshot objects.

Pipeline
--------
1. Fetch all raw events from the event repository.
2. Discard events that have already ended relative to the supplied
   simulated time  (epi_until_sim_time <= current_simulated_time).
3. Determine the set of unique calendar dates represented by the
   surviving events (using their start dates as bucket anchors).
4. For each (date, group) bucket compute:
       active_cases   — events spanning the bucket date
       new_cases      — events whose start falls on the bucket date
       critical_cases — active HIGH-severity events in the bucket
5. Write / replace the resulting SignalSnapshot objects in the store.

Grouping modes
--------------
aggregate_district_level
    Groups by (district_id, symptom_cluster). hospital_id = None in
    every snapshot.  Use for state-level heatmaps and trend charts.

aggregate_hospital_level
    Groups by (district_id, hospital_id, symptom_cluster). Use when
    the dashboard needs per-hospital breakdown.

Design constraints
------------------
- No CareFlow imports.
- No DB access (repository abstraction handles that).
- No ML or predictions.
- No mutation of SimulationContext.
- No background tasks or side effects beyond writing to the store.
- Fully deterministic given the same inputs → safe to test.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from datetime import date, datetime, timezone

from app.storage.signal_store import (
    AbstractEpiEventRepository,
    EpiEvent,
    Severity,
    SignalSnapshot,
    SignalStore,
    SnapshotKey,
)

logger = logging.getLogger(__name__)


def _season_quarter_from_date(dt: datetime) -> tuple[str, str]:
    """
    Derive (season_key, quarter_label) from a simulated datetime.

    Uses the same month boundaries as SeasonManager so observations are
    consistent with SimulationContext.current_season — without importing
    the simulation module (keeps this service dependency-free).

    Returns one of:
        ('JAN_APR', 'Q1') | ('MAY_AUG', 'Q2') | ('SEPT_DEC', 'Q3')
    """
    m = dt.month
    if 1 <= m <= 4:
        return "JAN_APR", "Q1"
    if 5 <= m <= 8:
        return "MAY_AUG", "Q2"
    return "SEPT_DEC", "Q3"


class SignalAggregationService:
    """
    Aggregates raw epi events into district- or hospital-level signal
    snapshots and persists them to a SignalStore.

    Parameters
    ----------
    repository : AbstractEpiEventRepository
        Source of raw EpiEvent records.  Injected so the service can be
        tested with any concrete implementation (in-memory stub, DB
        adapter, etc.).
    store : SignalStore
        Destination for the computed SignalSnapshot objects.
    """

    def __init__(
        self,
        repository: AbstractEpiEventRepository,
        store: SignalStore,
    ) -> None:
        self._repo  = repository
        self._store = store

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #

    def aggregate_district_level(
        self, current_simulated_time: datetime
    ) -> list[SignalSnapshot]:
        """
        Produce district-level signal snapshots and persist them.

        Each snapshot covers one (bucket_date, district_id,
        symptom_cluster) triple.  hospital_id is always None.

        Parameters
        ----------
        current_simulated_time
            The simulation's "now".  Only events still active at this
            point in simulated time are included.

        Returns
        -------
        list[SignalSnapshot]
            The newly generated snapshots (also written to the store).
        """
        active_events = self._filter_active(current_simulated_time)

        # Observability — log season/quarter once per aggregation run at DEBUG.
        # Derived from current_simulated_time, not from individual bucket dates,
        # so the log line reflects the simulation's declared "now" consistently.
        # No control flow depends on this computation.
        _season, _quarter = _season_quarter_from_date(current_simulated_time)
        logger.debug(
            "[Aggregation:district] sim_time=%s season=%s quarter=%s "
            "active_events=%d",
            current_simulated_time.date().isoformat(),
            _season,
            _quarter,
            len(active_events),
        )

        snapshots = self._build_snapshots(
            active_events,
            include_hospital=False,
        )
        self._store.write_many(snapshots)
        return snapshots

    def aggregate_hospital_level(
        self, current_simulated_time: datetime
    ) -> list[SignalSnapshot]:
        """
        Produce per-hospital signal snapshots and persist them.

        Each snapshot covers one (bucket_date, district_id, hospital_id,
        symptom_cluster) quad.  Provides finer granularity for dashboards
        that need hospital-breakdown views.

        Parameters
        ----------
        current_simulated_time
            The simulation's "now".  Only events still active at this
            point in simulated time are included.

        Returns
        -------
        list[SignalSnapshot]
            The newly generated snapshots (also written to the store).
        """
        active_events = self._filter_active(current_simulated_time)
        snapshots = self._build_snapshots(
            active_events,
            include_hospital=True,
        )
        self._store.write_many(snapshots)
        return snapshots

    # ------------------------------------------------------------------ #
    # Internal helpers (pure functions — no side effects)                  #
    # ------------------------------------------------------------------ #

    def _filter_active(
        self, current_simulated_time: datetime
    ) -> list[EpiEvent]:
        """
        Fetch all raw events and return only those that have not yet ended.

        An event is kept when:
            event.epi_until_sim_time > current_simulated_time
        """
        all_events = self._repo.get_all_events()
        return [
            e for e in all_events
            if e.epi_until_sim_time > current_simulated_time
        ]

    @staticmethod
    def _collect_bucket_dates(events: list[EpiEvent]) -> list[date]:
        """
        Extract unique calendar start-dates from the event set.

        Start dates are used as bucket anchors.  This avoids expanding
        events day-by-day while still producing one bucket per distinct
        cohort of cases.
        """
        return sorted({e.epi_start_sim_time.date() for e in events})

    @staticmethod
    def _compute_bucket_metrics(
        bucket_date: date,
        events: list[EpiEvent],
    ) -> tuple[int, int, int]:
        """
        Compute (active_cases, new_cases, critical_cases) for one bucket.

        active_cases
            Events that span the bucket date:
            epi_start.date() <= bucket_date <= epi_until.date()
        new_cases
            Events whose start date equals the bucket date.
        critical_cases
            Subset of active_cases with severity HIGH.
        """
        active:   list[EpiEvent] = []
        new:      list[EpiEvent] = []
        critical: list[EpiEvent] = []

        for event in events:
            start = event.epi_start_sim_time.date()
            until = event.epi_until_sim_time.date()

            if start <= bucket_date <= until:
                active.append(event)
                if start == bucket_date:
                    new.append(event)
                if event.severity == Severity.HIGH:
                    critical.append(event)

        return len(active), len(new), len(critical)

    def _build_snapshots(
        self,
        active_events: list[EpiEvent],
        include_hospital: bool,
    ) -> list[SignalSnapshot]:
        """
        Core aggregation routine.

        For every unique bucket date, partition events into groups keyed
        by (district_id [, hospital_id], symptom_cluster), then compute
        metrics per group and emit one SignalSnapshot per group.

        Parameters
        ----------
        active_events
            Pre-filtered events (already stripped of expired records).
        include_hospital
            When True, hospital_id is included in the group key.
            When False, district-level roll-ups are produced and
            hospital_id is set to None in every snapshot.
        """
        if not active_events:
            return []

        generated_at = datetime.now(tz=timezone.utc).replace(tzinfo=None)
        bucket_dates  = self._collect_bucket_dates(active_events)
        snapshots: list[SignalSnapshot] = []

        for bucket_date in bucket_dates:
            # ── partition into groups ─────────────────────────────────
            groups: dict[tuple, list[EpiEvent]] = defaultdict(list)

            for event in active_events:
                start = event.epi_start_sim_time.date()
                until = event.epi_until_sim_time.date()

                if not (start <= bucket_date <= until):
                    continue  # event not active on this bucket date

                if include_hospital:
                    group_key = (
                        event.district_id,
                        event.hospital_id,
                        event.symptom_cluster,
                    )
                else:
                    group_key = (
                        event.district_id,
                        None,
                        event.symptom_cluster,
                    )

                groups[group_key].append(event)

            # ── emit one snapshot per group ───────────────────────────
            for (district_id, hospital_id, symptom_cluster), g_events in groups.items():
                active_cases, new_cases, critical_cases = (
                    self._compute_bucket_metrics(bucket_date, g_events)
                )

                key = SnapshotKey(
                    bucket_date     = bucket_date,
                    district_id     = district_id,
                    hospital_id     = hospital_id,
                    symptom_cluster = symptom_cluster,
                )
                snapshots.append(
                    SignalSnapshot(
                        key            = key,
                        active_cases   = active_cases,
                        new_cases      = new_cases,
                        critical_cases = critical_cases,
                        generated_at   = generated_at,
                    )
                )

        return snapshots
