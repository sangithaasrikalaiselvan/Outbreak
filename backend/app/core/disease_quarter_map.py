"""
disease_quarter_map.py — read-only classification constants.

Two mappings.  Neither imports from, nor affects, any simulation,
aggregation, generation, or ML module.

SYMPTOM_CLUSTER_QUARTER_MAP
    Maps the three symptom_cluster season keys used by SignalSnapshot
    (set during patient generation) to epidemic quarters Q1/Q2/Q3.
    Used by state_admin.py to bucket district active_cases by quarter.

DISEASE_QUARTER_MAP
    Maps each canonical disease name to its primary epidemic quarter.
    Available for future use (e.g. per-patient classification endpoints).
    Not consumed by any existing logic.
"""

# Maps SignalSnapshot.symptom_cluster → epidemic quarter.
# Only the three seasonal keys are present; "departmental" and "general"
# are intentionally absent so they produce no quarter count.
SYMPTOM_CLUSTER_QUARTER_MAP: dict[str, str] = {
    "JAN_APR":  "Q1",
    "MAY_AUG":  "Q2",
    "SEPT_DEC": "Q3",
}

# Maps canonical disease name → primary epidemic quarter.
# Mirrors the seasonal bucketing in simulation_service.py.
DISEASE_QUARTER_MAP: dict[str, str] = {
    "Dengue":                             "Q1",
    "Chikungunya":                        "Q1",
    "Typhoid":                            "Q1",
    "Seasonal Influenza":                 "Q1",
    "Acute Viral Fever":                  "Q1",
    "Heatstroke":                         "Q2",
    "Dehydration-related Illness":        "Q2",
    "Gastroenteritis":                    "Q2",
    "Food Poisoning":                     "Q2",
    "Leptospirosis":                      "Q2",
    "Pneumonia":                          "Q3",
    "Respiratory Tract Infection (RTI)":  "Q3",
    "Dengue (Second Wave)":               "Q3",
    "Malaria":                            "Q3",
    "H1N1-like Influenza":                "Q3",
}
