"""Smoke test on a tiny SYNTHETIC frame (not OULAD) to check the code path only."""
import pathlib
import tempfile

import numpy as np
import pandas as pd

from educlean.profile_missing import profile, schema_check


def test_profile_runs():
    d = pathlib.Path(tempfile.mkdtemp())
    pd.DataFrame({"id_assessment": [1, 2], "id_student": [1, 2],
                  "date_submitted": [3, 4], "is_banked": [0, 0],
                  "score": [50.0, np.nan]}).to_csv(d / "studentAssessment.csv", index=False)
    p = profile(d)
    assert p.loc[p.column == "score", "n_missing"].iloc[0] == 1
    status = schema_check(d).query("file == 'studentAssessment.csv'").status.iloc[0]
    assert status == "OK"
