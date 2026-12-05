"""Outlier analysis on student-level engagement (TotalClicks).

Detection is per (code_module, code_presentation) group. Nothing is deleted: observations are
flagged and classified. Modified Z-score is reported as not computable when MAD == 0.
"""
import numpy as np
import pandas as pd
from scipy import stats

from .data import KEYS, SOURCE_TABLES

SCALES = {"raw": lambda x: x, "log1p": np.log1p}
GROUP_KEYS = ["code_module", "code_presentation"]
DETECTORS = ["z_raw", "mz_raw", "z_log1p", "mz_log1p", "iqr_raw", "iqr_log1p"]


def total_clicks(daily, info):
    t = daily.groupby(KEYS, as_index=False)["sum_click"].sum().rename(
        columns={"sum_click": "TotalClicks"})
    t["TotalClicks"] = t["TotalClicks"].astype(float)
    return t.merge(info, on=KEYS, how="left", validate="one_to_one")


def _z(x):
    sd = x.std(ddof=1) if len(x) > 1 else np.nan
    if not np.isfinite(sd) or sd == 0:
        return np.full(len(x), np.nan), False
    return (x - x.mean()) / sd, True


def _mz(x):
    med = np.median(x)
    mad = np.median(np.abs(x - med))
    if mad == 0:
        return np.full(len(x), np.nan), False
    return 0.6745 * (x - med) / mad, True


def _iqr(x, k):
    q1, q3 = np.percentile(x, [25, 75])
    iqr = q3 - q1
    if iqr == 0:
        return np.zeros(len(x), bool), False
    return (x < q1 - k * iqr) | (x > q3 + k * iqr), True


def detect(frame, cfg, value_col="TotalClicks"):
    """Return (row-level results DataFrame, list of per-group summaries)."""
    out = frame.reset_index(drop=True).copy()
    n = len(out)
    vals = out[value_col].to_numpy(float)
    cols = {}
    for s in SCALES:
        cols[f"z_{s}"] = np.full(n, np.nan)
        cols[f"mz_{s}"] = np.full(n, np.nan)
        cols[f"group_median_{s}"] = np.full(n, np.nan)
        for c in ("flag_z", "flag_mz", "flag_iqr"):
            cols[f"{c}_{s}"] = np.zeros(n, bool)
        for c in ("z", "mz", "iqr"):
            cols[f"{c}_not_computable_{s}"] = np.ones(n, bool)
    group_n = np.zeros(n, int)
    status = np.full(n, "analysed", dtype=object)
    summaries = []
    for key, idx in out.groupby(GROUP_KEYS).indices.items():
        idx = np.asarray(idx)
        group_n[idx] = len(idx)
        summ = dict(code_module=key[0], code_presentation=key[1], n=len(idx))
        if len(idx) < cfg.min_outlier_group_size:
            summ["status"] = "skipped_group_too_small"
            status[idx] = "skipped_group_too_small"
            summaries.append(summ)
            continue
        summ["status"] = "analysed"
        for s, fn in SCALES.items():
            x = fn(vals[idx])
            z, zok = _z(x)
            mz, mzok = _mz(x)
            iq, iqok = _iqr(x, cfg.iqr_k)
            with np.errstate(invalid="ignore"):
                cols[f"z_{s}"][idx] = z
                cols[f"mz_{s}"][idx] = mz
                cols[f"flag_z_{s}"][idx] = np.abs(z) > cfg.z_threshold
                cols[f"flag_mz_{s}"][idx] = np.abs(mz) > cfg.mz_threshold
            cols[f"flag_iqr_{s}"][idx] = iq
            cols[f"group_median_{s}"][idx] = np.median(x)
            cols[f"z_not_computable_{s}"][idx] = not zok
            cols[f"mz_not_computable_{s}"][idx] = not mzok
            cols[f"iqr_not_computable_{s}"][idx] = not iqok
            summ[f"mad_zero_{s}"] = not mzok
            summ[f"sd_zero_{s}"] = not zok
        summaries.append(summ)
    for k, v in cols.items():
        out[k] = v
    out["group_n"] = group_n
    out["analysis_status"] = status
    return out, summaries


