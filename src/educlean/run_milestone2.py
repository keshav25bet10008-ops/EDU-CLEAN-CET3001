"""Milestone 2 runner: missingness patterns, imputation experiments, outlier analysis.

Usage (original CLI, unchanged):
    python -m educlean.run_milestone2 --raw-dir data/raw --out-dir outputs
Additional options: --chunk-size, --fresh-run, --overwrite, --no-sensitivity.

Safety: all seven OULAD CSVs must exist and match the documented schema or the run stops.
Raw files are only read; SHA-256 of all seven is recorded before and after. The output
directory must not already contain previous Milestone 2 outputs unless --overwrite is given
(only the files this program generates are deleted) or --fresh-run is used (a new
run_<UTC>_<confighash> subdirectory is created). Every table carries a run_id column and
run_manifest.json records status (RUNNING / COMPLETED / FAILED), config and input hashes.
"""
import argparse
import dataclasses
import datetime as dt
import hashlib
import json
import shlex
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp, wasserstein_distance

from . import outliers as O
from .config import M2Config, OUT_DIR, RAW_DIR
from .data import SOURCE_TABLES, build_score_frame, eligible_scores, load_inputs
from .imputation import (METHODS, SENSITIVITY_METHODS, impute, impute_submission_order)
from .integrity import RawDataError, hash_all, sha256_file, validate_raw
from .missingness import missingness_patterns, plot_heatmap
from .profile_missing import CHUNK_SIZE
from .reporting import plot_before_after, write_log
from .simulate import make_mask, make_rng, target_count

PRIMARY = "primary_retrospective"
SENS = "sensitivity_submission_order_proxy"
KNOWN_OUTPUTS = [
    "tables/missingness_patterns.csv", "tables/imputation_comparison.csv",
    "tables/imputation_recovery_metrics.csv", "tables/imputation_fallback_counts.csv",
    "tables/outlier_detection_results.csv", "tables/outlier_method_comparison.csv",
    "tables/outlier_injection_runs.csv", "tables/outlier_handling_comparison.csv",
    "figures/before_after_distributions.png", "figures/missingness_heatmap.png",
    "processed/studentAssessment_with_indicators.csv.gz",
    "processed/exemplar_imputation.csv.gz", "milestone2_experiment_log.md",
    "run_manifest.json"]


class OutputDirError(RuntimeError):
    """Output directory already holds previous results and no overwrite was requested."""


def prepare_output_dir(base, fresh, overwrite, run_id):
    """Prepare a dedicated output directory without silently touching user files.

    Empty standard output subdirectories are tolerated. Any unexpected file or directory
    causes a clear failure. With --overwrite, only files listed in KNOWN_OUTPUTS may be
    replaced; unrelated files are never removed.
    """
    out = Path(base) / f"run_{run_id}" if fresh else Path(base)
    out.mkdir(parents=True, exist_ok=True)
    known_dirs = {"tables", "figures", "processed"}
    existing = [f for f in KNOWN_OUTPUTS if (out / f).is_file()]

    unexpected = []
    if out.exists():
        for item in out.rglob("*"):
            rel = item.relative_to(out).as_posix()
            if item.is_file() and rel not in KNOWN_OUTPUTS and item.name != ".gitkeep":
                unexpected.append(rel)
            elif item.is_dir() and rel not in known_dirs:
                unexpected.append(rel + "/")

    if unexpected:
        preview = ", ".join(unexpected[:5])
        more = " ..." if len(unexpected) > 5 else ""
        raise OutputDirError(
            f"{out} contains unrecognized files/directories ({preview}{more}). "
            "Choose a dedicated empty --out-dir; no unrecognized content was changed.")

    removed = []
    if existing:
        if not overwrite:
            raise OutputDirError(
                f"{out} already contains outputs of a previous run ({len(existing)} files, e.g. "
                f"{existing[0]}). Use --fresh-run for a new run directory, --overwrite to replace "
                "them explicitly, or choose another --out-dir.")
        for f in existing:
            (out / f).unlink()
            removed.append(f)
    for d in known_dirs:
        (out / d).mkdir(exist_ok=True)
    return out, removed


def _write_manifest(path, manifest):
    path.write_text(json.dumps(manifest, indent=2, default=str), encoding="utf-8")


