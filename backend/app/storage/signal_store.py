"""
Signal Store — immutable snapshot storage for the State Admin layer.

Responsibilities
----------------
- Define the raw-event contract (EpiEvent) consumed by the aggregation
  service.
- Define the abstract repository that all concrete event sources must
  implement (DB, in-memory stub, test double, etc.).
- Hold aggregated SignalSnapshot objects in memory, keyed for fast
  lookup by date, district, or hospital.

Design constraints
------------------
- No CareFlow imports.
- No background work or side effects.
- EpiEvent and SignalSnapshot are frozen dataclasses → hashable,
  immutable, safe to share across threads.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum
from typing import Optional


# ======================================================================
# Domain value types
# ======================================================================

class Severity(str, Enum):
    """Epidemiological severity of a single raw event."""

    LOW    = "LOW"
    MEDIUM = "MEDIUM"
    HIGH   = "HIGH"


@dataclass(frozen=True)
class EpiEvent:
    """
    A single raw epidemiological event sourced from the epi_events table.

    Times are simulated datetimes, not wall-clock datetimes.
    An event is considered active while:
        epi_start_sim_time <= sim_now < epi_until_sim_time
    """

    hospital_id:        str
    district_id:        str
    symptom_cluster:    str
    severity:           Severity
    epi_start_sim_time: datetime   # inclusive start in simulated time
    epi_until_sim_time: datetime   # exclusive end in simulated time


# ======================================================================
# Abstract repository (implemented by callers / tests)
# ======================================================================

class AbstractEpiEventRepository(ABC):
    """
    Contract that any concrete event source must satisfy.

    The aggregation service depends only on this interface, keeping it
    decoupled from the storage backend (DB, file, in-memory, etc.).
    """

    @abstractmethod
    def get_all_events(self) -> list[EpiEvent]:
        """
        Return every stored EpiEvent without pre-filtering.

        The aggregation service owns the filtering logic; the repository
        returns the complete raw set.
        """
        ...


# ======================================================================
# Aggregated snapshot
# ======================================================================

@dataclass(frozen=True)
class SnapshotKey:
    """
    Unique composite key for one aggregated bucket.

    hospital_id is None for district-level roll-ups.
    """

    bucket_date:     date
    district_id:     str
    hospital_id:     Optional[str]   # None → district-level aggregate
    symptom_cluster: str


@dataclass(frozen=True)
class SignalSnapshot:
    """
    An immutable, ML-ready aggregate of epi events for one time bucket.

    Covers one calendar date, one symptom cluster, and one district
    (or optionally one hospital within that district).

    Fields
    ------
    key
        Composite identifier: date + district + hospital + cluster.
    active_cases
        Events that span (i.e. were active on) the bucket date.
    new_cases
        Events whose start date falls on the bucket date.
    critical_cases
        Subset of active_cases with severity == HIGH.
    generated_at
        Wall-clock UTC datetime when this snapshot was produced.
        Used for cache invalidation and audit trails.
    """

    key:            SnapshotKey
    active_cases:   int
    new_cases:      int
    critical_cases: int
    generated_at:   datetime

    # ----------------------------------------------------------------
    # Convenience accessors (mirror key fields without nesting)
    # ----------------------------------------------------------------

    @property
    def bucket_date(self) -> date:
        return self.key.bucket_date

    @property
    def district_id(self) -> str:
        return self.key.district_id

    @property
    def hospital_id(self) -> Optional[str]:
        return self.key.hospital_id

    @property
    def symptom_cluster(self) -> str:
        return self.key.symptom_cluster

    def to_dict(self) -> dict:
        """Return a JSON-serialisable plain dict."""
        return {
            "bucket_date":     self.key.bucket_date.isoformat(),
            "district_id":     self.key.district_id,
            "hospital_id":     self.key.hospital_id,
            "symptom_cluster": self.key.symptom_cluster,
            "active_cases":    self.active_cases,
            "new_cases":       self.new_cases,
            "critical_cases":  self.critical_cases,
            "generated_at":    self.generated_at.isoformat(),
        }


# ======================================================================
# In-memory snapshot store
# ======================================================================

class SignalStore:
    """
    In-memory store for SignalSnapshot objects.

    Each write() replaces any previous snapshot with the same key,
    so re-running aggregation is idempotent.

    All query methods return new lists — callers cannot mutate internal
    state through returned references.
    """

    def __init__(self) -> None:
        self._store: dict[SnapshotKey, SignalSnapshot] = {}

    # ----------------------------------------------------------------
    # Writes
    # ----------------------------------------------------------------

    def write(self, snapshot: SignalSnapshot) -> None:
        """Insert or replace a snapshot. Existing key is overwritten."""
        self._store[snapshot.key] = snapshot

    def write_many(self, snapshots: list[SignalSnapshot]) -> None:
        """Bulk upsert. Calls write() for each item."""
        for snapshot in snapshots:
            self.write(snapshot)

    def clear(self) -> None:
        """Remove all snapshots. Useful for test tear-down and admin resets."""
        self._store.clear()

    # ----------------------------------------------------------------
    # Reads
    # ----------------------------------------------------------------

    def all(self) -> list[SignalSnapshot]:
        """Return all stored snapshots, unsorted."""
        return list(self._store.values())

    def get(self, key: SnapshotKey) -> Optional[SignalSnapshot]:
        """Return the snapshot for this exact key, or None."""
        return self._store.get(key)

    def query_by_date(self, bucket_date: date) -> list[SignalSnapshot]:
        """Return all snapshots covering the given bucket date."""
        return [
            s for s in self._store.values()
            if s.key.bucket_date == bucket_date
        ]

    def query_by_district(self, district_id: str) -> list[SignalSnapshot]:
        """Return all snapshots for the given district, across all dates."""
        return [
            s for s in self._store.values()
            if s.key.district_id == district_id
        ]

    def query_by_hospital(self, hospital_id: str) -> list[SignalSnapshot]:
        """Return all snapshots for the given hospital, across all dates."""
        return [
            s for s in self._store.values()
            if s.key.hospital_id == hospital_id
        ]

    def query(self, *, district_id: Optional[str] = None,
              hospital_id: Optional[str] = None,
              bucket_date: Optional[date] = None,
              symptom_cluster: Optional[str] = None) -> list[SignalSnapshot]:
        """
        Multi-field filter. All supplied arguments are ANDed together.

        Omit a parameter (or pass None) to skip that filter criterion.
        """
        results = self._store.values()
        if district_id is not None:
            results = (s for s in results if s.key.district_id == district_id)
        if hospital_id is not None:
            results = (s for s in results if s.key.hospital_id == hospital_id)
        if bucket_date is not None:
            results = (s for s in results if s.key.bucket_date == bucket_date)
        if symptom_cluster is not None:
            results = (
                s for s in results if s.key.symptom_cluster == symptom_cluster
            )
        return list(results)

    def __len__(self) -> int:
        return len(self._store)

    def __repr__(self) -> str:
        return f"SignalStore(snapshots={len(self._store)})"
