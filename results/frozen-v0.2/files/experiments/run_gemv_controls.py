"""Controlled GEMV scans for PN-02.

Run with the NumPy-enabled runtime:

    <runtime python> -m experiments.run_gemv_controls

All energy coefficients are the S1 synthetic scenario. These are not measured
chip results. The purpose is to exercise the model and locate its own
quality/energy boundaries for P1/P2-style tests.
"""

from __future__ import annotations

import csv
import json
from dataclasses import asdict
from pathlib import Path

import numpy as np

from pnmodel.accounting import conversion_budget
from pnmodel.crossbar import BaselineConfig, run_gemv

from .scenario import ACCURACY_THRESHOLD_REL_L2, PROVENANCE, S1_ENERGY, make_config

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def make_record(res, **context) -> dict:
    a = res.analog_energy
    d = res.digital_energy
    u = res.analog_utilization
    s = res.sparsity
    budget = res.conversion_budget
    record = {
        "evidence": res.provenance,
        "seed": res.seed,
        "n_nominal": s.n_nominal,
        "n_use": s.n_use,
        "n_input_zero": s.n_input_zero,
        "n_weight_zero": s.n_weight_zero,
        "n_both_zero": s.n_both_zero,
        "weight_active_columns": s.weight_active_columns,
        "weight_active_rows": s.weight_active_rows,
        "analog_n_exec": u.n_exec,
        "analog_n_use_after_dac": u.analog_n_use,
        "digital_n_exec": res.digital_n_exec,
        "analog_relative_l2_error": res.analog_relative_l2_error,
        "digital_relative_l2_error": res.digital_relative_l2_error,
        "quality_pass": res.analog_relative_l2_error <= ACCURACY_THRESHOLD_REL_L2,
        "E_analog_total_pj": a.e_total,
        "E_digital_total_pj": d.e_total,
        "E_analog_act_pj": a.e_act,
        "E_analog_move_pj": a.e_move,
        "E_analog_conv_pj": a.e_conv,
        "E_analog_write_pj": a.e_write,
        "E_analog_oh_pj": a.e_oh,
        "E_analog_setup_amortized_pj": a.e_setup_amortized,
        "E_digital_act_pj": d.e_act,
        "E_digital_move_pj": d.e_move,
        "E_digital_conv_pj": d.e_conv,
        "E_digital_write_pj": d.e_write,
        "E_digital_oh_pj": d.e_oh,
        "E_digital_setup_amortized_pj": d.e_setup_amortized,
        "E_conv_share_analog": a.e_conv / a.e_total if a.e_total else 0.0,
        "conversion_headroom_pj": budget.headroom,
        "chi_C": budget.ratio,
        "net_win": budget.passes,
        "both_gates": bool(budget.passes and res.analog_relative_l2_error <= ACCURACY_THRESHOLD_REL_L2),
        "fill_fraction": u.logical_fill_fraction,
        "converted_columns_per_pass": u.converted_columns_per_pass,
        "total_driven_rows": u.total_driven_rows,
        "dac_conversion_events": u.dac_conversion_events,
        "adc_conversion_events": u.adc_conversion_events,
        "dac_active_instance_visits": u.dac_active_instance_visits,
        "adc_active_instance_visits": u.adc_active_instance_visits,
        "conversion_latency_proxy_cycles": u.conversion_latency_proxy_cycles,
        "analog_movement_bits_per_eval": sum(res.analog_movement_bits.values()),
        "digital_movement_bits_per_eval": sum(res.digital_movement_bits.values()),
    }
    record.update(context)
    return record


def write_csv(name: str, rows: list[dict]) -> Path:
    path = RESULTS / name
    fieldnames: list[str] = []
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in fieldnames})
    return path


