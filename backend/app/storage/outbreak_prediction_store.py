"""
Outbreak Prediction Store — persistence layer for ML-produced predictions.

Responsibilities
----------------
- Define the OutbreakPrediction dataclass that holds a single district-level
  outbreak risk prediction produced by the ML orchestration pipeline.
- Provide OutbreakPredictionStore, an in-memory upsert store keyed by
  (district_id, time_bucket).

Design constraints
------------------
- No CareFlow imports.
- No raw epi-event data (patient-level fields are strictly excluded).
- No ML logic — this module only stores and retrieves already-computed
  predictions.
- Fully deterministic: same inputs → same observable state.
- OutbreakPrediction is frozen (hashable, safe to share across threads).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Optional


# ======================================================================
# Domain value type
# ======================================================================

@dataclass(frozen=True)
class OutbreakPrediction:
    """
    An immutable ML-produced outbreak risk prediction for a single district
    and time bucket.

    Fields
    ------
    district_id
        Identifier of the district this prediction covers.
    time_bucket
        The calendar date this prediction refers to.  Typically the
        leading-edge bucket date of the signal window that was fed to
        the model.
    outbreak_risk
        Normalised risk score in [0.0, 1.0].  Higher values indicate
        greater predicted outbreak probability.
    confidence
        Model confidence in [0.0, 100.0].  Derived from the signal
        volume and cluster consistency, but calculated by the ML
        component — not recomputed here.
    drivers
        Ordered list of human-readable strings describing the primary
        risk factors that influenced the prediction (e.g. cluster names,
        severity ratios).  Empty list if the ML component provides none.
    projection
        Optional free-form dict of forward-looking projections (e.g.
        expected case counts per day).  None if the ML component omits
        this field.
    generated_at
        Wall-clock UTC datetime when this prediction was produced.
        Used for staleness checks and audit trails.
    """

    district_id:    str
    time_bucket:    date
    outbreak_risk:  float               # 0.0 – 1.0
    confidence:     float               # 0.0 – 100.0
    drivers:        tuple[str, ...]     # frozen: tuple instead of list
    projection:     Optional[dict]
    generated_at:   datetime

    def to_dict(self) -> dict:
        """Return a JSON-serialisable plain dict."""
        return {
            "district_id":   self.district_id,
            "time_bucket":   self.time_bucket.isoformat(),
            "outbreak_risk": self.outbreak_risk,
            "confidence":    self.confidence,
            "drivers":       list(self.drivers),
            "projection":    self.projection,
            "generated_at":  self.generated_at.isoformat(),
        }


# ======================================================================
# In-memory prediction store
# ======================================================================

# Internal composite key type: (district_id, time_bucket)
_PredictionKey = tuple[str, date]


class OutbreakPredictionStore:
    """
    In-memory store for OutbreakPrediction objects.

    Keyed by (district_id, time_bucket).  Each write() upserts — a newer
    prediction for the same key replaces the previous one.

    All query methods return new lists or None; callers cannot mutate
    internal state through returned references.
    """

    def __init__(self) -> None:
        # Primary store: exact (district_id, time_bucket) key
        self._store: dict[_PredictionKey, OutbreakPrediction] = {}

    # ----------------------------------------------------------------
    # Writes
    # ----------------------------------------------------------------

    def write(self, prediction: OutbreakPrediction) -> None:
        """
        Upsert a prediction.

        If a prediction for (district_id, time_bucket) already exists,
        it is replaced unconditionally.  Callers should pass freshly-
        generated predictions so that generated_at always advances.
        """
        key: _PredictionKey = (prediction.district_id, prediction.time_bucket)
        self._store[key] = prediction

    # ----------------------------------------------------------------
    # Reads
    # ----------------------------------------------------------------

    def get_latest_by_district(self, district_id: str) -> Optional[OutbreakPrediction]:
        """
        Return the prediction with the most recent time_bucket for the
        given district, or None if no predictions exist for it.

        "Latest" is determined by time_bucket (calendar date), not
        generated_at, so the result is deterministic regardless of
        insertion order.
        """
        candidates = [
            p for p in self._store.values()
            if p.district_id == district_id
        ]
        if not candidates:
            return None
        return max(candidates, key=lambda p: p.time_bucket)

    def get_latest_all(self) -> list[OutbreakPrediction]:
        """
        Return the most-recent-time_bucket prediction for every district
        that has at least one stored prediction.

        Result is one entry per district, sorted by district_id for
        deterministic ordering.

        Returns
        -------
        list[OutbreakPrediction]
            One prediction per district, selected by latest time_bucket.
        """
        # Collect all district IDs
        district_ids = {p.district_id for p in self._store.values()}
        latest: list[OutbreakPrediction] = []
        for district_id in sorted(district_ids):
            best = self.get_latest_by_district(district_id)
            if best is not None:
                latest.append(best)
        return latest

    def get_all_for_district(self, district_id: str) -> list[OutbreakPrediction]:
        """
        Return all stored predictions for a district, sorted ascending
        by time_bucket.

        Useful for building trend charts without discarding older buckets.
        """
        results = [
            p for p in self._store.values()
            if p.district_id == district_id
        ]
        return sorted(results, key=lambda p: p.time_bucket)

    def clear(self) -> None:
        """Remove all predictions. Useful for test tear-down and admin resets."""
        self._store.clear()

    # ----------------------------------------------------------------
    # Introspection helpers
    # ----------------------------------------------------------------

    def __len__(self) -> int:
        return len(self._store)

    def __repr__(self) -> str:
        return f"OutbreakPredictionStore(predictions={len(self._store)})"
