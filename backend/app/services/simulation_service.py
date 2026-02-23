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


# Seasonal disease mapping
SEASONAL_DISEASES = {
    "JAN_APR": ["dengue", "influenza", "viral_fever", "chikungunya", "typhoid"],
    "MAY_AUG": ["heatstroke", "food_poisoning", "gastroenteritis", "viral_fever", "dehydration"],
    "SEPT_DEC": ["influenza", "pneumonia", "respiratory_infection", "dengue", "viral_fever"]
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


def get_current_season() -> str:
    """Determine current season based on month."""
    month = datetime.now().month
    if 1 <= month <= 4:
        return "JAN_APR"
    elif 5 <= month <= 8:
        return "MAY_AUG"
    else:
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
    Generate patient data for widespread seasonal disease.
    Uses the passed-in hospital-specific RNG instance.
    Returns dict with disease-specific symptoms and disease_name.
    
    IMPORTANT: rng must be the same instance created once in the caller.
    Do NOT call get_hospital_random() here.
    """
    # Determine current season and select disease
    season = get_current_season()
    disease = rng.choice(SEASONAL_DISEASES[season])
    
    # Get disease-specific symptoms
    available_symptoms = DISEASE_SYMPTOMS[disease]
    num_symptoms = rng.randint(3, len(available_symptoms))
    symptoms = rng.sample(available_symptoms, k=num_symptoms)
    
    # Generate demographics
    genders = ["Male", "Female", "Other"]
    age = rng.randint(18, 85)
    gender = rng.choice(genders)
    
    # Generate vitals (skewed toward moderate/high severity)
    # Higher temperature for fever-related diseases
    if "fever" in disease.lower() or disease in ["dengue", "chikungunya", "typhoid", "influenza"]:
        temperature = round(rng.uniform(38.0, 40.5), 1)
    else:
        temperature = round(rng.uniform(37.0, 39.0), 1)
    
    # Higher heart rate for severe conditions
    if disease in ["heatstroke", "dehydration", "dengue", "chikungunya"]:
        heart_rate = rng.randint(90, 140)
    else:
        heart_rate = rng.randint(70, 120)
    
    # Blood pressure variations
    blood_pressure_options = ["120/80", "130/85", "140/90", "110/70", "100/65"]
    blood_pressure = rng.choice(blood_pressure_options)
    
    # Pre-existing conditions
    pre_conditions = ["Hypertension", "Diabetes", "Asthma", None, None]
    pre_existing = rng.choice(pre_conditions)
    
    return {
        "age": age,
        "gender": gender,
        "symptoms": symptoms,
        "bloodPressure": blood_pressure,
        "heartRate": heart_rate,
        "temperature": temperature,
        "preExistingConditions": [pre_existing] if pre_existing else [],
        "disease_name": disease,
        "symptom_cluster": season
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
