"""
Simulation service for CareFlow AI.
Generates synthetic patients for real-time streaming demo.
"""

import random
import uuid
from datetime import datetime, timedelta
from typing import Dict, List

from app.models.patient import Patient
from app.storage.in_memory import InMemoryStorage
from app.services.ml_service import assess_risk
from app.services.department_service import assign_department
from app.services.explainability_service import generate_explanation
from app.domain.hospital_context import get_random_hospital, get_hospital_random


# Seasonal disease mapping — order must match SEASONAL_DISEASE_WEIGHTS below
SEASONAL_DISEASES = {
    "JAN_APR":  ["dengue", "influenza", "viral_fever", "chikungunya", "typhoid"],
    "MAY_AUG":  ["heatstroke", "food_poisoning", "gastroenteritis", "viral_fever", "dehydration"],
    "SEPT_DEC": ["influenza", "pneumonia", "respiratory_infection", "dengue", "viral_fever"]
}

# Weighted disease selection per season (must align index-for-index with SEASONAL_DISEASES).
# Weights reflect Tamil Nadu epidemiological burden per quarter:
#   JAN_APR  — post-winter rains: vector-borne diseases (dengue, chikungunya) peak
#   MAY_AUG  — extreme heat: heat illness and water/food-contamination dominate
#   SEPT_DEC — monsoon + cooling: respiratory surge + dengue second wave
SEASONAL_DISEASE_WEIGHTS = {
    "JAN_APR":  [0.30, 0.25, 0.20, 0.15, 0.10],
    "MAY_AUG":  [0.30, 0.25, 0.20, 0.15, 0.10],
    "SEPT_DEC": [0.30, 0.25, 0.20, 0.15, 0.10],
}

# Severity profile per season: (HIGH_cutoff, MEDIUM_cutoff) cumulative probability.
# A fresh RNG roll determines which tier governs the patient's vitals:
#   roll < HIGH_cutoff            → HIGH severity vitals
#   HIGH_cutoff ≤ roll < MED_cutoff → MEDIUM severity vitals
#   else                           → LOW severity vitals
#
#   JAN_APR  — 20 % HIGH, 50 % MEDIUM, 30 % LOW  (vector-borne causes critical cases)
#   MAY_AUG  — 35 % HIGH, 45 % MEDIUM, 20 % LOW  (heatstroke/dehydration worst burden)
#   SEPT_DEC — 25 % HIGH, 45 % MEDIUM, 30 % LOW  (respiratory serious but less acutely lethal)
SEASONAL_SEVERITY_PROFILE = {
    "JAN_APR":  (0.20, 0.70),
    "MAY_AUG":  (0.35, 0.80),
    "SEPT_DEC": (0.25, 0.70),
}

# Per-(season, severity_tier) vitals ranges: (temp_lo, temp_hi, hr_lo, hr_hi).
# Temperatures and heart rates are tuned to each season's dominant pathophysiology:
#   JAN_APR HIGH  — high dengue/chikungunya fever spikes
#   MAY_AUG HIGH  — hyperthermia and severe dehydration push HR to 150
#   SEPT_DEC HIGH — bacterial pneumonia fever + respiratory tachycardia
SEASONAL_VITALS = {
    ("JAN_APR",  "HIGH"):   (39.0, 41.0, 100, 145),
    ("JAN_APR",  "MEDIUM"): (38.0, 39.5,  85, 120),
    ("JAN_APR",  "LOW"):    (37.0, 38.5,  65, 100),
    ("MAY_AUG",  "HIGH"):   (39.5, 41.5, 110, 150),
    ("MAY_AUG",  "MEDIUM"): (38.5, 40.0,  90, 130),
    ("MAY_AUG",  "LOW"):    (37.5, 39.0,  70, 105),
    ("SEPT_DEC", "HIGH"):   (38.5, 40.5,  95, 135),
    ("SEPT_DEC", "MEDIUM"): (37.5, 39.0,  80, 115),
    ("SEPT_DEC", "LOW"):    (36.5, 38.0,  60,  95),
}

