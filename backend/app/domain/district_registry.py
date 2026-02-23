"""
District Registry for CareFlow AI.
Defines 5 districts in Tamil Nadu.
"""

from typing import Dict, List

DISTRICTS = [
    {
        "district_id": "chennai",
        "display_name": "Chennai District"
    },
    {
        "district_id": "thiruvallur",
        "display_name": "Thiruvallur District"
    },
    {
        "district_id": "kanchipuram",
        "display_name": "Kanchipuram District"
    },
    {
        "district_id": "chengalpattu",
        "display_name": "Chengalpattu District"
    },
    {
        "district_id": "viluppuram",
        "display_name": "Viluppuram District"
    }
]


def get_all_districts() -> List[Dict]:
    """Get all districts."""
    return DISTRICTS


def get_district_by_id(district_id: str) -> Dict:
    """Get specific district by ID."""
    for district in DISTRICTS:
        if district["district_id"] == district_id:
            return district
    return None
