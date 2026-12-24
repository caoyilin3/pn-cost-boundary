"""Post-freeze MNIST error-source ablation for PN-02.

All primary conditions start from the frozen v0.2 8-bit pipeline (8-bit digital
input/weight/output plus 8-bit DAC/ADC) and add only the named perturbation(s).
"only D2D/C2C" therefore means "relative to the 8-bit quantization base, enable
only D2D/C2C among the stochastic/nonlinear extensions". A separate high-
precision-port condition isolates DAC/ADC quantization for quality only.

Outputs:
  results/mnist_ablation_results.json
  results/mnist_ablation_conditions.csv
"""

from __future__ import annotations

import csv
import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from pnmodel.crossbar import run_gemv

from .run_mnist_mlp import (
    CKPT,
    RESULT as V02_RESULT,
    calibrate,
    energy_for_batch,
    load_mnist,
)

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
OUT_JSON = RESULTS / "mnist_ablation_results.json"
OUT_CSV = RESULTS / "mnist_ablation_conditions.csv"

# These values are intentionally the v0.2 "strong" noise settings for D2D, C2C,
# read noise and I-V nonlinearity. Drift was 0 in v0.2; this post-freeze
# ablation declares 2e-4 per sequential read pass (linear decay) and reports it
# as a separate, explicitly synthetic strength.
D2D = 0.008
C2C = 0.008
READ = 0.0005
IV = 0.03
DRIFT = 0.0002


def make_conditions() -> list[dict]:
    all_fields = {
        "d2d_rel_sigma": D2D,
        "c2c_rel_sigma": C2C,
        "read_noise_rel_std": READ,
        "iv_nonlinearity": IV,
        "drift_per_read": DRIFT,
    }
    return [
        {"id": "quant_only", "label": "8-bit 量化基座（无随机/非线性）", "group": "main_base",
         "fields": {}},
        {"id": "d2d_c2c", "label": "只加 D2D + C2C", "group": "main_group",
         "fields": {"d2d_rel_sigma": D2D, "c2c_rel_sigma": C2C}},
        {"id": "read_nl_drift", "label": "只加读出噪声 + 非线性 + 漂移", "group": "main_group",
         "fields": {"read_noise_rel_std": READ, "iv_nonlinearity": IV,
                    "drift_per_read": DRIFT}},
        {"id": "all", "label": "五类非理想性全部同开", "group": "main_group",
         "fields": dict(all_fields)},
        {"id": "d2d_only", "label": "仅 D2D", "group": "component",
         "fields": {"d2d_rel_sigma": D2D}},
        {"id": "c2c_only", "label": "仅 C2C", "group": "component",
         "fields": {"c2c_rel_sigma": C2C}},
        {"id": "read_noise_only", "label": "仅读出噪声", "group": "component",
         "fields": {"read_noise_rel_std": READ}},
        {"id": "iv_nonlinearity_only", "label": "仅 I–V 非线性", "group": "component",
         "fields": {"iv_nonlinearity": IV}},
        {"id": "drift_only", "label": "仅漂移", "group": "component",
         "fields": {"drift_per_read": DRIFT}},
    ]


def relative_error_stats(candidate: np.ndarray, reference: np.ndarray) -> dict:
    diff = np.abs(candidate - reference)
    p99 = float(np.quantile(diff, 0.99))
    rms_ref = float(np.sqrt(np.mean(reference.astype(np.float64) ** 2)))
    return {
        "p99_abs": p99,
        "p99_abs_over_float_rms": p99 / rms_ref if rms_ref else 0.0,
        "rmse": float(np.sqrt(np.mean((candidate - reference.astype(np.float64)) ** 2))),
        "max_abs": float(np.max(diff)),
        "float_rms": rms_ref,
    }


def evaluate_pipeline(x: np.ndarray, y_true: np.ndarray, params, cfg1, cfg2) -> dict:
    """Run the analog MLP and return layer outputs and task metrics."""
    W1, b1, W2, b2 = params
    hidden_parts = []
    logits_parts = []
    for start in range(0, x.shape[0], 250):
        stop = min(start + 250, x.shape[0])
        xb = x[start:stop].astype(np.float64)
        r1 = run_gemv(W1, xb, cfg1, seed=10000 + start)
        h1 = np.maximum(r1.y_analog + b1, 0.0)
        r2 = run_gemv(W2, h1, cfg2, seed=10000 + start + 1)
        logits = r2.y_analog + b2
        hidden_parts.append(h1)
        logits_parts.append(logits)
    return {
        "hidden": np.concatenate(hidden_parts),
        "logits": np.concatenate(logits_parts),
    }


