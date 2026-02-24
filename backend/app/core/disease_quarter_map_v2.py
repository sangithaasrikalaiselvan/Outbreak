"""
disease_quarter_map_v2.py
─────────────────────────
Pure constant dictionaries for quarter-aware disease classification.

No imports. No logic. No side effects.

Quarter definitions (Tamil Nadu / South-India epidemiological calendar):
  Q1  Dec – Feb   Winter respiratory season
  Q2  Mar – Apr   Transition / early summer
  Q3  May – Aug   Peak summer + monsoon onset
  Q4  Sep – Nov   Post-monsoon / second vector-borne wave
"""

# ---------------------------------------------------------------------------
# QUARTER_MONTHS_MAP
# Maps each quarter label to the calendar month numbers it covers.
# ---------------------------------------------------------------------------
QUARTER_MONTHS_MAP: dict[str, list[int]] = {
    "Q1": [12, 1, 2],
    "Q2": [3, 4],
    "Q3": [5, 6, 7, 8],
    "Q4": [9, 10, 11],
}

# ---------------------------------------------------------------------------
# DISEASE_QUARTER_MAP_V2
# Maps each disease name (title-cased) to its primary epidemic quarter.
# Each key appears exactly once — no cross-quarter duplication.
# ---------------------------------------------------------------------------
DISEASE_QUARTER_MAP_V2: dict[str, str] = {

    # ── Q1  (Dec – Feb) ─────────────────────────────────────────────────────
    "Seasonal Influenza":                    "Q1",
    "H1N1-Like Influenza":                   "Q1",
    "Pneumonia":                             "Q1",
    "Respiratory Tract Infection (RTI)":     "Q1",
    "Bronchitis":                            "Q1",
    "Asthma Exacerbations":                  "Q1",
    "Common Cold / Viral URTI":              "Q1",

    # ── Q2  (Mar – Apr) ─────────────────────────────────────────────────────
    "Acute Viral Fever":                     "Q2",
    "Seasonal Influenza (Tail-End)":         "Q2",
    "Typhoid":                               "Q2",
    "Early Dengue (Sporadic)":               "Q2",
    "Gastroenteritis":                       "Q2",
    "Food-Borne Infections":                 "Q2",

    # ── Q3  (May – Aug) ─────────────────────────────────────────────────────
    "Heatstroke":                            "Q3",
    "Dehydration-Related Illness":           "Q3",
    "Dengue":                                "Q3",
    "Chikungunya":                           "Q3",
    "Malaria":                               "Q3",
    "Leptospirosis":                         "Q3",
    "Food Poisoning":                        "Q3",

    # ── Q4  (Sep – Nov) ─────────────────────────────────────────────────────
    "Dengue (Second Wave)":                  "Q4",
    "Chikungunya (Second Wave)":             "Q4",
    "Malaria (Late Peak)":                   "Q4",
    "Respiratory Infections":                "Q4",
    "Pneumonia (Post-Monsoon)":              "Q4",
    "Viral Fever":                           "Q4",
    "Typhoid (Post-Monsoon)":                "Q4",
}
