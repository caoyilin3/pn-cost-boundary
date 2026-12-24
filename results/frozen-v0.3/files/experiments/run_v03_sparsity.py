"""v0.3 expanded sparsity sweep: sparsity x structure x shape x ADC range.

Controlled GEMV, no stochastic/nonlinear device noise. The only perturbations
are zero patterns, zero-input row skipping, whole-column gating and the declared
ADC/output full-scale range. S1 synthetic energy; not a chip measurement.

Quality is evaluated on one vector per configuration (as in the v0.2 sparsity
sweep), with a fixed seed and nested zero masks per shape/mode.
"""

from __future__ import annotations

import csv
import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from pnmodel.crossbar import BaselineConfig, run_gemv

from .scenario import ACCURACY_THRESHOLD_REL_L2, make_config

ROOT = Path(__file__).resolve().parents[1]
OUTDIR = ROOT / "results" / "v0.3"
OUT_CSV = OUTDIR / "sparsity_grid.csv"
OUT_JSON = OUTDIR / "sparsity_summary.json"

SHAPES = [(128, 32), (256, 64), (512, 128)]
SPARSITIES = [0.25, 0.5, 0.75, 0.9]
RANGE_SCALES = [0.125, 0.25, 0.5, 1.0, 2.0]
MODES = ["input_random_zero", "weight_random_zero", "weight_columns_zero", "weight_rows_zero"]
MODE_LABELS = {
    "dense": "dense",
    "input_random_zero": "input random zeros",
    "weight_random_zero": "weight random zeros",
    "weight_columns_zero": "whole-column zeros",
    "weight_rows_zero": "whole-row zeros",
}
BITS = 10


def make_patterns(shape_index: int, K: int, N: int):
    shape_rng = np.random.default_rng(90_000 + shape_index)
    W = shape_rng.uniform(-1.0, 1.0, size=(K, N))
    x = shape_rng.uniform(-1.0, 1.0, size=(1, K))
    patterns: list[tuple[str, float, np.ndarray, np.ndarray, int, int, str, int]] = [
        ("dense", 0.0, W, x, shape_index, -1, "dense", 0)
    ]
    for mode_index, mode in enumerate(MODES):
        mask_seed = 95_000 + shape_index * 1000 + mode_index * 100
        rng = np.random.default_rng(mask_seed)
        if mode == "input_random_zero":
            scores = rng.random(x.shape)
            order = np.argsort(scores.ravel())
            zero_order = order
        elif mode == "weight_random_zero":
            scores = rng.random(W.shape)
            order = np.argsort(scores.ravel())
            zero_order = order
        elif mode == "weight_columns_zero":
            zero_order = rng.permutation(N)
        elif mode == "weight_rows_zero":
            zero_order = rng.permutation(K)
        else:
            raise ValueError(mode)
        for level_index, s in enumerate(SPARSITIES):
            Wv = W.copy()
            xv = x.copy()
            if mode == "input_random_zero":
                count = int(round(s * x.size))
                positions = zero_order[:count]
                xv.ravel()[positions] = 0.0
            elif mode == "weight_random_zero":
                count = int(round(s * W.size))
                positions = zero_order[:count]
                Wv.ravel()[positions] = 0.0
            elif mode == "weight_columns_zero":
                count = int(round(s * N))
                Wv[:, zero_order[:count]] = 0.0
            elif mode == "weight_rows_zero":
                count = int(round(s * K))
                Wv[zero_order[:count], :] = 0.0
            patterns.append((mode, s, Wv, xv, mask_seed, mode_index, "", level_index))
    return W, x, patterns