def classify(res, cfg):
    """Explainable classification. Adds outlier_class, recommended_action, explanation."""
    raw = res["flag_z_raw"] | res["flag_mz_raw"]
    log = res["flag_z_log1p"] | res["flag_mz_log1p"]
    direction = np.where(res["TotalClicks"].to_numpy(float)
                         >= res["group_median_raw"].to_numpy(float), "high", "low")
    kind = np.select([raw & log, raw & ~log, ~raw & log],
                     ["robust_extreme", "raw_scale_only_skew_driven", "log_scale_only"],
                     default="not_flagged")
    res["outlier_class"] = np.where(kind == "not_flagged", "not_flagged",
                                    pd.Series(direction).str.cat(pd.Series(kind), sep="_"))
    res.loc[res["analysis_status"] != "analysed", "outlier_class"] = "not_analysed"
    res["recommended_action"] = np.where(kind == "not_flagged", "none",
                                         np.where(kind == "robust_extreme",
                                                  "retain_flag_manual_review", "retain_flag"))
    expl = np.full(len(res), "", dtype=object)
    for i in np.flatnonzero(kind != "not_flagged"):
        r = res.iloc[i]
        parts = []
        for name, fz in (("z_raw", "z_raw"), ("mz_raw", "mz_raw"),
                         ("z_log1p", "z_log1p"), ("mz_log1p", "mz_log1p")):
            if r[f"flag_{name.split('_')[0]}_{name.split('_')[1]}"]:
                parts.append(f"{name}={r[fz]:.2f}")
        txt = (f"Flagged by {', '.join(parts)}; TotalClicks={r['TotalClicks']:.0f} vs group "
               f"median {r['group_median_raw']:.0f}. ")
        if kind[i] == "robust_extreme":
            txt += "Persists on raw and log1p scale."
        elif kind[i] == "raw_scale_only_skew_driven":
            txt += "Not flagged on log1p scale: consistent with right-skewed counts."
        else:
            txt += "Flagged only on log1p scale."
        if direction[i] == "low" and r.get("final_result") == "Withdrawn":
            txt += " Low engagement is consistent with withdrawal (kept)."
        expl[i] = txt
    res["explanation"] = expl
    res["source_tables"] = SOURCE_TABLES
    return res


def prf(truth, flagged):
    tp = int((truth & flagged).sum())
    fp = int((~truth & flagged).sum())
    fn = int((truth & ~flagged).sum())
    p = tp / (tp + fp) if tp + fp else np.nan
    r = tp / (tp + fn) if tp + fn else np.nan
    f1 = 2 * p * r / (p + r) if (p == p and r == r and (p + r) > 0) else np.nan
    return dict(tp=tp, fp=fp, fn=fn, n_flagged=tp + fp, precision=p, recall=r, f1=f1)


def flag_matrix(res, cfg):
    d = {"z_raw": res["flag_z_raw"], "mz_raw": res["flag_mz_raw"],
         "z_log1p": res["flag_z_log1p"], "mz_log1p": res["flag_mz_log1p"]}
    if cfg.include_iqr:
        d["iqr_raw"] = res["flag_iqr_raw"]
        d["iqr_log1p"] = res["flag_iqr_log1p"]
    return {k: v.to_numpy(bool) for k, v in d.items()}


DIRECTION_ID = {"HIGH": 1, "LOW": 2}


def injection_rng(seed, pct, direction):
    """Separate reproducible stream per (seed, rate, direction)."""
    return np.random.default_rng(np.random.SeedSequence([int(seed), 99, int(pct),
                                                         DIRECTION_ID[direction]]))


def injection_candidates(frame, cfg):
    """Positive observations in groups large enough to be analysed."""
    gn = frame.groupby(GROUP_KEYS)["TotalClicks"].transform("size")
    return ((frame["TotalClicks"] > 0) & (gn >= cfg.min_outlier_group_size)).to_numpy(bool)