def _strata(banked):
    return {"all": np.ones(len(banked), bool), "not_banked": banked == 0, "banked": banked == 1}


def _metric_rows(common, imp, true_m, sm_m, sm_f, score, pos, full_dist):
    """One row per stratum. n_masked_stratum = masked cells in the stratum; metrics use only
    cells that were imputable (finite imputed value)."""
    finite = np.isfinite(imp)
    in_bounds = bool(np.all((imp[finite] >= common["_lo"]) & (imp[finite] <= common["_hi"])))
    common = {k: v for k, v in common.items() if not k.startswith("_")}
    after = None
    if full_dist:
        after = score.copy()
        after[pos] = imp
    rows = []
    for s, sel in sm_m.items():
        use = sel & finite
        row = dict(common, stratum=s, n_masked_stratum=int(sel.sum()),
                   n_imputable_stratum=int(use.sum()),
                   n_not_imputable_stratum=int((sel & ~finite).sum()),
                   imputed_within_bounds=in_bounds)
        if use.sum() > 0:
            err = imp[use] - true_m[use]
            row.update(MAE=float(np.mean(np.abs(err))), RMSE=float(np.sqrt(np.mean(err ** 2))),
                       bias=float(np.mean(err)))
        if use.sum() > 1:
            row["ks_imputed_vs_true"] = float(ks_2samp(imp[use], true_m[use]).statistic)
            row["wasserstein_imputed_vs_true"] = float(
                wasserstein_distance(imp[use], true_m[use]))
        if full_dist and sm_f[s].sum() > 1:
            o, a = score[sm_f[s]], after[sm_f[s]]
            row["ks_full_after_vs_original"] = float(ks_2samp(a, o).statistic)
            row["mean_shift_full"] = float(a.mean() - o.mean())
            row["std_ratio_full"] = (float(a.std(ddof=1) / o.std(ddof=1))
                                     if o.std(ddof=1) > 0 else np.nan)
        rows.append(row)
    return rows


def _fallback_rows(common, lvl, rsn):
    base = {k: v for k, v in common.items() if k in
            ("experiment", "benchmark", "mechanism", "mask_pct", "seed", "method")}
    rows = []
    for kind, arr in (("level", lvl), ("fallback_reason", rsn)):
        s = pd.Series(arr, dtype=object)
        s = s[s.notna() & (s != "")]
        for label, c in s.value_counts().items():
            rows.append(dict(base, kind=kind, label=label, count=int(c)))
    return rows


def run_imputation(frame, cfg, skipped, keep):
    rows, fb, n_ok = [], [], 0
    for bench, types in cfg.benchmarks:
        elig = eligible_scores(frame, types)
        if len(elig) < cfg.min_eligible:
            skipped.append(dict(experiment=f"imputation/{bench}",
                                reason=f"only {len(elig)} eligible scores (< {cfg.min_eligible})"))
            continue
        score = elig["score"].to_numpy(float)
        bank = elig["is_banked"].to_numpy(float)
        sm_f = _strata(bank)
        for mech in cfg.mechanisms:
            for pct in cfg.mask_rates_pct:
                for seed in cfg.seeds:
                    tag = f"imputation/{bench}/{mech}/{pct}%/seed{seed}"
                    try:
                        mask = make_mask(elig, pct, mech, make_rng(seed, mech, pct),
                                         cfg.mar_gamma)
                    except Exception as e:
                        skipped.append(dict(experiment=tag, reason=f"{type(e).__name__}: {e}"))
                        continue
                    pos = np.flatnonzero(mask)
                    true_m = score[pos]
                    sm_m = _strata(bank[pos])
                    base = dict(benchmark=bench, mechanism=mech, mask_pct=pct, seed=seed,
                                n_eligible=len(elig),
                                target_n_masked_total=target_count(len(elig), pct),
                                n_masked_total=int(mask.sum()), source_tables=SOURCE_TABLES,
                                _lo=cfg.score_min, _hi=cfg.score_max)
                    try:
                        for method in METHODS:
                            imp, lvl, rsn = impute(elig, mask, method, cfg.min_group_size,
                                                   cfg.knn_k)
                            c = dict(base, experiment=PRIMARY, method=method)
                            rows += _metric_rows(c, imp, true_m, sm_m, sm_f, score, pos, True)
                            fb += _fallback_rows(c, lvl, rsn)
                            if (bench, mech, pct, seed) == tuple(cfg.exemplar):
                                after = score.copy()
                                after[pos] = imp
                                keep.setdefault("after", {})[method] = after
                                keep.update(elig=elig, mask=mask, original=score.copy(),
                                            title=f"{bench} {mech} {pct}% seed {seed}")
                        n_ok += 1
                    except Exception as e:
                        skipped.append(dict(experiment=tag, reason=f"{type(e).__name__}: {e}"))
                    if cfg.sensitivity:
                        try:
                            for method in SENSITIVITY_METHODS:
                                imp, lvl, rsn = impute_submission_order(
                                    elig, mask, method, cfg.min_group_size, cfg.knn_k)
                                c = dict(base, experiment=SENS, method=method)
                                rows += _metric_rows(c, imp, true_m, sm_m, sm_f, score, pos,
                                                     False)
                                fb += _fallback_rows(c, lvl, rsn)
                        except Exception as e:
                            skipped.append(dict(experiment=tag + "/sensitivity",
                                                reason=f"{type(e).__name__}: {e}"))
    return pd.DataFrame(rows), pd.DataFrame(fb), n_ok


