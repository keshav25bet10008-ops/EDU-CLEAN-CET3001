"""Read-only loading of OULAD tables and construction of the score analysis frame."""
from pathlib import Path

import numpy as np
import pandas as pd

from .integrity import RawDataError, sha256_file  # noqa: F401  (re-exported)
from .profile_missing import CHUNK_SIZE, NA_VALUES, ColumnProfiler

KEYS = ["code_module", "code_presentation", "id_student"]
SOURCE_TABLES = "studentAssessment.csv;assessments.csv;studentVle.csv"


def _profiled(df, profilers, name):
    p = ColumnProfiler()
    p.update(df)
    profilers[name] = p


def load_inputs(raw_dir, chunk_size=CHUNK_SIZE):
    """Load the tables needed for Milestone 2 (files only read).

    Column profiles are accumulated during this single pass, so studentVle.csv is read ONCE
    (in chunks, aggregated to per-student-day clicks) and never re-read for profiling.
    """
    raw_dir = Path(raw_dir)
    profilers = {}
    sa = pd.read_csv(raw_dir / "studentAssessment.csv", na_values=NA_VALUES)
    asm = pd.read_csv(raw_dir / "assessments.csv", na_values=NA_VALUES)
    info_full = pd.read_csv(raw_dir / "studentInfo.csv", na_values=NA_VALUES)
    for name, df in (("studentAssessment.csv", sa), ("assessments.csv", asm),
                     ("studentInfo.csv", info_full)):
        _profiled(df, profilers, name)

    n_coerced = 0
    if not pd.api.types.is_numeric_dtype(sa["score"]):
        coerced = pd.to_numeric(sa["score"], errors="coerce")
        n_coerced = int((sa["score"].notna() & coerced.isna()).sum())
        sa["score"] = coerced
    sa["id_student"] = sa["id_student"].astype("int64")
    info = info_full[KEYS + ["final_result"]].copy()
    info["id_student"] = info["id_student"].astype("int64")

    vle_prof, parts, n_vle = ColumnProfiler(), [], 0
    vle_path = raw_dir / "studentVle.csv"
    vle_prof.init(pd.read_csv(vle_path, nrows=0).columns)
    for ch in pd.read_csv(vle_path, na_values=NA_VALUES, chunksize=chunk_size):
        vle_prof.update(ch)
        n_vle += len(ch)
        c = ch[KEYS + ["date", "sum_click"]].copy()
        if c["id_student"].isna().any():
            raise RawDataError("studentVle.csv contains null id_student values")
        c["id_student"] = c["id_student"].astype("int64")
        parts.append(c.groupby(KEYS + ["date"], as_index=False)["sum_click"].sum())
    profilers["studentVle.csv"] = vle_prof
    daily = (pd.concat(parts, ignore_index=True) if parts
             else pd.DataFrame(columns=KEYS + ["date", "sum_click"]))
    daily = daily.groupby(KEYS + ["date"], as_index=False)["sum_click"].sum()
    return dict(sa=sa, asm=asm, info=info, daily=daily, profilers=profilers,
                counts=dict(studentAssessment=len(sa), assessments=len(asm),
                            studentInfo=len(info), studentVle=n_vle,
                            score_values_coerced_to_nan=n_coerced, chunk_size=chunk_size))


def pre_deadline_clicks(df, daily):
    """Total clicks strictly BEFORE the assessment deadline (no future data).

    Unknown deadline => NaN (engagement unavailable). No VLE record before it => 0.
    """
    d = daily.sort_values(KEYS + ["date"]).copy()
    d["cum_clicks"] = d.groupby(KEYS)["sum_click"].cumsum()
    d["date"] = d["date"].astype("float64")
    d = d[KEYS + ["date", "cum_clicks"]].sort_values("date")

    ok = df["deadline"].notna() & df["code_module"].notna()
    left = df.loc[ok, KEYS + ["deadline"]].copy()
    left["deadline"] = left["deadline"].astype("float64")
    left["_row"] = left.index
    left = left.sort_values("deadline")
    res = pd.merge_asof(left, d, left_on="deadline", right_on="date", by=KEYS,
                        direction="backward", allow_exact_matches=False)
    out = pd.Series(np.nan, index=df.index)
    out.loc[res["_row"].to_numpy()] = res["cum_clicks"].fillna(0.0).to_numpy()
    return out


def build_score_frame(inputs, cfg):
    """Score table + assessment context + pre-deadline engagement + indicators."""
    a = inputs["asm"][["id_assessment", "code_module", "code_presentation",
                       "assessment_type", "date", "weight"]].rename(columns={"date": "deadline"})
    df = inputs["sa"].merge(a, on="id_assessment", how="left", validate="many_to_one")
    df["score_missing_original"] = df["score"].isna()
    df["score_out_of_bounds"] = df["score"].notna() & ~df["score"].between(cfg.score_min,
                                                                            cfg.score_max)
    df["pre_deadline_clicks"] = pre_deadline_clicks(df, inputs["daily"])
    df["eng_log"] = np.log1p(df["pre_deadline_clicks"])
    df = df.merge(inputs["info"], on=KEYS, how="left", validate="many_to_one")
    df["grp2"] = (df["code_module"].astype(str) + "|" + df["code_presentation"].astype(str)
                  + "|" + df["assessment_type"].astype(str))
    return df


def eligible_scores(df, types):
    """Originally observed, in-bounds scores of the given assessment types (ground truth)."""
    m = df["assessment_type"].isin(types) & df["score"].notna() & ~df["score_out_of_bounds"]
    return df.loc[m].reset_index(drop=True)
