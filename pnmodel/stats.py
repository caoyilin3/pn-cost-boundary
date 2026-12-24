"""Small deterministic statistics helpers for post-freeze repeats."""

from __future__ import annotations

import numpy as np


def bootstrap_mean_ci(
    values,
    *,
    seed: int = 2026,
    n_resamples: int = 20000,
    level: float = 0.95,
) -> dict:
    """Percentile bootstrap CI for the mean of independent replicate values.

    The interval describes variation across simulated array/noise instances,
    conditional on the fixed trained network and test set. It is not a test-set
    sampling or retraining confidence interval.
    """
    arr = np.asarray(values, dtype=float)
    if arr.ndim != 1 or arr.size == 0:
        raise ValueError("values must be a non-empty 1-D sequence")
    if not (0.0 < level < 1.0):
        raise ValueError("level must be in (0, 1)")
    if n_resamples < 100:
        raise ValueError("n_resamples must be at least 100")
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, arr.size, size=(n_resamples, arr.size))
    means = arr[draws].mean(axis=1)
    alpha = (1.0 - level) / 2.0
    lo, hi = np.quantile(means, [alpha, 1.0 - alpha])
    return {
        "n": int(arr.size),
        "mean": float(arr.mean()),
        "sd": float(arr.std(ddof=1)) if arr.size > 1 else 0.0,
        "min": float(arr.min()),
        "max": float(arr.max()),
        "ci_low": float(lo),
        "ci_high": float(hi),
        "level": float(level),
        "n_resamples": int(n_resamples),
        "method": "percentile bootstrap across independent simulated replicates",
    }


__all__ = ["bootstrap_mean_ci"]
