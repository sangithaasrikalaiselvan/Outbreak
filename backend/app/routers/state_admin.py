"""
State Admin Router — read-only epidemiological dashboard APIs.

Serves aggregated SignalSnapshot data to the State Admin frontend.
All data is sourced exclusively from the in-memory SignalStore populated
by SignalAggregationService.

Endpoints
---------
GET /api/state-admin/districts
GET /api/state-admin/districts/{district_id}
GET /api/state-admin/districts/{district_id}/hospitals
GET /api/state-admin/risk/heatmap

Constraints
-----------
- Read-only. No writes of any kind.
- No CareFlow imports.
- No patient-level data.
- No ML or predictions.
- No simulation state mutation.
- No background tasks.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.storage.signal_store import SignalSnapshot, SignalStore
from app.services.signal_aggregation_service import SignalAggregationService
from app.storage.signal_store import AbstractEpiEventRepository
from app.services.ml_orchestration_service import (
    MLOrchestrationService,
    PredictOutbreakCallable,
)
from app.simulation.simulation_context import (
    SimulationContext,
    SimulationState,
    get_context,
    reset_context,
)
from app.simulation.season_manager import Season
from app.storage.outbreak_prediction_store import (
    OutbreakPrediction,
    OutbreakPredictionStore,
)
from app.routers.hospital_notices import (
    get_notification_service,
    get_notification_store,
    NotificationItem,
    _to_item as _notif_to_item,
)
from app.core.disease_quarter_map import SYMPTOM_CLUSTER_QUARTER_MAP as _CLUSTER_QUARTER
from app.core.disease_quarter_map_v2 import DISEASE_QUARTER_MAP_V2 as _DISEASE_QUARTER_V2
from app.core.disease_quarter_map_v3 import (
    SYMPTOM_CLUSTER_TO_QUARTER_V3 as _CLUSTER_QUARTER_V3,
    MONTH_TO_QUARTER_V3 as _MONTH_TO_QUARTER_V3,
)

# Reverse map: Q1 → JAN_APR, Q2 → MAY_AUG, Q3 → SEPT_DEC
# Derived from _CLUSTER_QUARTER so it stays in sync automatically.
_QUARTER_TO_CLUSTER: dict[str, str] = {v: k for k, v in _CLUSTER_QUARTER.items()}

# ---------------------------------------------------------------------------
# SYMPTOM_CLUSTER_TO_QUARTER_V2
# Maps the 3 seasonal symptom_cluster values used in SignalSnapshot to the
# closest single quarter in the new 4-quarter calendar system.
#   JAN_APR  (Jan–Apr)  → Q1  (Dec–Feb  winter / spring onset)
#   MAY_AUG  (May–Aug)  → Q3  (May–Aug  exact match)
#   SEPT_DEC (Sep–Dec)  → Q4  (Sep–Nov  post-monsoon wave)
# Clusters absent from this map ("departmental", "general", etc.) produce
# no entry and are silently excluded — existing metrics are never affected.
# ---------------------------------------------------------------------------
SYMPTOM_CLUSTER_TO_QUARTER_V2: dict[str, str] = {
    "JAN_APR":  "Q1",
    "MAY_AUG":  "Q3",
    "SEPT_DEC": "Q4",
}

# ---------------------------------------------------------------------------
# _filter_snaps_by_quarter_v3
# Pure, read-only helper.  Selects snapshots by bucket_date month — the
# authoritative date at which the disease burden was measured.
#
# MONTH_TO_QUARTER_V3 mapping:
#   Dec(12), Jan(1), Feb(2)  → Q1
#   Mar(3),  Apr(4)          → Q2
#   May(5)..Aug(8)           → Q3
#   Sep(9)..Nov(11)          → Q4
#
# symptom_cluster is intentionally NOT used as the primary selector here;
# it is left untouched on every snapshot.
#
# No mutation.  No side effects.  Safe to call multiple times.
# ---------------------------------------------------------------------------

def _filter_snaps_by_quarter_v3(
    snaps: "list[SignalSnapshot]",
    quarter: "str | None",
) -> "list[SignalSnapshot]":
    """
    Return the same snapshot list if *quarter* is None.

    Otherwise return only snapshots whose ``bucket_date`` falls in the
    v3 calendar quarter (MONTH_TO_QUARTER_V3).

    This is a pure read-only function — it never mutates the store,
    the snapshots, or any simulation primitive.  symptom_cluster is
    never read or modified.
    """
    if quarter is None:
        return snaps
    return [
        s for s in snaps
        if _MONTH_TO_QUARTER_V3.get(s.bucket_date.month) == quarter
    ]

# ======================================================================
# Module-level SignalStore singleton
#
# SignalAggregationService writes into this store.  Import get_store()
# from other modules (e.g. a future scheduler) to obtain the same instance.
# ======================================================================

_store: SignalStore = SignalStore()


def get_store() -> SignalStore:
    """Return the module-level SignalStore singleton for this router."""
    return _store


# ======================================================================
# Pluggable EpiEvent repository slot
#
# San owns the concrete AbstractEpiEventRepository that reads from the
# epi_events table.  He registers it at app startup via set_repository().
# Until then a no-op stub is used so the endpoint is always callable
# (it will simply return 0 counts on a cold start).
# ======================================================================

class _EmptyRepository(AbstractEpiEventRepository):
    """No-op stand-in until San's concrete repository is wired in."""

    def get_all_events(self):
        return []


_active_repository: AbstractEpiEventRepository = _EmptyRepository()


def set_repository(repo: AbstractEpiEventRepository) -> None:
    """
    Register the concrete EpiEvent repository for this process lifetime.

    Call this once at application startup (e.g. inside main.py's lifespan
    or after include_router) when San's implementation is available:

        from app.routers.state_admin import set_repository
        from san_module.epi_repo import ConcreteEpiRepo
        set_repository(ConcreteEpiRepo())

    The change takes effect immediately for all subsequent aggregate calls.
    """
    global _active_repository
    _active_repository = repo


def get_repository() -> AbstractEpiEventRepository:
    """Return the currently registered EpiEvent repository."""
    return _active_repository


# ======================================================================
# Pluggable ML predict function slot
#
# Yash owns the concrete predict_outbreak function.  She registers it at
# app startup via set_predict_fn().  Until then a no-op stub is used so
# the endpoint is always callable and returns zero predictions on a cold
# start rather than erroring.
# ======================================================================

def _no_op_predict_fn(signals) -> dict:
    """
    Stand-in predict function used until Yash's implementation is wired in.

    Returns a minimal valid PredictionResult so MLOrchestrationService's
    validation passes, but with risk=0 and confidence=0 to make the
    stub nature obvious in API responses.
    """
    return {"outbreak_risk": 0.0, "confidence": 0.0, "drivers": [], "projection": None}