def aggregate_imputation(rec):
    keys = ["experiment", "benchmark", "mechanism", "mask_pct", "method", "stratum"]
    r = rec[rec["n_imputable_stratum"] > 0]
    agg = r.groupby(keys).agg(
        n_seeds=("seed", "nunique"),
        n_masked_stratum_mean=("n_masked_stratum", "mean"),
        n_imputable_stratum_mean=("n_imputable_stratum", "mean"),
        n_not_imputable_stratum_mean=("n_not_imputable_stratum", "mean"),
        MAE_mean=("MAE", "mean"), MAE_sd=("MAE", "std"),
        RMSE_mean=("RMSE", "mean"), RMSE_sd=("RMSE", "std"),
        bias_mean=("bias", "mean"), bias_sd=("bias", "std"),
        ks_imputed_vs_true_mean=("ks_imputed_vs_true", "mean"),
        ks_full_after_vs_original_mean=("ks_full_after_vs_original", "mean"),
        std_ratio_full_mean=("std_ratio_full", "mean")).reset_index()
    parts = []
    # Baselines are WITHIN each experiment; MAE is never compared across experiments because
    # their imputable subsets can differ.
    for exp, bm in ((PRIMARY, "assessment_median"),
                    (SENS, "assessment_median_submission_order")):
        rr = r[r["experiment"] == exp]
        if rr.empty:
            continue
        k2 = ["benchmark", "mechanism", "mask_pct", "stratum", "seed"]
        base = rr[rr["method"] == bm][k2 + ["MAE"]].rename(columns={"MAE": "MAE_base"})
        m = rr.merge(base, on=k2)
        m["dMAE"] = m["MAE"] - m["MAE_base"]
        parts.append(m.groupby(keys).agg(
            paired_dMAE_vs_experiment_baseline_mean=("dMAE", "mean"),
            seeds_lower_MAE_than_baseline=("dMAE", lambda s: int((s < 0).sum()))
        ).reset_index())
    # n=5 seeds: min exact two-sided Wilcoxon p = 0.0625, so no p-value is reported.
    return agg.merge(pd.concat(parts), on=keys, how="left") if parts else agg