# Disease-specific symptom patterns
DISEASE_SYMPTOMS = {
    "dengue": ["high fever", "severe headache", "joint pain", "rash", "fatigue"],
    "influenza": ["fever", "cough", "sore throat", "body aches", "fatigue"],
    "viral_fever": ["fever", "body aches", "fatigue", "headache"],
    "chikungunya": ["high fever", "joint pain", "muscle pain", "headache", "rash"],
    "typhoid": ["sustained fever", "weakness", "abdominal pain", "headache", "loss of appetite"],
    "heatstroke": ["high body temperature", "confusion", "rapid heartbeat", "nausea", "dizziness"],
    "food_poisoning": ["nausea", "vomiting", "diarrhea", "abdominal cramps", "fever"],
    "gastroenteritis": ["diarrhea", "vomiting", "abdominal pain", "nausea", "fever"],
    "dehydration": ["extreme thirst", "dizziness", "fatigue", "dry mouth", "rapid heartbeat"],
    "pneumonia": ["cough", "fever", "chest pain", "difficulty breathing", "fatigue"],
    "respiratory_infection": ["cough", "sore throat", "runny nose", "fever", "chest discomfort"]
}


def _get_sim_season() -> str:
    """
    Return the current season key from SimulationContext.
    Falls back to wall-clock month only if the context is not yet initialised
    (e.g. during unit tests that don't boot the full app).
    Always returns one of: 'JAN_APR' | 'MAY_AUG' | 'SEPT_DEC'.
    """
    try:
        from app.simulation.simulation_context import get_context  # deferred — no circular import
        return get_context().current_season.value
    except Exception:
        month = datetime.now().month
        if 1 <= month <= 4:
            return "JAN_APR"
        elif 5 <= month <= 8:
            return "MAY_AUG"
        return "SEPT_DEC"


def generate_synthetic_patient_input() -> Dict:
    """
    Generate realistic synthetic PatientInput data.
    Returns dict matching PatientInput schema.
    """
    genders = ["Male", "Female", "Other"]
    ages = list(range(18, 90))

    symptom_sets = {
        "cardiac": ["chest pain", "shortness of breath", "palpitations"],
        "neuro": ["severe headache", "confusion", "vision changes"],
        "trauma": ["fall", "bleeding", "leg injury"],
        "infection": ["fever", "cough", "fatigue"],
        "general": ["abdominal pain", "nausea", "dizziness"]
    }

    condition_type = random.choice(list(symptom_sets.keys()))
    symptoms = random.sample(
        symptom_sets[condition_type],
        k=random.randint(1, len(symptom_sets[condition_type]))
    )

    heart_rate = random.randint(60, 140)
    temperature = round(random.uniform(36.5, 39.5), 1)

    blood_pressure = random.choice(
        ["120/80", "140/90", "160/100", "100/60", "90/50"]
    )

    pre_conditions = ["Hypertension", "Diabetes", "Asthma", None]
    pre_existing = random.choice(pre_conditions)

    return {
        "age": random.choice(ages),
        "gender": random.choice(genders),
        "symptoms": symptoms,
        "bloodPressure": blood_pressure,
        "heartRate": heart_rate,
        "temperature": temperature,
        "preExistingConditions": [pre_existing] if pre_existing else []
    }


