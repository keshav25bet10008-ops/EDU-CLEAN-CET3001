"""Tests on SYNTHETIC data. They check code behaviour only; no result here is an OULAD result."""
import json
import pathlib
import sys
import tempfile

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from synth import make_synthetic_oulad  # noqa: E402

from educlean import outliers as O  # noqa: E402
from educlean.config import M2Config  # noqa: E402
from educlean.imputation import (R_ENG, assessment_median, impute,  # noqa: E402
                                 impute_submission_order)
from educlean.integrity import RawDataError, hash_all, validate_raw  # noqa: E402
from educlean.profile_missing import profile  # noqa: E402
from educlean.run_milestone2 import OutputDirError, main  # noqa: E402
from educlean.simulate import make_mask, make_rng, target_count  # noqa: E402

CFG = M2Config()


def _tmp():
    return pathlib.Path(tempfile.mkdtemp())


@pytest.fixture(scope="module")
def raw_dir():
    d = _tmp()
    make_synthetic_oulad(d)
    return d


def _elig(n=200):
    rng = np.random.default_rng(0)
    return pd.DataFrame({"id_assessment": rng.integers(1, 4, n), "score": rng.uniform(0, 100, n),
                         "eng_log": rng.uniform(0, 8, n), "grp2": "A|1|TMA",
                         "date_submitted": rng.integers(1, 100, n).astype(float)})


def _clicks(n=300, seed=0):
    rng = np.random.default_rng(seed)
    return pd.DataFrame({"code_module": "AAA", "code_presentation": "2013J",
                         "id_student": np.arange(n),
                         "TotalClicks": rng.lognormal(5, 0.6, n).round() + 1,
                         "final_result": "Pass"})


# ---------- masking / imputation (existing behaviour) ----------
def test_exact_mask_rate_and_reproducible():
    e = _elig()
    for mech in ("MCAR", "MAR"):
        m1 = make_mask(e, 10, mech, make_rng(42, mech, 10))
        m2 = make_mask(e, 10, mech, make_rng(42, mech, 10))
        assert m1.sum() == target_count(len(e), 10) and (m1 == m2).all()


def test_mar_prefers_low_engagement():
    e = _elig(3000)
    m = make_mask(e, 20, "MAR", make_rng(1, "MAR", 20), gamma=4.0)
    assert e.loc[m, "eng_log"].mean() < e.loc[~m, "eng_log"].mean()


def test_fallback_hierarchy_levels_and_bounds():
    e = _elig(60)
    e["id_assessment"] = np.arange(60) % 30
    m = np.zeros(60, bool)
    m[:5] = True
    vals, lvl = assessment_median(e, m, min_size=5)
    assert set(lvl) <= {"L2_module_presentation_type", "L3_overall"} and not np.isnan(vals).any()
    for meth in ("mean", "median", "assessment_median", "knn"):
        v, _, _ = impute(e, m, meth, 5, 5)
        assert len(v) == 5 and np.all((v >= 0) & (v <= 100))


def test_knn_records_fallback_reason():
    e = _elig(100)
    e.loc[0, "eng_log"] = np.nan
    m = np.zeros(100, bool)
    m[0] = True
    v, lvl, rs = impute(e, m, "knn", 5, 5)
    assert lvl[0].startswith("FALLBACK_") and rs[0] == R_ENG and np.isfinite(v[0])


def test_submission_order_uses_only_earlier_donors():
    e = pd.DataFrame({"id_assessment": 1, "grp2": "A|1|TMA", "eng_log": 1.0,
                      "date_submitted": [1.0, 2, 3, 4, 5, 6, 7, 8],
                      "score": [10.0, 20, 30, 40, 50, 60, 70, 80]})
    m = np.zeros(8, bool)
    m[[0, 6]] = True      # earliest record, and a late one
    v, lvl, rs = impute_submission_order(e, m, "assessment_median_submission_order", 2, 5)
    assert np.isnan(v[0]) and lvl[0] == "NOT_IMPUTABLE"          # no earlier donor
    assert v[1] == np.median([20, 30, 40, 50, 60])               # donors with date 2..6 only
    assert v[1] != np.median([20, 30, 40, 50, 60, 80])           # later donor (8) excluded


# ---------- outliers ----------
def test_modified_z_zero_mad_is_not_computable():
    z, ok = O._mz(np.array([5.0, 5.0, 5.0, 5.0, 100.0]))
    assert not ok and np.isnan(z).all()


