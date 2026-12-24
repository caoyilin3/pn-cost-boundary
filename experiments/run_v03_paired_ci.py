"""v0.3 paired multi-seed / multi-array-instance MNIST ablation with CIs.

Main difference from the v0.2 single-seed ablation: D2D is drawn once per layer
per replicate and stays fixed across the whole 10,000-image test set, so each
replicate is one programmed-array instance. The same replicate seed is used
across all conditions (paired design); C2C/read-noise streams are seeded from
the replicate noise seed. The number of replicates defaults to 10.

Run:
    <runtime python> -m experiments.run_v03_paired_ci
"""

from __future__ import annotations

import csv
import json
import time
from dataclasses import replace
from pathlib import Path

import numpy as np

from pnmodel.instances import infer_mlp_fixed_instance
from pnmodel.stats import bootstrap_mean_ci

from .run_mnist_mlp import CKPT, RESULT as V02_RESULT, layer_configs, load_mnist
from .run_mnist_ablation import relative_error_stats

ROOT = Path(__file__).resolve().parents[1]
OUTDIR = ROOT / "results" / "v0.3"
REPLICATES_CSV = OUTDIR / "paired_ci_replicates.csv"
SUMMARY_JSON = OUTDIR / "paired_ci_summary.json"
SUMMARY_CSV = OUTDIR / "paired_ci_summary.csv"

N_REPLICATES = 10
PROGRAM_SEED_BASE = 310_000
NOISE_SEED_BASE = 410_000
BOOTSTRAP_SEED = 20261222
BOOTSTRAP_RESAMPLES = 20_000

D2D, C2C, READ, IV, DRIFT = 0.008, 0.008, 0.0005, 0.03, 0.0002
ALL_FIELDS = {
    "d2d_rel_sigma": D2D, "c2c_rel_sigma": C2C,
    "read_noise_rel_std": READ, "iv_nonlinearity": IV,
    "drift_per_read": DRIFT,
}

CONDITIONS = [
    ("d2d_c2c", "main_group", {"d2d_rel_sigma": D2D, "c2c_rel_sigma": C2C}),
    ("read_nl_drift", "main_group",
     {"read_noise_rel_std": READ, "iv_nonlinearity": IV, "drift_per_read": DRIFT}),
    ("all", "main_group", dict(ALL_FIELDS)),
    ("d2d_only", "component", {"d2d_rel_sigma": D2D}),
    ("c2c_only", "component", {"c2c_rel_sigma": C2C}),
    ("read_noise_only", "component", {"read_noise_rel_std": READ}),
    ("iv_nonlinearity_only", "component", {"iv_nonlinearity": IV}),
    ("drift_only", "component", {"drift_per_read": DRIFT}),
]


def metric_record(outputs, h1_float, logits_float, y_test, acc_float):
    hidden = outputs["hidden"]
    logits = outputs["logits"]
    accuracy = float((logits.argmax(axis=1) == y_test).mean())
    l1 = relative_error_stats(hidden, h1_float)
    l2 = relative_error_stats(logits, logits_float)
    return {
        "accuracy": accuracy,
        "delta_Q": acc_float - accuracy,
        "delta_Q_pp": (acc_float - accuracy) * 100.0,
        "logit_rmse_vs_float": float(np.sqrt(np.mean((logits - logits_float) ** 2))),
        "flips": int((logits.argmax(axis=1) != logits_float.argmax(axis=1)).sum()),
        "layer1_p99_abs": l1["p99_abs"],
        "layer1_p99_over_rms": l1["p99_abs_over_float_rms"],
        "layer2_p99_abs": l2["p99_abs"],
        "layer2_p99_over_rms": l2["p99_abs_over_float_rms"],
    }


def summarize(values: list[float], seed: int) -> dict:
    return bootstrap_mean_ci(
        values, seed=seed, n_resamples=BOOTSTRAP_RESAMPLES, level=0.95,
    )


