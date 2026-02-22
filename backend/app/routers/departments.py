"""
Departments router for CareFlow AI.
RESTful API endpoints for department and bed management.
"""

from fastapi import APIRouter, HTTPException, status
from typing import Optional
from pydantic import BaseModel

from app.models.department import (
    DepartmentListResponse,
    DepartmentQueueResponse,
    DepartmentWithBeds,
    PatientInQueue,
    Ward,
)
from app.services.department_service import department_service
from app.services.bed_service import bed_service
from app.services.predictions import prediction_service


# Response model for bed updates
class WardUpdateResponse(BaseModel):
    """Response for ward bed count updates."""
    department: str
    ward_name: str
    total_beds: int
    occupied: int
    available: int
    occupancy_percentage: float
    message: str


router = APIRouter(
    prefix="/api/departments",
    tags=["departments"],
    responses={404: {"description": "Department not found"}},
)


@router.get("", response_model=DepartmentListResponse)
@router.get("/", response_model=DepartmentListResponse)
async def get_all_departments() -> DepartmentListResponse:
    """
    Get all departments with bed availability information.
    
    Returns a list of all departments including:
    - Ward details
    - Bed availability
    - Occupancy percentages
    """
    return department_service.get_all_departments()


@router.get("/{department_name}", response_model=DepartmentWithBeds)
async def get_department(department_name: str) -> DepartmentWithBeds:
    """
    Get a specific department by name.
    
    Args:
        department_name: Name of the department (e.g., "Cardiology")
        
    Returns:
        Department details with bed information
        
    Raises:
        HTTPException 404 if department not found
    """
    dept = department_service.get_department(department_name)
    if dept is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Department '{department_name}' not found",
        )
    return dept


@router.get("/{department_name}/queue", response_model=DepartmentQueueResponse)
async def get_department_queue(department_name: str) -> DepartmentQueueResponse:
    """
    Get the patient queue for a specific department.
    
    Returns patients ordered by risk score (highest first).
    
    Args:
        department_name: Name of the department
        
    Returns:
        List of patients in queue with risk assessments
        
    Raises:
        HTTPException 404 if department not found
    """
    queue = department_service.get_department_queue(department_name)
    if queue is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Department '{department_name}' not found",
        )
    return queue


@router.post("/{department_name}/queue", status_code=status.HTTP_201_CREATED)
async def add_patient_to_queue(department_name: str, patient: PatientInQueue):
    """
    Add a patient to a department's queue.
    
    Args:
        department_name: Name of the department
        patient: Patient data to add
        
    Returns:
        Success message with patient ID
        
    Raises:
        HTTPException 404 if department not found
    """
    success = department_service.add_patient_to_queue(department_name, patient)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Department '{department_name}' not found",
        )
    return {"message": "Patient added to queue", "patient_id": patient.id}


@router.delete("/{department_name}/queue/{patient_id}")
async def remove_patient_from_queue(department_name: str, patient_id: str):
    """
    Remove a patient from a department's queue.
    
    Args:
        department_name: Name of the department
        patient_id: ID of the patient to remove
        
    Returns:
        Success message
        
    Raises:
        HTTPException 404 if department or patient not found
    """
    success = department_service.remove_patient_from_queue(department_name, patient_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient '{patient_id}' not found in department '{department_name}'",
        )
    return {"message": "Patient removed from queue", "patient_id": patient_id}


@router.get("/{department_name}/beds/available")
async def get_available_beds(department_name: str):
    """
    Get available bed count for a department.
    
    Args:
        department_name: Name of the department
        
    Returns:
        Available bed count and total beds
    """
    dept = department_service.get_department(department_name)
    if dept is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Department '{department_name}' not found",
        )
    return {
        "department": department_name,
        "available": dept.available,
        "total": dept.total_beds,
        "occupancy_percentage": dept.occupancy_percentage,
    }


@router.post("/{department_name}/wards/{ward_name}/increment", response_model=WardUpdateResponse)
async def increment_occupied_beds(department_name: str, ward_name: str):
    """
    Increment occupied bed count for a ward (patient admitted).
    
    Args:
        department_name: Name of the department
        ward_name: Name of the ward
        
    Returns:
        Updated ward information
    """
    updated_ward = bed_service.increment_occupied(department_name, ward_name)
    if updated_ward is None:
        existing_ward = bed_service.get_ward(department_name, ward_name)
        if existing_ward is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ward '{ward_name}' not found in department '{department_name}'",
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Ward '{ward_name}' is at full capacity",
        )
    
    return WardUpdateResponse(
        department=department_name,
        ward_name=updated_ward.name,
        total_beds=updated_ward.total_beds,
        occupied=updated_ward.occupied,
        available=updated_ward.total_beds - updated_ward.occupied,
        occupancy_percentage=updated_ward.occupancy_percentage,
        message="Bed occupied successfully",
    )


@router.post("/{department_name}/wards/{ward_name}/decrement", response_model=WardUpdateResponse)
async def decrement_occupied_beds(department_name: str, ward_name: str):
    """
    Decrement occupied bed count for a ward (patient discharged).
    
    Args:
        department_name: Name of the department
        ward_name: Name of the ward
        
    Returns:
        Updated ward information
    """
    updated_ward = bed_service.decrement_occupied(department_name, ward_name)
    if updated_ward is None:
        existing_ward = bed_service.get_ward(department_name, ward_name)
        if existing_ward is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ward '{ward_name}' not found in department '{department_name}'",
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Ward '{ward_name}' has no occupied beds to release",
        )
    
    return WardUpdateResponse(
        department=department_name,
        ward_name=updated_ward.name,
        total_beds=updated_ward.total_beds,
        occupied=updated_ward.occupied,
        available=updated_ward.total_beds - updated_ward.occupied,
        occupancy_percentage=updated_ward.occupancy_percentage,
        message="Bed released successfully",
    )