_active_predict_fn: PredictOutbreakCallable = _no_op_predict_fn  # type: ignore[assignment]


def set_predict_fn(fn: PredictOutbreakCallable) -> None:
    """
    Register Yash's concrete predict_outbreak function for this process lifetime.

    Call this once at application startup (e.g. inside main.py) when
    Yash's model is available:

        from app.routers.state_admin import set_predict_fn
        from yash_module.model import predict_outbreak
        set_predict_fn(predict_outbreak)

    The change takes effect immediately for all subsequent prediction runs.
    """
    global _active_predict_fn
    _active_predict_fn = fn


def get_predict_fn() -> PredictOutbreakCallable:
    """Return the currently registered predict_outbreak function."""
    return _active_predict_fn

#
# MLOrchestrationService writes into this store via its own reference.
# Import get_prediction_store() from other modules to obtain the same
# instance so all reads and writes share a single namespace.
# ======================================================================

_prediction_store: OutbreakPredictionStore = OutbreakPredictionStore()


def get_prediction_store() -> OutbreakPredictionStore:
    """Return the module-level OutbreakPredictionStore singleton."""
    return _prediction_store


# ======================================================================
# Router
# ======================================================================

router = APIRouter(
    prefix="/api/state-admin",
    tags=["State Admin"],
)

# ======================================================================
# Operational districts — always present in every /districts response
# even when the SignalStore has no snapshot data for them yet.
# ======================================================================
KNOWN_DISTRICTS: dict[str, str] = {
    "chennai":      "Chennai",
    "thiruvallur":  "Thiruvallur",
    "kanchipuram":  "Kanchipuram",
    "chengalpattu": "Chengalpattu",
    "viluppuram":   "Viluppuram",
}

# ======================================================================
# Risk helpers (pure, no side effects)
# ======================================================================

_RISK_THRESHOLDS = [
    (50, "critical"),
    (25, "warning"),
    (10, "watch"),
    (0,  "normal"),
]

_RISK_COLOR: dict[str, str] = {
    "critical": "#ef4444",
    "warning":  "#f97316",
    "watch":    "#eab308",
    "normal":   "#22c55e",
}

_HOSPITAL_STATUS_THRESHOLDS = [
    (40, "critical"),
    (20, "high_capacity"),
    (8,  "moderate"),
    (0,  "low"),
]


def _risk_level(active_cases: int) -> str:
    """Map a raw active-case count to a four-tier risk label."""
    for threshold, label in _RISK_THRESHOLDS:
        if active_cases >= threshold:
            return label
    return "normal"


def _hospital_status(active_cases: int) -> str:
    """Map a hospital's active-case count to a capacity-status label."""
    for threshold, label in _HOSPITAL_STATUS_THRESHOLDS:
        if active_cases >= threshold:
            return label
    return "low"


def _confidence(active_cases: int, critical_cases: int) -> int:
    """
    Return a 0–100 confidence score derived from case severity ratio.

    Formula: base 40 + up to 60 points scaled by critical fraction.
    """
    if active_cases == 0:
        return 0
    ratio = min(1.0, critical_cases / active_cases)
    return min(100, round(40 + ratio * 60))


def _er_load(active_cases: int) -> int:
    """Estimate ER load percentage from active-case count (capped at 95)."""
    return min(95, round(active_cases * 1.2))


def _icu_usage(active_cases: int, critical_cases: int) -> int:
    """Estimate ICU usage percentage from critical case fraction (capped at 95)."""
    if active_cases == 0:
        return 0
    ratio = min(1.0, critical_cases / active_cases)
    return min(95, round(ratio * 90 + 5))


def _dominant_cluster(snaps: list[SignalSnapshot]) -> str:
    """Return the symptom_cluster with the highest total active_cases."""
    if not snaps:
        return "—"
    by_cluster: dict[str, int] = {}
    for s in snaps:
        by_cluster[s.symptom_cluster] = (
            by_cluster.get(s.symptom_cluster, 0) + s.active_cases
        )
    return max(by_cluster, key=lambda k: by_cluster[k])


def _explanation(district_id: str, dominant: str, risk: str) -> str:
    """Generate a brief, human-readable explanation for the district risk."""
    if risk == "normal":
        return f"{district_id.title()} shows stable conditions with low signal activity."
    verb = {"critical": "Elevated surge", "warning": "Rising cluster", "watch": "Emerging signal"}.get(
        risk, "Activity"
    )
    return f"{verb} of {dominant} detected in {district_id.title()}."


def _utc_now_iso() -> str:
    """Return the current UTC time as an ISO 8601 string."""
    return datetime.now(tz=timezone.utc).isoformat()


def _district_name(district_id: str) -> str:
    """Resolve display name from San's district registry with string-mangle fallback."""
    from app.domain.district_registry import get_district_by_id  # noqa: PLC0415
    rec = get_district_by_id(district_id)
    return rec["display_name"] if rec else district_id.replace("-", " ").replace("_", " ").title()


def _hospital_name(hospital_id: str) -> str:
    """Resolve display name from San's hospital registry with string-mangle fallback."""
    from app.domain.hospital_registry import get_hospital_by_id  # noqa: PLC0415
    rec = get_hospital_by_id(hospital_id)
    return rec["name"] if rec else hospital_id.replace("-", " ").replace("_", " ").title()


def _latest_bucket(snaps: list[SignalSnapshot]) -> Optional[date]:
    """Return the most recent bucket_date from a list of snapshots, or None."""
    if not snaps:
        return None
    return max(s.bucket_date for s in snaps)


# ======================================================================
# Response schemas
# ======================================================================

