"""
Bed forecast and prediction service for CareFlow AI.
Calculates bed availability forecasts based on admission rates.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from app.services.db_persistence import load_departments_db


class PredictionService:
    """
    Service for predicting bed availability and calculating forecasts.
    Uses live bed counts and admission logs from persistent storage.
    """
    
    def calculate_forecast_hours(
        self, 
        department_name: str, 
        ward_name: str
    ) -> Optional[float]:
        """
        Calculate hours until ward is full based on recent admission rate.
        
        Uses current live bed counts (total, occupied) from database.
        Analyzes admission logs from the last hour to determine rate.
        
        Args:
            department_name: Name of the department
            ward_name: Name of the ward
            
        Returns:
            Forecast hours (float), 0 if already full, or None if insufficient data
        """
        # Load current data from database
        data = load_departments_db()
        departments = data.get("departments", {})
        
        if department_name not in departments:
            return None
        
        dept_data = departments[department_name]
        wards = dept_data.get("wards", [])
        
        # Find the ward
        ward = None
        for w in wards:
            if w.get("name") == ward_name:
                ward = w
                break
        
        if not ward:
            return None
        
        # Get current bed counts (live data, not hardcoded)
        total = ward.get("total", 0)
        occupied = ward.get("occupied", 0)
        remaining = total - occupied
        
        # Already full
        if remaining <= 0:
            return 0.0
        
        # Get admission logs for this ward
        admission_logs = dept_data.get("admission_logs", [])
        
        # Filter logs for this specific ward
        ward_logs = [
            log for log in admission_logs 
            if log.get("ward") == ward_name
        ]
        
        # Calculate admission rate from last hour
        one_hour_ago = datetime.now() - timedelta(hours=1)
        recent_admissions = []
        
        for log in ward_logs:
            timestamp_str = log.get("timestamp")
            if timestamp_str:
                try:
                    timestamp = datetime.fromisoformat(timestamp_str)
                    if timestamp >= one_hour_ago:
                        recent_admissions.append(timestamp)
                except (ValueError, TypeError):
                    continue
        
        rate = len(recent_admissions)
        
        # No data to calculate rate
        if rate == 0:
            return None
        
        # Calculate forecast: remaining beds / admissions per hour
        forecast_hours = remaining / rate
        return round(forecast_hours, 2)
    
    def get_department_forecast(
        self, 
        department_name: str
    ) -> Dict[str, Optional[float]]:
        """
        Calculate forecast for all wards in a department.
        
        Args:
            department_name: Name of the department
            
        Returns:
            Dictionary mapping ward names to forecast hours
        """
        data = load_departments_db()
        departments = data.get("departments", {})
        
        if department_name not in departments:
            return {}
        
        dept_data = departments[department_name]
        wards = dept_data.get("wards", [])
        
        forecasts = {}
        for ward in wards:
            ward_name = ward.get("name")
            if ward_name:
                forecasts[ward_name] = self.calculate_forecast_hours(
                    department_name, 
                    ward_name
                )
        
        return forecasts
    
    def get_all_forecasts(self) -> Dict[str, Dict[str, Optional[float]]]:
        """
        Calculate forecasts for all wards across all departments.
        
        Returns:
            Nested dictionary: {department: {ward: forecast_hours}}
        """
        data = load_departments_db()
        departments = data.get("departments", {})
        
        all_forecasts = {}
        for dept_name in departments:
            all_forecasts[dept_name] = self.get_department_forecast(dept_name)
        
        return all_forecasts
    
    def get_critical_wards(
        self, 
        threshold_hours: float = 2.0
    ) -> List[Dict[str, Any]]:
        """
        Get wards that are predicted to be full soon.
        
        Args:
            threshold_hours: Report wards predicted to fill within this many hours
            
        Returns:
            List of dicts with department, ward, and forecast information
        """
        all_forecasts = self.get_all_forecasts()
        critical = []
        
        for dept_name, ward_forecasts in all_forecasts.items():
            for ward_name, forecast in ward_forecasts.items():
                if forecast is not None and 0 < forecast <= threshold_hours:
                    critical.append({
                        "department": dept_name,
                        "ward": ward_name,
                        "forecast_hours": forecast,
                        "status": "critical"
                    })
        
        # Sort by most urgent first
        critical.sort(key=lambda x: x["forecast_hours"])
        return critical


# Singleton instance
prediction_service = PredictionService()