@router.get("/{department_name}/forecast")
async def get_department_forecast(department_name: str):
    """
    Get bed availability forecast for all wards in a department.
    
    Calculates hours until each ward is full based on recent admission rates.
    Uses live bed counts and admission logs.
    
    Args:
        department_name: Name of the department
        
    Returns:
        Forecast data for each ward showing hours until full
    """
    forecasts = prediction_service.get_department_forecast(department_name)
    
    if not forecasts:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Department '{department_name}' not found",
        )
    
    return {
        "department": department_name,
        "forecasts": forecasts,
        "timestamp": bed_service.get_last_updated()
    }


@router.get("/{department_name}/wards/{ward_name}/forecast")
async def get_ward_forecast(department_name: str, ward_name: str):
    """
    Get bed availability forecast for a specific ward.
    
    Args:
        department_name: Name of the department
        ward_name: Name of the ward
        
    Returns:
        Forecast hours until ward is full, or None if insufficient data
    """
    forecast = prediction_service.calculate_forecast_hours(department_name, ward_name)
    
    if forecast is None:
        ward = bed_service.get_ward(department_name, ward_name)
        if ward is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ward '{ward_name}' not found in department '{department_name}'",
            )
    
    return {
        "department": department_name,
        "ward": ward_name,
        "forecast_hours": forecast,
        "timestamp": bed_service.get_last_updated()
    }


@router.post("/{department_name}/wards/{ward_name}/add-capacity")
async def add_bed_capacity(
    department_name: str, 
    ward_name: str, 
    beds_to_add: int = 1
):
    """
    Add bed capacity to a ward.
    
    Increases total bed count and updates persistent storage.
    Automatically recalculates available beds.
    
    Args:
        department_name: Name of the department
        ward_name: Name of the ward
        beds_to_add: Number of beds to add (default: 1)
        
    Returns:
        Updated ward information with new capacity
    """
    if beds_to_add < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="beds_to_add must be at least 1",
        )
    
    updated_ward = bed_service.add_bed_capacity(department_name, ward_name, beds_to_add)
    
    if updated_ward is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Ward '{ward_name}' not found in department '{department_name}'",
        )
    
    return {
        "department": department_name,
        "ward": ward_name,
        "total": updated_ward.get("total"),
        "occupied": updated_ward.get("occupied"),
        "available": updated_ward.get("available"),
        "minBeds": updated_ward.get("minBeds"),
        "message": f"Added {beds_to_add} bed(s) to capacity",
        "last_updated": bed_service.get_last_updated()
    }


@router.post("/{department_name}/wards/{ward_name}/remove-capacity")
async def remove_bed_capacity(
    department_name: str, 
    ward_name: str, 
    beds_to_remove: int = 1
):
    """
    Remove bed capacity from a ward.
    
    Decreases total bed count with safety constraints:
    - Cannot reduce below minBeds
    - Cannot reduce below current occupied count
    
    Updates persistent storage and recalculates available beds.
    
    Args:
        department_name: Name of the department
        ward_name: Name of the ward
        beds_to_remove: Number of beds to remove (default: 1)
        
    Returns:
        Updated ward information with new capacity
        
    Raises:
        HTTPException 400 if operation violates constraints
    """
    if beds_to_remove < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="beds_to_remove must be at least 1",
        )
    
    updated_ward = bed_service.remove_bed_capacity(department_name, ward_name, beds_to_remove)
    
    if updated_ward is None:
        # Determine specific reason for failure
        from app.services.db_persistence import get_ward_data
        ward_data = get_ward_data(department_name, ward_name)
        
        if ward_data is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ward '{ward_name}' not found in department '{department_name}'",
            )
        
        current_total = ward_data.get("total", 0)
        min_beds = ward_data.get("minBeds", 0)
        occupied = ward_data.get("occupied", 0)
        
        if current_total - beds_to_remove < min_beds:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot reduce below minimum bed count of {min_beds}",
            )
        
        if current_total - beds_to_remove < occupied:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot reduce below current occupied count of {occupied}",
            )
        
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot remove bed capacity",
        )
    
    return {
        "department": department_name,
        "ward": ward_name,
        "total": updated_ward.get("total"),
        "occupied": updated_ward.get("occupied"),
        "available": updated_ward.get("available"),
        "minBeds": updated_ward.get("minBeds"),
        "message": f"Removed {beds_to_remove} bed(s) from capacity",
        "last_updated": bed_service.get_last_updated()
    }


@router.get("/analytics/critical-wards")
async def get_critical_wards(threshold_hours: float = 2.0):
    """
    Get wards predicted to be full soon.
    
    Returns wards that are forecast to reach capacity within the threshold.
    Useful for proactive capacity management.
    
    Args:
        threshold_hours: Report wards predicted to fill within this many hours (default: 2.0)
        
    Returns:
        List of critical wards sorted by urgency
    """
    critical = prediction_service.get_critical_wards(threshold_hours)
    
    return {
        "threshold_hours": threshold_hours,
        "critical_wards": critical,
        "count": len(critical),
        "timestamp": bed_service.get_last_updated()
    }


# Expose router as departments_router for imports
departments_router = router
