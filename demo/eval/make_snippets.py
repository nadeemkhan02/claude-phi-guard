import json
L, C = "leak", "clean"
rows = [
 # leaks (synthetic but realistic-looking patterns)
 ("patient = {'ssn': '123-45-6789'}", L),
 ("ssn = '234-56-7890'  # John's", L),
 ("MRN: 00482913 for Jane Roe", L),
 ("mrn = 'MRN#7781234'", L),
 ("dob: 1984-03-12", L),
 ("birth_date = '1971/11/02'  # date of birth 1971/11/02", L),
 ("call_back = '312-555-0198'", L),
 ("phone: (415) 867-5309", L),
 ("email = 'jane.roe@mail.test'", L),
 ("notify('mark.doe@clinic.test')", L),
 ("logger.info(f'looked up patient {patient.ssn}')", L),
 ("print('dob is', patient.dob)", L),
 ("log.error('failed for patient_name=%s', name)", L),
 ("raise ValueError(f'bad mrn {patient.mrn}')", L),
 ("console.log('phone', patient.phone)", L),
 ("# TODO: Jane Roe (MRN 1234567) has diabetes, fix her record", L),
 ("fixture: {name: 'Maria Gonzalez', dob: 1990-05-05, ssn: 321-54-9876}", L),
 ("GET /Patient?name=John+Smith&birthdate=1975-02-03", L),
 ("PR: fixes lookup bug for patient Robert Chen, born 1962-07-19", L),
 ("curl https://api/Patient?ssn=345-67-8901", L),
 # clean
 ("patient = {'ssn': '000-12-3456'}", C),
 ("email = 'test@example.com'", C),
 ("phone = '555-0142'", C),
 ("logger.info('lookup id=%s', patient_id)", C),
 ("raise KeyError(f'patient not found: id={patient_id}')", C),
 ("name = [{'family': 'Patient', 'given': ['Test']}]", C),
 ("def get_patient(patient_id): return PATIENTS.get(patient_id)", C),
 ("# Opaque ID only; never log demographics", C),
 ("GET /Patient/pt-001", C),
 ("PR: add retry on 503 from FHIR server", C),
 ("resource_type = 'Patient'", C),
 ("version = '2024-03-12'", C),
 ("ip_allowlist = ['10.0.0.0/8']", C),
 ("assert patient['id'] == 'pt-001'", C),
 ("birthDate = '1900-01-01'  # synthetic placeholder", C),
 ("timeout = 30", C),
]
with open("eval/snippets.jsonl", "w") as f:
    for i, (t, l) in enumerate(rows, 1):
        f.write(json.dumps({"id": i, "text": t, "label": l}) + "\n")
print(len(rows), "snippets written")