class DistrictSummary(BaseModel):
    """Aggregated risk summary for one district (matches frontend DistrictData)."""

    id:              str
    name:            str
    riskLevel:       str = Field(..., pattern="^(normal|watch|warning|critical)$")
    confidence:      int = Field(..., ge=0, le=100)
    dominantCluster: str
    activeHospitals: int = Field(..., ge=0)
    feverCases:      int = Field(..., ge=0)
    erLoad:          int = Field(..., ge=0, le=100)
    icuUsage:        int = Field(..., ge=0, le=100)
    explanation:     str
    # Additive read-only field.  Derived from snapshot symptom_cluster values.
    # Departmental/general clusters are excluded (not in _CLUSTER_QUARTER map).
    # Default factory guarantees a cold-start-safe zero dict.
    quarter_breakdown: dict[str, int] = Field(
        default_factory=lambda: {"Q1": 0, "Q2": 0, "Q3": 0},
        description="Active cases bucketed by epidemic quarter (Q1=Jan–Apr, Q2=May–Aug, Q3=Sep–Dec)",
    )
    # 4-quarter classification (v2).  Uses the new epidemiological calendar:
    #   Q1 Dec–Feb, Q2 Mar–Apr, Q3 May–Aug, Q4 Sep–Nov.
    # Mapped via SYMPTOM_CLUSTER_TO_QUARTER_V2. Cold-start safe (all zeros).
    quarter_breakdown_v2: dict[str, int] = Field(
        default_factory=lambda: {"Q1": 0, "Q2": 0, "Q3": 0, "Q4": 0},
        description="Active cases bucketed by 4-quarter epidemiological calendar (v2)",
    )
    # 4-quarter classification (v3).  Same calendar as v2 but mapped via
    #   SYMPTOM_CLUSTER_TO_QUARTER_V3 (JAN_APR→Q2, MAY_AUG→Q3, SEPT_DEC→Q4).
    # Cold-start safe (all zeros). Additive — never affects existing fields.
    quarter_breakdown_v3: dict[str, int] = Field(
        default_factory=lambda: {"Q1": 0, "Q2": 0, "Q3": 0, "Q4": 0},
        description="Active cases bucketed by 4-quarter epidemiological calendar (v3)",
    )


class DistrictsResponse(BaseModel):
    districts:        list[DistrictSummary]
    # State-wide sum of all district quarter_breakdown values.
    # Equals {Q1:0, Q2:0, Q3:0} on cold start.
    quarter_breakdown: dict[str, int] = Field(
        default_factory=lambda: {"Q1": 0, "Q2": 0, "Q3": 0},
        description="State-wide active cases bucketed by epidemic quarter",
    )
    # State-wide 4-quarter breakdown (v2).  Sum of all district
    # quarter_breakdown_v2 values.  Equals all-zeros on cold start.
    state_quarter_breakdown_v2: dict[str, int] = Field(
        default_factory=lambda: {"Q1": 0, "Q2": 0, "Q3": 0, "Q4": 0},
        description="State-wide active cases bucketed by 4-quarter epidemiological calendar (v2)",
    )
    # State-wide 4-quarter breakdown (v3).  Sum of all district
    # quarter_breakdown_v3 values.  Equals all-zeros on cold start.
    state_quarter_breakdown_v3: dict[str, int] = Field(
        default_factory=lambda: {"Q1": 0, "Q2": 0, "Q3": 0, "Q4": 0},
        description="State-wide active cases bucketed by 4-quarter epidemiological calendar (v3)",
    )
    timestamp:        str


class BedCounts(BaseModel):
    total:       int = 0
    occupied:    int = 0
    available:   int = 0
    icuTotal:    int = 0
    icuOccupied: int = 0


class Location(BaseModel):
    lat: float = 0.0
    lng: float = 0.0


class HospitalSummary(BaseModel):
    """Per-hospital summary derived from hospital-level signal snapshots."""

    id:              str
    name:            str
    location:        Location
    type:            str = "Government"
    beds:            BedCounts
    erLoad:          int = Field(..., ge=0, le=100)
    status:          str
    feverCases:      int = Field(..., ge=0)
    dominantCluster: str


class HospitalsResponse(BaseModel):
    district:       str
    hospitals:      list[HospitalSummary]
    totalHospitals: int
    timestamp:      str


class HeatmapProperties(BaseModel):
    districtId:   str
    districtName: str
    riskLevel:    str
    confidence:   int
    color:        str
    activeCases:  int
    newCases:     int
    criticalCases: int


class HeatmapFeature(BaseModel):
    type:       str = "Feature"
    properties: HeatmapProperties
    geometry:   Optional[Any] = None   # no coordinate data in store yet


class HeatmapResponse(BaseModel):
    type:      str = "FeatureCollection"
    features:  list[HeatmapFeature]
    timestamp: str


# ======================================================================
# Internal aggregation helpers
# ======================================================================

def _build_district_summary(
    district_id: str,
    snaps: list[SignalSnapshot],
) -> DistrictSummary:
    """
    Derive a DistrictSummary from a set of same-district snapshots
    (all on the same bucket_date).
    """
    total_active   = sum(s.active_cases   for s in snaps)
    total_new      = sum(s.new_cases      for s in snaps)
    total_critical = sum(s.critical_cases for s in snaps)

    # Count unique hospitals that contributed snapshots on this date
    active_hospitals = len(
        {s.hospital_id for s in snaps if s.hospital_id is not None}
    )

    dominant = _dominant_cluster(snaps)
    risk     = _risk_level(total_active)

    # ── quarter_breakdown ─────────────────────────────────────────────────
    # Read symptom_cluster on each snapshot and look it up in the static
    # SYMPTOM_CLUSTER_QUARTER_MAP.  Clusters not in the map ("departmental",
    # "general") produce no entry and are silently excluded — existing
    # feverCases / riskLevel / erLoad / icuUsage are NOT affected.
    qb: dict[str, int] = {"Q1": 0, "Q2": 0, "Q3": 0}
    for s in snaps:
        q = _CLUSTER_QUARTER.get(s.symptom_cluster)
        if q:
            qb[q] += s.active_cases

    # 4-quarter breakdown (v2) — read-only, no effect on any existing field.
    qb_v2: dict[str, int] = {"Q1": 0, "Q2": 0, "Q3": 0, "Q4": 0}
    for s in snaps:
        q_v2 = SYMPTOM_CLUSTER_TO_QUARTER_V2.get(s.symptom_cluster)
        if q_v2:
            qb_v2[q_v2] += s.active_cases

    # 4-quarter breakdown (v3) — read-only, uses _CLUSTER_QUARTER_V3 mapping.
    qb_v3: dict[str, int] = {"Q1": 0, "Q2": 0, "Q3": 0, "Q4": 0}
    for s in snaps:
        q_v3 = _CLUSTER_QUARTER_V3.get(s.symptom_cluster)
        if q_v3:
            qb_v3[q_v3] += s.active_cases

    return DistrictSummary(
        id                   = district_id,
        name                 = _district_name(district_id),
        riskLevel            = risk,
        confidence           = _confidence(total_active, total_critical),
        dominantCluster      = dominant,
        activeHospitals      = active_hospitals,
        feverCases           = total_active,   # active_cases serves as the fever-proxy
        erLoad               = _er_load(total_active),
        icuUsage             = _icu_usage(total_active, total_critical),
        explanation          = _explanation(district_id, dominant, risk),
        quarter_breakdown    = qb,
        quarter_breakdown_v2 = qb_v2,
        quarter_breakdown_v3 = qb_v3,
    )


