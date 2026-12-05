"""Score imputation methods.

PRIMARY (retrospective, post-hoc data cleaning -- NOT real-time prediction):
  donors/statistics = ALL unmasked observed scores of the benchmark (same assessment for the
  primary groups); donors are not restricted by date_submitted. The only context feature is
  engagement strictly BEFORE the assessment deadline. Demographics and final_result are not used.

SENSITIVITY (submission-order PROXY):
  donors restricted to unmasked scores of records with date_submitted strictly earlier than the
  target's. This is a proxy only: it does not verify when a score actually became available.
  Targets with no usable earlier donor are reported as not imputable (never filled with later
  data).

Missing submissions are never turned into marks: only existing records whose score was masked
are imputed.
"""
import numpy as np
import pandas as pd

METHODS = ("mean", "median", "assessment_median", "knn")
SENSITIVITY_METHODS = ("assessment_median_submission_order", "knn_submission_order")
L1, L2, L3 = "L1_assessment", "L2_module_presentation_type", "L3_overall"
R_ENG, R_POOL, R_NODONOR, R_NODATE = ("target_engagement_unavailable",
                                       "donor_pool_below_min_size", "no_prior_donors",
                                       "target_date_submitted_unavailable")


def _group_median(obs, key, min_size):
    g = obs.groupby(key)["score"].agg(["median", "count"])
    return g["median"].where(g["count"] >= min_size)


def assessment_median(df, masked, min_size):
    """Median by id_assessment -> by module/presentation/type -> overall median."""
    obs, tgt = df.loc[~masked], df.loc[masked]
    v = tgt["id_assessment"].map(_group_median(obs, "id_assessment", min_size)).astype(float)
    lvl = pd.Series(L1, index=tgt.index, dtype=object)
    need2 = v.isna()
    v2 = tgt["grp2"].map(_group_median(obs, "grp2", min_size)).astype(float)
    v[need2] = v2[need2]
    lvl[need2] = L2
    need3 = v.isna()
    v[need3] = obs["score"].median()
    lvl[need3] = L3
    return v.to_numpy(float), lvl.to_numpy(object)


def knn_impute(df, masked, k, min_size, chunk=500):
    """KNN within the same assessment on log1p pre-deadline engagement (1-D), mean of k donors.

    Falls back to assessment-wise median; the reason is recorded per target.
    Returns (values, levels, reasons) aligned with np.flatnonzero(masked).
    """
    n = len(df)
    out = np.full(n, np.nan)
    lvl = np.empty(n, dtype=object)
    reason = np.full(n, "", dtype=object)
    eng = df["eng_log"].to_numpy(float)
    score = df["score"].to_numpy(float)
    need = max(k, min_size)
    for _, idx in df.groupby("id_assessment").indices.items():
        idx = np.asarray(idx)
        tgt_all = idx[masked[idx]]
        if len(tgt_all) == 0:
            continue
        tm = idx[masked[idx] & np.isfinite(eng[idx])]
        dn = idx[~masked[idx] & np.isfinite(eng[idx])]
        reason[tgt_all[~np.isfinite(eng[tgt_all])]] = R_ENG
        if len(dn) < need:
            reason[tm] = R_POOL
            continue
        for s in range(0, len(tm), chunk):
            t = tm[s:s + chunk]
            diff = np.abs(eng[t][:, None] - eng[dn][None, :])
            nn = np.argsort(diff, axis=1, kind="stable")[:, :k]
            out[t] = score[dn][nn].mean(axis=1)
            lvl[t] = "KNN"
    pos = np.flatnonzero(masked)
    fb_vals, fb_lvl = assessment_median(df, masked, min_size)
    miss = np.isnan(out[pos])
    vals = out[pos].copy()
    lv = lvl[pos].copy()
    rs = reason[pos].copy()
    vals[miss] = fb_vals[miss]
    lv[miss] = ["FALLBACK_" + x for x in fb_lvl[miss]]
    return vals, lv, rs


