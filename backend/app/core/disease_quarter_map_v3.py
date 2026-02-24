"""
disease_quarter_map_v3.py
─────────────────────────
Pure constants for the 4-quarter epidemiological calendar (v3).

No imports from other application modules.
No logic. No functions. No side effects.

Quarter definitions:
  Q1  Dec – Feb   (cluster key: DEC_FEB)
  Q2  Mar – Apr   (cluster key: MAR_APR)
  Q3  May – Aug   (cluster key: MAY_AUG)
  Q4  Sep – Nov   (cluster key: SEPT_NOV)

These constants coexist safely alongside the existing
disease_quarter_map.py and disease_quarter_map_v2.py files.
Nothing here modifies or replaces any prior mapping.
"""

# ---------------------------------------------------------------------------
# QUARTER_V3_LABELS
# Ordered list of all valid quarter labels in this system.
# ---------------------------------------------------------------------------
QUARTER_V3_LABELS: list[str] = ["Q1", "Q2", "Q3", "Q4"]

# ---------------------------------------------------------------------------
# MONTH_TO_QUARTER_V3
# Maps every calendar month number (1–12) to its v3 quarter label.
# ---------------------------------------------------------------------------
MONTH_TO_QUARTER_V3: dict[int, str] = {
    # Q1 — Dec–Feb
    12: "Q1",
    1:  "Q1",
    2:  "Q1",
    # Q2 — Mar–Apr
    3:  "Q2",
    4:  "Q2",
    # Q3 — May–Aug
    5:  "Q3",
    6:  "Q3",
    7:  "Q3",
    8:  "Q3",
    # Q4 — Sep–Nov
    9:  "Q4",
    10: "Q4",
    11: "Q4",
}

# ---------------------------------------------------------------------------
# SYMPTOM_CLUSTER_TO_QUARTER_V3
# Maps the existing symptom_cluster string values used in SignalSnapshot
# to their closest v3 quarter.
#
#   "JAN_APR"  spans Jan–Apr; the dominant disease season is Mar–Apr → Q2
#   "MAY_AUG"  maps exactly to May–Aug                               → Q3
#   "SEPT_DEC" spans Sep–Dec; the dominant disease burden is Sep–Nov → Q4
#
# Clusters absent from this map ("departmental", "general", etc.)
# are silently ignored by any consumer of this constant.
# ---------------------------------------------------------------------------
SYMPTOM_CLUSTER_TO_QUARTER_V3: dict[str, str] = {
    "JAN_APR":  "Q2",
    "MAY_AUG":  "Q3",
    "SEPT_DEC": "Q4",
}