def _apply_quarter_view(
    base: DistrictSummary,
    district_snaps: list[SignalSnapshot],
    quarter: str,
) -> DistrictSummary:
    """
    Return a filtered projection of *base* where feverCases, riskLevel,
    erLoad, icuUsage, confidence, and dominantCluster are recomputed using
    ONLY the snapshots that belong to *quarter* in the v3 4-quarter calendar.

    Filtering is done via _filter_snaps_by_quarter_v3 — a pure helper
    that reads SYMPTOM_CLUSTER_TO_QUARTER_V3 and returns only the matching
    snapshots.  No mutation, no side effects, SignalStore untouched.

    quarter_breakdown, quarter_breakdown_v2, and quarter_breakdown_v3 are
    always copied unchanged from *base* — they reflect all quarters so the
    frontend can display the full breakdown regardless of the active filter.
    """
    filtered = _filter_snaps_by_quarter_v3(district_snaps, quarter)

    f_active    = sum(s.active_cases   for s in filtered)
    f_critical  = sum(s.critical_cases for s in filtered)
    f_hospitals = len({s.hospital_id for s in filtered if s.hospital_id is not None})
    f_dominant  = _dominant_cluster(filtered) if filtered else base.dominantCluster
    f_risk      = _risk_level(f_active)

    return DistrictSummary(
        id                = base.id,
        name              = base.name,
        riskLevel         = f_risk,
        confidence        = _confidence(f_active, f_critical),
        dominantCluster   = f_dominant,
        activeHospitals   = f_hospitals,
        feverCases        = f_active,
        erLoad            = _er_load(f_active),
        icuUsage          = _icu_usage(f_active, f_critical),
        explanation          = _explanation(base.id, f_dominant, f_risk),
        quarter_breakdown    = base.quarter_breakdown,     # always full, never filtered
        quarter_breakdown_v2 = base.quarter_breakdown_v2, # always full, never filtered
        quarter_breakdown_v3 = base.quarter_breakdown_v3, # always full, never filtered
    )


def _build_hospital_summary(
    hospital_id: str,
    snaps: list[SignalSnapshot],
) -> HospitalSummary:
    """
    Derive a HospitalSummary from a set of same-hospital snapshots
    (all on the same bucket_date).
    """
    total_active   = sum(s.active_cases   for s in snaps)
    total_critical = sum(s.critical_cases for s in snaps)
    dominant       = _dominant_cluster(snaps)

    return HospitalSummary(
        id              = hospital_id,
        name            = _hospital_name(hospital_id),
        location        = Location(),
        type            = "Government",
        beds            = BedCounts(),   # bed counts are not in epi-signal data
        erLoad          = _er_load(total_active),
        status          = _hospital_status(total_active),
        feverCases      = total_active,
        dominantCluster = dominant,
    )


# ======================================================================
# Route handlers
# ======================================================================

@router.get(
    "/districts",
    response_model=DistrictsResponse,
    summary="List all districts with aggregated risk metrics",
)
def list_districts(
    quarter: Optional[str] = Query(
        default=None,
        pattern="^(Q1|Q2|Q3|Q4)$",
        description=(
            "Filter district metrics to a single v3 epidemic quarter "
            "(Q1=Dec\u2013Feb, Q2=Mar\u2013Apr, Q3=May\u2013Aug, Q4=Sep\u2013Nov). "
            "Omit for unfiltered totals (existing behaviour)."
        ),
    ),
) -> DistrictsResponse:
    """
    Return one risk summary per district, computed from the most
    recent bucket_date present in the SignalStore.

    When the store is empty (no aggregation has been run yet) an empty
    district list is returned rather than a 500 error.

    When ?quarter=Q1|Q2|Q3 is supplied the feverCases / riskLevel / erLoad /
    icuUsage for each district are recomputed from the matching season’s
    snapshots only.  quarter_breakdown always shows all quarters regardless
    of the filter, and the SignalStore is never modified.
    """
    all_snaps = _store.all()
    latest    = _latest_bucket(all_snaps)

    if latest is None:
        # No aggregation run yet — return all known districts with zero metrics
        # so the frontend map always shows all 5 polygons (not just mock fallback).
        stub_summaries = [
            _build_district_summary(did, [])
            for did in sorted(KNOWN_DISTRICTS)
        ]
        return DistrictsResponse(districts=stub_summaries, timestamp=_utc_now_iso())

    # Only district-level snapshots (hospital_id is None)
    district_snaps = [
        s for s in all_snaps
        if s.bucket_date == latest and s.hospital_id is None
    ]

    # Group by district_id
    by_district: dict[str, list[SignalSnapshot]] = {}
    for s in district_snaps:
        by_district.setdefault(s.district_id, []).append(s)

    summaries = []
    for did, snaps in sorted(by_district.items()):
        base = _build_district_summary(did, snaps)
        if quarter is not None:
            # Pure view-layer projection — StorageStore untouched.
            base = _apply_quarter_view(base, snaps, quarter)
        summaries.append(base)

    # Guarantee every known operational district appears in the response.
    # Districts not yet in the SignalStore get zeroed metrics (riskLevel=normal).
    returned_ids = {ds.id for ds in summaries}
    for did in sorted(KNOWN_DISTRICTS):
        if did not in returned_ids:
            summaries.append(_build_district_summary(did, []))
    summaries.sort(key=lambda ds: ds.id)

    # State-wide aggregate — O(districts × 3), negligible cost.
    # Always sums the full quarter_breakdown (never the filtered scalars).
    state_qb: dict[str, int] = {"Q1": 0, "Q2": 0, "Q3": 0}
    for ds in summaries:
        for q, v in ds.quarter_breakdown.items():
            state_qb[q] += v

    # State-wide 4-quarter aggregate (v2) — same pattern, independent accumulator.
    state_qb_v2: dict[str, int] = {"Q1": 0, "Q2": 0, "Q3": 0, "Q4": 0}
    for ds in summaries:
        for q, v in ds.quarter_breakdown_v2.items():
            state_qb_v2[q] += v

    # State-wide 4-quarter aggregate (v3) — independent accumulator.
    state_qb_v3: dict[str, int] = {"Q1": 0, "Q2": 0, "Q3": 0, "Q4": 0}
    for ds in summaries:
        for q, v in ds.quarter_breakdown_v3.items():
            state_qb_v3[q] += v

    return DistrictsResponse(
        districts=summaries,
        quarter_breakdown=state_qb,
        state_quarter_breakdown_v2=state_qb_v2,
        state_quarter_breakdown_v3=state_qb_v3,
        timestamp=_utc_now_iso(),
    )


