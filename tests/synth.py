"""SYNTHETIC OULAD-shaped data. For testing code paths ONLY; never report results from it."""
import numpy as np
import pandas as pd


def make_synthetic_oulad(d, n_students=400, seed=0):
    rng = np.random.default_rng(seed)
    mods = [("AAA", "2013J"), ("AAA", "2014J"), ("BBB", "2013J")]
    asm, sa, info, vle, reg = [], [], [], [], []
    aid = 1
    for m, p in mods:
        spec = [("TMA", 50), ("TMA", 100), ("CMA", 150), ("Exam", 240)]
        ids = []
        for t, dd in spec:
            asm.append(dict(code_module=m, code_presentation=p, id_assessment=aid,
                            assessment_type=t, date=dd if t != "Exam" or m != "BBB" else np.nan,
                            weight=10))
            ids.append((aid, t, dd))
            aid += 1
        for s in range(n_students):
            sid = mods.index((m, p)) * 1000 + s
            info.append(dict(code_module=m, code_presentation=p, id_student=sid,
                             gender="M", region="R", highest_education="HE",
                             imd_band="10-20%" if rng.random() > 0.05 else np.nan,
                             age_band="0-35", num_of_prev_attempts=0, studied_credits=60,
                             disability="N",
                             final_result=rng.choice(["Pass", "Fail", "Withdrawn"])))
            reg.append(dict(code_module=m, code_presentation=p, id_student=sid,
                            date_registration=-30, date_unregistration=np.nan))
            days = rng.choice(np.arange(-5, 240), size=rng.integers(1, 60), replace=False)
            lam = rng.lognormal(1.5, 1.0)
            for day in days:
                vle.append((m, p, sid, int(day), int(rng.poisson(lam)) + 1))
            for a, t, dd in ids:
                if rng.random() < 0.9:
                    sc = float(np.clip(rng.normal(70, 15), 0, 100))
                    if rng.random() < 0.02:
                        sc = np.nan
                    sa.append(dict(id_assessment=a, id_student=sid, date_submitted=dd,
                                   is_banked=int(rng.random() < 0.03), score=sc))
    # a few extreme engagement values (genuine-looking heavy users)
    vle = pd.DataFrame(vle, columns=["code_module", "code_presentation", "id_student", "date",
                                     "sum_click"])
    vle.loc[vle.sample(15, random_state=1).index, "sum_click"] *= 200
    vle["id_site"] = 1
    pd.DataFrame(asm).to_csv(d / "assessments.csv", index=False)
    pd.DataFrame(reg).to_csv(d / "studentRegistration.csv", index=False)
    pd.DataFrame([dict(code_module=m, code_presentation=p, module_presentation_length=240)
                  for m, p in mods]).to_csv(d / "courses.csv", index=False)
    pd.DataFrame([dict(id_site=1, code_module=m, code_presentation=p, activity_type="x",
                       week_from=np.nan, week_to=np.nan) for m, p in mods]).to_csv(
        d / "vle.csv", index=False)
    pd.DataFrame(sa).to_csv(d / "studentAssessment.csv", index=False)
    pd.DataFrame(info).to_csv(d / "studentInfo.csv", index=False)
    vle[["code_module", "code_presentation", "id_student", "id_site", "date",
         "sum_click"]].to_csv(d / "studentVle.csv", index=False)
