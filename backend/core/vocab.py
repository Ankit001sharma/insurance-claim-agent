"""Fixed vocabulary for grounds and rules.

The agents must choose from these lists, and the evals score against them, so both import from here.
(It lives in backend/, not evals/, so the application never depends on its tests.)
"""

# Grounds that support contesting the rejection
PATIENT_GROUNDS = {
    "stay_met_24_hours": "In-patient stay was 24 hours or more",
    "doctor_advised_admission": "A qualified doctor advised admission",
    "emergency_admission": "Admission was an emergency",
    "active_treatment_given": "Active treatment needing a hospital was given (e.g. IV drugs, surgery)",
    "procedure_needs_operation_theatre": "Procedure needs an operation theatre; technology shortened the stay (day care)",
    "treating_doctor_certificate": "Treating doctor certified the treatment was not OPD / admission was needed",
    "insurer_gave_no_medical_opinion": "Insurer rejected without any medical opinion",
    "insurer_rule_not_disclosed": "Insurer relied on an internal rule never disclosed to the policyholder",
    "investigations_part_of_treatment": "Tests were part of treatment, not stand-alone evaluation",
    "partly_admissible_expenses": "At least part of the expenses is payable",
}

# Grounds that support the insurer's rejection
INSURER_GROUNDS = {
    "no_doctor_advice_for_admission": "No doctor advised admission",
    "treatment_possible_as_opd": "Treatment given (e.g. oral drugs, plaster) could be done as an outpatient",
    "evaluation_only_no_active_treatment": "Admission was only for tests, with no active treatment",
    "not_admitted_as_inpatient": "Patient was never admitted as an in-patient (daily visits/OPD)",
    "under_24_hours_not_exempt": "Stay under 24 hours and the treatment is not an exempt day-care procedure",
    "documents_inconsistent": "Documents contradict each other or were altered",
    "nursing_care_only": "Stay was for nursing care, not active treatment",
    "treatment_excluded_otherwise": "Claim fails on another exclusion (dental, unproven treatment, pre-existing)",
}

ALL_GROUNDS = {**PATIENT_GROUNDS, **INSURER_GROUNDS}

RULES = {
    "policy_24_hour_condition": "Policy: minimum 24 hours in-patient hospitalisation",
    "policy_day_care_exceptions": "Policy: day-care procedures exempt from the 24-hour rule",
    "policy_opd_exclusion": "Policy: outpatient treatment not covered",
    "policy_diagnostic_exclusion": "Policy: evaluation/diagnostic expenses without active treatment excluded",
    "policy_medical_advice_requirement": "Policy: hospitalisation on the advice of a medical practitioner",
    "policy_other_exclusion": "Policy: another specific exclusion",
    "principle_utmost_good_faith": "Insurance principle: utmost good faith / disclosure",
}

DECISIONS = ("contest", "accept")
