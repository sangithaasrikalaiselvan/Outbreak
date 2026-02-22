"""
Bed management service for CareFlow AI.
Handles bed allocation, availability tracking, and occupancy calculations.
"""

from typing import Dict, List, Optional
from datetime import datetime, timedelta

from app.models.department import Bed, BedStatus, Ward
from app.services.db_persistence import (
    load_departments_db,
    save_departments_db,
    update_ward_capacity,
    update_ward_occupied,
    get_ward_data
)


class BedService:
    """
    Service for managing hospital beds across wards and departments.
    Provides bed allocation, status tracking, and availability queries.
    """
    
    # Static ward data with minimum bed counts
    _WARD_DATA: Dict[str, List[Ward]] = {
        "Cardiology": [
            Ward(name="General Ward", total_beds=30, occupied=0, ward_code="C-GW", min_beds=30),
            Ward(name="ICU", total_beds=20, occupied=0, ward_code="C-ICU", min_beds=20),
            Ward(name="Intermediate Care", total_beds=10, occupied=0, ward_code="C-IC", min_beds=10),
        ],
        "Neurology": [
            Ward(name="Neuro General Ward", total_beds=15, occupied=0, ward_code="N-NGW", min_beds=15),
            Ward(name="Neuro ICU", total_beds=15, occupied=0, ward_code="N-NICU", min_beds=15),
            Ward(name="Stroke ICU", total_beds=10, occupied=0, ward_code="N-SICU", min_beds=10),
            Ward(name="Neuro Step Down Unit", total_beds=10, occupied=0, ward_code="N-NSU", min_beds=10),
        ],
        "General Medicine": [
            Ward(name="General Medicine Ward", total_beds=30, occupied=0, ward_code="GM-GMW", min_beds=30),
            Ward(name="High Dependency Unit", total_beds=20, occupied=0, ward_code="GM-HDU", min_beds=20),
            Ward(name="Isolation Ward", total_beds=20, occupied=0, ward_code="GM-IW", min_beds=20),
        ],
        "Emergency": [
            Ward(name="Resuscitation Bay", total_beds=30, occupied=0, ward_code="E-RB", min_beds=30),
            Ward(name="Observation Ward", total_beds=20, occupied=0, ward_code="E-OW", min_beds=20),
            Ward(name="Minor Treatment Ward", total_beds=20, occupied=0, ward_code="E-MTW", min_beds=20),
        ],
        "Gynecology": [
            Ward(name="Maternity", total_beds=20, occupied=0, ward_code="G-MAT", min_beds=20),
            Ward(name="Antenatal", total_beds=15, occupied=0, ward_code="G-ANT", min_beds=15),
            Ward(name="Postnatal", total_beds=15, occupied=0, ward_code="G-POST", min_beds=15),
            Ward(name="Minor Treatment", total_beds=10, occupied=0, ward_code="G-MT", min_beds=10),
        ],
    }
    
    def __init__(self):
        """Initialize bed service with ward data."""
        self._ward_data = self._WARD_DATA.copy()
        # Admission logs: maps "dept:ward" to list of admission timestamps
        self._admission_logs: Dict[str, List[datetime]] = {}
    
    def get_wards_for_department(self, department_name: str) -> List[Ward]:
        """
        Get all wards for a specific department.
        
        Args:
            department_name: Name of the department
            
        Returns:
            List of Ward objects for the department
        """
        return self._ward_data.get(department_name, [])
    
    def get_total_beds(self, department_name: str) -> int:
        """
        Calculate total beds for a department.
        
        Args:
            department_name: Name of the department
            
        Returns:
            Total number of beds across all wards
        """
        wards = self.get_wards_for_department(department_name)
        return sum(ward.total_beds for ward in wards)
    
    def get_occupied_beds(self, department_name: str) -> int:
        """
        Calculate occupied beds for a department.
        
        Args:
            department_name: Name of the department
            
        Returns:
            Number of occupied beds across all wards
        """
        wards = self.get_wards_for_department(department_name)
        return sum(ward.occupied for ward in wards)
    
    def get_available_beds(self, department_name: str) -> int:
        """
        Calculate available beds for a department.
        
        Args:
            department_name: Name of the department
            
        Returns:
            Number of available beds across all wards
        """
        return self.get_total_beds(department_name) - self.get_occupied_beds(department_name)
    
    def get_department_occupancy(self, department_name: str) -> float:
        """
        Calculate occupancy percentage for a department.
        
        Args:
            department_name: Name of the department
            
        Returns:
            Occupancy percentage (0-100)
        """
        total = self.get_total_beds(department_name)
        if total == 0:
            return 0.0
        occupied = self.get_occupied_beds(department_name)
        return round((occupied / total) * 100, 1)
    
    def get_ward_occupancy(self, department_name: str, ward_name: str) -> Optional[float]:
        """
        Calculate occupancy percentage for a specific ward.
        
        Args:
            department_name: Name of the department
            ward_name: Name of the ward
            
        Returns:
            Occupancy percentage or None if ward not found
        """
        wards = self.get_wards_for_department(department_name)
        for ward in wards:
            if ward.name == ward_name:
                return ward.occupancy_percentage
        return None
    
    def allocate_bed(self, department_name: str, ward_name: str, patient_id: str) -> bool:
        """
        Allocate an available bed to a patient.
        
        Args:
            department_name: Name of the department
            ward_name: Name of the ward
            patient_id: ID of the patient to assign
            
        Returns:
            True if allocation successful, False otherwise
        """
        wards = self._ward_data.get(department_name, [])
        for i, ward in enumerate(wards):
            if ward.name == ward_name and ward.occupied < ward.total_beds:
                # Update occupied count
                self._ward_data[department_name][i] = Ward(
                    name=ward.name,
                    total_beds=ward.total_beds,
                    occupied=ward.occupied + 1
                )
                return True
        return False
    
    def release_bed(self, department_name: str, ward_name: str, patient_id: str) -> bool:
        """
        Release a bed when patient is discharged.
        
        Args:
            department_name: Name of the department
            ward_name: Name of the ward
            patient_id: ID of the patient being discharged
            
        Returns:
            True if release successful, False otherwise
        """
        wards = self._ward_data.get(department_name, [])
        for i, ward in enumerate(wards):
            if ward.name == ward_name and ward.occupied > 0:
                # Update occupied count
                self._ward_data[department_name][i] = Ward(
                    name=ward.name,
                    total_beds=ward.total_beds,
                    occupied=ward.occupied - 1
                )
                return True
        return False
    
    def get_all_department_names(self) -> List[str]:
        """
        Get list of all department names.
        
        Returns:
            List of department name strings
        """
        return list(self._ward_data.keys())
    
    def get_total_hospital_beds(self) -> int:
        """
        Calculate total beds across entire hospital.
        
        Returns:
            Total number of beds in hospital
        """
        total = 0
        for dept_name in self._ward_data:
            total += self.get_total_beds(dept_name)
        return total
    
    def get_total_available_hospital_beds(self) -> int:
        """
        Calculate total available beds across entire hospital.
        
        Returns:
            Total number of available beds in hospital
        """
        available = 0
        for dept_name in self._ward_data:
            available += self.get_available_beds(dept_name)
        return available
    
    def increment_occupied(self, department_name: str, ward_name: str) -> Optional[Ward]:
        """
        Increment occupied bed count for a ward (patient admitted).
        Also logs the admission timestamp for forecast calculations.
        
        Args:
            department_name: Name of the department
            ward_name: Name of the ward
            
        Returns:
            Updated Ward object or None if operation failed
        """
        wards = self._ward_data.get(department_name, [])
        for i, ward in enumerate(wards):
            if ward.name == ward_name:
                if ward.occupied < ward.total_beds:
                    updated_ward = Ward(
                        name=ward.name,
                        total_beds=ward.total_beds,
                        occupied=ward.occupied + 1
                    )
                    self._ward_data[department_name][i] = updated_ward
                    # Log admission timestamp for forecast calculations
                    self.log_admission(department_name, ward_name)
                    return updated_ward
                return None  # Already at capacity
        return None  # Ward not found
    
    def decrement_occupied(self, department_name: str, ward_name: str) -> Optional[Ward]:
        """
        Decrement occupied bed count for a ward (patient discharged).
        
        Args:
            department_name: Name of the department
            ward_name: Name of the ward
            
        Returns:
            Updated Ward object or None if operation failed
        """
        wards = self._ward_data.get(department_name, [])
        for i, ward in enumerate(wards):
            if ward.name == ward_name:
                if ward.occupied > 0:
                    updated_ward = Ward(
                        name=ward.name,
                        total_beds=ward.total_beds,
                        occupied=ward.occupied - 1
                    )
                    self._ward_data[department_name][i] = updated_ward
                    return updated_ward
                return None  # Already at 0
        return None  # Ward not found
    
    def get_ward(self, department_name: str, ward_name: str) -> Optional[Ward]:
        """
        Get a specific ward by department and ward name.
        
        Args:
            department_name: Name of the department
            ward_name: Name of the ward
            
        Returns:
            Ward object or None if not found
        """
        wards = self._ward_data.get(department_name, [])
        for ward in wards:
            if ward.name == ward_name:
                return ward
        return None
    
    def log_admission(self, department_name: str, ward_name: str) -> None:
        """
        Log an admission timestamp for a ward.
        Should be called every time a bed is allocated.
        
        Args:
            department_name: Name of the department
            ward_name: Name of the ward
        """
        key = f"{department_name}:{ward_name}"
        if key not in self._admission_logs:
            self._admission_logs[key] = []
        self._admission_logs[key].append(datetime.now())
    
    def predict_bed_exhaustion(
        self, 
        department_name: str, 
        ward_name: str
    ) -> Dict[str, Optional[float]]:
        """
        Predict hours until all beds are full based on admission rate.
        Uses current total beds, current occupied beds, and current admission logs.
        
        Args:
            department_name: Name of the department
            ward_name: Name of the ward
            
        Returns:
            Dict with 'forecast_hours': float, None (no data), or 0 (already full)
        """
        ward = self.get_ward(department_name, ward_name)
        if not ward:
            return {"forecast_hours": None}
        
        total = ward.total_beds
        occupied = ward.occupied
        remaining = total - occupied
        
        # Already full
        if remaining <= 0:
            return {"forecast_hours": 0}
        
        # Check admissions in last 1 hour
        key = f"{department_name}:{ward_name}"
        logs = self._admission_logs.get(key, [])
        
        one_hour_ago = datetime.now() - timedelta(hours=1)
        recent_admissions = [t for t in logs if t >= one_hour_ago]
        
        rate = len(recent_admissions)
        
        # No data to calculate rate
        if rate == 0:
            return {"forecast_hours": None}
        
        forecast_hours = remaining / rate
        
        return {"forecast_hours": round(forecast_hours, 2)}
    
    def add_bed_capacity(
        self, 
        department_name: str, 
        ward_name: str, 
        beds_to_add: int = 1
    ) -> Optional[Dict[str, any]]:
        """
        Safely add bed capacity to a ward.
        Updates persistent storage and logs the change.
        
        Args:
            department_name: Name of the department
            ward_name: Name of the ward
            beds_to_add: Number of beds to add (default: 1)
            
        Returns:
            Updated ward data dict with new totals, or None if failed
        """
        # Get current ward data from persistent storage
        ward_data = get_ward_data(department_name, ward_name)
        if not ward_data:
            return None
        
        current_total = ward_data.get("total", 0)
        new_total = current_total + beds_to_add
        
        # Update capacity in persistent storage
        updated_ward = update_ward_capacity(department_name, ward_name, new_total)
        
        if updated_ward:
            # Also update in-memory cache
            self._sync_from_db(department_name, ward_name)
        
        return updated_ward
    
    def remove_bed_capacity(
        self, 
        department_name: str, 
        ward_name: str, 
        beds_to_remove: int = 1
    ) -> Optional[Dict[str, any]]:
        """
        Safely remove bed capacity from a ward.
        Enforces minimum bed constraint - cannot reduce below minBeds.
        Cannot reduce below current occupied count.
        
        Args:
            department_name: Name of the department
            ward_name: Name of the ward
            beds_to_remove: Number of beds to remove (default: 1)
            
        Returns:
            Updated ward data dict with new totals, or None if operation violates constraints
        """
        # Get current ward data from persistent storage
        ward_data = get_ward_data(department_name, ward_name)
        if not ward_data:
            return None
        
        current_total = ward_data.get("total", 0)
        current_occupied = ward_data.get("occupied", 0)
        min_beds = ward_data.get("minBeds", 0)
        
        new_total = current_total - beds_to_remove
        
        # Safety checks
        if new_total < min_beds:
            # Cannot reduce below minimum bed count
            return None
        
        if new_total < current_occupied:
            # Cannot reduce below current occupied count
            return None
        
        # Update capacity in persistent storage
        updated_ward = update_ward_capacity(department_name, ward_name, new_total)
        
        if updated_ward:
            # Also update in-memory cache
            self._sync_from_db(department_name, ward_name)
        
        return updated_ward
    
    def _sync_from_db(self, department_name: str, ward_name: str) -> None:
        """
        Sync in-memory ward data from persistent database.
        Updates the local cache to match database state.
        
        Args:
            department_name: Name of the department
            ward_name: Name of the ward
        """
        ward_data = get_ward_data(department_name, ward_name)
        if not ward_data:
            return
        
        # Update in-memory cache
        wards = self._ward_data.get(department_name, [])
        for i, ward in enumerate(wards):
            if ward.name == ward_name:
                # Create updated Ward object from database data
                updated_ward = Ward(
                    name=ward_data.get("name"),
                    total_beds=ward_data.get("total"),
                    occupied=ward_data.get("occupied"),
                    ward_code=ward_data.get("wardCode"),
                    min_beds=ward_data.get("minBeds", 0)
                )
                self._ward_data[department_name][i] = updated_ward
                break
    
    def persist_increment_occupied(
        self, 
        department_name: str, 
        ward_name: str
    ) -> Optional[Dict[str, any]]:
        """
        Increment occupied bed count with persistent storage.
        Also logs admission timestamp for forecast calculations.
        
        Args:
            department_name: Name of the department
            ward_name: Name of the ward
            
        Returns:
            Updated ward data dict or None if failed
        """
        # Use db_persistence to update and log
        updated_ward = update_ward_occupied(department_name, ward_name, +1)
        
        if updated_ward:
            # Sync in-memory cache
            self._sync_from_db(department_name, ward_name)
        
        return updated_ward
    
    def persist_decrement_occupied(
        self, 
        department_name: str, 
        ward_name: str
    ) -> Optional[Dict[str, any]]:
        """
        Decrement occupied bed count with persistent storage.
        
        Args:
            department_name: Name of the department
            ward_name: Name of the ward
            
        Returns:
            Updated ward data dict or None if failed
        """
        # Use db_persistence to update
        updated_ward = update_ward_occupied(department_name, ward_name, -1)
        
        if updated_ward:
            # Sync in-memory cache
            self._sync_from_db(department_name, ward_name)
        
        return updated_ward
    
    def get_last_updated(self) -> Optional[str]:
        """
        Get the last updated timestamp from persistent storage.
        
        Returns:
            ISO format timestamp string or None
        """
        data = load_departments_db()
        return data.get("last_updated")


# Singleton instance for application-wide use
bed_service = BedService()
