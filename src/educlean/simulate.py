"""Controlled missingness simulation on originally observed scores.

Simulated MAR (engagement-dependent masking) is a modelling device for stress-testing imputers.
It does NOT establish the natural missingness mechanism of OULAD.
"""
import numpy as np
import pandas as pd

MECH_ID = {"MCAR": 1, "MAR": 2}


def make_rng(seed, mechanism, pct):
    """Independent, reproducible stream per (seed, mechanism, rate)."""
    return np.random.default_rng(np.random.SeedSequence([int(seed), MECH_ID[mechanism], int(pct)]))


def target_count(n_eligible, pct):
    return int(round(n_eligible * pct / 100.0))


def make_mask(elig, pct, mechanism, rng, gamma=2.0):
    """Boolean mask over `elig` rows with EXACTLY round(pct% * n) True entries.

    MCAR: uniform without replacement.
    MAR : sequential weighted draw without replacement; weight = exp(-gamma * (r - 0.5)) where r
          is the percentile rank (0..1) of pre-deadline engagement within the assessment, so
          lower engagement => higher masking probability. Unknown engagement gets r = 0.5.
          (Weights are draw weights, not exact inclusion probabilities.)
    """
    n = len(elig)
    k = target_count(n, pct)
    if k < 1 or k >= n:
        raise ValueError(f"cannot mask {k} of {n} eligible observations")
    if mechanism == "MCAR":
        idx = rng.choice(n, size=k, replace=False)
    elif mechanism == "MAR":
        r = (elig["eng_log"].groupby(elig["id_assessment"]).rank(pct=True)
             .fillna(0.5).to_numpy(float))
        w = np.exp(-gamma * (r - 0.5))
        idx = rng.choice(n, size=k, replace=False, p=w / w.sum())
    else:
        raise ValueError(mechanism)
    mask = np.zeros(n, dtype=bool)
    mask[idx] = True
    return mask