def run_outliers(inputs, cfg, skipped, keep):
    tc = O.total_clicks(inputs["daily"], inputs["info"])
    res, summaries = O.detect(tc, cfg)
    res = O.classify(res, cfg)
    nat = O.flag_matrix(res, cfg)
    hi, lo = O.side_mask(res, "HIGH"), O.side_mask(res, "LOW")
    facts = {"student-module-presentation rows": len(res),
             "analysis_status counts": res["analysis_status"].value_counts().to_dict(),
             "groups analysed": sum(s["status"] == "analysed" for s in summaries),
             "groups skipped (too small)": sum(s["status"] != "analysed" for s in summaries),
             "groups with MAD == 0 (raw)": sum(bool(s.get("mad_zero_raw")) for s in summaries),
             "groups with MAD == 0 (log1p)": sum(bool(s.get("mad_zero_log1p")) for s in summaries),
             "groups with SD == 0 (raw)": sum(bool(s.get("sd_zero_raw")) for s in summaries),
             "rows with modified Z not computable (raw)": int(res["mz_not_computable_raw"].sum()),
             "rows with modified Z not computable (log1p)":
                 int(res["mz_not_computable_log1p"].sum())}
    for k, v in nat.items():
        facts[f"natural flags: {k}"] = int(v.sum())
    facts["outlier_class counts"] = res["outlier_class"].value_counts().to_dict()
    for s in summaries:
        if s["status"] != "analysed":
            skipped.append(dict(experiment=f"outliers/{s['code_module']}-{s['code_presentation']}",
                                reason="group too small for outlier detection"))
    handling, hb = O.handling_comparison(res, cfg)
    keep["outlier_bundle"] = hb

    scope = "injected_anomaly_recovery_only (not natural-outlier detection accuracy)"
    runs, n_ok = [], 0
    for name, f in nat.items():
        runs.append(dict(injection_direction="NONE", injection_pct=0, seed=np.nan, method=name,
                         n_rows=len(res), n_candidates=np.nan, n_injected=0,
                         n_flagged_two_sided=int(f.sum()),
                         n_flagged_direction_matched=np.nan,
                         natural_flagged_high_side=int((f & hi).sum()),
                         natural_flagged_low_side=int((f & lo).sum()), metric_scope="natural_counts"))
    cand = O.injection_candidates(tc, cfg)
    for direction, frange in (("HIGH", cfg.injection_high_range),
                              ("LOW", cfg.injection_low_range)):
        for pct in cfg.injection_rates_pct:
            for seed in cfg.seeds:
                tag = f"outlier_injection/{direction}/{pct}%/seed{seed}"
                try:
                    inj, truth, ncand = O.inject_anomalies(
                        tc, pct, O.injection_rng(seed, pct, direction), direction, frange, cand)
                    r2, _ = O.detect(inj, cfg)
                    side = O.side_mask(r2, direction)
                    for name, f in O.flag_matrix(r2, cfg).items():
                        d = O.prf(truth, f & side)
                        d.pop("n_flagged")
                        runs.append(dict(injection_direction=direction, injection_pct=pct,
                                         seed=seed, method=name, n_rows=len(inj),
                                         n_candidates=ncand, n_injected=int(truth.sum()),
                                         n_flagged_two_sided=int(f.sum()),
                                         n_flagged_direction_matched=int((f & side).sum()),
                                         metric_scope=scope, **d))
                    n_ok += 1
                except Exception as e:
                    skipped.append(dict(experiment=tag, reason=f"{type(e).__name__}: {e}"))
    runs = pd.DataFrame(runs)
    inj_rows = runs[runs["injection_pct"] > 0]
    keys = ["injection_direction", "injection_pct", "method"]
    comp = inj_rows.groupby(keys).agg(
        n_runs=("seed", "nunique"), n_candidates_mean=("n_candidates", "mean"),
        n_injected_mean=("n_injected", "mean"),
        n_flagged_direction_matched_mean=("n_flagged_direction_matched", "mean"),
        precision_mean=("precision", "mean"), precision_sd=("precision", "std"),
        recall_mean=("recall", "mean"), recall_sd=("recall", "std"),
        f1_mean=("f1", "mean"), f1_sd=("f1", "std")).reset_index()
    natc = runs[runs["injection_direction"] == "NONE"][
        ["method", "natural_flagged_high_side", "natural_flagged_low_side"]]
    comp = comp.merge(natc, on="method", how="left")
    comp["natural_flagged_same_side_no_injection"] = np.where(
        comp["injection_direction"] == "HIGH", comp["natural_flagged_high_side"],
        comp["natural_flagged_low_side"])
    comp = comp.drop(columns=["natural_flagged_high_side", "natural_flagged_low_side"])
    comp["metric_scope"] = scope
    comp["source_tables"] = "studentVle.csv;studentInfo.csv"
    return res, comp, runs, handling, facts, n_ok