def shape_bit_sweep() -> list[dict]:
    shapes = [(64, 32), (128, 32), (128, 64), (256, 32), (256, 64), (256, 128),
              (512, 64), (512, 128)]
    bit_values = [4, 6, 8, 9, 10, 11, 12, 13, 14]
    rows: list[dict] = []
    for shape_index, (K, N) in enumerate(shapes):
        rng = np.random.default_rng(2026 + shape_index)
        W = rng.uniform(-1.0, 1.0, size=(K, N))
        x = rng.uniform(-1.0, 1.0, size=(1, K))
        for bits in bit_values:
            cfg = make_config(K, N, dac_bits=bits, adc_bits=bits)
            res = run_gemv(W, x, cfg, seed=7000 + shape_index * 100 + bits)
            rows.append(make_record(
                res,
                sweep="shape_bit",
                shape=f"{K}x{N}",
                logical_rows=K,
                logical_cols=N,
                dac_bits=bits,
                adc_bits=bits,
                digital_bits=cfg.input_bits,
                R=cfg.write_schedule.R,
            ))
    return rows


def noise_sweep() -> list[dict]:
    K, N = 256, 64
    bits = 11
    rng = np.random.default_rng(809)
    W = rng.uniform(-1.0, 1.0, size=(K, N))
    x = rng.uniform(-1.0, 1.0, size=(1, K))
    rows: list[dict] = []
    families = {
        "d2d": ("d2d_rel_sigma", [0.0, 0.001, 0.002, 0.003, 0.004, 0.006, 0.01, 0.016]),
        "c2c": ("c2c_rel_sigma", [0.0, 0.001, 0.002, 0.003, 0.004, 0.006, 0.01, 0.016]),
        "read_noise": ("read_noise_rel_std",
                       [0.0, 0.00005, 0.0001, 0.0002, 0.0005, 0.001, 0.002]),
        "iv_nonlinearity": ("iv_nonlinearity", [0.0, 0.002, 0.005, 0.01, 0.02, 0.04, 0.08]),
    }
    for family, (field, levels) in families.items():
        for level in levels:
            cfg = make_config(K, N, dac_bits=bits, adc_bits=bits, **{field: level})
            res = run_gemv(W, x, cfg, seed=4400)
            rows.append(make_record(
                res,
                sweep="noise",
                noise_family=family,
                level=level,
                shape=f"{K}x{N}",
                logical_rows=K,
                logical_cols=N,
                dac_bits=bits,
                adc_bits=bits,
                digital_bits=cfg.input_bits,
                R=cfg.write_schedule.R,
                d2d_rel_sigma=cfg.d2d_rel_sigma,
                c2c_rel_sigma=cfg.c2c_rel_sigma,
                read_noise_rel_std=cfg.read_noise_rel_std,
                iv_nonlinearity=cfg.iv_nonlinearity,
            ))
    combined = [
        ("none", {}),
        ("mild", dict(d2d_rel_sigma=0.001, c2c_rel_sigma=0.001,
                      read_noise_rel_std=0.00005, iv_nonlinearity=0.002)),
        ("medium", dict(d2d_rel_sigma=0.002, c2c_rel_sigma=0.002,
                        read_noise_rel_std=0.0001, iv_nonlinearity=0.005)),
        ("strong", dict(d2d_rel_sigma=0.004, c2c_rel_sigma=0.004,
                        read_noise_rel_std=0.0002, iv_nonlinearity=0.01)),
        ("extreme", dict(d2d_rel_sigma=0.008, c2c_rel_sigma=0.008,
                         read_noise_rel_std=0.0004, iv_nonlinearity=0.02)),
    ]
    for label, params in combined:
        cfg = make_config(K, N, dac_bits=bits, adc_bits=bits, **params)
        res = run_gemv(W, x, cfg, seed=4400)
        rows.append(make_record(
            res,
            sweep="noise",
            noise_family="combined",
            level=label,
            shape=f"{K}x{N}",
            logical_rows=K,
            logical_cols=N,
            dac_bits=bits,
            adc_bits=bits,
            digital_bits=cfg.input_bits,
            R=cfg.write_schedule.R,
            d2d_rel_sigma=cfg.d2d_rel_sigma,
            c2c_rel_sigma=cfg.c2c_rel_sigma,
            read_noise_rel_std=cfg.read_noise_rel_std,
            iv_nonlinearity=cfg.iv_nonlinearity,
        ))
    return rows


def _zero_random(arr: np.ndarray, fraction: float, rng: np.random.Generator) -> np.ndarray:
    out = np.array(arr, copy=True)
    out[rng.random(out.shape) < fraction] = 0.0
    return out


