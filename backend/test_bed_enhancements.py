"""
Comprehensive test suite for bed management enhancements.
Tests bed capacity management, forecasting, and persistence.
"""

import pytest
import sys
import os

# Add app to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.services.bed_service import BedService
from app.services.predictions import PredictionService
from app.services.db_persistence import (
    load_departments_db,
    get_ward_data,
    update_ward_capacity,
    update_ward_occupied
)


class TestBedService:
    """Test suite for BedService enhancements."""
    
    def setup_method(self):
        """Setup fresh service instance for each test."""
        self.bed_service = BedService()
    
    def test_ward_data_structure(self):
        """Test that all wards have required fields."""
        departments = self.bed_service.get_all_department_names()
        
        assert len(departments) == 5, "Should have 5 departments"
        
        expected_departments = ["Cardiology", "Neurology", "General Medicine", "Emergency", "Gynecology"]
        for dept in expected_departments:
            assert dept in departments, f"Missing department: {dept}"
            
        # Check ward structure
        cardiology_wards = self.bed_service.get_wards_for_department("Cardiology")
        assert len(cardiology_wards) == 3, "Cardiology should have 3 wards"
        
        for ward in cardiology_wards:
            assert hasattr(ward, 'name'), "Ward should have name"
            assert hasattr(ward, 'total_beds'), "Ward should have total_beds"
            assert hasattr(ward, 'occupied'), "Ward should have occupied"
            assert hasattr(ward, 'ward_code'), "Ward should have ward_code"
            assert hasattr(ward, 'min_beds'), "Ward should have min_beds"
    
    def test_increment_decrement_occupied(self):
        """Test bed occupancy increment and decrement."""
        dept = "Cardiology"
        ward_name = "General Ward"
        
        # Get initial state
        ward = self.bed_service.get_ward(dept, ward_name)
        initial_occupied = ward.occupied
        
        # Test increment
        updated = self.bed_service.increment_occupied(dept, ward_name)
        assert updated is not None, "Increment should succeed"
        assert updated.occupied == initial_occupied + 1, "Occupied should increase by 1"
        
        # Test decrement
        updated = self.bed_service.decrement_occupied(dept, ward_name)
        assert updated is not None, "Decrement should succeed"
        assert updated.occupied == initial_occupied, "Occupied should return to initial"
    
    def test_increment_at_capacity(self):
        """Test that increment fails when ward is full."""
        dept = "Cardiology"
        ward_name = "ICU"
        
        # Fill the ward to capacity
        ward = self.bed_service.get_ward(dept, ward_name)
        while ward.occupied < ward.total_beds:
            result = self.bed_service.increment_occupied(dept, ward_name)
            if result is None:
                break
            ward = result
        
        # Try to increment beyond capacity
        result = self.bed_service.increment_occupied(dept, ward_name)
        assert result is None, "Should not be able to exceed capacity"
    
    def test_decrement_at_zero(self):
        """Test that decrement fails when no beds occupied."""
        dept = "Neurology"
        ward_name = "Neuro General Ward"
        
        # Empty the ward
        ward = self.bed_service.get_ward(dept, ward_name)
        while ward.occupied > 0:
            result = self.bed_service.decrement_occupied(dept, ward_name)
            if result is None:
                break
            ward = result
        
        # Try to decrement below zero
        result = self.bed_service.decrement_occupied(dept, ward_name)
        assert result is None, "Should not be able to go below 0"
    
    def test_bed_exhaustion_prediction(self):
        """Test bed exhaustion forecast calculation."""
        dept = "Emergency"
        ward_name = "Resuscitation Bay"
        
        # When no admissions logged, should return None
        prediction = self.bed_service.predict_bed_exhaustion(dept, ward_name)
        assert "forecast_hours" in prediction
        
        # Simulate some admissions to generate data
        for _ in range(3):
            self.bed_service.increment_occupied(dept, ward_name)
        
        # Now there should be admission data
        ward = self.bed_service.get_ward(dept, ward_name)
        remaining = ward.total_beds - ward.occupied
        
        if remaining <= 0:
            prediction = self.bed_service.predict_bed_exhaustion(dept, ward_name)
            assert prediction["forecast_hours"] == 0, "Full ward should return 0"
    
    def test_total_hospital_beds(self):
        """Test hospital-wide bed calculations."""
        total = self.bed_service.get_total_hospital_beds()
        
        # 310 beds total across 5 departments
        assert total == 310, f"Expected 310 total beds, got {total}"
        
        # Check department totals
        cardiology_total = self.bed_service.get_total_beds("Cardiology")
        assert cardiology_total == 60, f"Cardiology should have 60 beds, got {cardiology_total}"
        
        neurology_total = self.bed_service.get_total_beds("Neurology")
        assert neurology_total == 50, f"Neurology should have 50 beds, got {neurology_total}"
        
        gm_total = self.bed_service.get_total_beds("General Medicine")
        assert gm_total == 70, f"General Medicine should have 70 beds, got {gm_total}"
        
        emergency_total = self.bed_service.get_total_beds("Emergency")
        assert emergency_total == 70, f"Emergency should have 70 beds, got {emergency_total}"
        
        gynecology_total = self.bed_service.get_total_beds("Gynecology")
        assert gynecology_total == 60, f"Gynecology should have 60 beds, got {gynecology_total}"


class TestPredictionService:
    """Test suite for PredictionService."""
    
    def setup_method(self):
        """Setup fresh service instance for each test."""
        self.prediction_service = PredictionService()
    
    def test_department_forecast(self):
        """Test department-wide forecast calculation."""
        forecasts = self.prediction_service.get_department_forecast("Cardiology")
        
        # Should return forecasts for each ward
        assert isinstance(forecasts, dict), "Should return dictionary"
    
    def test_all_forecasts(self):
        """Test hospital-wide forecast calculation."""
        all_forecasts = self.prediction_service.get_all_forecasts()
        
        assert isinstance(all_forecasts, dict), "Should return dictionary"
        # Should have forecasts for all 5 departments if data exists
    
    def test_critical_wards(self):
        """Test critical ward identification."""
        critical = self.prediction_service.get_critical_wards(threshold_hours=2.0)
        
        assert isinstance(critical, list), "Should return list"
        
        # Each critical ward should have required fields
        for ward in critical:
            assert "department" in ward
            assert "ward" in ward
            assert "forecast_hours" in ward
            assert "status" in ward


def run_tests():
    """Run all tests and print results."""
    print("=" * 60)
    print("Running Bed Management Enhancement Tests")
    print("=" * 60)
    
    # Run pytest programmatically
    exit_code = pytest.main([
        __file__,
        "-v",
        "--tb=short",
        "-x"  # Stop on first failure
    ])
    
    if exit_code == 0:
        print("\n" + "=" * 60)
        print("✓ All tests passed!")
        print("=" * 60)
    else:
        print("\n" + "=" * 60)
        print("✗ Some tests failed")
        print("=" * 60)
    
    return exit_code


if __name__ == "__main__":
    run_tests()
