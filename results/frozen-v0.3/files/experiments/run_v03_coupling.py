"""v0.3 noise-energy coupling: precision recovery has a price.

Controlled GEMV, K=256, N=64. Quality is measured on 64 independent input
vectors; energy is a B=1 GEMV single-vector evaluation. Three stress regimes
isolate quantization, random C2C/read noise, and deterministic nonlinearity.
Actions: change ADC bits, repeat reads with averaging, or apply one-time affine
per-column calibration with a declared cost.

All energy values are S1 synthetic (provenance synthetic:PN-S1-illustrative-v0.1).
"""

from __future__ import annotations

import csv
import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from pnmodel.crossbar import crossbar_gemv, run_gemv, weights_to_conductance
from pnmodel.policy import repeat_read_ledger

from .scenario import make_config

ROOT = Path(__file__).resolve().parents[1]
OUTDIR = ROOT / "results" / "v0.3"
OUT_JSON = OUTDIR / "coupling_results.json"
OUT_CSV = OUTDIR / "coupling_points.csv"

K, N, B_TEST = 256, 64, 64
N_CAL = 128
TARGET_REL_L2 = 0.01
QUALITY_SEED = 61_000
ENERGY_SEEDS = [701, 702]
DATA_SEED = 5150
CAL_SEED = 808

REGIMES = {
    "quantization": {
        "label": "量化受限：DAC=ADC=8 bit，无随机/非线性",
        "base_fields": {}, "base_adc_bits": 8,
    },
    "random_read": {
        "label": "随机读出噪声受限：ADC=10，C2C=0.008、read=0.0005",
        "base_fields": {"c2c_rel_sigma": 0.008, "read_noise_rel_std": 0.0005},
        "base_adc_bits": 10,
    },
    "nonlinearity": {
        "label": "确定性非线性受限：ADC=10，I–V λ=0.015",
        "base_fields": {"iv_nonlinearity": 0.015},
        "base_adc_bits": 10,
    },
}


def make_wx():
    rng = np.random.default_rng(DATA_SEED)
    W = rng.uniform(-1.0, 1.0, size=(K, N))
    X_test = rng.uniform(-1.0, 1.0, size=(B_TEST, K))
    X_cal = rng.uniform(-1.0, 1.0, size=(N_CAL, K))
    return W, X_test, X_cal


def config_for(regime: str, adc_bits: int | None = None):
    reg = REGIMES[regime]
    if adc_bits is None:
        adc_bits = reg["base_adc_bits"]
    return make_config(
        K, N, dac_bits=8, adc_bits=adc_bits,
        input_bits=12, weight_bits=12, output_bits=16,
        **reg["base_fields"],
    )


def evaluate_output(W, X, cfg, *, repeats: int = 1, calibrate: bool = False,
                    X_cal=None, cal_seed: int = CAL_SEED):
    """Return error, outputs, and calibration details for one policy."""
    ref = X.astype(np.float64) @ W
    G = weights_to_conductance(W, cfg)
    cuts = []
    for j in range(repeats):
        y = crossbar_gemv(X, G, cfg, rng=np.random.default_rng(QUALITY_SEED + j),
                          read_index=0)
        cuts.append(y)
    y_hat = np.mean(cuts, axis=0) if repeats > 1 else cuts[0]
    info: dict = {}
    if calibrate:
        if X_cal is None:
            raise ValueError("X_cal is required for calibration")
        ref_cal = X_cal.astype(np.float64) @ W
        y_cal = crossbar_gemv(X_cal, G, cfg, rng=np.random.default_rng(cal_seed),
                               read_index=0)
        slopes = np.zeros(N)
        intercepts = np.zeros(N)
        for col in range(N):
            design = np.column_stack([y_cal[:, col], np.ones(len(y_cal))])
            coef, *_ = np.linalg.lstsq(design, ref_cal[:, col], rcond=None)
            slopes[col], intercepts[col] = coef
        y_hat = y_hat * slopes + intercepts
        info["slopes_range"] = [float(slopes.min()), float(slopes.max())]
    error = float(np.linalg.norm(y_hat - ref) / np.linalg.norm(ref))
    return error, y_hat, info


