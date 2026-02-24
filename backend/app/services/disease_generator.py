"""
Synthetic disease data generator for CareFlow AI.

Runs as a background asyncio task every 2 seconds.
Reads hospital UUIDs from the Supabase `hospitals` table once at startup,
then upserts aggregated disease_cases rows on every tick.

DO NOT expose Supabase credentials.
DO NOT return raw rows to the frontend.
DO NOT modify the disease_cases schema.

PERSISTENCE ROLE (non-authoritative)
-------------------------------------
- This generator writes to Supabase for durability and external
  dashboard visibility ONLY.  The data written here is NOT read back
  by any ML, aggregation, simulation, or State Admin path.
- In-memory stores remain the sole runtime source of truth.
- If Supabase is unavailable, _load_hospitals() and _run_generation()
  each catch the exception, print a warning, and continue.  The loop
  does NOT crash the application.
- No request handler depends on the success of these writes.

KNOWN LIMITATION — sync I/O in async context
----------------------------------------------
- get_supabase() and .execute() are synchronous.  Wrapping them inside
  `async def` functions means they block the event loop for the
  duration of the network call.  Impact is bounded by the 2-second
  sleep between cycles.  Migrate to acreate_client() to eliminate.
"""

import asyncio
import random
from datetime import datetime, timezone
from collections import defaultdict

from app.services.supabase_client import get_supabase

DISEASES = ["Dengue", "Flu", "Chikungunya", "Typhoid", "Gastroenteritis"]

# Season-specific disease display names for Supabase disease_cases rows.
# Aligned with SEASONAL_DISEASES in simulation_service.py (title-cased for display).
# Supabase rows are keyed by (hospital_id, disease_name, recorded_at), so switching
# season changes which disease names are written — old rows remain but new ones
# reflect the active quarter's burden.
SEASONAL_DISEASES_DISPLAY = {
    "JAN_APR":  ["Dengue", "Influenza", "Viral Fever", "Chikungunya", "Typhoid"],
    "MAY_AUG":  ["Heatstroke", "Food Poisoning", "Gastroenteritis", "Viral Fever", "Dehydration"],
    "SEPT_DEC": ["Influenza", "Pneumonia", "Respiratory Infection", "Dengue", "Viral Fever"],
}


def _get_season_diseases() -> list[str]:
    """Return the active season's disease display names from SimulationContext."""
    try:
        from app.simulation.simulation_context import get_context  # deferred import
        season = get_context().current_season.value
    except Exception:
        season = "JAN_APR"
    return SEASONAL_DISEASES_DISPLAY.get(season, DISEASES)

# Cache populated once at startup
_hospitals: list[dict] = []


def _round_to_minute(dt: datetime) -> datetime:
    """Zero out seconds and microseconds to deduplicate per-minute rows."""
    return dt.replace(second=0, microsecond=0)


async def _load_hospitals() -> None:
    """Fetch all hospitals (id + name) from Supabase once."""
    global _hospitals
    try:
        sb = get_supabase()
        print(f"[Generator] 🔍 Querying hospitals table...")
        result = sb.table("hospitals").select("id, name").execute()
        print(f"[Generator] 🔍 Raw result: {result}")
        _hospitals = result.data or []
        if _hospitals:
            print(f"[Generator] ✅ Loaded {len(_hospitals)} hospitals from Supabase")
            print(f"[Generator] 📋 First hospital: {_hospitals[0]}")
        else:
            print("[Generator] ⚠️  hospitals table returned 0 rows — is the table populated?")
    except Exception as exc:
        import traceback
        print(f"[Generator] ❌ Failed to load hospitals: {exc}")
        traceback.print_exc()


async def _run_generation() -> None:
    """One generation cycle: count patients from InMemoryStorage and upsert into disease_cases."""
    if not _hospitals:
        print("[Generator] ⚠️  No hospitals loaded — skipping cycle")
        return

    from app.storage.in_memory import InMemoryStorage  # deferred to avoid circular import

    recorded_at = _round_to_minute(
        datetime.now(tz=timezone.utc)
    ).isoformat()

    # Count live patients per (hospital_id, disease_name) from InMemoryStorage
    counts: dict[tuple, int] = defaultdict(int)
    for p in InMemoryStorage.get_all_patients():
        h_id    = getattr(p, "hospital_id",    None)
        cluster = getattr(p, "symptom_cluster", None) or "Unknown"
        if h_id:
            counts[(h_id, cluster)] += 1

    # Build rows for the active season's disease list so Supabase reflects
    # the current quarter's burden rather than a static cross-season set.
    active_diseases = _get_season_diseases()
    rows = [
        {
            "hospital_id":   h["id"],
            "hospital_name": h["name"],
            "disease_name":  disease,
            "patient_count": counts.get((h["id"], disease), 0),
            "recorded_at":   recorded_at,
        }
        for h in _hospitals
        for disease in active_diseases
    ]

    try:
        sb = get_supabase()
        sb.table("disease_cases").upsert(
            rows,
            on_conflict="hospital_id,disease_name,recorded_at",
        ).execute()
        print(
            f"[Generator] ✅ Upserted {len(rows)} rows "
            f"({len(_hospitals)} hospitals × {len(active_diseases)} diseases) "
            f"@ {recorded_at}"
        )
    except Exception as exc:
        print(f"[Generator] ❌ Upsert failed: {exc}")


async def synthetic_generator_loop() -> None:
    """
    Background loop: load hospitals once, then generate every 2 seconds.
    Runs for the lifetime of the FastAPI process.
    """
    await _load_hospitals()
    retry_count = 0
    while True:
        # Retry loading hospitals if still empty (table might get populated later)
        if not _hospitals and retry_count < 10:
            retry_count += 1
            print(f"[Generator] 🔄 Retrying hospital load ({retry_count}/10)...")
            await _load_hospitals()
        await _run_generation()
        await asyncio.sleep(2)