def impute(df, masked, method, min_group_size=5, knn_k=5):
    """PRIMARY methods. Returns (values, levels, reasons) aligned with np.flatnonzero(masked)."""
    m = int(masked.sum())
    obs = df.loc[~masked, "score"]
    blank = np.full(m, "", dtype=object)
    if method == "mean":
        return np.full(m, obs.mean()), np.full(m, "global", dtype=object), blank
    if method == "median":
        return np.full(m, obs.median()), np.full(m, "global", dtype=object), blank
    if method == "assessment_median":
        v, l = assessment_median(df, masked, min_group_size)
        return v, l, blank
    if method == "knn":
        return knn_impute(df, masked, knn_k, min_group_size)
    raise ValueError(f"unknown method {method}")


def _pools(df, donors, key):
    """key -> (dates, scores, eng) of donors sorted by date_submitted (stable)."""
    sub = df.loc[donors]
    pools = {}
    for k_, g in sub.groupby(key):
        g = g.sort_values("date_submitted", kind="stable")
        pools[k_] = (g["date_submitted"].to_numpy(float), g["score"].to_numpy(float),
                     g["eng_log"].to_numpy(float))
    return pools


def impute_submission_order(df, masked, method, min_group_size=5, knn_k=5):
    """SENSITIVITY (proxy): donors submitted strictly before the target record.

    method: 'assessment_median_submission_order' or 'knn_submission_order'.
    Returns (values, levels, reasons); value NaN => not imputable (reason says why).
    """
    date = df["date_submitted"].to_numpy(float)
    eng = df["eng_log"].to_numpy(float)
    donors = (~masked) & np.isfinite(date)
    p1 = _pools(df, donors, "id_assessment")
    p2 = _pools(df, donors, "grp2")
    d_all = df.loc[donors].sort_values("date_submitted", kind="stable")
    p3 = (d_all["date_submitted"].to_numpy(float), d_all["score"].to_numpy(float),
          d_all["eng_log"].to_numpy(float))
    ida, g2 = df["id_assessment"].to_numpy(), df["grp2"].to_numpy()
    pos = np.flatnonzero(masked)
    vals = np.full(len(pos), np.nan)
    lvl = np.full(len(pos), "", dtype=object)
    rs = np.full(len(pos), "", dtype=object)

    def med_chain(i, t):
        for pool, name, need in ((p1.get(ida[i]), L1, min_group_size),
                                 (p2.get(g2[i]), L2, min_group_size), (p3, L3, 1)):
            if pool is None:
                continue
            nb = int(np.searchsorted(pool[0], t, side="left"))
            if nb >= need:
                return float(np.median(pool[1][:nb])), name
        return np.nan, ""

    for j, i in enumerate(pos):
        t = date[i]
        if not np.isfinite(t):
            rs[j] = R_NODATE
            continue
        if method == "knn_submission_order":
            pool = p1.get(ida[i])
            if not np.isfinite(eng[i]):
                rs[j] = R_ENG
            elif pool is None:
                rs[j] = R_POOL
            else:
                nb = int(np.searchsorted(pool[0], t, side="left"))
                e, s = pool[2][:nb], pool[1][:nb]
                fin = np.isfinite(e)
                if fin.sum() >= max(knn_k, min_group_size):
                    nn = np.argsort(np.abs(e[fin] - eng[i]), kind="stable")[:knn_k]
                    vals[j], lvl[j] = float(s[fin][nn].mean()), "KNN"
                    continue
                rs[j] = R_POOL
        elif method != "assessment_median_submission_order":
            raise ValueError(f"unknown method {method}")
        v, name = med_chain(i, t)
        if np.isfinite(v):
            vals[j] = v
            lvl[j] = ("FALLBACK_" + name) if method == "knn_submission_order" else name
        else:
            rs[j] = R_NODONOR
            lvl[j] = "NOT_IMPUTABLE"
    return vals, lvl, rs
