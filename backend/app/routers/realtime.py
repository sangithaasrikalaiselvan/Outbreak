"""
Realtime patient streaming endpoint using Server-Sent Events (SSE).
Streams new synthetic patients every 2 seconds.
"""

import json
import time
from typing import Optional
from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse

from app.models.patient import RealtimePatientPayload
from app.services.simulation_service import create_simulated_patient, create_simulated_patient_for_hospital
from app.domain.hospital_registry import get_hospital_by_name


router = APIRouter(prefix="/api/patients", tags=["Realtime"])


def event_generator(hospital_name: Optional[str] = None):
    """SSE generator that emits a new patient every 2 seconds."""
    # Resolve hospital_name to hospital_id
    hospital_id = None
    if hospital_name:
        hospital = get_hospital_by_name(hospital_name)
        if hospital:
            hospital_id = hospital["hospital_id"]
    
    while True:
        try:
            # Generate hospital-specific patient or random patient
            if hospital_id:
                patient = create_simulated_patient_for_hospital(hospital_id)
            else:
                patient = create_simulated_patient()

            payload = RealtimePatientPayload(
                event="patient_created",
                patient=patient
            )

            yield f"data: {json.dumps(payload.model_dump(mode='json'))}\n\n"

            time.sleep(2)

        except Exception:
            # Never kill the stream
            time.sleep(2)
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
