"""Natural missingness patterns (observed data only; nothing simulated here)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .profile_missing import CHUNK_SIZE, profile

DIMS = [["assessment_type"], ["is_banked"], ["code_module"], ["code_presentation"],
        ["id_assessment"], ["final_result"], ["assessment_type", "is_banked"],
        ["code_module", "code_presentation"],
        ["code_module", "code_presentation", "assessment_type"]]


def missingness_patterns(frame, raw_dir, profilers=None, chunk_size=CHUNK_SIZE):
    """Column-level missingness for all tables plus score missingness by context.

    `profilers` holds profiles already accumulated while loading (so studentVle.csv is not
    re-read); tables not in it are profiled in chunks."""
    prof = profile(raw_dir, chunk_size, precomputed=profilers)
    rows = []
    for r in prof.itertuples():
        rows.append(dict(table=r.file, column=r.column, dimension="column_overall", group="all",
                         n_rows=r.n_rows, n_missing=r.n_missing, pct_missing=r.pct_missing,
                         note=("HYPOTHESIS (unverified): " + r.hypothesised_meaning)
                         if r.hypothesised_meaning else ""))
    base = dict(table="studentAssessment.csv", column="score", note="natural missingness")
    n, m = len(frame), int(frame["score_missing_original"].sum())
    rows.append(dict(base, dimension="overall", group="all", n_rows=n, n_missing=m,
                     pct_missing=100 * m / n if n else np.nan))
    for dim in DIMS:
        g = frame.groupby(dim, dropna=False)["score_missing_original"].agg(["size", "sum"])
        for key, r in g.iterrows():
            key = key if isinstance(key, tuple) else (key,)
            rows.append(dict(base, dimension="x".join(dim), group="|".join(map(str, key)),
                             n_rows=int(r["size"]), n_missing=int(r["sum"]),
                             pct_missing=100 * r["sum"] / r["size"]))
    return pd.DataFrame(rows)


def plot_heatmap(frame, patterns, path):
    types = sorted(frame["assessment_type"].dropna().unique())
    pivots = {}
    for t in types:
        sub = frame[frame["assessment_type"] == t]
        pivots[t] = sub.pivot_table(index="code_module", columns="code_presentation",
                                    values="score_missing_original", aggfunc="mean") * 100
    vmax = max([np.nanmax(p.to_numpy(float)) for p in pivots.values() if p.size] + [1e-9])
    vmax = vmax if vmax > 0 else 1.0
    fig, axes = plt.subplots(1, len(types) + 1, figsize=(5 * (len(types) + 1), 5),
                             squeeze=False)
    axes = axes[0]
    for ax, t in zip(axes, types):
        p = pivots[t]
        im = ax.imshow(p.to_numpy(float), aspect="auto", vmin=0, vmax=vmax, cmap="viridis")
        ax.set_xticks(range(p.shape[1]), p.columns, rotation=45)
        ax.set_yticks(range(p.shape[0]), p.index)
        for i in range(p.shape[0]):
            for j in range(p.shape[1]):
                v = p.iat[i, j]
                ax.text(j, i, "–" if np.isnan(v) else f"{v:.1f}", ha="center", va="center",
                        color="white", fontsize=8)
        ax.set_title(f"score missing (%), {t}")
    fig.colorbar(im, ax=axes[:-1].tolist(), shrink=0.8, label="% of records with missing score") \
        if types else None
    cm = patterns[(patterns["dimension"] == "column_overall") & (patterns["n_missing"] > 0)]
    ax = axes[-1]
    if len(cm):
        lab = cm["table"].str.replace(".csv", "", regex=False) + "." + cm["column"]
        ax.barh(lab, cm["pct_missing"])
        ax.set_xlabel("% missing")
    ax.set_title("columns with missing values")
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)