def test_high_low_injection_ranges_and_exact_count():
    tc = _clicks()
    cand = O.injection_candidates(tc, CFG)
    for direction, (lo, hi) in (("HIGH", CFG.injection_high_range),
                                ("LOW", CFG.injection_low_range)):
        inj, truth, nc = O.inject_anomalies(tc, 5, O.injection_rng(42, 5, direction), direction,
                                            (lo, hi), cand)
        assert truth.sum() == int(round(nc * 5 / 100))
        ratio = inj.loc[truth, "TotalClicks"].to_numpy() / tc.loc[truth, "TotalClicks"].to_numpy()
        assert ratio.min() >= lo - 1e-9 and ratio.max() <= hi + 1e-9
        assert np.allclose(inj.loc[~truth, "TotalClicks"], tc.loc[~truth, "TotalClicks"])


def test_injection_reproducible_and_streams_separate():
    tc = _clicks()
    cand = O.injection_candidates(tc, CFG)
    a = O.inject_anomalies(tc, 5, O.injection_rng(42, 5, "HIGH"), "HIGH", (5, 20), cand)
    b = O.inject_anomalies(tc, 5, O.injection_rng(42, 5, "HIGH"), "HIGH", (5, 20), cand)
    c = O.inject_anomalies(tc, 5, O.injection_rng(42, 5, "LOW"), "LOW", (0.05, 0.2), cand)
    assert (a[1] == b[1]).all() and np.allclose(a[0].TotalClicks, b[0].TotalClicks)
    assert not (a[1] == c[1]).all()


def test_bidirectional_detection_metrics():
    tc = _clicks(600)
    cand = O.injection_candidates(tc, CFG)
    for direction, rngs in (("HIGH", (5, 20)), ("LOW", (0.05, 0.2))):
        inj, truth, _ = O.inject_anomalies(tc, 2, O.injection_rng(1, 2, direction), direction,
                                           rngs, cand)
        res, _ = O.detect(inj, CFG)
        side = O.side_mask(res, direction)
        d = O.prf(truth, O.flag_matrix(res, CFG)["mz_log1p"] & side)
        assert d["tp"] + d["fn"] == truth.sum() and d["recall"] > 0  # weak LOW factors may be missed
        assert 0 <= d["precision"] <= 1 and 0 <= d["f1"] <= 1
    d = O.prf(np.array([1, 1, 0, 0], bool), np.array([1, 0, 1, 0], bool))
    assert (d["tp"], d["fp"], d["fn"]) == (1, 1, 1) and d["f1"] == 0.5


def test_analysis_status_distinguishes_skipped_groups():
    tc = pd.concat([_clicks(50), _clicks(4).assign(code_module="ZZZ")])
    res, _ = O.detect(tc, CFG)
    res = O.classify(res, CFG)
    assert set(res.loc[res.code_module == "ZZZ", "analysis_status"]) == {"skipped_group_too_small"}
    assert set(res.loc[res.code_module == "ZZZ", "outlier_class"]) == {"not_analysed"}
    assert (res.loc[res.code_module == "AAA", "analysis_status"] == "analysed").all()


# ---------- integrity / schema ----------
def test_missing_required_file_fails(raw_dir):
    d = _tmp()
    for f in raw_dir.glob("*.csv"):
        if f.name != "courses.csv":
            (d / f.name).write_bytes(f.read_bytes())
    with pytest.raises(RawDataError, match="courses.csv"):
        validate_raw(d)
    with pytest.raises(RawDataError):
        main(["--raw-dir", str(d), "--out-dir", str(_tmp())])


def test_schema_mismatch_fails(raw_dir):
    d = _tmp()
    for f in raw_dir.glob("*.csv"):
        (d / f.name).write_bytes(f.read_bytes())
    df = pd.read_csv(d / "studentInfo.csv").drop(columns=["imd_band"])
    df.to_csv(d / "studentInfo.csv", index=False)
    with pytest.raises(RawDataError, match="Schema validation failed"):
        validate_raw(d)
    out = _tmp()
    with pytest.raises(RawDataError):
        main(["--raw-dir", str(d), "--out-dir", str(out)])
    assert not (out / "tables").exists()        # stopped before producing anything


def test_valid_synthetic_passes_schema(raw_dir):
    assert (validate_raw(raw_dir)["status"] == "OK").all()


def test_chunked_profile_matches_full_read(raw_dir):
    full = profile(raw_dir, chunk_size=10 ** 9)
    for cs in (7, 101):
        pd.testing.assert_frame_equal(profile(raw_dir, chunk_size=cs), full)