def sparsity_sweep() -> list[dict]:
    K, N = 256, 64
    rng = np.random.default_rng(1010)
    W_dense = rng.uniform(-1.0, 1.0, size=(K, N))
    x_dense = rng.uniform(-1.0, 1.0, size=(1, K))
    variants = {
        "dense": (W_dense, x_dense),
        "input_random_zero_50": (W_dense, _zero_random(x_dense, 0.5, rng)),
        "weight_random_zero_50": (_zero_random(W_dense, 0.5, rng), x_dense),
        "weight_columns_zero_50": (np.where(np.arange(N) < N // 2, W_dense, 0.0), x_dense),
    }
    rows: list[dict] = []
    array_modes = {
        "dense_drive": dict(skip_zero_input_rows=False, column_gating=False),
        "sparse_aware": dict(skip_zero_input_rows=True, column_gating=True),
    }
    baseline_modes = {
        "dense_weight_storage": False,
        "csr_weight_storage": True,
    }
    for variant, (W, x) in variants.items():
        for array_mode, array_kwargs in array_modes.items():
            for baseline_mode, sparse_storage in baseline_modes.items():
                cfg = make_config(
                    K, N, dac_bits=10, adc_bits=10,
                    baseline=BaselineConfig(reads_weights_per_call=True,
                                            skip_zero_macs=True,
                                            sparse_weight_storage=sparse_storage),
                    **array_kwargs,
                )
                res = run_gemv(W, x, cfg, seed=5500)
                rows.append(make_record(
                    res,
                    sweep="sparsity",
                    variant=variant,
                    array_mode=array_mode,
                    baseline_storage=baseline_mode,
                    shape=f"{K}x{N}",
                    logical_rows=K,
                    logical_cols=N,
                    dac_bits=10,
                    adc_bits=10,
                    digital_bits=cfg.input_bits,
                    R=cfg.write_schedule.R,
                ))
    return rows


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    grid = shape_bit_sweep()
    noise = noise_sweep()
    sparsity = sparsity_sweep()
    paths = [
        write_csv("gemv_grid_sweep.csv", grid),
        write_csv("gemv_noise_sweep.csv", noise),
        write_csv("gemv_sparsity_sweep.csv", sparsity),
    ]

    boundary_by_shape: dict[str, dict] = {}
    shapes = sorted({row["shape"] for row in grid}, key=lambda s: tuple(map(int, s.split("x"))))
    for shape in shapes:
        rows = [r for r in grid if r["shape"] == shape]
        rows.sort(key=lambda r: r["dac_bits"])
        boundary_by_shape[shape] = {
            "bits": [r["dac_bits"] for r in rows],
            "quality_pass": [r["dac_bits"] for r in rows if r["quality_pass"]],
            "net_win": [r["dac_bits"] for r in rows if r["net_win"]],
            "both_gates": [r["dac_bits"] for r in rows if r["both_gates"]],
            "chi": {str(r["dac_bits"]): r["chi_C"] for r in rows},
        }

    noise_fail = {}
    for family in sorted({r["noise_family"] for r in noise}):
        rows = [r for r in noise if r["noise_family"] == family]
        failed = [r["level"] for r in rows if not r["quality_pass"]]
        noise_fail[family] = failed[0] if failed else None

    summary = {
        "warning": (
            "SYNTHETIC ILLUSTRATION ONLY. All energy values are declared S1 "
            "assumptions, not measurements. These runs test the simulator "
            "model; they do not rank real hardware or confirm P1/P2 empirically."
        ),
        "provenance": PROVENANCE,
        "accuracy_threshold_relative_l2": ACCURACY_THRESHOLD_REL_L2,
        "S1_energy_assumptions_pj": asdict(S1_ENERGY),
        "run_counts": {"grid": len(grid), "noise": len(noise), "sparsity": len(sparsity)},
        "grid_boundaries": boundary_by_shape,
        "noise_first_failed_level": noise_fail,
        "files": [str(p.relative_to(ROOT)) for p in paths],
    }
    (RESULTS / "gemv_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("wrote:")
    for p in paths:
        print(" ", p.relative_to(ROOT))
    print(" ", Path("results/gemv_summary.json"))
    for shape, info in boundary_by_shape.items():
        print(shape, "both_gates bits:", info["both_gates"])


if __name__ == "__main__":
    main()
