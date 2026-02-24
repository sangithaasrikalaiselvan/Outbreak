"""
ML asset loader utilities for CareFlow Sentinel.

Provides explicit, on-demand loading of trained .pkl files.
No model is loaded at import time — callers must call these
functions explicitly when they need the asset.

Paths are resolved from environment variables via app.core.config.settings
so they can be overridden without touching source code.

Usage
-----
    from app.utils.ml_loader import load_outbreak_model, load_outbreak_explainer

    model     = load_outbreak_model()
    explainer = load_outbreak_explainer()
"""

from __future__ import annotations

from pathlib import Path

import joblib

from app.core.config import settings


def _resolve(env_path: str) -> Path:
    """
    Turn an env-supplied path string into an absolute Path.

    If the value is relative it is resolved relative to the backend/
    directory (the parent of the app/ package), matching the working
    directory convention used when uvicorn is launched.
    """
    p = Path(env_path)
    if not p.is_absolute():
        # backend/ is two parents above this file (utils → app → backend)
        backend_root = Path(__file__).resolve().parent.parent.parent
        p = backend_root / p
    return p


def load_outbreak_model():
    """
    Load and return the trained outbreak prediction model from disk.

    Path is read from the OUTBREAK_MODEL_PATH environment variable
    (default: app/ml_assets/models/outbreak_model.pkl).

    Returns
    -------
    The deserialized scikit-learn (or compatible) model object.

    Raises
    ------
    RuntimeError
        If the .pkl file is not found at the configured path.
    """
    path = _resolve(settings.OUTBREAK_MODEL_PATH)
    if not path.exists():
        raise RuntimeError(
            f"Outbreak model not found at '{path}'. "
            "Set OUTBREAK_MODEL_PATH in .env or place the file at the default "
            "location: app/ml_assets/models/outbreak_model.pkl"
        )
    return joblib.load(path)


def load_outbreak_explainer():
    """
    Load and return the trained outbreak explainer (e.g. SHAP / LIME) from disk.

    Path is read from the OUTBREAK_EXPLAINER_PATH environment variable
    (default: app/ml_assets/models/outbreak_explainer.pkl).

    Returns
    -------
    The deserialized explainer object.

    Raises
    ------
    RuntimeError
        If the .pkl file is not found at the configured path.
    """
    path = _resolve(settings.OUTBREAK_EXPLAINER_PATH)
    if not path.exists():
        raise RuntimeError(
            f"Outbreak explainer not found at '{path}'. "
            "Set OUTBREAK_EXPLAINER_PATH in .env or place the file at the default "
            "location: app/ml_assets/models/outbreak_explainer.pkl"
        )
    return joblib.load(path)
