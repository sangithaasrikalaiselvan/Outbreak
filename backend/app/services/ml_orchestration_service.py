"""
ML Orchestration Service — plumbing between the signal layer and the
external ML component.

Responsibilities
----------------
- Accept aggregated SignalSnapshot objects from the SignalStore.
- Transform them into a safe, patient-free input format (MLSignalInput)
  suitable for passing to the external predict_outbreak function.
- Call the injected predict_outbreak callable and interpret its output.
- Persist the resulting OutbreakPrediction objects in the
  OutbreakPredictionStore.

Pipeline (per district)
-----------------------
1. Query SignalStore for all district-level snapshots (hospital_id=None)
   for the requested district.
2. Convert each snapshot to an MLSignalInput dict — counts and metadata
   only, no patient identifiers.
3. Pass the list to predict_outbreak(signals) → PredictionResult dict.
4. Wrap the result in an OutbreakPrediction and upsert it to the store.

Design constraints
------------------
- No CareFlow imports.
- No access to raw EpiEvent records (operates only on SignalSnapshot).
- No background jobs or scheduled triggers — all methods are synchronous
  and must be called explicitly by the API layer.
- No mutation of SimulationContext or any simulation primitive.
- No ML logic implemented here; the ML function is entirely external and
  injected via the constructor.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Any, Callable, Optional, Protocol, TypedDict

from app.storage.signal_store import SignalSnapshot, SignalStore
from app.storage.outbreak_prediction_store import (
    OutbreakPrediction,
    OutbreakPredictionStore,
)
from app.core.disease_quarter_map_v3 import (
    SYMPTOM_CLUSTER_TO_QUARTER_V3 as _CLUSTER_Q_V3,
    MONTH_TO_QUARTER_V3 as _MONTH_TO_QUARTER_V3,
)

logger = logging.getLogger(__name__)


def _filter_snaps_by_quarter_v3(
    snaps: list[SignalSnapshot],
    quarter: str | None,
) -> list[SignalSnapshot]:
    """
    Pure, read-only helper.  Returns *snaps* unchanged when *quarter* is None.

    Otherwise returns only the snapshots whose ``bucket_date`` month falls
    in the requested v3 quarter (MONTH_TO_QUARTER_V3):
      Q1 = Dec–Feb, Q2 = Mar–Apr, Q3 = May–Aug, Q4 = Sep–Nov.

    This is the same rule as state_admin._filter_snaps_by_quarter_v3 so
    ML predictions and heatmap intensities are always driven by the same
    date-based universe of snapshots.

    No mutation.  No side effects.  Safe to call with an empty list.
    """
    if quarter is None:
        return snaps
    return [s for s in snaps if _MONTH_TO_QUARTER_V3.get(s.bucket_date.month) == quarter]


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


# ======================================================================
# Interface types (shared contract with the external ML component)
# ======================================================================

class MLSignalInput(TypedDict):
    """
    A single ML-safe input record derived from one SignalSnapshot.

    Contains only aggregate counts and categorical labels — no patient
    identifiers, no hospital-level detail.
    """

    district_id:     str
    bucket_date:     str        # ISO-8601 date string "YYYY-MM-DD"
    symptom_cluster: str
    active_cases:    int
    new_cases:       int
    critical_cases:  int


class PredictionResult(TypedDict, total=False):
    """
    Expected shape of the dict returned by predict_outbreak().

    ``outbreak_risk`` and ``confidence`` are required; ``drivers`` and
    ``projection`` are optional but will be safely defaulted if absent.

    The ``total=False`` flag means all keys are treated as optional at
    the type-checker level, but the service validates required keys at
    runtime and raises ValueError if they are missing.
    """

    outbreak_risk: float        # required — 0.0 – 1.0
    confidence:    float        # required — 0.0 – 100.0
    drivers:       list[str]    # optional — defaults to []
    projection:    dict         # optional — defaults to None


class PredictOutbreakCallable(Protocol):
    """
    Structural type (Protocol) that the injected ML function must satisfy.

    The function must:
    - Accept a list of MLSignalInput dicts as its sole positional argument.
    - Return a dict conforming to PredictionResult.
    - Be pure and synchronous (no side effects, no I/O).
    """

    def __call__(self, signals: list[MLSignalInput]) -> PredictionResult:
        ...


# ======================================================================
# Service
# ======================================================================

class MLOrchestrationService:
    """
    Orchestrates the signal-to-prediction pipeline for the State Admin
    outbreak forecasting system.

    The service is intentionally a thin coordinator:
    - It owns the input-preparation logic (snapshot → MLSignalInput).
    - It delegates all ML computation to the injected predict_fn.
    - It owns the result-wrapping logic (PredictionResult → OutbreakPrediction).
    - It delegates persistence to the injected OutbreakPredictionStore.

    Parameters
    ----------
    signal_store : SignalStore
        Source of aggregated, district-level signal snapshots.
    prediction_store : OutbreakPredictionStore
        Destination for the computed OutbreakPrediction objects.
    predict_fn : PredictOutbreakCallable
        External ML function.  Injected so the service can be tested
        with any deterministic stub and swapped at deployment time.
    """

    def __init__(
        self,
        signal_store: SignalStore,
        prediction_store: OutbreakPredictionStore,
        predict_fn: PredictOutbreakCallable,
    ) -> None:
        self._signal_store     = signal_store
        self._prediction_store = prediction_store
        self._predict_fn       = predict_fn

    # ------------------------------------------------------------------ #
    # Public API                                                           #
    # ------------------------------------------------------------------ #

    def run_for_district(
        self,
        district_id: str,
        current_simulated_time: datetime,
        quarter: str | None = None,
    ) -> Optional[OutbreakPrediction]:
        """
        Run the ML pipeline for a single district and persist the result.

        When *quarter* is provided (e.g. "Q2", "Q3", "Q4") the ML input is
        restricted to snapshots that belong to that quarter in the v3 calendar.
        When *quarter* is None (default) all district-level snapshots are used
        — identical to the original behaviour.

        No mutation of the SignalStore, SimulationContext, or ML math.
        """
        snapshots = self._district_level_snapshots(district_id)
        if not snapshots:
            return None

        # Quarter filter (Phase 3) — pure, read-only; no effect when quarter=None
        snapshots = _filter_snaps_by_quarter_v3(snapshots, quarter)
        if not snapshots:
            # Selected quarter has zero disease burden for this district.
            # Return None (no prediction written) rather than calling the ML
            # function with an empty input list.
            return None

        inputs      = self._prepare_inputs(snapshots)
        raw_result  = self._predict_fn(inputs)
        time_bucket = self._resolve_time_bucket(snapshots, current_simulated_time)
        prediction  = self._build_prediction(district_id, time_bucket, raw_result)

        self._prediction_store.write(prediction)
        return prediction

    def run_all(
        self,
        current_simulated_time: datetime,
        quarter: str | None = None,
    ) -> list[OutbreakPrediction]:
        """
        Run the ML pipeline for every district that has signal data and
        persist all results.

        When *quarter* is provided the ML input for every district is
        restricted to that quarter's snapshots via run_for_district.
        When *quarter* is None (default) all snapshots are used —
        identical to the original behaviour.

        No mutation of the SignalStore, SimulationContext, or ML math.
        """
        # Collect distinct district IDs from district-level snapshots only
        district_ids = sorted({
            s.district_id
            for s in self._signal_store.all()
            if s.hospital_id is None
        })

        # Observability — log season/quarter once per predictions run at DEBUG.
        # Derived from current_simulated_time so it tracks SET_QUARTER resets.
        # No control flow depends on this computation.
        _season, _quarter = _season_quarter_from_date(current_simulated_time)
        logger.debug(
            "[ML:run_all] sim_time=%s season=%s quarter=%s filter_quarter=%s districts=%d",
            current_simulated_time.date().isoformat(),
            _season,
            _quarter,
            quarter,
            len(district_ids),
        )

        predictions: list[OutbreakPrediction] = []
        for district_id in district_ids:
            result = self.run_for_district(district_id, current_simulated_time, quarter=quarter)
            if result is not None:
                predictions.append(result)

        return predictions

    # ------------------------------------------------------------------ #
    # Input preparation (pure, no side effects)                           #
    # ------------------------------------------------------------------ #

    def _district_level_snapshots(self, district_id: str) -> list[SignalSnapshot]:
        """
        Return all district-level snapshots (hospital_id == None) for the
        given district.

        Filtering by hospital_id=None ensures no hospital-specific data
        leaks into the ML input.
        """
        return [
            s for s in self._signal_store.query_by_district(district_id)
            if s.hospital_id is None
        ]

    def _prepare_inputs(self, snapshots: list[SignalSnapshot]) -> list[MLSignalInput]:
        """
        Convert a list of SignalSnapshots into ML-safe MLSignalInput dicts.

        Each snapshot becomes one input record.  Only aggregate counts and
        categorical labels are included; no patient identifiers or
        hospital-level detail are present.

        The list is sorted by (bucket_date, symptom_cluster) so the ML
        function receives a consistent, deterministic ordering regardless
        of insertion order in the store.
        """
        sorted_snapshots = sorted(
            snapshots,
            key=lambda s: (s.bucket_date, s.symptom_cluster),
        )
        return [
            MLSignalInput(
                district_id=s.district_id,
                bucket_date=s.bucket_date.isoformat(),
                symptom_cluster=s.symptom_cluster,
                active_cases=s.active_cases,
                new_cases=s.new_cases,
                critical_cases=s.critical_cases,
            )
            for s in sorted_snapshots
        ]

    def _resolve_time_bucket(
        self,
        snapshots: list[SignalSnapshot],
        current_simulated_time: datetime,
    ) -> date:
        """
        Determine the time_bucket date to stamp on the prediction.

        Uses the maximum (most recent) bucket_date found among the
        supplied snapshots.  Falls back to the date portion of
        current_simulated_time if the snapshot list is empty (defensive;
        callers should only invoke this after confirming snapshots exist).
        """
        if not snapshots:
            return current_simulated_time.date()
        return max(s.bucket_date for s in snapshots)

    # ------------------------------------------------------------------ #
    # Result wrapping (pure, no side effects)                             #
    # ------------------------------------------------------------------ #

    def _build_prediction(
        self,
        district_id: str,
        time_bucket: date,
        result: PredictionResult,
    ) -> OutbreakPrediction:
        """
        Convert a raw PredictionResult dict into an OutbreakPrediction.

        Validates that the required keys (``outbreak_risk``,
        ``confidence``) are present and raises ValueError if not, so
        misconfigurations surface immediately rather than silently storing
        corrupt data.

        Parameters
        ----------
        district_id
            District this prediction is for.
        time_bucket
            Calendar date anchor for this prediction.
        result
            Raw dict returned by predict_fn.

        Returns
        -------
        OutbreakPrediction
            Fully populated, frozen dataclass.

        Raises
        ------
        ValueError
            If ``outbreak_risk`` or ``confidence`` are absent from result.
        """
        if "outbreak_risk" not in result:
            raise ValueError(
                f"predict_fn result for district '{district_id}' is missing "
                f"required key 'outbreak_risk'."
            )
        if "confidence" not in result:
            raise ValueError(
                f"predict_fn result for district '{district_id}' is missing "
                f"required key 'confidence'."
            )

        raw_drivers   = result.get("drivers", [])
        raw_projection = result.get("projection", None)

        return OutbreakPrediction(
            district_id=district_id,
            time_bucket=time_bucket,
            outbreak_risk=float(result["outbreak_risk"]),
            confidence=float(result["confidence"]),
            drivers=tuple(raw_drivers),     # freeze list → tuple
            projection=raw_projection,
            generated_at=datetime.now(tz=timezone.utc),
        )
