"""
Realtime patient streaming endpoint using Server-Sent Events (SSE).
Streams new synthetic patients every 2 seconds.
"""

import asyncio
import json
from typing import Optional, AsyncGenerator
from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse

from app.models.patient import RealtimePatientPayload
from app.services.simulation_service import create_simulated_patient, create_simulated_patient_for_hospital
from app.domain.hospital_registry import get_hospital_by_name


router = APIRouter(prefix="/api/patients", tags=["Realtime"])


# Number of patients emitted per sleep cycle.
# Higher value fills the 350-patient census faster so ML patterns emerge sooner.
PATIENTS_PER_TICK = 4
TICK_INTERVAL_SECONDS = 2


async def event_generator(hospital_name: Optional[str] = None) -> AsyncGenerator[str, None]:
    """Async SSE generator that emits PATIENTS_PER_TICK new patients every TICK_INTERVAL_SECONDS."""
    # Resolve hospital_name to hospital_id
    hospital_id = None
    if hospital_name:
        hospital = get_hospital_by_name(hospital_name)
        if hospital:
            hospital_id = hospital["hospital_id"]

    while True:
        try:
            # Emit a batch of patients before sleeping so the frontend census
            # builds quickly enough to hit the 350-patient threshold.
            for _ in range(PATIENTS_PER_TICK):
                if hospital_id:
                    patient = create_simulated_patient_for_hospital(hospital_id)
                else:
                    patient = create_simulated_patient()

                payload = RealtimePatientPayload(
                    event="patient_created",
                    patient=patient
                )
                yield f"data: {json.dumps(payload.model_dump(mode='json'))}\n\n"

            # Yield control to the event loop instead of blocking the thread
            await asyncio.sleep(TICK_INTERVAL_SECONDS)

        except Exception:
            # Never kill the stream
            await asyncio.sleep(TICK_INTERVAL_SECONDS)
            continue


@router.get("/realtime")
def realtime_patients(hospital: Optional[str] = Query(None, description="Hospital name to filter patients")):
    """Stream new patients every 2 seconds via SSE, optionally filtered by hospital."""
    return StreamingResponse(
        event_generator(hospital),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
        }
    )