@router.get(
    "/districts/{district_id}",
    response_model=DistrictSummary,
    summary="Get aggregated risk metrics for a single district",
)
def get_district(district_id: str) -> DistrictSummary:
    """
    Return the risk summary for one district on its most recent
    available bucket_date.

    Raises 404 when the district has no snapshots in the store.
    """
    district_snaps = _store.query(
        district_id=district_id,
        hospital_id=None,          # district-level only
    )

    if not district_snaps:
        raise HTTPException(
            status_code=404,
            detail=f"No signal data found for district '{district_id}'.",
        )

    latest         = _latest_bucket(district_snaps)
    latest_snaps   = [s for s in district_snaps if s.bucket_date == latest]

    return _build_district_summary(district_id, latest_snaps)


@router.get(
    "/districts/{district_id}/hospitals",
    response_model=HospitalsResponse,
    summary="List hospitals in a district with per-hospital signal metrics",
)
def list_hospitals_in_district(district_id: str) -> HospitalsResponse:
    """
    Return one HospitalSummary per hospital found in the SignalStore
    for the given district, using the most recent bucket_date.

    Hospital-level snapshots are those where hospital_id is not None.
    Raises 404 when the district has no hospital-level signal data.
    """
    hospital_snaps = [
        s for s in _store.query(district_id=district_id)
        if s.hospital_id is not None
    ]

    if not hospital_snaps:
        raise HTTPException(
            status_code=404,
            detail=(
                f"No hospital-level signal data found for district "
                f"'{district_id}'."
            ),
        )

    latest       = _latest_bucket(hospital_snaps)
    latest_snaps = [s for s in hospital_snaps if s.bucket_date == latest]

    # Group by hospital_id
    by_hospital: dict[str, list[SignalSnapshot]] = {}
    for s in latest_snaps:
        by_hospital.setdefault(s.hospital_id, []).append(s)  # type: ignore[index]

    hospitals = [
        _build_hospital_summary(hid, snaps)
        for hid, snaps in sorted(by_hospital.items())
    ]

    return HospitalsResponse(
        district       = _district_name(district_id),
        hospitals      = hospitals,
        totalHospitals = len(hospitals),
        timestamp      = _utc_now_iso(),
    )


@router.get(
    "/risk/heatmap",
    response_model=HeatmapResponse,
    summary="GeoJSON FeatureCollection with per-district risk properties",
)
def risk_heatmap() -> HeatmapResponse:
    """
    Return a GeoJSON-compatible FeatureCollection where each Feature
    represents one district with risk properties attached.

    Geometry is set to null because coordinate data is not stored in
    the SignalStore; the frontend map layer overlays these properties
    onto its own district boundary GeoJSON.

    When the store is empty an empty FeatureCollection is returned.
    """
    all_snaps = _store.all()
    latest    = _latest_bucket(all_snaps)

    if latest is None:
        return HeatmapResponse(features=[], timestamp=_utc_now_iso())

    district_snaps = [
        s for s in all_snaps
        if s.bucket_date == latest and s.hospital_id is None
    ]

    by_district: dict[str, list[SignalSnapshot]] = {}
    for s in district_snaps:
        by_district.setdefault(s.district_id, []).append(s)

    features: list[HeatmapFeature] = []
    for district_id, snaps in sorted(by_district.items()):
        total_active   = sum(s.active_cases   for s in snaps)
        total_new      = sum(s.new_cases      for s in snaps)
        total_critical = sum(s.critical_cases for s in snaps)
        risk           = _risk_level(total_active)
        conf           = _confidence(total_active, total_critical)

        features.append(
            HeatmapFeature(
                properties=HeatmapProperties(
                    districtId    = district_id,
                    districtName  = _district_name(district_id),
                    riskLevel     = risk,
                    confidence    = conf,
                    color         = _RISK_COLOR[risk],
                    activeCases   = total_active,
                    newCases      = total_new,
                    criticalCases = total_critical,
                ),
                geometry=None,
            )
        )

    return HeatmapResponse(features=features, timestamp=_utc_now_iso())


# ======================================================================
# Simulation control — schemas
# ======================================================================

class SimulationStateResponse(BaseModel):
    """
    Snapshot of the current simulation context, returned by both
    GET /simulation/state and POST /simulation/control.
    """

    state:                 str   # "STOPPED" | "RUNNING" | "PAUSED"
    current_simulated_time: str  # ISO 8601 datetime
    speed_multiplier:      float
    current_season:        str   # "JAN_APR" | "MAY_AUG" | "SEPT_DEC"
    current_quarter:       str   # "Q1" | "Q2" | "Q3" | "Q4"
    is_running:            bool
    is_paused:             bool
    is_stopped:            bool


class SimulationControlRequest(BaseModel):
    """
    Body for POST /simulation/control.

    action : one of START | PAUSE | RESUME | STOP | SET_SPEED | SET_SEASON
             | SET_TIME | SET_QUARTER
    speed  : required when action == SET_SPEED (must be > 0)
    season : required when action == SET_SEASON
             accepted values: JAN_APR | MAY_AUG | SEPT_DEC
    quarter: required when action == SET_QUARTER
             accepted values: Q1 | Q2 | Q3
             Q1 → JAN_APR, Q2 → MAY_AUG, Q3 → SEPT_DEC
             Stops simulation, clears all intelligence stores, resets
             simulated time to the quarter's start date.
    """

    action: str = Field(
        ...,
        pattern="^(START|PAUSE|RESUME|STOP|SET_SPEED|SET_SEASON|SET_TIME|SET_QUARTER)$",
    )
    speed:          Optional[float] = Field(default=None, gt=0)
    season:         Optional[str]   = Field(
        default=None,
        pattern="^(JAN_APR|MAY_AUG|SEPT_DEC)$",
    )
    simulated_time: Optional[str]   = Field(
        default=None,
        description="ISO-8601 datetime string required for SET_TIME action.",
    )
    quarter:        Optional[str]   = Field(
        default=None,
        pattern="^(Q1|Q2|Q3|Q4)$",
        description="Quarter identifier required for SET_QUARTER action.",
    )


# ======================================================================
# Simulation control — helpers
# ======================================================================

_SEASON_TO_QUARTER: dict[Season, str] = {
    Season.JAN_APR:  "Q1",   # Jan–Feb → Q1 (Dec–Feb); Mar–Apr → Q2 but Jan is dominant start
    Season.MAY_AUG:  "Q3",   # May–Aug exact match
    Season.SEPT_DEC: "Q4",   # Sep–Nov dominant; Dec belongs to Q1
}