def build_config(args):
    base = M2Config()
    ex = (base.exemplar[0], base.exemplar[1],
          base.exemplar[2] if base.exemplar[2] in args.rates else max(args.rates),
          base.exemplar[3] if base.exemplar[3] in args.seeds else args.seeds[0])
    return M2Config(seeds=tuple(args.seeds), mask_rates_pct=tuple(args.rates),
                    min_group_size=args.min_group_size, knn_k=args.knn_k,
                    mar_gamma=args.mar_gamma, include_iqr=not args.no_iqr,
                    sensitivity=not args.no_sensitivity, chunk_size=args.chunk_size,
                    exemplar=ex)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    d = M2Config()
    p.add_argument("--raw-dir", default=str(RAW_DIR))
    p.add_argument("--out-dir", default=str(OUT_DIR))
    p.add_argument("--seeds", type=int, nargs="+", default=list(d.seeds))
    p.add_argument("--rates", type=int, nargs="+", default=list(d.mask_rates_pct))
    p.add_argument("--min-group-size", type=int, default=d.min_group_size)
    p.add_argument("--knn-k", type=int, default=d.knn_k)
    p.add_argument("--mar-gamma", type=float, default=d.mar_gamma)
    p.add_argument("--no-iqr", action="store_true")
    p.add_argument("--chunk-size", type=int, default=CHUNK_SIZE)
    p.add_argument("--fresh-run", action="store_true",
                   help="write into a new run_<UTC>_<hash> subdirectory of --out-dir")
    p.add_argument("--overwrite", action="store_true",
                   help="explicitly replace outputs of a previous run in --out-dir")
    p.add_argument("--no-sensitivity", action="store_true",
                   help="skip the submission-order proxy experiment")
    args = p.parse_args(argv)

    t0 = time.time()
    started_dt = dt.datetime.now(dt.timezone.utc)
    started = started_dt.strftime("%Y-%m-%d %H:%M:%S")
    cfg = build_config(args)
    raw = Path(args.raw_dir)

    sc = validate_raw(raw)                      # raises RawDataError: missing file / bad schema
    h0 = hash_all(raw)
    cfg_hash = hashlib.sha256(json.dumps({"cfg": dataclasses.asdict(cfg), "inputs": h0},
                                         sort_keys=True, default=str).encode()).hexdigest()
    run_id = f"{started_dt.strftime('%Y%m%dT%H%M%SZ')}_{cfg_hash[:8]}"
    out, removed = prepare_output_dir(args.out_dir, args.fresh_run, args.overwrite, run_id)
    tdir, fdir, pdir = out / "tables", out / "figures", out / "processed"
    command = "python -m educlean.run_milestone2 " + " ".join(
        shlex.quote(a) for a in (argv if argv is not None else sys.argv[1:]))
    manifest = dict(run_id=run_id, status="RUNNING", started_utc=started, command=command,
                    raw_dir=str(raw.resolve()), input_sha256_before=h0,
                    config=dataclasses.asdict(cfg), config_sha256=cfg_hash,
                    stale_files_removed_by_overwrite=removed)
    _write_manifest(out / "run_manifest.json", manifest)

    try:
        inputs = load_inputs(raw, cfg.chunk_size)
        frame = build_score_frame(inputs, cfg)
        skipped, keep = [], {}
        counts = dict(inputs["counts"])
        counts.update({
            "score rows": len(frame),
            "score missing (natural)": int(frame["score_missing_original"].sum()),
            "score out of [0,100] (excluded from benchmarks)":
                int(frame["score_out_of_bounds"].sum()),
            "score rows with no matching assessment": int(frame["assessment_type"].isna().sum()),
            "rows with unknown deadline (no pre-deadline engagement)":
                int(frame["deadline"].isna().sum()),
            "assessment_type counts":
                frame["assessment_type"].value_counts(dropna=False).to_dict(),
            "is_banked counts": frame["is_banked"].value_counts(dropna=False).to_dict()})
        for bench, types in cfg.benchmarks:
            counts[f"eligible scores, {bench}"] = len(eligible_scores(frame, types))

        def stamp(df):
            df.insert(0, "run_id", run_id)
            return df

        patterns = missingness_patterns(frame, raw, inputs["profilers"], cfg.chunk_size)
        stamp(patterns.copy()).to_csv(tdir / "missingness_patterns.csv", index=False)
        plot_heatmap(frame, patterns, fdir / "missingness_heatmap.png")
        keep_cols = ["id_assessment", "id_student", "code_module", "code_presentation",
                     "assessment_type", "deadline", "weight", "date_submitted", "is_banked",
                     "score", "score_missing_original", "score_out_of_bounds",
                     "pre_deadline_clicks"]
        stamp(frame[keep_cols].copy()).to_csv(
            pdir / "studentAssessment_with_indicators.csv.gz", index=False)

        rec, fb, n_imp = run_imputation(frame, cfg, skipped, keep)
        if len(rec):
            stamp(rec).to_csv(tdir / "imputation_recovery_metrics.csv", index=False)
            stamp(aggregate_imputation(rec)).to_csv(tdir / "imputation_comparison.csv",
                                                    index=False)
            stamp(fb).to_csv(tdir / "imputation_fallback_counts.csv", index=False)
        else:
            skipped.append(dict(experiment="imputation/all", reason="no results produced"))
        score_bundle = None
        if "after" in keep:
            e = keep["elig"][["id_assessment", "id_student", "assessment_type", "is_banked"]].copy()
            e["score_original"] = keep["original"]
            e["score_sim_masked"] = keep["mask"]
            e["score_with_simulated_missing"] = np.where(keep["mask"], np.nan, keep["original"])
            for m, a in keep["after"].items():
                e[f"score_imputed_{m}"] = a
            e["score_missing_original"] = False
            stamp(e).to_csv(pdir / "exemplar_imputation.csv.gz", index=False)
            score_bundle = dict(original=keep["original"], after=keep["after"],
                                title=keep["title"])
        else:
            skipped.append(dict(experiment="exemplar figure",
                                reason=f"exemplar run {cfg.exemplar} not executed"))

        res, comp, runs, handling, facts, n_out = run_outliers(inputs, cfg, skipped, keep)
        stamp(res).to_csv(tdir / "outlier_detection_results.csv", index=False)
        stamp(comp).to_csv(tdir / "outlier_method_comparison.csv", index=False)
        stamp(runs).to_csv(tdir / "outlier_injection_runs.csv", index=False)
        stamp(handling).to_csv(tdir / "outlier_handling_comparison.csv", index=False)
        plot_before_after(score_bundle, keep.get("outlier_bundle"),
                          fdir / "before_after_distributions.png")

        h1 = hash_all(raw)
        raw_ok = h0 == h1
        fb_txt = "(none)"
        if len(fb):
            fb_txt = (fb.groupby(["experiment", "method", "kind", "label"])["count"].sum()
                      .reset_index().to_string(index=False))
        outputs = sorted(str(q.relative_to(out)) for q in out.rglob("*") if q.is_file())
        for f in ("milestone2_experiment_log.md",):
            if f not in outputs:
                outputs.append(f)
        ctx = dict(
            run_id=run_id, started=started, elapsed_s=time.time() - t0, command=command,
            params={k: getattr(cfg, k) for k in cfg.__dataclass_fields__},
            files={f: ((raw / f).stat().st_size, h0[f], h1[f]) for f in h0},
            raw_ok=raw_ok, counts=counts, n_imp_ok=n_imp, n_out_ok=n_out, skipped=skipped,
            outlier_facts=facts, outputs=outputs, fallback_txt=fb_txt,
            schema_md="```\n" + sc.to_string(index=False) + "\n```", removed=removed)
        write_log(out / "milestone2_experiment_log.md", ctx)
    except BaseException as e:
        manifest.update(status="FAILED", error=f"{type(e).__name__}: {e}")
        _write_manifest(out / "run_manifest.json", manifest)
        raise

    manifest.update(
        status="COMPLETED" if raw_ok else "FAILED_RAW_FILES_CHANGED",
        finished_utc=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
        input_sha256_after=h1, raw_files_unchanged=raw_ok,
        skipped_or_failed=len(skipped),
        output_sha256={f: sha256_file(out / f) for f in outputs
                       if (out / f).exists() and f != "run_manifest.json"})
    _write_manifest(out / "run_manifest.json", manifest)
    print(f"Run {run_id}: {manifest['status']} in {time.time() - t0:.1f}s; "
          f"skipped/failed entries: {len(skipped)}; outputs in {out}")
    if not raw_ok:
        raise RawDataError("Raw input files changed during the run (SHA-256 mismatch).")
    return out


def cli():
    try:
        main()
    except (RawDataError, OutputDirError) as e:
        sys.exit(f"ERROR: {e}")


if __name__ == "__main__":
    cli()
