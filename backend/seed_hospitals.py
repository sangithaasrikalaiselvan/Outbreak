"""
Seed script to populate the hospitals table in Supabase.
Run once: python seed_hospitals.py
"""

from dotenv import load_dotenv
from pathlib import Path
import os

# Load .env
load_dotenv(dotenv_path=Path(__file__).parent / ".env")

from supabase import create_client

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in .env")

supabase = create_client(SUPABASE_URL, SUPABASE_KEY)

# 25 hospitals across 5 districts (only 'name' column exists in table)
HOSPITALS = [
    # Chennai (5)
    {"name": "Apollo Hospital Greams Road"},
    {"name": "SIMS Hospitals"},
    {"name": "Apollo Spectra Hospital"},
    {"name": "Rela Hospital"},
    {"name": "MIOT International"},
    # Thiruvallur (5)
    {"name": "Sunshine Multispeciality Hospital"},
    {"name": "MV Life Care Multispeciality Hospital"},
    {"name": "Grand Care Multispeciality Hospital"},
    {"name": "Logidasan Hospital"},
    {"name": "G.K. Hospitals"},
    # Kanchipuram (5)
    {"name": "Sri Dkk Multispeciality Hospital"},
    {"name": "Sri Ne Medical Foundation"},
    {"name": "EMMESS Women Care Centre"},
    {"name": "Sankara Multi Speciality Hospital"},
    {"name": "Krupa Hospital"},
    # Chengalpattu (5)
    {"name": "Medway JSP Hospital"},
    {"name": "Sree Renga Hospital"},
    {"name": "SIVA Hospital 24x7"},
    {"name": "Sai Fertility Centre"},
    {"name": "Athveka Multispeciality Clinic"},
    # Viluppuram (5)
    {"name": "E.S. Hospital"},
    {"name": "Medway Hospitals"},
    {"name": "Dr Agarwals Eye Hospital"},
    {"name": "Sundara Pandian Bone and Joint Hospital"},
    {"name": "Jayam Nallam Hospital"},
]


def seed():
    print(f"🌱 Seeding {len(HOSPITALS)} hospitals...")
    
    # Check if already seeded
    existing = supabase.table("hospitals").select("name").execute()
    existing_names = {h["name"] for h in existing.data}
    
    # Filter out already existing hospitals
    to_insert = [h for h in HOSPITALS if h["name"] not in existing_names]
    
    if not to_insert:
        print("✅ All hospitals already exist, nothing to insert")
    else:
        result = supabase.table("hospitals").insert(to_insert).execute()
        print(f"✅ Inserted {len(result.data)} new hospitals")
    
    # Verify
    check = supabase.table("hospitals").select("id, name").execute()
    print(f"📊 Total hospitals in table: {len(check.data)}")
    for h in check.data[:5]:
        print(f"   - {h['name']}")
    if len(check.data) > 5:
        print(f"   ... and {len(check.data) - 5} more")


if __name__ == "__main__":
    seed()
