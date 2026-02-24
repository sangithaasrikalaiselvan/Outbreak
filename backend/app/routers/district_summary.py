"""
GET /api/district-summary

Queries disease_cases for the last 5 minutes,
aggregates SUM(patient_count) per district,
and returns a plain JSON object.

Response format:
{
    "Chennai": 420,
    "Thiruvallur": 310,
    ...
}

DO NOT return raw disease_cases rows.
DO NOT expose Supabase credentials or internal IDs.

PERSISTENCE ROLE (display / inspection only)
---------------------------------------------
- This endpoint surfaces data that the disease_generator background task
  wrote to Supabase.  It is a *display* endpoint, not a control path.
- No ML prediction, signal aggregation, or simulation result depends on
  this endpoint or on the disease_cases table.
- If Supabase is unavailable the try/except block converts the exception
  into HTTP 500.  The rest of the API (State Admin, hospital, patient
  endpoints) continues operating normally — in-memory stores are not
  affected.

KNOWN LIMITATION — sync I/O in async request handler
------------------------------------------------------
- get_supabase() and .execute() are synchronous, so this handler stalls
  the asyncio event loop for each Supabase round-trip.  All other async
  handlers are unaffected for the duration of prior-queued tasks;
  sustained high traffic to this endpoint may introduce latency.
  Migrate to acreate_client() + async handler to eliminate.
"""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException

from app.services.supabase_client import get_supabase

router = APIRouter()

# Maps hospital_name → district display name.
# Matches the `name` values stored in the Supabase hospitals table.
_HOSPITAL_DISTRICT: dict[str, str] = {
    # Chennai
    "Apollo Hospital Greams Road": "Chennai",
    "SIMS Hospitals": "Chennai",
    "Apollo Spectra Hospital": "Chennai",
    "Rela Hospital": "Chennai",
    "MIOT International": "Chennai",
    # Thiruvallur
    "Sunshine Multispeciality Hospital": "Thiruvallur",
    "MV Life Care Multispeciality Hospital": "Thiruvallur",
    "Grand Care Multispeciality Hospital": "Thiruvallur",
    "Logidasan Hospital": "Thiruvallur",
    "G.K. Hospitals": "Thiruvallur",
    # Kanchipuram
    "Sri Dkk Multispeciality Hospital": "Kanchipuram",
    "Sri Ne Medical Foundation": "Kanchipuram",
    "EMMESS Women Care Centre": "Kanchipuram",
    "Sankara Multi Speciality Hospital": "Kanchipuram",
    "Krupa Hospital": "Kanchipuram",
    # Chengalpattu
    "Medway JSP Hospital": "Chengalpattu",
    "Sree Renga Hospital": "Chengalpattu",
    "SIVA Hospital 24x7": "Chengalpattu",
    "Sai Fertility Centre": "Chengalpattu",
    "Athveka Multispeciality Clinic": "Chengalpattu",
    # Viluppuram
    "E.S. Hospital": "Viluppuram",
    "Medway Hospitals": "Viluppuram",
    "Dr Agarwals Eye Hospital": "Viluppuram",
    "Sundara Pandian Bone and Joint Hospital": "Viluppuram",
    "Jayam Nallam Hospital": "Viluppuram",
}


@router.get("/api/district-summary")
async def district_summary() -> dict[str, int]:
    """
    Returns aggregated patient counts per district
    from disease_cases recorded in the last 5 minutes.
    """
    try:
        five_minutes_ago = (
            datetime.now(tz=timezone.utc) - timedelta(minutes=5)
        ).isoformat()

        sb = get_supabase()
        result = (
            sb.table("disease_cases")
            .select("hospital_name, patient_count")
            .gte("recorded_at", five_minutes_ago)
            .execute()
        )

        summary: dict[str, int] = {}
        for row in result.data or []:
            district = _HOSPITAL_DISTRICT.get(row["hospital_name"])
            if district is None:
                continue
            summary[district] = summary.get(district, 0) + (row["patient_count"] or 0)

        return summary

    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
