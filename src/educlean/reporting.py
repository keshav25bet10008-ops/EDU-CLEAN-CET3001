"""Figure and experiment-log writers. The log records facts and parameters, not interpretation."""
import platform
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy


def plot_before_after(score_bundle, outlier_bundle, path):
    """Row 1: score distribution before/after each imputer (exemplar run).
    Row 2: TotalClicks under each outlier-handling strategy."""
    fig, axes = plt.subplots(2, 4, figsize=(18, 8))
    if score_bundle:
        orig, after, title = score_bundle["original"], score_bundle["after"], score_bundle["title"]
        for ax, (m, a) in zip(axes[0], after.items()):
            bins = np.linspace(0, 100, 41)
            ax.hist(orig, bins=bins, color="lightgrey", label="original", density=True)
            ax.hist(a, bins=bins, histtype="step", color="C3", label=f"after: {m}", density=True)
            ax.set_title(f"{m}\n{title}", fontsize=9)
            ax.set_xlabel("score")
            ax.legend(fontsize=7)
    else:
        for ax in axes[0]:
            ax.axis("off")
    if outlier_bundle:
        items = [("TotalClicks (raw)", outlier_bundle["original"]),
                 ("log1p(TotalClicks)", outlier_bundle["log1p"]),
                 ("winsorised p1/p99 by group", outlier_bundle["winsor"]),
                 ("Tukey-capped on log1p scale", outlier_bundle["tukey"])]
        for ax, (t, v) in zip(axes[1], items):
            ax.hist(v, bins=60, color="C0")
            ax.set_title(t, fontsize=9)
    else:
        for ax in axes[1]:
            ax.axis("off")
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


ASSUMPTIONS = [
    "PRIMARY imputation is retrospective post-hoc data cleaning, NOT real-time prediction: donors "
    "are all unmasked observed scores of the same assessment (not restricted by date_submitted). "
    "Only strictly pre-deadline VLE activity is used as context.",
    "SENSITIVITY experiment (submission-order proxy): donors are unmasked scores of records with "
    "date_submitted strictly before the target. It is a proxy, NOT verified score availability. "
    "Targets without a usable earlier donor are counted as not imputable; MAE is compared only "
    "within an experiment because imputable subsets can differ.",
    "Eligible ground truth = observed scores in [0,100] for the benchmark's assessment types; "
    "natural missing scores are left missing (not imputed). Non-submissions have no row in "
    "studentAssessment and are never turned into marks.",
    "Pre-deadline engagement = clicks on days strictly before assessments.date; unknown deadline "
    "=> engagement unavailable (KNN falls back; MAR uses neutral weight).",
    "target_n_masked_total / n_masked_total = masked cells over all strata; n_masked_stratum = "
    "masked cells in the stratum row; n_imputable_stratum = those with a finite imputed value.",
    "MAR draw weights exp(-gamma*(r-0.5)), r = within-assessment engagement percentile. Simulated "
    "MAR does not establish OULAD's natural missingness mechanism.",
    "Outlier groups = (code_module, code_presentation). analysis_status = analysed or "
    "skipped_group_too_small (class not_analysed) so skipped groups differ from groups with no "
    "detected outliers. Students with no VLE record have no TotalClicks row (no zeros invented).",
    "Injection is bidirectional on positive TotalClicks in analysable groups: HIGH x U(5,20), LOW "
    "x U(0.05,0.20), separate seeded streams, values not rounded. Each direction is scored only "
    "on flags on the injected side of the group median; natural extremes are unlabelled so "
    "precision is conservative. These are INJECTED-ANOMALY RECOVERY metrics, not verified "
    "natural-outlier detection accuracy.",
    "No significance tests across seeds (n=5); paired MAE differences and win counts only.",
    "Large CSVs are read in chunks (chunk_size logged); results do not depend on chunk size."]


def write_log(path, ctx):
    L = []
    a = L.append
    a("# Milestone 2 experiment log\n")
    a("This log records parameters, inputs, counts and skipped experiments produced by the run. "
      "It contains no interpretation. Results are UNVERIFIED until reviewed by the Technical "
      "Lead.\n")
    a("## 1. Run metadata\n")
    a(f"- Run ID: `{ctx['run_id']}` (see run_manifest.json; every table has a run_id column)")
    a(f"- Started (UTC): {ctx['started']}\n- Elapsed: {ctx['elapsed_s']:.1f} s")
    if ctx["removed"]:
        a(f"- Previous outputs explicitly overwritten: {len(ctx['removed'])} files")
    a(f"- Command: `{ctx['command']}`")
    a(f"- Python {sys.version.split()[0]} on {platform.platform()}; pandas {pd.__version__}, "
      f"numpy {np.__version__}, scipy {scipy.__version__}")
    a("- Random streams: `numpy.random.default_rng(SeedSequence([seed, mechanism_id, mask_pct]))`"
      " (MCAR=1, MAR=2); outlier injection uses `SeedSequence([seed, 99, injection_pct, direction_id])` (HIGH=1, LOW=2).\n")
    a("## 2. Parameters\n")
    for k, v in ctx["params"].items():
        a(f"- `{k}` = {v}")
    a("\n## 3. Input files (traceability and raw-data preservation)\n")
    a("| file | bytes | SHA-256 before | SHA-256 after | unchanged |")
    a("|---|---|---|---|---|")
    for f, (size, h0, h1) in ctx["files"].items():
        a(f"| {f} | {size} | `{h0[:16]}…` | `{h1[:16]}…` | {h0 == h1} |")
    a(f"\nRaw files unchanged after run: **{ctx['raw_ok']}**")
    a("\n## 4. Schema check (all seven required files; the run stops on any failure)\n")
    a(ctx["schema_md"])
    a("\n## 5. Data preparation counts\n")
    for k, v in ctx["counts"].items():
        a(f"- {k}: {v}")
    a("\n## 6. Experiments\n")
    a(f"- Imputation runs completed: {ctx['n_imp_ok']}")
    a(f"- Outlier-injection runs completed: {ctx['n_out_ok']}")
    a(f"- Skipped/failed entries: {len(ctx['skipped'])}\n")
    if ctx["skipped"]:
        a("| experiment | reason |\n|---|---|")
        for s in ctx["skipped"]:
            a(f"| {s['experiment']} | {s['reason']} |")
    a("\n### Imputation fallback levels and reasons (summed over all runs)\n")
    a("```\n" + ctx["fallback_txt"] + "\n```")
    a("\n## 7. Outlier analysis facts\n")
    for k, v in ctx["outlier_facts"].items():
        a(f"- {k}: {v}")
    a("\n## 8. Output files\n")
    for f in ctx["outputs"]:
        a(f"- `{f}`")
    a("\n## 9. Assumptions needing Technical Lead review\n")
    for s in ASSUMPTIONS:
        a(f"- {s}")
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