def generate_widespread_disease_patient(rng: random.Random) -> Dict:
    """
    Generate patient data for a widespread seasonal disease.

    Uses the passed-in hospital-specific RNG instance.
    Season is read from SimulationContext so SET_QUARTER resets are
    immediately reflected in all new patients — no restart needed.

    IMPORTANT: rng must be the same instance created once in the caller.
    Do NOT call get_hospital_random() here.
    """
    # Read season from SimulationContext — respects SET_QUARTER resets
    season = _get_sim_season()

    # Weighted disease selection — dominant diseases drawn more frequently
    diseases = SEASONAL_DISEASES[season]
    weights  = SEASONAL_DISEASE_WEIGHTS[season]
    disease  = rng.choices(diseases, weights=weights, k=1)[0]

    # Symptom set from disease-specific table
    available_symptoms = DISEASE_SYMPTOMS[disease]
    num_symptoms = rng.randint(3, len(available_symptoms))
    symptoms = rng.sample(available_symptoms, k=num_symptoms)

    # Demographics
    genders = ["Male", "Female", "Other"]
    age    = rng.randint(18, 85)
    gender = rng.choice(genders)

    # Determine severity tier for this patient via seasonal probability profile
    high_cut, med_cut = SEASONAL_SEVERITY_PROFILE[season]
    severity_roll = rng.random()
    if severity_roll < high_cut:
        tier = "HIGH"
    elif severity_roll < med_cut:
        tier = "MEDIUM"
    else:
        tier = "LOW"

    # Vitals drawn from season+tier-specific ranges
    t_lo, t_hi, hr_lo, hr_hi = SEASONAL_VITALS[(season, tier)]
    temperature = round(rng.uniform(t_lo, t_hi), 1)
    heart_rate  = rng.randint(hr_lo, hr_hi)

    blood_pressure_options = ["120/80", "130/85", "140/90", "110/70", "100/65"]
    blood_pressure = rng.choice(blood_pressure_options)

    pre_conditions = ["Hypertension", "Diabetes", "Asthma", None, None]
    pre_existing   = rng.choice(pre_conditions)

    return {
        "age":                  age,
        "gender":               gender,
        "symptoms":             symptoms,
        "bloodPressure":        blood_pressure,
        "heartRate":            heart_rate,
        "temperature":          temperature,
        "preExistingConditions": [pre_existing] if pre_existing else [],
        "disease_name":         disease,
        # symptom_cluster = season key — aggregation buckets patients by this
        "symptom_cluster":      season,
    }


def create_simulated_patient() -> Patient:
    """
    Create fully processed synthetic patient using real ML pipeline.
    60% widespread diseases, 40% departmental cases.
    Each patient assigned to a specific hospital and district.
    Stores in memory and returns Patient object.
    """
    # Step A: Choose hospital first
    hospital = get_random_hospital()
    hospital_id = hospital["hospital_id"]
    district_id = hospital["district_id"]
    
    # Get hospital-specific random generator
    hosp_rand = get_hospital_random(hospital_id)
    
    # Step B: Decide generation type (60% widespread, 40% departmental)
    is_widespread = hosp_rand.random() < 0.6
    
    if is_widespread:
        # Generate widespread disease patient — pass rng, do NOT reinitialize
        patient_input = generate_widespread_disease_patient(hosp_rand)
        disease_name = patient_input.pop("disease_name")
        symptom_cluster = patient_input.pop("symptom_cluster")
        
        # Real ML pipeline for risk assessment
        risk_result = assess_risk(
            patient_input["age"],
            patient_input["gender"],
            patient_input["symptoms"],
            patient_input["bloodPressure"],
            patient_input["heartRate"],
            patient_input["temperature"],
            patient_input["preExistingConditions"]
        )
        
        # For widespread diseases, department = disease name
        department = disease_name
        
        # Generate explanation
        explanation = generate_explanation(
            risk_result["riskLevel"],
            risk_result["contributingFactors"],
            department
        )
        
    else:
        # Use existing departmental generation (UNCHANGED)
        patient_input = generate_synthetic_patient_input()
        symptom_cluster = "departmental"
        
        # Real ML pipeline
        risk_result = assess_risk(
            patient_input["age"],
            patient_input["gender"],
            patient_input["symptoms"],
            patient_input["bloodPressure"],
            patient_input["heartRate"],
            patient_input["temperature"],
            patient_input["preExistingConditions"]
        )
        
        # Use existing department assignment logic
        department = assign_department(
            ", ".join(patient_input["symptoms"]),
            patient_input["heartRate"],
            patient_input["bloodPressure"],
            patient_input["temperature"]
        )
        
        # Generate explanation
        explanation = generate_explanation(
            risk_result["riskLevel"],
            risk_result["contributingFactors"],
            department
        )
    
    # Set epi_until (3-7 days from now, simulated) - use same hospital rng
    epi_duration_days = hosp_rand.randint(3, 7)
    epi_until = datetime.now() + timedelta(days=epi_duration_days)
    
    # Create patient with all fields
    patient = Patient(
        patientId=str(uuid.uuid4()),
        age=patient_input["age"],
        gender=patient_input["gender"],
        symptoms=patient_input["symptoms"],
        bloodPressure=patient_input["bloodPressure"],
        heartRate=patient_input["heartRate"],
        temperature=patient_input["temperature"],
        preExistingConditions=patient_input["preExistingConditions"],
        riskScore=risk_result["riskScore"] / 100,
        riskLevel=risk_result["riskLevel"],
        department=department,
        contributingFactors=risk_result["contributingFactors"],
        reasonSummary=explanation["reasonSummary"],
        confidenceScore=explanation["confidenceScore"],
        # Extended epidemic tracking fields
        hospital_id=hospital_id,
        district_id=district_id,
        symptom_cluster=symptom_cluster,
        epi_until=epi_until
    )

    InMemoryStorage.add_patient(patient)
    return patient