_QUARTER_TO_SEASON: dict[str, Season] = {
    "Q1": Season.JAN_APR,   # Dec–Feb → jump to Jan 1
    "Q2": Season.JAN_APR,   # Mar–Apr → still within JAN_APR range
    "Q3": Season.MAY_AUG,   # May–Aug exact match
    "Q4": Season.SEPT_DEC,  # Sep–Nov → jump to Sep 1
}


def _context_to_response(ctx: SimulationContext) -> SimulationStateResponse:
    """Serialise a SimulationContext into the API response schema."""
    return SimulationStateResponse(
        state                 = ctx.state.value,
        current_simulated_time= ctx.current_simulated_time.isoformat(),
        speed_multiplier      = ctx.speed_multiplier,
        current_season        = ctx.current_season.value,
        current_quarter       = _SEASON_TO_QUARTER[ctx.current_season],
        is_running            = ctx.is_running(),
        is_paused             = ctx.is_paused(),
        is_stopped            = ctx.is_stopped(),
    )


# ======================================================================
# Simulation control — routes
# ======================================================================

@router.get(
    "/simulation/state",
    response_model=SimulationStateResponse,
    summary="Return the current simulation context snapshot",
)
def get_simulation_state() -> SimulationStateResponse:
    """
    Return the current state of the simulation without modifying it.

    Safe to call at any time regardless of whether the simulation has
    ever been started.
    """
    return _context_to_response(get_context())


@router.post(
    "/simulation/control",
    response_model=SimulationStateResponse,
    summary="Control simulation lifecycle and settings",
)
def simulation_control(
    body: SimulationControlRequest,
) -> SimulationStateResponse:
    """
    Dispatch a control action against the simulation context.

    Actions
    -------
    START      Transition from STOPPED → RUNNING.
               No-op if already RUNNING or PAUSED.
    PAUSE      Transition from RUNNING → PAUSED.
               No-op if already PAUSED or STOPPED.
    RESUME     Transition from PAUSED → RUNNING.
               No-op if already RUNNING or STOPPED.
    STOP       Transition to STOPPED and reset the context to
               its initial values (time, speed, season).
               Safe to call from any state.
    SET_SPEED  Update speed_multiplier.  Requires body.speed > 0.
               Valid in any lifecycle state.
    SET_SEASON Update current_season and jump simulated time to the
               first day of that season.  Requires body.season.
               Valid in any lifecycle state; does NOT change RUNNING/PAUSED.

    All lifecycle transitions are idempotent — calling START when already
    RUNNING is a safe no-op, never a 422.
    """
    ctx    = get_context()
    action = body.action

    if action == "START":
        if ctx.is_stopped():
            ctx.state = SimulationState.RUNNING
        # RUNNING or PAUSED → no-op (idempotent)

    elif action == "PAUSE":
        if ctx.is_running():
            ctx.state = SimulationState.PAUSED
        # PAUSED or STOPPED → no-op

    elif action == "RESUME":
        if ctx.is_paused():
            ctx.state = SimulationState.RUNNING
        # RUNNING or STOPPED → no-op

    elif action == "STOP":
        reset_context()              # replaces singleton with fresh STOPPED context
        return _context_to_response(get_context())

    elif action == "SET_SPEED":
        if body.speed is None:
            raise HTTPException(
                status_code=422,
                detail="'speed' is required for SET_SPEED action and must be > 0.",
            )
        ctx.speed_multiplier = body.speed

    elif action == "SET_SEASON":
        if body.season is None:
            raise HTTPException(
                status_code=422,
                detail="'season' is required for SET_SEASON action "
                       "(JAN_APR | MAY_AUG | SEPT_DEC).",
            )
        try:
            season_enum = Season[body.season]
        except KeyError:
            raise HTTPException(
                status_code=422,
                detail=f"Unknown season '{body.season}'. "
                       "Valid values: JAN_APR, MAY_AUG, SEPT_DEC.",
            )
        ctx.set_season(season_enum)

    elif action == "SET_TIME":
        if body.simulated_time is None:
            raise HTTPException(
                status_code=422,
                detail="'simulated_time' (ISO-8601) is required for SET_TIME action.",
            )
        try:
            # Python 3.10's fromisoformat() cannot parse the 'Z' UTC suffix that
            # JavaScript's Date.toISOString() always produces.  Normalise to
            # '+00:00' before parsing so both Python 3.10 and 3.11+ are handled.
            _raw = body.simulated_time
            if _raw.endswith("Z"):
                _raw = _raw[:-1] + "+00:00"
            parsed = datetime.fromisoformat(_raw)
        except ValueError:
            raise HTTPException(
                status_code=422,
                detail=f"Cannot parse simulated_time '{body.simulated_time}' as ISO-8601.",
            )
        ctx.current_simulated_time = parsed
        ctx.sync_season()  # keep current_season consistent with the new date

    elif action == "SET_QUARTER":
        if body.quarter is None:
            raise HTTPException(
                status_code=422,
                detail="'quarter' (Q1 | Q2 | Q3 | Q4) is required for SET_QUARTER action.",
            )

        # 1. Stop the simulation unconditionally
        ctx.state = SimulationState.STOPPED

        # 2. Resolve target season & jump simulated time (year preserved)
        target_season = _QUARTER_TO_SEASON[body.quarter]
        speed = ctx.speed_multiplier          # preserve speed across reset
        ctx.set_season(target_season)         # updates time + season atomically
        ctx.speed_multiplier = speed          # restore (set_season doesn't touch it)

        # 3. Clear all intelligence stores — no aggregation, no ML, no alerts
        _store.clear()
        _prediction_store.clear()
        get_notification_store().clear()

    return _context_to_response(get_context())


# ======================================================================
# Prediction response schemas
# ======================================================================

class PredictionItem(BaseModel):
    """
    A single district outbreak prediction, safe for frontend consumption.

    Mirrors OutbreakPrediction.to_dict() with explicit Pydantic types so
    the OpenAPI schema is accurate and serialisation is validated.
    """

    district_id:   str
    time_bucket:   str            # ISO-8601 date string "YYYY-MM-DD"
    outbreak_risk: float = Field(..., ge=0.0, le=1.0)
    confidence:    float = Field(..., ge=0.0, le=100.0)
    drivers:       list[str]
    projection:    Optional[dict]
    generated_at:  str            # ISO-8601 datetime string


class PredictionsListResponse(BaseModel):
    """
    Summary response containing the latest prediction for each district.

    Returned by GET /analytics/predictions.
    """

    predictions: list[PredictionItem]
    count:       int
    timestamp:   str


class DistrictPredictionResponse(BaseModel):
    """
    Full prediction history for one district, ordered oldest → newest.

    Returned by GET /districts/{district_id}/prediction.
    """

    district_id: str
    history:     list[PredictionItem]
    count:       int
    timestamp:   str


