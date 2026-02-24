"""
outbreak_predict.py
-------------------
Concrete implementation of ``PredictOutbreakCallable`` for use with
``MLOrchestrationService``.

Wire-up (call once at startup, e.g. in ``main.py``):

    from app.services.outbreak_predict import predict_outbreak_with_model
    from app.routers.state_admin import set_predict_fn
    set_predict_fn(predict_outbreak_with_model)

The function is **lazy** — .pkl files are loaded on *first call*, not at
import time, so server cold-start is never blocked by disk I/O.
"""

from __future__ import annotations

import logging
import math
import warnings
from collections import defaultdict
from datetime import date
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from app.services.ml_orchestration_service import MLSignalInput, PredictionResult
from app.utils.ml_loader import load_outbreak_explainer, load_outbreak_model

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Lazy singletons
# ---------------------------------------------------------------------------

_model = None
_explainer = None


def _get_model():
    global _model
    if _model is None:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            _model = load_outbreak_model()
        logger.info("outbreak_model loaded — %s", type(_model).__name__)
    return _model


def _get_explainer():
    global _explainer
    if _explainer is None:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                _explainer = load_outbreak_explainer()
            logger.info("outbreak_explainer loaded — %s", type(_explainer).__name__)
        except Exception as exc:  # shap missing or pkl corrupt
            logger.warning("Could not load explainer (%s) — drivers will be empty.", exc)
            _explainer = False  # sentinel: don't retry
    return _explainer if _explainer is not False else None


# ---------------------------------------------------------------------------
# India climate defaults (seasonal averages, Tamil Nadu / South India)
# ---------------------------------------------------------------------------

_SEASON_CLIMATE = {
    "JAN_APR": {"temperature": 30.0, "humidity": 60.0, "rainfall_index": 0.15},
    "MAY_AUG": {"temperature": 36.0, "humidity": 75.0, "rainfall_index": 0.45},
    "SEP_DEC": {"temperature": 28.0, "humidity": 80.0, "rainfall_index": 0.70},
}
_CLIMATE_PRESSURE = 1013.25


def _season_for_month(month: int) -> str:
    if month in (1, 2, 3, 4):
        return "JAN_APR"
    if month in (5, 6, 7, 8):
        return "MAY_AUG"
    return "SEP_DEC"


# ---------------------------------------------------------------------------
# Feature engineering
# ---------------------------------------------------------------------------

def _build_feature_row(signals: list[MLSignalInput]) -> pd.DataFrame:
    """
    Aggregate a list of MLSignalInput records into a single 12-feature row
    expected by the ``CalibratedClassifierCV`` (RandomForest).

    Model feature order
    -------------------
    active_cases, growth_rate_7d, growth_acceleration, severity_ratio,
    momentum, temperature, humidity, rainfall_index, climate_pressure,
    season_JAN_APR, season_MAY_AUG, season_SEP_DEC
    """
    # Group by bucket_date and sum case counts across symptom clusters
    by_date: dict[date, dict] = defaultdict(
        lambda: {"active_cases": 0, "new_cases": 0, "critical_cases": 0}
    )
    latest_date_str = "0000-00-00"

    for s in signals:
        d = s["bucket_date"]  # "YYYY-MM-DD"
        by_date[d]["active_cases"] += s["active_cases"]
        by_date[d]["new_cases"] += s["new_cases"]
        by_date[d]["critical_cases"] += s["critical_cases"]
        if d > latest_date_str:
            latest_date_str = d

    sorted_dates = sorted(by_date.keys())
    latest = by_date[sorted_dates[-1]]
    prev = by_date[sorted_dates[-2]] if len(sorted_dates) > 1 else None

    # Core counts
    active_cases = float(latest["active_cases"])
    new_cases = float(latest["new_cases"])
    critical_cases = float(latest["critical_cases"])

    # growth_rate_7d: new_cases / recovering_cases (avoids div-by-zero)
    recovering = max(active_cases - new_cases, 1.0)
    growth_rate_7d = new_cases / recovering

    # growth_acceleration: delta growth between latest and previous bucket
    if prev is not None:
        prev_active = max(float(prev["active_cases"]), 1.0)
        prev_new = float(prev["new_cases"])
        prev_recovering = max(prev_active - prev_new, 1.0)
        prev_growth = prev_new / prev_recovering
        growth_acceleration = growth_rate_7d - prev_growth
    else:
        growth_acceleration = 0.0

    # severity_ratio
    severity_ratio = critical_cases / max(active_cases, 1.0)

    # momentum: growth_rate_7d scaled by log of case volume
    momentum = growth_rate_7d * math.log1p(active_cases)

    # Season / climate
    try:
        report_date = date.fromisoformat(latest_date_str)
    except ValueError:
        report_date = date.today()

    season = _season_for_month(report_date.month)
    climate = _SEASON_CLIMATE[season]

    season_jan_apr = 1 if season == "JAN_APR" else 0
    season_may_aug = 1 if season == "MAY_AUG" else 0
    season_sep_dec = 1 if season == "SEP_DEC" else 0

    row = {
        "active_cases":         active_cases,
        "growth_rate_7d":       growth_rate_7d,
        "growth_acceleration":  growth_acceleration,
        "severity_ratio":       severity_ratio,
        "momentum":             momentum,
        "temperature":          climate["temperature"],
        "humidity":             climate["humidity"],
        "rainfall_index":       climate["rainfall_index"],
        "climate_pressure":     _CLIMATE_PRESSURE,
        "season_JAN_APR":       float(season_jan_apr),
        "season_MAY_AUG":       float(season_may_aug),
        "season_SEP_DEC":       float(season_sep_dec),
    }

    return pd.DataFrame([row])