def inject_anomalies(frame, pct, rng, direction, factor_range, candidates):
    """Multiply an exact-count random subset of candidate rows by U(factor_range).

    HIGH: factors in [5, 20]; LOW: factors in [0.05, 0.20]. Values are not rounded.
    Returns (modified copy, boolean truth over rows, n_candidates).
    """
    out = frame.reset_index(drop=True).copy()
    cand = np.flatnonzero(candidates)
    k = int(round(len(cand) * pct / 100.0))
    if k < 1 or k >= len(cand):
        raise ValueError(f"cannot inject {k} anomalies into {len(cand)} candidate rows")
    idx = rng.choice(cand, size=k, replace=False)
    f = rng.uniform(factor_range[0], factor_range[1], size=k)
    x = out["TotalClicks"].to_numpy(float).copy()
    x[idx] = x[idx] * f
    out["TotalClicks"] = x
    truth = np.zeros(len(out), bool)
    truth[idx] = True
    return out, truth, len(cand)


def side_mask(res, direction):
    """Rows on the injected side of the group median (raw scale): used to score a direction."""
    x = res["TotalClicks"].to_numpy(float)
    med = res["group_median_raw"].to_numpy(float)
    with np.errstate(invalid="ignore"):
        return (x >= med) if direction == "HIGH" else (x < med)


def _describe(x):
    return dict(n=len(x), mean=float(np.mean(x)), sd=float(np.std(x, ddof=1)),
                median=float(np.median(x)), min=float(np.min(x)), max=float(np.max(x)),
                skewness=float(stats.skew(x)), excess_kurtosis=float(stats.kurtosis(x)))


def handling_comparison(res, cfg):
    """Distribution statistics under alternative outlier-handling strategies (nothing saved over
    raw data). 'remove_flagged' is a SENSITIVITY scenario only."""
    x = res["TotalClicks"].to_numpy(float)
    wins = x.copy()
    tuk = x.copy()
    for _, idx in res.groupby(GROUP_KEYS).indices.items():
        idx = np.asarray(idx)
        if len(idx) < cfg.min_outlier_group_size:
            continue
        lo, hi = np.percentile(x[idx], [1, 99])
        wins[idx] = np.clip(x[idx], lo, hi)
        lx = np.log1p(x[idx])
        q1, q3 = np.percentile(lx, [25, 75])
        tuk[idx] = np.expm1(np.clip(lx, q1 - cfg.iqr_k * (q3 - q1), q3 + cfg.iqr_k * (q3 - q1)))
    primary = (res["flag_z_raw"] | res["flag_mz_raw"] | res["flag_z_log1p"]
               | res["flag_mz_log1p"]).to_numpy(bool)
    scen = {"original": (x, "raw"),
            "log1p_transform": (np.log1p(x), "log1p"),
            "winsorise_p01_p99_by_group": (wins, "raw"),
            "winsorise_tukey_log1p_by_group": (tuk, "raw"),
            "remove_flagged_SENSITIVITY_ONLY": (x[~primary], "raw")}
    base = _describe(x)
    rows = []
    for name, (v, scale) in scen.items():
        d = _describe(v)
        d.update(strategy=name, scale=scale,
                 n_values_changed=int((v != x).sum()) if len(v) == len(x) and scale == "raw"
                 else (len(x) - len(v) if name.startswith("remove") else np.nan))
        if scale == "raw":
            d["mean_change_pct"] = 100 * (d["mean"] - base["mean"]) / base["mean"]
            d["sd_change_pct"] = 100 * (d["sd"] - base["sd"]) / base["sd"]
        rows.append(d)
    cols = ["strategy", "scale", "n", "n_values_changed", "mean", "sd", "median", "min", "max",
            "skewness", "excess_kurtosis", "mean_change_pct", "sd_change_pct"]
    return pd.DataFrame(rows).reindex(columns=cols), dict(original=x, log1p=np.log1p(x),
                                                          winsor=wins, tukey=tuk)