def main() -> None:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    x_train, y_train, x_test, y_test = load_mnist()
    ckpt = np.load(CKPT)
    params = (
        ckpt["W1"].astype(np.float64), ckpt["b1"].astype(np.float64),
        ckpt["W2"].astype(np.float64), ckpt["b2"].astype(np.float64),
    )
    W1, b1, W2, b2 = params
    v02 = json.loads(V02_RESULT.read_text(encoding="utf-8"))
    ranges = v02["calibrated_ranges"]
    base1 = layer_configs(ranges, 1)
    base2 = layer_configs(ranges, 2)
    h1_float = np.maximum(x_test.astype(np.float64) @ W1 + b1, 0.0)
    logits_float = h1_float @ W2 + b2
    acc_float = float((logits_float.argmax(axis=1) == y_test).mean())

    # Deterministic quantisation-only baseline (D2D=0, all stochastic terms off).
    base_out = infer_mlp_fixed_instance(
        x_test, params, base1, base2, program_seed=1, noise_seed=2,
    )
    baseline_metrics = metric_record(base_out, h1_float, logits_float, y_test, acc_float)

    rows: list[dict] = []
    start_all = time.time()
    for cond_index, (cid, group, fields) in enumerate(CONDITIONS):
        for rep in range(N_REPLICATES):
            # Use the same instance/noise seed across conditions per replicate.
            program_seed = PROGRAM_SEED_BASE + rep * 1000
            noise_seed = NOISE_SEED_BASE + rep * 1000
            started = time.time()
            out = infer_mlp_fixed_instance(
                x_test, params, replace(base1, **fields), replace(base2, **fields),
                program_seed=program_seed, noise_seed=noise_seed,
            )
            m = metric_record(out, h1_float, logits_float, y_test, acc_float)
            row = {
                "condition": cid,
                "group": group,
                "replicate": rep,
                "program_seed": program_seed,
                "noise_seed": noise_seed,
                **{k: fields.get(k, 0.0) for k in ALL_FIELDS},
                **m,
                "seconds": time.time() - started,
            }
            rows.append(row)
            print(
                f"{cid:20s} rep {rep:02d} acc={m['accuracy']:.4f} "
                f"dQ={m['delta_Q_pp']:+.3f}pp flips={m['flips']} "
                f"L2p99={m['layer2_p99_abs']:.3f} ({time.time()-started:.1f}s)",
                flush=True,
            )
        print("finished", cid, f"elapsed {time.time()-start_all:.0f}s", flush=True)

    fieldnames = list(rows[0].keys())
    with REPLICATES_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    metric_keys = ["accuracy", "delta_Q_pp", "logit_rmse_vs_float", "flips",
                   "layer1_p99_abs", "layer1_p99_over_rms",
                   "layer2_p99_abs", "layer2_p99_over_rms"]
    paired_extra_keys = ["extra_delta_Q_pp", "delta_flips",
                         "delta_layer1_p99_abs", "delta_layer1_p99_over_rms",
                         "delta_layer2_p99_abs", "delta_layer2_p99_over_rms"]

    summaries: dict = {}
    flat_rows: list[dict] = []
    for cond_index, (cid, group, fields) in enumerate(CONDITIONS):
        subset = [r for r in rows if r["condition"] == cid]
        metric_summaries: dict[str, dict] = {}
        for key in metric_keys:
            metric_summaries[key] = summarize([r[key] for r in subset],
                                              BOOTSTRAP_SEED + cond_index * 100 + metric_keys.index(key))
        # Paired deltas vs the deterministic quant-only baseline.
        delta_fields = {
            "extra_delta_Q_pp": [r["delta_Q_pp"] for r in subset],
            "delta_flips": [r["flips"] - baseline_metrics["flips"] for r in subset],
            "delta_layer1_p99_abs": [r["layer1_p99_abs"] - baseline_metrics["layer1_p99_abs"] for r in subset],
            "delta_layer1_p99_over_rms": [r["layer1_p99_over_rms"] - baseline_metrics["layer1_p99_over_rms"] for r in subset],
            "delta_layer2_p99_abs": [r["layer2_p99_abs"] - baseline_metrics["layer2_p99_abs"] for r in subset],
            "delta_layer2_p99_over_rms": [r["layer2_p99_over_rms"] - baseline_metrics["layer2_p99_over_rms"] for r in subset],
        }
        delta_summaries = {
            key: summarize(vals, BOOTSTRAP_SEED + cond_index * 100 + 50 + i)
            for i, (key, vals) in enumerate(delta_fields.items())
        }
        dq_values = [r["delta_Q_pp"] for r in subset]
        summaries[cid] = {
            "group": group,
            "fields": fields,
            "n_replicates": N_REPLICATES,
            "metrics": metric_summaries,
            "paired_deltas_vs_quant_only": delta_summaries,
            "delta_Q_sign_counts": {
                "negative_accuracy_gain": sum(v < 0 for v in dq_values),
                "zero": sum(v == 0 for v in dq_values),
                "positive_degradation": sum(v > 0 for v in dq_values),
            },
        }
        # compact CSV row: one row per condition, columns metric_<stat>
        flat = {"condition": cid, "group": group, "n": N_REPLICATES}
        for key, summ in metric_summaries.items():
            for stat in ("mean", "ci_low", "ci_high", "sd", "min", "max"):
                flat[f"{key}_{stat}"] = summ[stat]
        for key, summ in delta_summaries.items():
            flat[f"{key}_mean"] = summ["mean"]
            flat[f"{key}_ci_low"] = summ["ci_low"]
            flat[f"{key}_ci_high"] = summ["ci_high"]
        flat_rows.append(flat)

    with SUMMARY_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(flat_rows[0].keys()))
        writer.writeheader()
        writer.writerows(flat_rows)

    summary = {
        "warning": (
            "POST-FREEZE v0.3 simulated experimental evidence. MNIST accuracy is on the "
            "real test split; energy is not involved in this table. CIs describe variation "
            "across simulated array/noise instances, conditional on this fixed trained model "
            "and fixed 10,000-image test set."
        ),
        "status": "v0.3 paired multi-seed / multi-array-instance replication",
        "design": {
            "n_replicates": N_REPLICATES,
            "conditions": [
                {"id": cid, "group": group, "fields": fields}
                for cid, group, fields in CONDITIONS
            ],
            "quant_only_baseline_point_metrics": baseline_metrics,
            "program_seed_rule": f"program_seed = {PROGRAM_SEED_BASE} + 1000*replicate",
            "noise_seed_rule": f"noise_seed = {NOISE_SEED_BASE} + 1000*replicate",
            "same_seed_across_conditions": True,
            "d2d_semantics": (
                "D2D drawn once per layer per replicate and fixed for all 10,000 test "
                "images: each replicate is one programmed-array instance."
            ),
            "noise_semantics": (
                "C2C/read noise drawn inside crossbar_gemv per input pass from one "
                "streaming Generator per layer per replicate. Drift is reset to read_index=0 "
                "at each 250-image chunk (v0.2 ablation convention)."
            ),
            "bootstrap": {
                "method": "percentile bootstrap of the mean across 10 independent replicates",
                "resamples": BOOTSTRAP_RESAMPLES,
                "seed": BOOTSTRAP_SEED,
                "level": 0.95,
            },
            "delta_Q_sign": "accuracy_float - accuracy_condition, positive = degradation",
            "p99": "0.99 quantile across 10,000 test samples x that layer's units",
        },
        "conditions": summaries,
        "files": {
            "replicates_csv": str(REPLICATES_CSV.relative_to(ROOT)),
            "summary_csv": str(SUMMARY_CSV.relative_to(ROOT)),
        },
    }
    SUMMARY_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", SUMMARY_JSON.relative_to(ROOT))
    print("wrote", SUMMARY_CSV.relative_to(ROOT))
    print("wrote", REPLICATES_CSV.relative_to(ROOT))


if __name__ == "__main__":
    main()
