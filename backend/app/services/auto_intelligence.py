"""
Auto-Intelligence Background Loop
===================================
Runs every 60 seconds on server startup:
  1. Signal aggregation  (district + hospital level)
  2. ML outbreak predictions for every district that has signal data
  3. Auto-creates State Admin alerts for high/moderate-risk districts —
     deduplicated so the same district only generates a new alert every
     10 minutes to avoid spam.

This replaces the need to manually call:
  POST /api/state-admin/aggregate
  POST /api/state-admin/run-predictions

Both manual endpoints still work and are unaffected.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Dict

logger = logging.getLogger("auto_intelligence")


# How often to aggregate + predict (real seconds).
# At 1 real-second = 1 simulated day this means the loop fires every ~5 simulated days.
LOOP_INTERVAL_SECONDS = 5

# Minimum gap before re-alerting the *same* district at the same risk level
ALERT_COOLDOWN_MINUTES = 10

# outbreak_risk thresholds
THRESHOLD_CRITICAL = 0.65
THRESHOLD_WARNING  = 0.35


def _utc_now() -> datetime:
    return datetime.now(tz=timezone.utc)


async def auto_intelligence_loop() -> None:
    """
    Background coroutine — started once inside the FastAPI lifespan.
    Imports are deferred to avoid circular references at module load time.
    """
    # Deferred imports — all module-level singletons are fully initialised
    # by the time this coroutine first executes.
    from app.routers.state_admin import (
        get_store,
        get_repository,
        get_predict_fn,
        get_prediction_store,
    )
    from app.routers.hospital_notices import get_notification_service
    from app.simulation.simulation_context import get_context
    from app.services.signal_aggregation_service import SignalAggregationService
    from app.services.ml_orchestration_service import MLOrchestrationService

    # district_id → last time we sent an alert at that severity level
    last_alerted: Dict[str, Dict[str, datetime]] = {}  # {district_id: {severity: ts}}

    logger.info("[AutoIntel] Background loop started — interval=%ds", LOOP_INTERVAL_SECONDS)

    while True:
        await asyncio.sleep(LOOP_INTERVAL_SECONDS)

        try:
            ctx      = get_context()
            sim_time = ctx.current_simulated_time

            # ── 1. Aggregate signals ──────────────────────────────────────
            agg_svc = SignalAggregationService(
                repository=get_repository(),
                store=get_store(),
            )
            d_snaps = agg_svc.aggregate_district_level(sim_time)
            h_snaps = agg_svc.aggregate_hospital_level(sim_time)
            logger.info(
                "[AutoIntel] Aggregation done — %d district, %d hospital snapshots",
                len(d_snaps), len(h_snaps),
            )

            # ── 2. Run ML predictions ─────────────────────────────────────
            ml_svc = MLOrchestrationService(
                signal_store=get_store(),
                prediction_store=get_prediction_store(),
                predict_fn=get_predict_fn(),
            )
            predictions = ml_svc.run_all(sim_time)
            logger.info("[AutoIntel] Predictions done — %d districts", len(predictions))

            if not predictions:
                continue

            # ── 3. Auto-generate alerts for high/moderate risk districts ──
            notif_svc = get_notification_service()
            now       = _utc_now()
            cooldown  = timedelta(minutes=ALERT_COOLDOWN_MINUTES)

            for pred in sorted(predictions,
                               key=lambda p: p.outbreak_risk, reverse=True):
                district = pred.district_id
                risk     = pred.outbreak_risk  # 0.0 – 1.0
                risk_pct = round(risk * 100, 1)

                if risk >= THRESHOLD_CRITICAL:
                    severity = "CRITICAL"
                    level_label = "HIGH"
                elif risk >= THRESHOLD_WARNING:
                    severity = "WARNING"
                    level_label = "MODERATE"
                else:
                    continue  # low risk — no automatic alert

                # Deduplicate: skip if we already sent this severity for
                # this district within the cooldown window.
                district_history = last_alerted.setdefault(district, {})
                last_ts = district_history.get(severity)
                if last_ts and (now - last_ts) < cooldown:
                    logger.debug(
                        "[AutoIntel] Skipping %s alert for %s — cooldown active",
                        severity, district,
                    )
                    continue

                drivers = getattr(pred, "drivers", []) or []
                driver_str = (
                    f" Key drivers: {', '.join(drivers[:3])}." if drivers else ""
                )

                title   = (
                    f"[AUTO] {level_label} Outbreak Risk — {district}"
                )
                message = (
                    f"Automated ML alert: {district} has a {risk_pct}% "
                    f"outbreak risk score ({level_label}).{driver_str} "
                    f"Simulated time: {sim_time.strftime('%Y-%m-%d %H:%M')}. "
                    f"Review patient data and consider issuing hospital advisories."
                )

                notif_svc.create(
                    scope_type      = "DISTRICT",
                    scope_id        = district,
                    title           = title,
                    message         = message,
                    severity        = severity,
                    category        = "outbreak",
                    action_required = severity == "CRITICAL",
                )
                district_history[severity] = now
                logger.info(
                    "[AutoIntel] Created %s alert for %s (risk=%.2f)",
                    severity, district, risk,
                )

        except asyncio.CancelledError:
            logger.info("[AutoIntel] Loop cancelled — shutting down.")
            raise
        except Exception as exc:  # noqa: BLE001
            # Never crash the loop — log and continue next cycle
            logger.exception("[AutoIntel] Error in cycle: %s", exc)