# ---------- end-to-end, reproducibility, output safety ----------
@pytest.fixture(scope="module")
def run(raw_dir):
    out = _tmp()
    before = {p.name: p.read_bytes() for p in raw_dir.glob("*.csv")}
    sha0 = hash_all(raw_dir)
    args = ["--raw-dir", str(raw_dir), "--out-dir", str(out), "--seeds", "42", "43",
            "--rates", "5", "20", "--chunk-size", "5000"]
    main(args)
    assert before == {p.name: p.read_bytes() for p in raw_dir.glob("*.csv")}
    return out, sha0, args


def test_end_to_end_outputs_and_manifest(run, raw_dir):
    out, sha0, _ = run
    for f in ["tables/missingness_patterns.csv", "tables/imputation_comparison.csv",
              "tables/imputation_recovery_metrics.csv", "tables/imputation_fallback_counts.csv",
              "tables/outlier_detection_results.csv", "tables/outlier_method_comparison.csv",
              "figures/before_after_distributions.png", "figures/missingness_heatmap.png",
              "milestone2_experiment_log.md", "run_manifest.json"]:
        assert (out / f).exists(), f
    man = json.loads((out / "run_manifest.json").read_text())
    assert man["status"] == "COMPLETED" and man["raw_files_unchanged"] is True
    assert man["input_sha256_before"] == man["input_sha256_after"] == sha0 == hash_all(raw_dir)
    assert len(man["input_sha256_before"]) == 7
    rec = pd.read_csv(out / "tables/imputation_recovery_metrics.csv")
    assert (rec["run_id"] == man["run_id"]).all()
    prim = rec[(rec.experiment == "primary_retrospective") & (rec.stratum == "all")]
    assert (prim.n_masked_total == prim.target_n_masked_total).all()
    assert (prim.n_masked_stratum == prim.target_n_masked_total).all()
    assert prim.imputed_within_bounds.all()
    sens = rec[rec.experiment == "sensitivity_submission_order_proxy"]
    assert len(sens) and (sens.n_not_imputable_stratum >= 0).all()
    fb = pd.read_csv(out / "tables/imputation_fallback_counts.csv")
    assert {"kind", "label", "count"} <= set(fb.columns) and "level" in set(fb.kind)


def test_outlier_comparison_has_both_directions(run):
    out, _, _ = run
    comp = pd.read_csv(out / "tables/outlier_method_comparison.csv")
    assert set(comp.injection_direction) == {"HIGH", "LOW"}
    assert comp.metric_scope.str.contains("not natural-outlier").all()
    res = pd.read_csv(out / "tables/outlier_detection_results.csv")
    assert "analysis_status" in res.columns


def test_results_reproducible_and_stale_output_protection(run, raw_dir):
    out, _, args = run
    with pytest.raises(OutputDirError):                      # no silent reuse of old results
        main(args)
    new_base = _tmp()
    a2 = list(args)
    a2[a2.index("--out-dir") + 1] = str(new_base)
    out2 = main(a2 + ["--fresh-run"])
    assert out2.parent == new_base and out2.name.startswith("run_")
    r1 = pd.read_csv(out / "tables/imputation_recovery_metrics.csv").drop(columns="run_id")
    r2 = pd.read_csv(out2 / "tables/imputation_recovery_metrics.csv").drop(columns="run_id")
    pd.testing.assert_frame_equal(r1, r2)                    # same seeds => identical metrics
    main(args + ["--overwrite"])                             # explicit overwrite works


def test_output_dir_refuses_unrecognized_file_even_with_overwrite():
    from educlean.run_milestone2 import prepare_output_dir
    out = _tmp()
    (out / "notes.txt").write_text("user content", encoding="utf-8")
    with pytest.raises(OutputDirError, match="unrecognized files/directories"):
        prepare_output_dir(out, fresh=False, overwrite=True, run_id="test")
    assert (out / "notes.txt").read_text(encoding="utf-8") == "user content"


def test_output_dir_refuses_unrecognized_nested_directory():
    from educlean.run_milestone2 import prepare_output_dir
    out = _tmp()
    (out / "custom").mkdir()
    with pytest.raises(OutputDirError, match="unrecognized files/directories"):
        prepare_output_dir(out, fresh=False, overwrite=False, run_id="test")


def test_output_dir_allows_gitkeep_placeholder():
    from educlean.run_milestone2 import prepare_output_dir
    out = _tmp()
    (out / ".gitkeep").write_text("", encoding="utf-8")
    chosen, removed = prepare_output_dir(out, fresh=False, overwrite=False, run_id="test")
    assert chosen == out and removed == []
    assert (out / "tables").is_dir()