def metrics_against_float(outputs: dict, h1_float: np.ndarray, logits_float: np.ndarray,
                          y_true: np.ndarray, acc_float: float) -> dict:
    acc = float((outputs["logits"].argmax(axis=1) == y_true).mean())
    delta = acc_float - acc
    return {
        "accuracy": acc,
        "delta_Q": delta,
        "delta_Q_percentage_points": delta * 100.0,
        "logit_rmse_vs_float": float(
            np.sqrt(np.mean((outputs["logits"] - logits_float) ** 2))
        ),
        "prediction_disagreements_vs_float": int(
            (outputs["logits"].argmax(axis=1) != logits_float.argmax(axis=1)).sum()
        ),
        "layer1_hidden": relative_error_stats(outputs["hidden"], h1_float),
        "layer2_logits": relative_error_stats(outputs["logits"], logits_float),
    }


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    x_train, y_train, x_test, y_test = load_mnist()
    ckpt = np.load(CKPT)
    params = (
        ckpt["W1"].astype(np.float64),
        ckpt["b1"].astype(np.float64),
        ckpt["W2"].astype(np.float64),
        ckpt["b2"].astype(np.float64),
    )
    W1, b1, W2, b2 = params
    # Use the frozen v0.2 calibration ranges and verify they are reproducible.
    v02 = json.loads(V02_RESULT.read_text(encoding="utf-8"))
    ranges_from_v02 = v02["calibrated_ranges"]
    recomputed_ranges = calibrate(params, x_train[:2000])
    for key, value in ranges_from_v02.items():
        if isinstance(value, (int, float)) and abs(float(recomputed_ranges[key]) - float(value)) > 1e-8:
            raise AssertionError(f"v0.2 calibration mismatch for {key}")
    # Import here to avoid a circular top-level dependency on the constants above.
    from .run_mnist_mlp import layer_configs

    base1 = layer_configs(ranges_from_v02, 1)
    base2 = layer_configs(ranges_from_v02, 2)
    h1_float = np.maximum(x_test.astype(np.float64) @ W1 + b1, 0.0)
    logits_float = h1_float @ W2 + b2
    y_true = y_test
    acc_float = float((logits_float.argmax(axis=1) == y_true).mean())

    conditions = make_conditions()
    results: list[dict] = []
    for cond in conditions:
        cfg1 = replace(base1, **cond["fields"])
        cfg2 = replace(base2, **cond["fields"])
        outputs = evaluate_pipeline(x_test, y_true, params, cfg1, cfg2)
        metrics = metrics_against_float(outputs, h1_float, logits_float, y_true, acc_float)
        e_analog, e_digital, budget = energy_for_batch(
            x_test[:100].astype(np.float64), params,
            cfg1, cfg2, base1, base2, seed=123,
        )
        item = {
            "id": cond["id"],
            "label": cond["label"],
            "group": cond["group"],
            "fields": cond["fields"],
            "metrics": metrics,
            "energy_batch100_pj": {
                "analog_total": e_analog.e_total,
                "digital_total": e_digital.e_total,
                "ratio_analog_over_digital": e_analog.e_total / e_digital.e_total,
                "chi_C": budget.ratio,
                "analog_components": {
                    "act": e_analog.e_act, "move": e_analog.e_move,
                    "conv": e_analog.e_conv, "wr": e_analog.e_write,
                    "oh": e_analog.e_oh, "setup_amortized": e_analog.e_setup_amortized,
                },
            },
        }
        results.append(item)
        m = metrics
        print(
            f"{cond['id']:20s} acc={m['accuracy']:.4f} "
            f"dQ={m['delta_Q_percentage_points']:+.4f}pp "
            f"L1P99={m['layer1_hidden']['p99_abs']:.5f} "
            f"L2P99={m['layer2_logits']['p99_abs']:.5f} "
            f"Eratio={item['energy_batch100_pj']['ratio_analog_over_digital']:.4f}",
            flush=True,
        )

    # Check that toggling stochastic/nonlinear switches leaves v0.2 energy intact.
    energy_totals = [r["energy_batch100_pj"]["analog_total"] for r in results if r["group"] != "component"]
    if max(energy_totals) - min(energy_totals) > 1e-6:
        raise AssertionError("energy should not depend on non-ideality switches in this model")

    # High-precision-port isolation: only 8-bit DAC/ADC quantization remains.
    hp1 = replace(base1, input_bits=24, weight_bits=24, output_bits=24)
    hp2 = replace(base2, input_bits=24, weight_bits=24, output_bits=24)
    hp_outputs = evaluate_pipeline(x_test, y_true, params, hp1, hp2)
    hp_metrics = metrics_against_float(hp_outputs, h1_float, logits_float, y_true, acc_float)
    hp_e_analog, hp_e_digital, hp_budget = energy_for_batch(
        x_test[:100].astype(np.float64), params, hp1, hp2, hp1, hp2, seed=123
    )
    supplemental = {
        "id": "dac_adc_only_hp",
        "label": "只留 DAC/ADC 8-bit（数字输入/权重/输出 24-bit，无随机项）",
        "group": "quality_isolation_high_precision_ports",
        "note": "Changes port precision, so its energy is not the v0.2 1.95x architecture.",
        "fields": {"input_bits": 24, "weight_bits": 24, "output_bits": 24,
                   "dac_bits": 8, "adc_bits": 8},
        "metrics": hp_metrics,
        "energy_batch100_pj": {
            "analog_total": hp_e_analog.e_total,
            "digital_total": hp_e_digital.e_total,
            "ratio_analog_over_digital": hp_e_analog.e_total / hp_e_digital.e_total,
            "chi_C": hp_budget.ratio,
        },
    }

    # Exact arithmetic attribution of the frozen v0.2 MNIST energy ratio.
    nominal = next(r for r in results if r["id"] == "quant_only")
    ao = nominal["energy_batch100_pj"]["analog_components"]
    # Use the stored frozen v0.2 component values for the digital side and setup.
    do = v02["energy_digital_components_per_batch_pj"]
    a_total = v02["energy_analog_per_batch_pj"]
    d_total = v02["energy_digital_per_batch_pj"]
    if abs(nominal["energy_batch100_pj"]["analog_total"] - a_total) > 1e-3:
        raise AssertionError("ablation base analog energy does not match frozen v0.2")
    if abs(nominal["energy_batch100_pj"]["digital_total"] - d_total) > 1e-3:
        raise AssertionError("ablation digital baseline energy does not match frozen v0.2")
    delta_total = a_total - d_total
    # Build the difference term by term with explicit sign.
    d_act = ao["act"] - do["act"]
    d_move = ao["move"] - do["move"]
    d_conv = ao["conv"] - do["conv"]
    d_wr = ao["wr"] - do["write"]
    d_oh = ao["oh"] - do["oh"]
    d_setup = ao["setup_amortized"] - do["setup_amortized"]
    # Setup amortised in the v0.2 JSON is rounded to a float; use exact sums.
    if abs((d_act + d_move + d_conv + d_wr + d_oh + d_setup) - delta_total) > 1e-3:
        raise AssertionError("term-wise attribution did not sum to total difference")
    energy_attribution = {
        "source": "results/mnist_mlp_results.json (frozen v0.2), batch=100, R=1000, static inference",
        "analog_total_pj": a_total,
        "digital_total_pj": d_total,
        "ratio_analog_over_digital": a_total / d_total,
        "delta_total_pj": delta_total,
        "delta_terms_pj": {
            "conversion_plus": d_conv,
            "act_saving": -d_act,
            "move_saving": -d_move,
            "write_difference": d_wr,
            "oh_difference": d_oh,
            "setup_amortized_difference": d_setup,
        },
        "analog_components_pj": ao,
        "conversion_share_of_analog": ao["conv"] / a_total,
        "reading": (
            "E_conv adds +4,862,600 pJ; lower E_act and E_mov save 927,183.2 and 812,242.944 pJ; "
            "setup adds 73.175 pJ; net extra is 3,123,247.031 pJ, giving ratio 1.953... "
            "Toggling D2D/C2C/read noise/nonlinearity/drift changes no energy term in v0.2."
        ),
    }

    out = {
        "warning": (
            "POST-FREEZE ABLATION, NOT PART OF THE FROZEN v0.2 BUNDLE. Task accuracy "
            "is measured on the actual MNIST test split; all energy is the S1 synthetic scenario."
        ),
        "status": "post-freeze addendum, 2026-12-21",
        "provenance": "synthetic:PN-S1-illustrative-v0.1",
        "reference": {
            "accuracy_float": acc_float,
            "model": "784-64-10 ReLU MLP; biases kept in float",
            "dataset": "MNIST 60k train / 10k test; centered to [-1,1]",
            "checkpoint": str(CKPT.relative_to(ROOT)),
            "v02_calibrated_ranges": ranges_from_v02,
            "v02_nominal_accuracy": v02["accuracy_analog_8bit"],
            "v02_nominal_logit_rmse": v02["analog_8bit_vs_float"]["logit_rmse_vs_float"],
        },
        "ablation_design": {
            "base": "v0.2 8-bit path (input/weight/DAC/ADC/output all 8-bit), no stochastic or nonlinear terms",
            "increment_rule": "Every main condition adds only the named fields to that base.",
            "strong_noise_values": {
                "d2d_rel_sigma": D2D, "c2c_rel_sigma": C2C,
                "read_noise_rel_std": READ, "iv_nonlinearity": IV,
                "drift_per_read": DRIFT,
            },
            "drift_semantics": (
                "In crossbar_gemv, each pass b in a 250-sample chunk uses conductance multiplier "
                "max(0, 1 - drift_per_read * (read_index + b)); run_gemv starts read_index=0 for "
                "each chunk, so drift resets at chunk boundaries. D2D is fixed within a run_gemv "
                "call but resampled for each chunk because the seed is 10000+chunk_start. This "
                "mirrors v0.2 prediction convention; it is not a calibrated retention model."
            ),
            "seed_convention": {
                "layer1": "run_gemv seed = 10000 + chunk_start (chunk_start=0,250,...,9750)",
                "layer2": "run_gemv seed = 10000 + chunk_start + 1",
                "energy_batch": "first 100 test images, energy_for_batch seed=123 (layer1), 124 (layer2)",
                "training": "seed=42, 10 epochs, all as in v0.2 checkpoint",
            },
            "p99_definition": (
                "P99 of elementwise absolute error against the float64 reference layer activation "
                "(layer1 = post-ReLU hidden, layer2 = logits including bias), over all 10000 test "
                "samples x units; numpy.quantile(...,0.99), linear interpolation. Normalized P99 "
                "divides by float64 RMS of the same layer output."
            ),
            "delta_Q_definition": "accuracy_float - accuracy_condition; positive means degradation.",
        },
        "conditions": results,
        "energy_check": {
            "all_main_analog_totals_pj": energy_totals,
            "max_minus_min_pj": max(energy_totals) - min(energy_totals),
            "conclusion": "Energy is invariant to all non-ideality switches in v0.2; 1.95x is not from them.",
        },
        "energy_attribution": energy_attribution,
        "supplemental_conditions": [supplemental],
        "files": {
            "conditions_csv": str(OUT_CSV.relative_to(ROOT)),
        },
    }
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    # Flat CSV for convenient tables.
    flat_rows = []
    for item in results + [supplemental]:
        m = item["metrics"]
        e = item["energy_batch100_pj"]
        flat_rows.append({
            "id": item["id"],
            "label": item["label"],
            "group": item["group"],
            "d2d_rel_sigma": item.get("fields", {}).get("d2d_rel_sigma", 0.0),
            "c2c_rel_sigma": item.get("fields", {}).get("c2c_rel_sigma", 0.0),
            "read_noise_rel_std": item.get("fields", {}).get("read_noise_rel_std", 0.0),
            "iv_nonlinearity": item.get("fields", {}).get("iv_nonlinearity", 0.0),
            "drift_per_read": item.get("fields", {}).get("drift_per_read", 0.0),
            "accuracy": m["accuracy"],
            "delta_Q": m["delta_Q"],
            "delta_Q_percentage_points": m["delta_Q_percentage_points"],
            "logit_rmse_vs_float": m["logit_rmse_vs_float"],
            "prediction_disagreements_vs_float": m["prediction_disagreements_vs_float"],
            "layer1_p99_abs": m["layer1_hidden"]["p99_abs"],
            "layer1_p99_abs_over_float_rms": m["layer1_hidden"]["p99_abs_over_float_rms"],
            "layer2_p99_abs": m["layer2_logits"]["p99_abs"],
            "layer2_p99_abs_over_float_rms": m["layer2_logits"]["p99_abs_over_float_rms"],
            "analog_total_pj_batch100": e["analog_total"],
            "digital_total_pj_batch100": e["digital_total"],
            "ratio_analog_over_digital": e["ratio_analog_over_digital"],
            "chi_C": e.get("chi_C"),
        })
    fieldnames = list(flat_rows[0].keys())
    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(flat_rows)
    print("wrote", OUT_JSON.relative_to(ROOT))
    print("wrote", OUT_CSV.relative_to(ROOT))
    print("energy ratio", energy_attribution["ratio_analog_over_digital"])
    print("energy invariance", energy_attribution["delta_total_pj"])


if __name__ == "__main__":
    main()
