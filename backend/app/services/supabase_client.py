"""
Supabase client for CareFlow AI backend.
Uses service role key — never exposed to the frontend.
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

    print("[Supabase] 🔍 SUPABASE_URL =", SUPABASE_URL)
    print("[Supabase] 🔍 SUPABASE_SERVICE_ROLE_KEY =", "SET" if SUPABASE_KEY else None)

    if not SUPABASE_URL or not SUPABASE_KEY:
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in .env"
        )

    return create_client(SUPABASE_URL, SUPABASE_KEY)