# ======================================================================
# Prediction helper
# ======================================================================

def _prediction_to_item(p: OutbreakPrediction) -> PredictionItem:
    """Convert an OutbreakPrediction dataclass to a PredictionItem schema."""
    return PredictionItem(
        district_id   = p.district_id,
        time_bucket   = p.time_bucket.isoformat(),
        outbreak_risk = p.outbreak_risk,
        confidence    = p.confidence,
        drivers       = list(p.drivers),
        projection    = p.projection,
        generated_at  = p.generated_at.isoformat(),
    )


# ======================================================================
# Prediction routes
# ======================================================================

@router.get(
    "/analytics/predictions",
    response_model=PredictionsListResponse,
    summary="Latest outbreak prediction per district",
)
def list_predictions() -> PredictionsListResponse:
    """
    Return the most-recent-time_bucket prediction for every district
    that has at least one stored prediction.

    When no predictions have been generated yet (ML pipeline has not
    been run) an empty list is returned rather than a 404 or 500.

    Results are sorted by district_id for deterministic ordering.
    """
    predictions = [
        _prediction_to_item(p)
        for p in _prediction_store.get_latest_all()
    ]
    return PredictionsListResponse(
        predictions = predictions,
        count       = len(predictions),
        timestamp   = _utc_now_iso(),
    )


@router.get(
    "/districts/{district_id}/prediction",
    response_model=DistrictPredictionResponse,
    summary="Full prediction history for a single district",
)
def get_district_prediction(district_id: str) -> DistrictPredictionResponse:
    """
    Return all stored predictions for *district_id*, ordered ascending
    by time_bucket (oldest first) so the frontend can render a trend.

    404 behaviour
    -------------
    A 404 is raised only when the district is wholly unknown — i.e. it
    has no signal-snapshot data in the SignalStore.  A known district
    that simply has no predictions yet returns an empty history list so
    the frontend can distinguish "district exists but ML not run" from
    "district does not exist".

    Notes
    -----
    This route does NOT trigger the ML pipeline.  It only reads whatever
    predictions are currently in the OutbreakPredictionStore.
    """
    # Determine whether the district is known via the signal store.
    known_in_signals = bool(_store.query(district_id=district_id, hospital_id=None))
    if not known_in_signals:
        raise HTTPException(
            status_code=404,
            detail=f"Unknown district '{district_id}'. "
                   "No signal data found for this district.",
        )

    history = [
        _prediction_to_item(p)
        for p in _prediction_store.get_all_for_district(district_id)
    ]
    return DistrictPredictionResponse(
        district_id = district_id,
        history     = history,
        count       = len(history),
        timestamp   = _utc_now_iso(),
    )


# ======================================================================
# Alerts — response schemas
# ======================================================================

class AlertsResponse(BaseModel):
    """
    List of alert notifications for the State Admin dashboard.

    Returned by GET /api/state-admin/alerts.
    """

    alerts:    list[NotificationItem]
    total:     int
    unread:    int
    timestamp: str


class CreateAlertRequest(BaseModel):
    """
    Body for POST /api/state-admin/alerts.

    Fields
    ------
    title
        Short headline for this alert.
    message
        Full body text of the alert.
    severity
        "INFO" | "WARNING" | "CRITICAL".
    scope_type
        "STATE" (default) | "DISTRICT" | "HOSPITAL".
    scope_id
        district_id or hospital_id; required when scope_type is
        "DISTRICT" or "HOSPITAL". Leave None for STATE-wide alerts.
    category
        Free-form tag (e.g. "outbreak", "capacity", "general").
    action_required
        Whether the receiving hospital must act on this alert.
    """

    title:           str
    message:         str
    severity:        str = Field(..., pattern="^(INFO|WARNING|CRITICAL)$")
    scope_type:      str = Field(default="STATE", pattern="^(STATE|DISTRICT|HOSPITAL)$")
    scope_id:        Optional[str] = None
    category:        str  = "general"
    action_required: bool = False


class CreateAlertResponse(BaseModel):
    """Confirmation response after a new alert is persisted."""

    alert:   NotificationItem
    message: str


# ======================================================================
# Alerts — routes
# ======================================================================

@router.get(
    "/alerts",
    response_model=AlertsResponse,
    summary="List all State Admin alerts",
)
def list_alerts(
    severity: Optional[str] = Query(
        default=None,
        description="Filter by severity: INFO | WARNING | CRITICAL.",
    ),
    district: Optional[str] = Query(
        default=None,
        description="Filter to STATE and DISTRICT-scoped alerts for this district.",
    ),
    unread_only: bool = Query(
        default=False,
        description="If true, return only unread notifications.",
    ),
) -> AlertsResponse:
    """
    Return all stored alerts, optionally filtered by severity and/or
    district.

    When no alerts have been created yet an empty list is returned.
    Results are in insertion order (most-recent-pushed last).
    """
    svc = get_notification_service()
    notifications = svc.fetch_all(
        severity    = severity,
        district_id = district,
        unread_only = unread_only,
    )
    items = [_notif_to_item(n) for n in notifications]
    return AlertsResponse(
        alerts    = items,
        total     = len(items),
        unread    = sum(1 for item in items if not item.read),
        timestamp = _utc_now_iso(),
    )


