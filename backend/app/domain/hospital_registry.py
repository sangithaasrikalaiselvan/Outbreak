"""
Hospital Registry for CareFlow AI.
Defines 25 hospitals across 5 districts.
"""

from typing import Dict, List

HOSPITALS = [
    # Chennai District - 5 hospitals
    {
        "hospital_id": "apollo_greams_road",
        "name": "Apollo Hospital Greams Road",
        "district_id": "chennai"
    },
    {
        "hospital_id": "sims_hospitals",
        "name": "SIMS Hospitals",
        "district_id": "chennai"
    },
    {
        "hospital_id": "apollo_spectra",
        "name": "Apollo Spectra Hospital",
        "district_id": "chennai"
    },
    {
        "hospital_id": "rela_hospital",
        "name": "Rela Hospital",
        "district_id": "chennai"
    },
    {
        "hospital_id": "miot_international",
        "name": "MIOT International",
        "district_id": "chennai"
    },
    
    # Thiruvallur District - 5 hospitals
    {
        "hospital_id": "sunshine_multispeciality",
        "name": "Sunshine Multispeciality Hospital",
        "district_id": "thiruvallur"
    },
    {
        "hospital_id": "mv_life_care",
        "name": "MV Life Care Multispeciality Hospital",
        "district_id": "thiruvallur"
    },
    {
        "hospital_id": "grand_care_multispeciality",
        "name": "Grand Care Multispeciality Hospital",
        "district_id": "thiruvallur"
    },
    {
        "hospital_id": "logidasan_hospital",
        "name": "Logidasan Hospital",
        "district_id": "thiruvallur"
    },
    {
        "hospital_id": "gk_hospitals",
        "name": "G.K. Hospitals",
        "district_id": "thiruvallur"
    },
    
    # Kanchipuram District - 5 hospitals
    {
        "hospital_id": "sri_dkk_multispeciality",
        "name": "Sri Dkk Multispeciality Hospital",
        "district_id": "kanchipuram"
    },
    {
        "hospital_id": "sri_ne_medical_foundation",
        "name": "Sri Ne Medical Foundation",
        "district_id": "kanchipuram"
    },
    {
        "hospital_id": "emmess_women_care",
        "name": "EMMESS Women Care Centre",
        "district_id": "kanchipuram"
    },
    {
        "hospital_id": "sankara_multi_speciality",
        "name": "Sankara Multi Speciality Hospital",
        "district_id": "kanchipuram"
    },
    {
        "hospital_id": "krupa_hospital",
        "name": "Krupa Hospital",
        "district_id": "kanchipuram"
    },
    
    # Chengalpattu District - 5 hospitals
    {
        "hospital_id": "medway_jsp",
        "name": "Medway JSP Hospital",
        "district_id": "chengalpattu"
    },
    {
        "hospital_id": "sree_renga",
        "name": "Sree Renga Hospital",
        "district_id": "chengalpattu"
    },
    {
        "hospital_id": "siva_hospital_24x7",
        "name": "SIVA Hospital 24x7",
        "district_id": "chengalpattu"
    },
    {
        "hospital_id": "sai_fertility_centre",
        "name": "Sai Fertility Centre and Hospital",
        "district_id": "chengalpattu"
    },
    {
        "hospital_id": "athveka_multispeciality",
        "name": "Athveka Multispeciality Clinic",
        "district_id": "chengalpattu"
    },
    
    # Viluppuram District - 5 hospitals
    {
        "hospital_id": "es_hospital",
        "name": "E.S. Hospital",
        "district_id": "viluppuram"
    },
    {
        "hospital_id": "medway_hospitals_viluppuram",
        "name": "Medway Hospitals",
        "district_id": "viluppuram"
    },
    {
        "hospital_id": "dr_agarwals_eye",
        "name": "Dr Agarwals Eye Hospital",
        "district_id": "viluppuram"
    },
    {
        "hospital_id": "sundara_pandian_bone_joint",
        "name": "Sundara Pandian Bone and Joint Hospital",
        "district_id": "viluppuram"
    },
    {
        "hospital_id": "jayam_nallam",
        "name": "Jayam Nallam Hospital",
        "district_id": "viluppuram"
    }
]


def get_all_hospitals() -> List[Dict]:
    """Get all 25 hospitals."""
    return HOSPITALS


def get_hospital_by_id(hospital_id: str) -> Dict:
    """Get specific hospital by ID."""
    for hospital in HOSPITALS:
        if hospital["hospital_id"] == hospital_id:
            return hospital
    return None


def get_hospitals_by_district(district_id: str) -> List[Dict]:
    """Get all hospitals in a specific district."""
    return [h for h in HOSPITALS if h["district_id"] == district_id]


def get_hospital_by_name(hospital_name: str) -> Dict:
    """Get specific hospital by name."""
    for hospital in HOSPITALS:
        if hospital["name"] == hospital_name:
            return hospital
    return None
