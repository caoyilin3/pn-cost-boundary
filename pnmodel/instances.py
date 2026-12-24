"""Fixed-array-instance MNIST inference helpers for post-freeze repeats (v0.3).

These helpers intentionally sit outside the frozen v0.2 modules. They differ
from the v0.2 chunk loop in one crucial way: D2D noise is drawn once per layer
per replicate and reused for all 10,000 test images. C2C/read noise still draws
per input pass. Drift is reset at each 250-image chunk by passing read_index=0,
matching the v0.2 ablation convention; a separate P3 experiment handles
accumulating drift and refresh.
"""

from __future__ import annotations

import numpy as np

from .crossbar import (
    ConductancePair,
    CrossbarConfig,
    crossbar_gemv,
    weights_to_conductance,
)


def program_array(W, cfg: CrossbarConfig, rng: np.random.Generator) -> ConductancePair:
    """Quantise/map weights, then draw one fixed D2D field for the array."""
    G = weights_to_conductance(W, cfg)
    if cfg.d2d_rel_sigma == 0.0:
        return G
    plus = np.clip(
        G.plus * (1.0 + rng.normal(0.0, cfg.d2d_rel_sigma, size=G.plus.shape)),
        0.0,
        cfg.g_max,
    )
    minus = np.clip(
        G.minus * (1.0 + rng.normal(0.0, cfg.d2d_rel_sigma, size=G.minus.shape)),
        0.0,
        cfg.g_max,
    )
    return ConductancePair(plus=plus, minus=minus, g_unit=G.g_unit, w_quantized=G.w_quantized)


def infer_mlp_fixed_instance(
    x: np.ndarray,
    params,
    cfg1: CrossbarConfig,
    cfg2: CrossbarConfig,
    *,
    program_seed: int,
    noise_seed: int,
    chunk: int = 250,
) -> dict[str, np.ndarray]:
    """Run the 784-64-10 MLP with one fixed set of programmed arrays.

    Parameters are (W1, b1, W2, b2); biases stay digital. Each replicate's D2D
    field is fixed across the whole test set. Layer noise streams are separate
    and deterministic from noise_seed. Input/weight/output/DAC/ADC quantisation
    and the per-pass C2C/read-noise logic are the frozen v0.2 crossbar_gemv path.
    """
    W1, b1, W2, b2 = params
    program_rng = np.random.default_rng(program_seed)
    G1 = program_array(W1, cfg1, program_rng)
    G2 = program_array(W2, cfg2, program_rng)
    rng1 = np.random.default_rng(noise_seed)
    rng2 = np.random.default_rng(noise_seed + 1)
    hidden_parts = []
    logits_parts = []
    for start in range(0, x.shape[0], chunk):
        stop = min(start + chunk, x.shape[0])
        xb = x[start:stop].astype(np.float64)
        y1 = crossbar_gemv(xb, G1, cfg1, rng=rng1, read_index=0)
        h1 = np.maximum(y1 + b1, 0.0)
        y2 = crossbar_gemv(h1, G2, cfg2, rng=rng2, read_index=0)
        hidden_parts.append(h1)
        logits_parts.append(y2 + b2)
    return {"hidden": np.concatenate(hidden_parts), "logits": np.concatenate(logits_parts)}


__all__ = ["program_array", "infer_mlp_fixed_instance"]
