"""
Synthetic disease data generator for CareFlow AI.

Runs as a background asyncio task every 2 seconds.
Reads hospital UUIDs from the Supabase `hospitals` table once at startup,
then upserts aggregated disease_cases rows on every tick.

DO NOT expose Supabase credentials.
DO NOT return raw rows to the frontend.
DO NOT modify the disease_cases schema.
"""

import asyncio
import random
from datetime import datetime, timezone

from app.services.supabase_client import get_supabase

DISEASES = ["Dengue", "Flu", "Chikungunya", "Typhoid", "Gastroenteritis"]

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
    """One generation cycle: build rows and batch-upsert into disease_cases."""
    if not _hospitals:
        print("[Generator] ⚠️  No hospitals loaded — skipping cycle")
        return

    recorded_at = _round_to_minute(
        datetime.now(tz=timezone.utc)
    ).isoformat()

    rows = [
        {
            "hospital_id": h["id"],
            "hospital_name": h["name"],
            "disease_name": disease,
            "patient_count": random.randint(2, 35),
            "recorded_at": recorded_at,
        }
        for h in _hospitals
        for disease in DISEASES
    ]

    try:
        sb = get_supabase()
        sb.table("disease_cases").upsert(
            rows,
            on_conflict="hospital_id,disease_name,recorded_at",
        ).execute()
        print(
            f"[Generator] ✅ Upserted {len(rows)} rows "
            f"({len(_hospitals)} hospitals × {len(DISEASES)} diseases) "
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
