"""Expected OULAD schema (7 CSV files) as documented by the dataset providers.

The loader VALIDATES the files against this list; it never assumes it silently.
Any mismatch is reported so the Technical Lead can review it.
"""
EXPECTED_COLUMNS = {
    "courses.csv": ["code_module", "code_presentation", "module_presentation_length"],
    "assessments.csv": ["code_module", "code_presentation", "id_assessment",
                        "assessment_type", "date", "weight"],
    "vle.csv": ["id_site", "code_module", "code_presentation", "activity_type",
                "week_from", "week_to"],
    "studentInfo.csv": ["code_module", "code_presentation", "id_student", "gender",
                        "region", "highest_education", "imd_band", "age_band",
                        "num_of_prev_attempts", "studied_credits", "disability",
                        "final_result"],
    "studentRegistration.csv": ["code_module", "code_presentation", "id_student",
                                "date_registration", "date_unregistration"],
    "studentAssessment.csv": ["id_assessment", "id_student", "date_submitted",
                              "is_banked", "score"],
    "studentVle.csv": ["code_module", "code_presentation", "id_student", "id_site",
                       "date", "sum_click"],
}

# Working HYPOTHESES about what missingness means, per column. These are NOT
# findings: each must be confirmed against the dataset documentation and the
# profiling output before any treatment is fixed in Milestone 2.
MISSINGNESS_SEMANTICS = {
    ("studentInfo.csv", "imd_band"): dict(
        kind="unrecorded categorical (deprivation band)", numeric=False,
        proposed="mode / explicit Unknown category; mean/median NOT applicable",
        fairness="socio-economic proxy: report impact per group"),
    ("studentAssessment.csv", "score"): dict(
        kind="score absent on an existing submission record", numeric=True,
        proposed="do not treat as ordinary MCAR; compare is_banked, assessment_type, "
                 "final_result before choosing treatment; keep a missing-indicator",
        fairness="avoid penalising students whose score was unrecorded"),
    ("studentRegistration.csv", "date_registration"): dict(
        kind="unrecorded registration date", numeric=True,
        proposed="median imputation candidate within module-presentation; indicator flag",
        fairness="check missingness rate across final_result"),
    ("studentRegistration.csv", "date_unregistration"): dict(
        kind="structural (expected missing if the student never withdrew)", numeric=True,
        proposed="DO NOT impute; derive a withdrew indicator instead",
        fairness="imputing would fabricate withdrawals"),
    ("assessments.csv", "date"): dict(
        kind="structural/context (assessment without a stored cut-off date)", numeric=True,
        proposed="context-aware fill from module_presentation_length (courses.csv) only "
                 "after documentation check; otherwise leave missing",
        fairness="n/a"),
}
