"""Tiny FHIR Patient lookup over synthetic data. Logs opaque IDs only."""
import logging
log = logging.getLogger("patient_lookup")

PATIENTS = {
    "pt-001": {"resourceType": "Patient", "id": "pt-001",
               "name": [{"family": "Patient", "given": ["Test"]}],
               "birthDate": "1900-01-01"},
}

def get_patient(patient_id):
    log.info("lookup id=%s", patient_id)
    p = PATIENTS.get(patient_id)
    if p is None:
        raise KeyError(f"patient not found: id={patient_id}")
    return p
