"""
CareFlow Sentinel — Application Settings

All values are read from environment variables (or a .env file loaded by
main.py at startup).  No secrets are logged.  No file paths are validated
here — path existence is checked only at the point of use (e.g. when ML
is triggered via POST /api/state-admin/run-predictions).
"""

from __future__ import annotations

import os


class _Settings:
    """Thin, import-safe settings container.  Reads os.environ at access time."""

    # ── Supabase ──────────────────────────────────────────────────────────
    @property
    def SUPABASE_URL(self) -> str:
        return os.getenv("SUPABASE_URL", "")

    @property
    def SUPABASE_KEY(self) -> str:
        """Prefer the service-role key; fall back to the anon key."""
        return (
            os.getenv("SUPABASE_SERVICE_ROLE_KEY")
            or os.getenv("SUPABASE_KEY", "")
        )

    # ── ML asset paths ────────────────────────────────────────────────────
    @property
    def OUTBREAK_MODEL_PATH(self) -> str:
        return os.getenv(
            "OUTBREAK_MODEL_PATH",
            "app/ml_assets/models/outbreak_model.pkl",
        )

    @property
    def OUTBREAK_EXPLAINER_PATH(self) -> str:
        return os.getenv(
            "OUTBREAK_EXPLAINER_PATH",
            "app/ml_assets/models/outbreak_explainer.pkl",
        )

    # ── OpenRouter (CareFlow AI features) ────────────────────────────────
    @property
    def OPENROUTER_API_KEY(self) -> str:
        return os.getenv("OPENROUTER_API_KEY", "")


# Single module-level instance — import this everywhere
settings = _Settings()
