# Bed Management Enhancements

## Overview

This document describes the comprehensive bed management enhancements implemented for CareFlow AI. The system now supports dynamic bed capacity management, forecast calculations, and persistent storage.

## Architecture

### Frontend Components

#### PatientContext.tsx
The central state management for patient and bed data.

**Types:**
```typescript
interface Ward {
  name: string;
  totalBeds: number;
  occupied: number;
  wardCode: string;  // Unique code for bed ID generation (e.g., "C-GW")
  minBeds: number;   // Minimum bed count - cannot go below this
}

type DepartmentsData = Record<Department, Ward[]>;
type AdmissionLogs = Record<string, number[]>; // "Dept:Ward" -> timestamps
```

**Functions:**
- `generateBedId(wardCode, bedNumber)` - Creates unique bed IDs (e.g., "C-GW-01")
- `incrementOccupied(dept, wardName)` - Patient admission
- `decrementOccupied(dept, wardName)` - Patient discharge
- `addBed(dept, wardName)` - Increase ward capacity
- `removeBed(dept, wardName)` - Decrease capacity (with minBeds constraint)
- `getDepartmentStats(dept)` - Aggregate statistics
- `getForecastHours(dept, wardName, ward)` - Admission rate forecasting

#### AdminDepartments.tsx
The admin UI for managing beds and wards.

**Features:**
- Department summary cards (Total Beds, Occupied, Available, Occupancy %)
- Ward table with columns: Name, Code, Min Beds, Current, Extra, Occupied, Available, Forecast, Capacity Controls
- Bed grid with unique IDs and visual indicators
- Individual discharge buttons per bed
- Add/Remove capacity controls
- Animation for newly added beds

### Backend Services

#### bed_service.py
Core bed management service with persistence support.

**Key Methods:**
```python
# Capacity Management
add_bed_capacity(department_name, ward_name, beds_to_add=1)
remove_bed_capacity(department_name, ward_name, beds_to_remove=1)

# Occupancy Management
persist_increment_occupied(department_name, ward_name)
persist_decrement_occupied(department_name, ward_name)

# Utilities
get_ward(department_name, ward_name) -> Ward
get_last_updated() -> str
_sync_from_db(department_name, ward_name)
```

#### predictions.py
Forecast calculation service for bed availability.

**Key Methods:**
```python
calculate_forecast_hours(department_name, ward_name) -> Optional[float]
get_department_forecast(department_name) -> Dict[str, Optional[float]]
get_all_forecasts() -> Dict[str, Dict[str, Optional[float]]]
get_critical_wards(threshold_hours=2.0) -> List[Dict]
```

### API Endpoints

#### Forecast Endpoints

**GET /api/departments/{department_name}/forecast**
- Returns forecast for all wards in a department
- Response: `{ department, forecasts: {ward_name: hours}, timestamp }`

**GET /api/departments/{department_name}/wards/{ward_name}/forecast**
- Returns forecast for a specific ward
- Response: `{ department, ward, forecast_hours, timestamp }`

#### Capacity Management Endpoints

**POST /api/departments/{department_name}/wards/{ward_name}/add-capacity**
- Query param: `beds_to_add` (default: 1)
- Response: Updated ward data with new totals

**POST /api/departments/{department_name}/wards/{ward_name}/remove-capacity**
- Query param: `beds_to_remove` (default: 1)
- Constraints: Cannot go below minBeds or current occupied count
- Response: Updated ward data or 400 error

#### Analytics Endpoint

**GET /api/departments/analytics/critical-wards**
- Query param: `threshold_hours` (default: 2.0)
- Response: List of wards predicted to fill within threshold

## Data Structure

### departments_db.json
```json
{
  "last_updated": "2026-02-15T00:00:00",
  "departments": {
    "Cardiology": {
      "wards": [
        {
          "name": "General Ward",
          "total": 30,
          "occupied": 0,
          "available": 30,
          "wardCode": "C-GW",
          "minBeds": 30
        }
      ],
      "admission_logs": []
    }
  }
}
```

### Ward Codes Reference

| Department       | Ward                   | Code     | Min Beds |
|-----------------|------------------------|----------|----------|
| Cardiology      | General Ward           | C-GW     | 30       |
| Cardiology      | ICU                    | C-ICU    | 20       |
| Cardiology      | Intermediate Care      | C-IC     | 10       |
| Neurology       | Neuro General Ward     | N-NGW    | 15       |
| Neurology       | Neuro ICU              | N-NICU   | 15       |
| Neurology       | Stroke ICU             | N-SICU   | 10       |
| Neurology       | Neuro Step Down Unit   | N-NSU    | 10       |
| General Medicine| General Medicine Ward  | GM-GMW   | 30       |
| General Medicine| High Dependency Unit   | GM-HDU   | 20       |
| General Medicine| Isolation Ward         | GM-IW    | 20       |
| Emergency       | Resuscitation Bay      | E-RB     | 30       |
| Emergency       | Observation Ward       | E-OW     | 20       |
| Emergency       | Minor Treatment Ward   | E-MTW    | 20       |
| Gynecology      | Maternity              | G-MAT    | 20       |
| Gynecology      | Antenatal              | G-ANT    | 15       |
| Gynecology      | Postnatal              | G-POST   | 15       |
| Gynecology      | Minor Treatment        | G-MT     | 10       |

**Total: 17 wards, 310 beds**

## Forecast Calculation

The forecast algorithm calculates hours until a ward is full:

```
forecast_hours = remaining_beds / admission_rate_per_hour
```

Where:
- `remaining_beds = total_beds - occupied_beds`
- `admission_rate_per_hour = count of admissions in last 60 minutes`

**Return values:**
- `0` - Ward is already full
- `null` - No admission data available for calculation
- `float` - Hours until full (based on current rate)

## Version Management

Frontend uses localStorage versioning to handle schema changes:

```typescript
const STORAGE_KEY_VERSION = "careflow_data_version";
const CURRENT_DATA_VERSION = "4.0.0";
```

When version changes, old data is cleared and reset to initial values.

## Testing

Run the test suite:

```bash
cd backend
python test_bed_enhancements.py
```

Or with pytest:

```bash
pytest test_bed_enhancements.py -v
```

### Test Coverage

1. **test_ward_data_structure** - Verifies all wards have required fields
2. **test_increment_decrement_occupied** - Tests occupancy changes
3. **test_increment_at_capacity** - Ensures capacity limits are enforced
4. **test_decrement_at_zero** - Ensures no negative occupancy
5. **test_bed_exhaustion_prediction** - Tests forecast calculation
6. **test_total_hospital_beds** - Verifies bed count totals

## Backward Compatibility

All existing functionality remains intact:
- Existing API endpoints work unchanged
- Patient context preserves all original methods
- No breaking changes to department service

## Future Enhancements

Potential improvements:
1. Real-time WebSocket updates for bed changes
2. Historical trending and analytics
3. Machine learning-based forecast improvements
4. Bed reservation system
5. Integration with patient assignment workflow