def main() -> None:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    W, X_test, X_cal = make_wx()
    points: list[dict] = []

    for regime, reg in REGIMES.items():
        base_cfg = config_for(regime)
        base_energy_result = run_gemv(W, X_test[:1], base_cfg, seed=ENERGY_SEEDS[0])
        digital_baseline = base_energy_result.digital_energy.e_total
        base_energy = base_energy_result.analog_energy

        def add_point(policy_id: str, label: str, *, adc_bits: int | None = None,
                      repeats: int = 1, calibrate: bool = False,
                      fields_note: str = ""):
            cfg = config_for(regime, adc_bits)
            error, _, info = evaluate_output(
                W, X_test, cfg, repeats=repeats, calibrate=calibrate,
                X_cal=X_cal if calibrate else None,
            )
            e_result = run_gemv(W, X_test[:1], cfg, seed=ENERGY_SEEDS[0])
            ledger = repeat_read_ledger(
                e_result.analog_energy, cfg, e_result.analog_utilization, repeats,
            )
            if calibrate:
                cal_run = run_gemv(W, X_cal, cfg, seed=ENERGY_SEEDS[1])
                cal_one_time = cal_run.analog_energy.e_total
                cal_amortized = cal_one_time / cfg.write_schedule.R
            else:
                cal_one_time = 0.0
                cal_amortized = 0.0
            total = ledger.e_total + cal_amortized
            point = {
                "regime": regime,
                "regime_label": reg["label"],
                "policy": policy_id,
                "label": label,
                "adc_bits": cfg.adc_bits,
                "dac_bits": cfg.dac_bits,
                "repeats": repeats,
                "calibration": calibrate,
                "fields_note": fields_note,
                "relative_l2_error": error,
                "quality_pass": bool(error <= TARGET_REL_L2),
                "E_act_pj": ledger.e_act,
                "E_mov_pj": ledger.e_move,
                "E_conv_pj": ledger.e_conv,
                "E_wr_pj": ledger.e_write,
                "E_oh_pj": ledger.e_oh,
                "E_setup_amortized_pj": ledger.e_setup_amortized,
                "calibration_one_time_pj": cal_one_time,
                "calibration_amortized_per_eval_pj": cal_amortized,
                "E_policy_total_pj": total,
                "E_digital_baseline_pj": digital_baseline,
                "ratio_policy_over_digital": total / digital_baseline,
                "net_win_vs_digital": bool(total < digital_baseline),
                "both_gates": bool(error <= TARGET_REL_L2 and total < digital_baseline),
                "calibration_fit": info if calibrate else {},
            }
            points.append(point)

        # Base point, plus ADC-bit policies around the regime's base precision.
        for bits in sorted({8, 10, 12}):
            is_base = bits == reg["base_adc_bits"]
            add_point(
                "base" if is_base else f"adc_{bits}",
                f"ADC {bits} bit" + ("（基座）" if is_base else ""),
                adc_bits=bits,
            )

        # Repeated-read readout averaging at the regime's base precision.
        for r in (2, 4, 8, 16):
            add_point(f"repeat_{r}", f"{r} 次读取平均（ADC {reg['base_adc_bits']}）",
                      repeats=r)

        # One-time affine per-column calibration at the regime's base precision.
        add_point("calibration_128", "128 向量逐列仿射校准（一次性，均摊 R=1000）",
                  calibrate=True)

    # Add increments relative to each regime's no-action base.
    for regime in REGIMES:
        base_point = next(p for p in points if p["regime"] == regime and p["policy"] == "base")
        for p in (q for q in points if q["regime"] == regime):
            p["E_delta_vs_base_pj"] = p["E_policy_total_pj"] - base_point["E_policy_total_pj"]
            p["E_delta_vs_base_percent"] = (
                100.0 * p["E_delta_vs_base_pj"] / base_point["E_policy_total_pj"]
            )
            p["error_delta_vs_base"] = p["relative_l2_error"] - base_point["relative_l2_error"]

    # Cheapest successful single action per regime, if any.
    cheapest: dict[str, dict | None] = {}
    for regime in REGIMES:
        feasible = [
            p for p in points
            if p["regime"] == regime and p["policy"] != "base" and p["quality_pass"]
        ]
        cheapest[regime] = (
            min(feasible, key=lambda p: p["E_policy_total_pj"]) if feasible else None
        )

    fields = list(points[0].keys())
    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for p in points:
            row = {k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v)
                   for k, v in p.items()}
            writer.writerow(row)

    out = {
        "warning": (
            "v0.3 SYNTHETIC ENERGY COUPLING. All energy coefficients are S1 synthetic; "
            "no hardware calibration. Controlled GEMV only. Quality target 1% relative L2."
        ),
        "provenance": "synthetic:PN-S1-illustrative-v0.1",
        "design": {
            "K": K, "N": N, "B_test": B_TEST, "B_energy": 1,
            "data_seed": DATA_SEED, "quality_seed": QUALITY_SEED,
            "energy_seeds": ENERGY_SEEDS, "cal_seed": CAL_SEED,
            "target_relative_l2": TARGET_REL_L2,
            "n_calibration_vectors": N_CAL,
            "R_amortization": 1000,
            "regimes": REGIMES,
            "action_semantics": {
                "adc_bits": "Changes ADC bits only; DAC stays 8 bit; DAC/ADC/other quantization fields as declared.",
                "repeat_reads": "Average r independent readout values; held DAC input, so extra cost per repeat = E_adc + E_act + E_oh.",
                "calibration": "One-time per-column affine map fit on 128 known calibration vectors to float GEMV outputs, then applied to test. Cost is one analog calibration GEMV amortized over R=1000; not a full device calibration model.",
            },
            "affine_calibration_limitation": (
                "Black-box output calibration; it may absorb smooth deterministic distortion "
                "but is not an oracle device calibration and does not remove random read noise."
            ),
        },
        "baseline_digital_pj": next(p["E_digital_baseline_pj"] for p in points),
        "points": points,
        "cheapest_success": {
            regime: (
                None if cheapest[regime] is None else {
                    "policy": cheapest[regime]["policy"],
                    "label": cheapest[regime]["label"],
                    "error": cheapest[regime]["relative_l2_error"],
                    "E_policy_total_pj": cheapest[regime]["E_policy_total_pj"],
                    "E_delta_vs_base_pj": cheapest[regime]["E_delta_vs_base_pj"],
                    "ratio_policy_over_digital": cheapest[regime]["ratio_policy_over_digital"],
                    "both_gates": cheapest[regime]["both_gates"],
                }
            )
            for regime in REGIMES
        },
        "files": {"points_csv": str(OUT_CSV.relative_to(ROOT))},
    }
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT_JSON.relative_to(ROOT))
    print("wrote", OUT_CSV.relative_to(ROOT))
    for regime in REGIMES:
        print(f"[{regime}]")
        for p in [p for p in points if p["regime"] == regime]:
            print(f"  {p['policy']:14s} err={p['relative_l2_error']:.5f} "
                  f"pass={p['quality_pass']} E={p['E_policy_total_pj']:.0f} "
                  f"ratio={p['ratio_policy_over_digital']:.2f} "
                  f"both={p['both_gates']}")


if __name__ == "__main__":
    main()