def create_simulated_patient_for_hospital(hospital_id: str) -> Patient:
    """
    Create fully processed synthetic patient for a specific hospital.
    Creates ONE RNG instance and passes it to all helpers.
    60% widespread diseases, 40% departmental cases.
    """
    from app.domain.hospital_registry import get_hospital_by_id
    
    # Get hospital details
    hospital = get_hospital_by_id(hospital_id)
    if not hospital:
        # Fallback to random hospital if invalid ID
        return create_simulated_patient()
    
    district_id = hospital["district_id"]
    
    # Create ONE RNG instance — never recreated inside helpers
    hosp_rand = get_hospital_random(hospital_id)
    
    # Decide generation type (60% widespread, 40% departmental)
    is_widespread = hosp_rand.random() < 0.6
    
    if is_widespread:
        # Pass rng instance directly — no reinitialization inside helper
        patient_input = generate_widespread_disease_patient(hosp_rand)
        disease_name = patient_input.pop("disease_name")
        symptom_cluster = patient_input.pop("symptom_cluster")
        
        # Real ML pipeline for risk assessment
        risk_result = assess_risk(
            patient_input["age"],
            patient_input["gender"],
            patient_input["symptoms"],
            patient_input["bloodPressure"],
            patient_input["heartRate"],
            patient_input["temperature"],
            patient_input["preExistingConditions"]
        )
        
        # For widespread diseases, department = disease name
        department = disease_name
        
        # Generate explanation
        explanation = generate_explanation(
            risk_result["riskLevel"],
            risk_result["contributingFactors"],
            department
        )
        
    else:
        # Use existing departmental generation (UNCHANGED)
        patient_input = generate_synthetic_patient_input()
        symptom_cluster = "departmental"
        
        # Real ML pipeline
        risk_result = assess_risk(
            patient_input["age"],
            patient_input["gender"],
            patient_input["symptoms"],
            patient_input["bloodPressure"],
            patient_input["heartRate"],
            patient_input["temperature"],
            patient_input["preExistingConditions"]
        )
        
        # Use existing department assignment logic
        department = assign_department(
            ", ".join(patient_input["symptoms"]),
            patient_input["heartRate"],
            patient_input["bloodPressure"],
            patient_input["temperature"]
        )
        
        # Generate explanation
        explanation = generate_explanation(
            risk_result["riskLevel"],
            risk_result["contributingFactors"],
            department
        )
    
    # Set epi_until — use same rng instance
    epi_duration_days = hosp_rand.randint(3, 7)
    epi_until = datetime.now() + timedelta(days=epi_duration_days)
    
    # Create patient with all fields
    patient = Patient(
        patientId=str(uuid.uuid4()),
        age=patient_input["age"],
        gender=patient_input["gender"],
        symptoms=patient_input["symptoms"],
        bloodPressure=patient_input["bloodPressure"],
        heartRate=patient_input["heartRate"],
        temperature=patient_input["temperature"],
        preExistingConditions=patient_input["preExistingConditions"],
        riskScore=risk_result["riskScore"] / 100,
        riskLevel=risk_result["riskLevel"],
        department=department,
        contributingFactors=risk_result["contributingFactors"],
        reasonSummary=explanation["reasonSummary"],
        confidenceScore=explanation["confidenceScore"],
        # Extended epidemic tracking fields
        hospital_id=hospital_id,
        district_id=district_id,
        symptom_cluster=symptom_cluster,
        epi_until=epi_until
    )

    InMemoryStorage.add_patient(patient)
    return patient
