import os
import time
import requests
from dotenv import load_dotenv

load_dotenv()
API_URL = "https://assessment.ksensetech.com/api"
API_KEY = os.getenv("API_KEY")


def fetch_all_patients():
    """Fetches all patient records handling pagination, rate limiting, and retries."""
    patients = []
    page = 1
    
    while True:
        response = None
        for attempt in range(5):
            try:
                response = requests.get(
                    f"{API_URL}/patients", 
                    headers={"x-api-key": API_KEY}, 
                    params={"page": page, "limit": 20},
                    timeout=10
                )
                if response.status_code in [429, 500, 503]:
                    time.sleep(1)
                    continue
                break
            except requests.RequestException:
                time.sleep(1)

        if response and response.status_code == 200:
            data = response.json()
            batch = data.get("data") or data.get("patients") or []
            patients.extend(batch)
            
            pagination = data.get("pagination", {})
            has_next = pagination.get("hasNext")
            
            total_records = data.get("total_records", 0)
            if not has_next and (page * 20 >= total_records):
                break
            
            page += 1
        else:
            break
            
    return patients


def calculate_risk_score(patient):
    """
    Calculates various risk scores based on patient data.
    Returns: (total_score, has_data_issue, has_fever)
    """
    bp_str = patient.get("blood_pressure")
    temp_str = patient.get("temperature")
    age_input = patient.get("age")
    
    score = 0
    has_issue = False
    
    try:
        parts = str(bp_str).split("/")
        if len(parts) != 2:
            raise ValueError("Invalid BP format")
            
        sys = int(parts[0])
        dia = int(parts[1])
        
        if sys >= 140 or dia >= 90:
            score += 4 
        elif (130 <= sys <= 139) or (80 <= dia <= 89):
            score += 3 
        elif (120 <= sys <= 129) and (dia < 80):
            score += 2 
        elif (sys < 120) and (dia < 80):
            score += 1 
        else:
            score += 0
            
    except (ValueError, IndexError, AttributeError):
        has_issue = True

    is_fever = False
    try:
        temp = float(temp_str)
        is_fever = temp >= 99.6
        
        if temp >= 101.0:
            score += 2 
        elif temp >= 99.6:
            score += 1 
        else:
            score += 0 
            
    except (ValueError, TypeError):
        has_issue = True

    try:
        if isinstance(age_input, str) and not age_input.isdigit():
            raise ValueError("Non-numeric age string")
            
        age = int(age_input)
        
        if age > 65:
            score += 2
        elif age >= 40:
            score += 1
        else:
            score += 0 
            
    except (ValueError, TypeError):
        has_issue = True
        
    return score, has_issue, is_fever


def run_assessment():
    print("Fetching patient records...")
    patients = fetch_all_patients()
    print(f"Successfully fetched {len(patients)} records.")
    
    high_risk_patients = []
    fever_patients = []
    data_quality_issues = []
    
    for patient in patients:
        patient_id = patient.get("patient_id")
        score, has_issue, has_fever = calculate_risk_score(patient)
        
        if score >= 4:
            high_risk_patients.append(patient_id)
        
        if has_fever:
            fever_patients.append(patient_id)
            
        if has_issue:
            data_quality_issues.append(patient_id)

    payload = {
        "high_risk_patients": high_risk_patients,
        "fever_patients": fever_patients,
        "data_quality_issues": data_quality_issues
    }
    
    print("\nSubmitting assessment...")
    try:
        response = requests.post(
            f"{API_URL}/submit-assessment",
            headers={"x-api-key": API_KEY},
            json=payload
        )
        print("Response:", response.json())
    except Exception as e:
        print(f"Submission failed: {e}")


if __name__ == "__main__":
    run_assessment()