# ---------------------------------------------------------------------------
# SHAP driver extraction
# ---------------------------------------------------------------------------

_FEATURE_NAMES = [
    "active_cases", "growth_rate_7d", "growth_acceleration", "severity_ratio",
    "momentum", "temperature", "humidity", "rainfall_index", "climate_pressure",
    "season_JAN_APR", "season_MAY_AUG", "season_SEP_DEC",
]

_FEATURE_LABELS = {
    "active_cases":        "High active case load",
    "growth_rate_7d":      "Rapid 7-day case growth",
    "growth_acceleration": "Accelerating growth trend",
    "severity_ratio":      "Elevated critical case ratio",
    "momentum":            "High outbreak momentum",
    "temperature":         "Elevated ambient temperature",
    "humidity":            "High atmospheric humidity",
    "rainfall_index":      "Elevated rainfall index",
    "climate_pressure":    "Atmospheric pressure anomaly",
    "season_JAN_APR":      "Summer season (Jan–Apr)",
    "season_MAY_AUG":      "Monsoon onset (May–Aug)",
    "season_SEP_DEC":      "Retreating monsoon (Sep–Dec)",
}

_TOP_N_DRIVERS = 3


def _extract_drivers(X_df: pd.DataFrame) -> list[str]:
    """
    Use SHAP values to identify the top contributing features.
    Returns a list of human-readable driver strings.
    Falls back to an empty list on any failure (shap not installed, etc.).
    """
    explainer = _get_explainer()
    if explainer is None:
        return []

    try:
        import shap  # noqa: F401 — guard in case installed after startup

        X_arr = X_df[_FEATURE_NAMES].values
        shap_values = explainer.shap_values(X_arr)

        # shap_values may be (n_classes, n_samples, n_features) or
        # (n_samples, n_features) depending on explainer type & version.
        if isinstance(shap_values, list):
            # Multi-class: pick class with highest predicted probability
            # (index 2 = severe, typically most risk-relevant)
            sv = np.array(shap_values[-1])[0]
        else:
            sv = np.array(shap_values)[0]

        # Rank features by absolute SHAP contribution
        importance = list(zip(_FEATURE_NAMES, sv.tolist()))
        importance.sort(key=lambda x: abs(x[1]), reverse=True)

        drivers = []
        for feat, val in importance[:_TOP_N_DRIVERS]:
            if abs(val) > 1e-6:  # skip near-zero contributions
                label = _FEATURE_LABELS.get(feat, feat)
                drivers.append(label)
        return drivers

    except Exception as exc:
        logger.warning("SHAP driver extraction failed: %s", exc)
        return []


# ---------------------------------------------------------------------------
# Public callable — satisfies PredictOutbreakCallable protocol
# ---------------------------------------------------------------------------

def predict_outbreak_with_model(signals: list[MLSignalInput]) -> PredictionResult:
    """
    Convert a list of MLSignalInput records for a single district into an
    OutbreakPrediction using the trained CalibratedClassifierCV.

    Parameters
    ----------
    signals
        All district-level signal snapshots for one district, as prepared
        by ``MLOrchestrationService._prepare_inputs()``.  Must be
        non-empty.

    Returns
    -------
    PredictionResult
        Always contains ``outbreak_risk`` (0.0–1.0) and
        ``confidence`` (0.0–100.0).  ``drivers`` and ``projection`` are
        populated when the explainer and probability data are available.

    Raises
    ------
    ValueError
        If ``signals`` is empty (callers should guard against this).
    """
    if not signals:
        raise ValueError("predict_outbreak_with_model requires at least one signal.")

    model = _get_model()
    X_df = _build_feature_row(signals)

    # Predict probability for each class (0=low, 1=moderate, 2=severe)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        proba = model.predict_proba(X_df[_FEATURE_NAMES])[0]  # shape: (3,)

    p_low, p_mod, p_sev = float(proba[0]), float(proba[1]), float(proba[2])

    # outbreak_risk: weighted class score (severe class counts full)
    outbreak_risk = float(np.clip(0.5 * p_mod + 1.0 * p_sev, 0.0, 1.0))

    # confidence: certainty of the dominant prediction (0–100)
    confidence = float(np.max(proba)) * 100.0

    # projection: per-class probabilities for UI display
    projection = {
        "class_0_low":      round(p_low, 4),
        "class_1_moderate": round(p_mod, 4),
        "class_2_severe":   round(p_sev, 4),
    }

    # drivers: SHAP top-k features (best-effort, empty list on failure)
    drivers = _extract_drivers(X_df)

    result: PredictionResult = {
        "outbreak_risk": round(outbreak_risk, 4),
        "confidence":    round(confidence, 2),
        "drivers":       drivers,
        "projection":    projection,
    }

    logger.debug(
        "predict_outbreak_with_model → risk=%.4f confidence=%.1f drivers=%s",
        outbreak_risk, confidence, drivers,
    )

    return result