def main() -> None:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    counts = {"total": 0}
    for shape_index, (K, N) in enumerate(SHAPES):
        W_dense, x_dense, patterns = make_patterns(shape_index, K, N)
        # make_config sets the v0.2 base range; each pattern scales adc/output range.
        base_cfg = make_config(K, N, dac_bits=BITS, adc_bits=BITS,
                               input_bits=12, weight_bits=12, output_bits=16)
        base_adc_range = base_cfg.adc_range
        for (mode, s, Wv, xv, mask_seed, mode_index, _, level_index) in patterns:
            reference = xv.astype(np.float64) @ Wv
            out_rms = float(np.sqrt(np.mean(reference.astype(np.float64) ** 2)))
            # A strong per-variant baseline: CSR only when weights are actually sparse.
            use_csr = (mode != "dense" and mode != "input_random_zero")
            for range_index, scale in enumerate(RANGE_SCALES):
                adc_range = base_adc_range * scale
                cfg = replace(
                    base_cfg,
                    adc_range=adc_range,
                    output_range=adc_range,
                    skip_zero_input_rows=True,
                    column_gating=True,
                    baseline=BaselineConfig(
                        reads_weights_per_call=True, skip_zero_macs=True,
                        sparse_weight_storage=use_csr,
                    ),
                )
                run_seed = (3_100_000 + shape_index * 100_000 + (mode_index + 1) * 10_000
                            + level_index * 100 + range_index)
                res = run_gemv(Wv, xv, cfg, seed=run_seed)
                err = res.analog_relative_l2_error
                row = {
                    "shape": f"{K}x{N}", "K": K, "N": N,
                    "mode": "dense" if mode == "dense" else mode,
                    "sparsity": s,
                    "adc_range_scale": scale,
                    "adc_range": adc_range,
                    "adc_bits": BITS,
                    "dac_bits": BITS,
                    "digital_bits": 12,
                    "output_bits": 16,
                    "input_bits": 12,
                    "weight_bits": 12,
                    "skip_zero_input_rows": True,
                    "column_gating": True,
                    "baseline_csr": use_csr,
                    "data_seed": 90_000 + shape_index,
                    "mask_seed": mask_seed,
                    "run_seed": run_seed,
                    "output_rms": out_rms,
                    "output_rms_over_adc_range": out_rms / adc_range,
                    "relative_l2_error": err,
                    "digital_relative_l2_error": res.digital_relative_l2_error,
                    "quality_pass": bool(err <= ACCURACY_THRESHOLD_REL_L2),
                    "n_nominal": res.sparsity.n_nominal,
                    "n_use": res.sparsity.n_use,
                    "n_weight_zero": res.sparsity.n_weight_zero,
                    "n_input_zero": res.sparsity.n_input_zero,
                    "weight_active_columns": res.sparsity.weight_active_columns,
                    "weight_active_rows": res.sparsity.weight_active_rows,
                    "n_exec": res.analog_n_exec,
                    "dac_events": res.analog_utilization.dac_conversion_events,
                    "adc_events": res.analog_utilization.adc_conversion_events,
                    "E_analog_total_pj": res.analog_energy.e_total,
                    "E_digital_total_pj": res.digital_energy.e_total,
                    "chi_C": res.conversion_budget.ratio,
                    "net_win": res.conversion_budget.passes,
                    "both_gates": bool(res.conversion_budget.passes and err <= ACCURACY_THRESHOLD_REL_L2),
                }
                rows.append(row)
                counts["total"] += 1
    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    # Compact summary tables: for every shape/mode/range, largest sparsity that passes.
    summary_map: dict = {}
    for shape in sorted({r["shape"] for r in rows},
                        key=lambda s: tuple(map(int, s.split("x")))):
        for mode in ["dense"] + MODES:
            if mode == "dense":
                keys = [("dense", 0.0)]
            else:
                keys = [(mode, s) for s in SPARSITIES]
            for scale in RANGE_SCALES:
                passed = []
                for m, s in keys:
                    r = next(x for x in rows
                             if x["shape"] == shape and x["mode"] == m
                             and x["sparsity"] == s and x["adc_range_scale"] == scale)
                    if r["quality_pass"]:
                        passed.append({"mode": m, "sparsity": s})
                summary_map.setdefault(shape, {}).setdefault(str(scale), {})[mode] = passed

    out = {
        "warning": (
            "v0.3 S1 synthetic simulation; no stochastic/nonlinear device noise in this "
            "sweep. Mass-fabricated zero masks are nested per shape/mode. Not a chip measurement."
        ),
        "provenance": "synthetic:PN-S1-illustrative-v0.1",
        "design": {
            "shapes": [f"{k}x{n}" for k, n in SHAPES],
            "sparsities": SPARSITIES,
            "range_scales": RANGE_SCALES,
            "modes": MODES,
            "dac_bits": BITS, "adc_bits": BITS,
            "digital_bits": 12, "output_bits": 16,
            "quality_threshold_relative_l2": ACCURACY_THRESHOLD_REL_L2,
            "range_rule": "adc_range = output_range = v0.2 base_range * scale; base_range = max(64, 8*sqrt(rows/3))",
            "seeds": {
                "shape_data": "default_rng(90000 + shape_index)",
                "masks": "default_rng(95000 + 1000*shape_index + 100*mode_index)",
                "run": "3100000 + 100000*shape_index + 10000*(mode_index+1) + 100*level_index + range_index",
            },
            "mask_making": (
                "For random modes, one random score array gives nested zero masks as s grows; "
                "for column/row modes a permutation gives nested whole-column/row zeros."
            ),
            "baseline": "Dense transfer for dense/input-zero variants; CSR transfer for weight-sparse variants; skip zero MACs.",
        },
        "rows": len(rows),
        "quality_summary": "largest passing sparsity per shape/mode/range is retained in quality_windows",
        "quality_windows": summary_map,
        "files": {"points_csv": str(OUT_CSV.relative_to(ROOT))},
    }
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT_CSV.relative_to(ROOT), len(rows), "rows")
    print("wrote", OUT_JSON.relative_to(ROOT))


if __name__ == "__main__":
    main()
