"""
Supabase client for CareFlow AI backend.
Uses service role key — never exposed to the frontend.

ARCHITECTURE NOTES
------------------
- Supabase is used ONLY for durability / replay / external inspection.
- In-memory stores (SignalStore, OutbreakPredictionStore, etc.) are the
  authoritative runtime source of truth.  All ML, aggregation and
  simulation logic reads from and writes to those in-memory stores only.
- Supabase writes are fire-and-forget; no request response path or ML
  / aggregation path waits for a DB confirmation before returning.
- If Supabase is unreachable or misconfigured, get_supabase() raises
  RuntimeError.  Every caller is expected to catch this and degrade
  gracefully (log the error, skip the write) rather than propagating
  the exception up to the ASGI layer.

WARNING — SYNC CLIENT IN ASYNC CONTEXT
---------------------------------------
- supabase-py create_client() is synchronous.  Callers that are async
  functions (disease_generator, district_summary) will block the event
  loop for the duration of the network round-trip.  This is an accepted
  limitation in the current codebase; migrate to acreate_client() +
  await syntax when async performance becomes a priority.
"""

from supabase import create_client
from dotenv import load_dotenv
from pathlib import Path
import os


def get_supabase():
    # Force load .env from backend root
    BASE_DIR = Path(__file__).resolve().parent.parent.parent
    env_path = BASE_DIR / ".env"
    load_dotenv(dotenv_path=env_path)

    SUPABASE_URL = os.getenv("SUPABASE_URL")
    SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

    print("[Supabase] SUPABASE_URL =", SUPABASE_URL)
    print("[Supabase] SUPABASE_SERVICE_ROLE_KEY =", "SET" if SUPABASE_KEY else None)

    if not SUPABASE_URL or not SUPABASE_KEY:
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in .env"
        )

    return create_client(SUPABASE_URL, SUPABASE_KEY)