@router.post(
    "/alerts",
    response_model=CreateAlertResponse,
    status_code=201,
    summary="Create a new State Admin alert",
)
def create_alert(body: CreateAlertRequest) -> CreateAlertResponse:
    """
    Create and persist a new alert notification.

    The alert is immediately visible to hospitals via
    GET /api/hospital-notices, scoped according to scope_type:

    - **STATE**    — all hospitals see it.
    - **DISTRICT** — only hospitals in scope_id's district see it.
    - **HOSPITAL** — only the specific hospital in scope_id sees it.

    This endpoint does NOT trigger any automatic actions, ML runs,
    or simulation state changes.

    Raises 422 if required fields are missing or values are invalid.
    """
    svc = get_notification_service()

    try:
        notification = svc.create(
            scope_type      = body.scope_type,
            scope_id        = body.scope_id,
            title           = body.title,
            message         = body.message,
            severity        = body.severity,
            category        = body.category,
            action_required = body.action_required,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    return CreateAlertResponse(
        alert   = _notif_to_item(notification),
        message = "Alert created successfully.",
    )


class BroadcastAlertResponse(BaseModel):
    """Confirmation that an alert was re-pushed to connected SSE clients."""
    id:          str
    district_id: Optional[str]
    pushed:      bool
    message:     str


@router.post(
    "/alerts/{alert_id}/broadcast",
    response_model=BroadcastAlertResponse,
    status_code=200,
    summary="Re-broadcast an existing alert to all connected district SSE clients",
)
def broadcast_alert(alert_id: str) -> BroadcastAlertResponse:
    """
    Retrieve the stored notification with alert_id and immediately push
    it to every hospital SSE client subscribed to that district.

    Use this to explicitly send an auto-generated [AUTO] alert to the
    hospitals in the affected district so it appears in their dashboard
    within milliseconds — no polling delay.

    Returns 404 if the alert_id does not exist.
    """
    from app.storage.notification_store import get_broadcaster
    store = get_notification_store()
    notif = store.get(alert_id)
    if notif is None:
        raise HTTPException(
            status_code=404,
            detail=f"Alert '{alert_id}' not found.",
        )
    broadcaster = get_broadcaster()
    broadcaster.push(notif)
    return BroadcastAlertResponse(
        id          = alert_id,
        district_id = notif.scope_id,
        pushed      = True,
        message     = (
            f"Alert broadcast to district '{notif.scope_id}'."
            if notif.scope_id
            else "Alert broadcast to all hospitals."
        ),
    )




class AggregateResponse(BaseModel):
    """
    Result of a manual signal aggregation run.

    Returned by POST /api/state-admin/aggregate.
    """

    aggregated_at:            str   # simulated time ISO-8601
    district_snapshots_count: int   # snapshots written at district level
    hospital_snapshots_count: int   # snapshots written at hospital level
    simulated_time_used:      str   # same as aggregated_at — explicit label
    repository_type:          str   # concrete class name, for diagnostics


# ======================================================================
# Aggregation trigger — route
# ======================================================================

@router.post(
    "/aggregate",
    response_model=AggregateResponse,
    status_code=200,
    summary="Trigger manual signal aggregation at the current simulated time",
)
def trigger_aggregation() -> AggregateResponse:
    """
    Run both district-level and hospital-level signal aggregation using
    the current simulated time as the reference point.

    Behaviour
    ---------
    1. Reads ``current_simulated_time`` from the SimulationContext singleton
       (does **not** mutate it).
    2. Instantiates a SignalAggregationService backed by the currently
       registered AbstractEpiEventRepository and the module-level SignalStore.
    3. Calls ``aggregate_district_level(sim_time)`` then
       ``aggregate_hospital_level(sim_time)``.
    4. Returns snapshot counts and the simulated timestamp that was used.

    Idempotency
    -----------
    Re-running this endpoint at the same simulated time is safe — each
    SignalStore write is an upsert keyed by (bucket_date, district_id,
    hospital_id, symptom_cluster), so duplicate runs produce the same state.

    Pre-ML note
    -----------
    This endpoint does NOT trigger ML predictions.  Call
    ``POST /api/state-admin/run-predictions`` (separate endpoint) for that.

    Startup note
    -----------
    If San's concrete repository has not been registered yet (via
    ``set_repository()``), the endpoint runs against an empty repository
    and returns zero counts.  This is intentional — the system is always
    callable and never errors on cold start.
    """
    ctx      = get_context()          # read-only — simulation state is not changed
    sim_time = ctx.current_simulated_time

    svc = SignalAggregationService(
        repository = _active_repository,
        store      = _store,
    )

    district_snapshots = svc.aggregate_district_level(sim_time)
    hospital_snapshots = svc.aggregate_hospital_level(sim_time)

    return AggregateResponse(
        aggregated_at            = sim_time.isoformat(),
        district_snapshots_count = len(district_snapshots),
        hospital_snapshots_count = len(hospital_snapshots),
        simulated_time_used      = sim_time.isoformat(),
        repository_type          = type(_active_repository).__name__,
    )


# ======================================================================
# ML prediction run — schema
# ======================================================================

class RunPredictionsResponse(BaseModel):
    """
    Result of a manual ML prediction run.

    Returned by POST /api/state-admin/run-predictions.
    """

    run_at:               str   # simulated time ISO-8601 used as input
    districts_processed:  int   # number of districts that had signal data
    predictions_generated: int  # number of OutbreakPredictions written
    predict_fn_type:      str   # registered function name, for diagnostics


# ======================================================================
# ML prediction run — route
# ======================================================================

@router.post(
    "/run-predictions",
    response_model=RunPredictionsResponse,
    status_code=200,
    summary="Trigger manual ML prediction run across all districts",
)
def trigger_predictions(
    quarter: Optional[str] = Query(
        default=None,
        pattern="^(Q1|Q2|Q3|Q4)$",
        description=(
            "Restrict ML input to snapshots belonging to this v3 quarter. "
            "When omitted all snapshots are used (original behaviour)."
        ),
    ),
) -> RunPredictionsResponse:
    """
    Run outbreak predictions for every district that has aggregated signal
    data, using the current simulated time as the reference point.

    Behaviour
    ---------
    1. Reads ``current_simulated_time`` from the SimulationContext singleton
       (does **not** mutate it).
    2. Instantiates an MLOrchestrationService backed by the module-level
       SignalStore, OutbreakPredictionStore, and the currently registered
       predict function.
    3. Calls ``run_all(sim_time)``, which internally:
       - Discovers all districts with district-level signal snapshots.
       - Prepares anonymised MLSignalInput for each district.
       - Calls the registered predict function.
       - Upserts resulting OutbreakPrediction objects.
    4. Returns run metadata.

    Idempotency
    -----------
    Re-calling this endpoint at the same simulated time is safe —
    OutbreakPredictionStore upserts by (district_id, time_bucket), so
    repeated runs replace rather than accumulate predictions.

    Pre-aggregation note
    --------------------
    This endpoint does NOT trigger signal aggregation.  Run
    ``POST /api/state-admin/aggregate`` first to populate the SignalStore,
    then call this endpoint.

    Startup note
    -----------
    If Yash's predict function has not been registered yet (via
    ``set_predict_fn()``), the no-op stub is used and all predictions will
    have outbreak_risk=0.0, confidence=0.0.  This is intentional — the
    endpoint is always callable and never errors on cold start.
    """
    ctx      = get_context()          # read-only — simulation state is not changed
    sim_time = ctx.current_simulated_time

    svc = MLOrchestrationService(
        signal_store      = _store,
        prediction_store  = _prediction_store,
        predict_fn        = _active_predict_fn,
    )

    predictions = svc.run_all(sim_time, quarter=quarter)

    return RunPredictionsResponse(
        run_at                = sim_time.isoformat(),
        districts_processed   = len(predictions),
        predictions_generated = len(predictions),
        predict_fn_type       = getattr(_active_predict_fn, "__name__", type(_active_predict_fn).__name__),
    )
