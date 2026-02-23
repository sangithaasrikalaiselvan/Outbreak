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

from datetime import date, datetime, timezone
from typing import Any, Callable, Optional, Protocol, TypedDict

from app.storage.signal_store import SignalSnapshot, SignalStore
from app.storage.outbreak_prediction_store import (
    OutbreakPrediction,
    OutbreakPredictionStore,
)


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
    ) -> Optional[OutbreakPrediction]:
        """
        Run the ML pipeline for a single district and persist the result.

        Queries the SignalStore for all district-level (hospital_id=None)
        snapshots belonging to ``district_id``, converts them to
        MLSignalInput records, calls predict_outbreak, and upserts the
        resulting OutbreakPrediction.

        Parameters
        ----------
        district_id
            The district to generate a prediction for.
        current_simulated_time
            The simulation's "now", used as the time_bucket anchor when
            no snapshot bucket dates are available.

        Returns
        -------
        OutbreakPrediction
            The newly produced prediction (also persisted to the store).
        None
            If the SignalStore has no snapshots for the district, nothing
            is persisted and None is returned.

        Raises
        ------
        ValueError
            If predict_fn returns a result that is missing the required
            ``outbreak_risk`` or ``confidence`` keys.
        """
        snapshots = self._district_level_snapshots(district_id)
        if not snapshots:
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
    ) -> list[OutbreakPrediction]:
        """
        Run the ML pipeline for every district that has signal data and
        persist all results.

        Iterates over every distinct district_id found in the SignalStore,
        calls run_for_district() for each, and collects the non-None
        results.

        Parameters
        ----------
        current_simulated_time
            The simulation's "now".  Passed through to run_for_district().

        Returns
        -------
        list[OutbreakPrediction]
            One prediction per district that had usable signal data,
            sorted by district_id for deterministic ordering.
        """
        # Collect distinct district IDs from district-level snapshots only
        district_ids = sorted({
            s.district_id
            for s in self._signal_store.all()
            if s.hospital_id is None
        })

        predictions: list[OutbreakPrediction] = []
        for district_id in district_ids:
            result = self.run_for_district(district_id, current_simulated_time)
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
