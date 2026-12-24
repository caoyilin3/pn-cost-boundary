"""Small MNIST MLP inference validation for PN-02.

This is a task-quality validation, not an MNIST leaderboard entry. The model is
784-64-10 ReLU with float biases kept in the digital domain; linear layers use
the synthetic S1 energy scenario and 8-bit simulated converters.

Run with the NumPy-enabled runtime:

    <runtime python> -m experiments.run_mnist_mlp
    <runtime python> -m experiments.run_mnist_mlp --retrain

The script downloads the canonical MNIST IDX files into data/mnist if absent.
"""

from __future__ import annotations

import argparse
import gzip
import json
import math
import shutil
import time
import urllib.request
from dataclasses import replace
from pathlib import Path

import numpy as np

from pnmodel.accounting import combine_energy_ledgers, conversion_budget
from pnmodel.crossbar import run_gemv

from .scenario import S1_ENERGY, make_config

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "mnist"
RESULTS = ROOT / "results"
CKPT = RESULTS / "mnist_mlp_checkpoint.npz"
HISTORY = RESULTS / "mnist_training_history.json"
RESULT = RESULTS / "mnist_mlp_results.json"

BASE_URL = "https://storage.googleapis.com/cvdf-datasets/mnist/"
FILES = {
    "train_images": "train-images-idx3-ubyte.gz",
    "train_labels": "train-labels-idx1-ubyte.gz",
    "test_images": "t10k-images-idx3-ubyte.gz",
    "test_labels": "t10k-labels-idx1-ubyte.gz",
}
EXPECTED_SIZES = {
    "train-images-idx3-ubyte.gz": 9_912_422,
    "train-labels-idx1-ubyte.gz": 28_881,
    "t10k-images-idx3-ubyte.gz": 1_648_877,
    "t10k-labels-idx1-ubyte.gz": 4_542,
}


def download(name: str) -> Path:
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / name
    expected_size = EXPECTED_SIZES[name]
    if path.exists() and path.stat().st_size == expected_size:
        return path
    # The canonical mirror is occasionally flaky on this Windows host. Use
    # sequential HTTP Range chunks with retries and cache each chunk, so a
    # failed run can resume rather than discard a 10 MB download.
    url = BASE_URL + name
    chunk_size = 262_144
    n_chunks = math.ceil(expected_size / chunk_size)
    parts = DATA / f"_{name.replace('.', '_')}_parts"
    parts.mkdir(exist_ok=True)
    print(f"downloading {url} ({expected_size} bytes, {n_chunks} range chunks)",
          flush=True)
    started = time.monotonic()
    for i in range(n_chunks):
        start = i * chunk_size
        end = min(expected_size - 1, start + chunk_size - 1)
        wanted = end - start + 1
        part = parts / f"{i:03d}.part"
        if part.exists() and part.stat().st_size == wanted:
            continue
        last_error = None
        for attempt in range(6):
            try:
                request = urllib.request.Request(
                    url,
                    headers={
                        "User-Agent": "pnmodel-mnist/0.2",
                        "Range": f"bytes={start}-{end}",
                        "Accept-Encoding": "identity",
                    },
                )
                with urllib.request.urlopen(request, timeout=20) as response:
                    payload = response.read()
                if len(payload) != wanted:
                    raise IOError(f"range returned {len(payload)} bytes, expected {wanted}")
                part.write_bytes(payload)
                break
            except Exception as exc:  # network/TLS flake; retry this chunk only
                last_error = exc
                time.sleep(0.7 + 0.5 * attempt)
        else:
            raise RuntimeError(f"download failed for {name} chunk {i}: {last_error}")
        if i % 8 == 0 or i == n_chunks - 1:
            print(f"  chunk {i + 1}/{n_chunks} ({time.monotonic() - started:.0f}s)",
                  flush=True)
    with path.open("wb") as handle:
        for i in range(n_chunks):
            handle.write((parts / f"{i:03d}.part").read_bytes())
    if path.stat().st_size != expected_size:
        raise IOError(f"size mismatch after download: {path}")
    shutil.rmtree(parts, ignore_errors=True)
    return path


def load_images(path: Path) -> np.ndarray:
    with gzip.open(path, "rb") as handle:
        magic = int.from_bytes(handle.read(4), "big")
        count = int.from_bytes(handle.read(4), "big")
        rows = int.from_bytes(handle.read(4), "big")
        cols = int.from_bytes(handle.read(4), "big")
        buffer = handle.read()
    if magic != 2051 or rows != 28 or cols != 28:
        raise ValueError(f"unexpected IDX image header in {path}")
    images = np.frombuffer(buffer, dtype=np.uint8, count=count * rows * cols)
    return images.reshape(count, rows * cols)


def load_labels(path: Path) -> np.ndarray:
    with gzip.open(path, "rb") as handle:
        magic = int.from_bytes(handle.read(4), "big")
        count = int.from_bytes(handle.read(4), "big")
        buffer = handle.read()
    if magic != 2049 or len(buffer) != count:
        raise ValueError(f"unexpected IDX label header in {path}")
    return np.frombuffer(buffer, dtype=np.uint8, count=count).astype(np.int64)


def load_mnist():
    paths = {key: download(name) for key, name in FILES.items()}
    x_train = load_images(paths["train_images"]).astype(np.float32) / 127.5 - 1.0
    y_train = load_labels(paths["train_labels"])
    x_test = load_images(paths["test_images"]).astype(np.float32) / 127.5 - 1.0
    y_test = load_labels(paths["test_labels"])
    return x_train, y_train, x_test, y_test


def train_mlp(
    x_train: np.ndarray,
    y_train: np.ndarray,
    x_test: np.ndarray,
    y_test: np.ndarray,
    *,
    hidden: int = 64,
    epochs: int = 10,
    batch_size: int = 128,
    learning_rate: float = 1e-3,
    seed: int = 42,
):
    rng = np.random.default_rng(seed)
    n, d = x_train.shape
    W1 = (rng.normal(0.0, np.sqrt(2.0 / d), size=(d, hidden))).astype(np.float32)
    b1 = np.zeros(hidden, dtype=np.float32)
    W2 = (rng.normal(0.0, np.sqrt(2.0 / hidden), size=(hidden, 10))).astype(np.float32)
    b2 = np.zeros(10, dtype=np.float32)
    params = [W1, b1, W2, b2]
    moments = [np.zeros_like(p) for p in params]
    velocities = [np.zeros_like(p) for p in params]
    beta1, beta2, eps = 0.9, 0.999, 1e-8
    step = 0
    history = []
    for epoch in range(epochs):
        perm = rng.permutation(n)
        losses = []
        for start in range(0, n, batch_size):
            idx = perm[start:start + batch_size]
            xb = x_train[idx].astype(np.float64)
            yb = y_train[idx]
            m = xb.shape[0]
            z1 = xb @ W1 + b1
            a1 = np.maximum(z1, 0.0)
            logits = a1 @ W2 + b2
            logits -= logits.max(axis=1, keepdims=True)
            probs = np.exp(logits)
            probs /= probs.sum(axis=1, keepdims=True)
            loss = float(-np.log(probs[np.arange(m), yb] + 1e-12).mean())
            losses.append(loss)

            dlogits = probs.copy()
            dlogits[np.arange(m), yb] -= 1.0
            dlogits /= m
            dW2 = a1.T @ dlogits
            db2 = dlogits.sum(axis=0)
            da1 = dlogits @ W2.T
            dz1 = da1 * (z1 > 0.0)
            dW1 = xb.T @ dz1
            db1 = dz1.sum(axis=0)
            grads = [dW1, db1, dW2, db2]
            step += 1
            for i, (param, grad) in enumerate(zip(params, grads)):
                moments[i] = beta1 * moments[i] + (1 - beta1) * grad
                velocities[i] = beta2 * velocities[i] + (1 - beta2) * (grad * grad)
                mhat = moments[i] / (1 - beta1 ** step)
                vhat = velocities[i] / (1 - beta2 ** step)
                param -= learning_rate * mhat / (np.sqrt(vhat) + eps)
        # Cheap epoch diagnostics on a 2000-image subset keep training fast.
        test_subset = x_test[:2000].astype(np.float64)
        logits = np.maximum(test_subset @ W1 + b1, 0.0) @ W2 + b2
        acc = float((logits.argmax(axis=1) == y_test[:2000]).mean())
        history.append({"epoch": epoch + 1, "train_loss": float(np.mean(losses)),
                        "test2000_accuracy": acc})
        print(f"epoch {epoch + 1:02d}/{epochs}: loss={np.mean(losses):.4f} test2000={acc:.4f}",
              flush=True)
    return (W1.astype(np.float64), b1.astype(np.float64),
            W2.astype(np.float64), b2.astype(np.float64)), history


def train_or_load(x_train, y_train, x_test, y_test, retrain: bool):
    if CKPT.exists() and not retrain:
        data = np.load(CKPT)
        params = (data["W1"].astype(np.float64), data["b1"].astype(np.float64),
                  data["W2"].astype(np.float64), data["b2"].astype(np.float64))
        history = json.loads(HISTORY.read_text(encoding="utf-8")) if HISTORY.exists() else []
        print(f"loaded {CKPT.name}", flush=True)
        return params, history
    started = time.time()
    params, history = train_mlp(x_train, y_train, x_test, y_test)
    RESULTS.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(CKPT, W1=params[0], b1=params[1], W2=params[2], b2=params[3])
    HISTORY.write_text(json.dumps({"hidden": 64, "epochs": 10, "batch_size": 128,
                                   "seed": 42, "seconds": time.time() - started,
                                   "history": history}, indent=2), encoding="utf-8")
    print(f"training took {time.time() - started:.1f}s; wrote {CKPT.name}", flush=True)
    return params, history


def float_forward(x, params):
    W1, b1, W2, b2 = params
    return np.maximum(x.astype(np.float64) @ W1 + b1, 0.0), None


def calibrate(params, x_cal: np.ndarray) -> dict:
    W1, b1, W2, b2 = params
    pre1 = x_cal.astype(np.float64) @ W1
    a1 = np.maximum(pre1 + b1, 0.0)
    pre2 = a1 @ W2
    # Quantile-based ranges are deployment-calibration choices. Keep the exact
    # numbers in the result so a reader can disagree with the choice.
    q = 0.9999
    ranges = {
        "input_range_1": 1.0,
        "weight_range_1": float(np.max(np.abs(W1))),
        "adc_range_1": float(np.quantile(np.abs(pre1), q) * 1.05),
        "input_range_2": float(np.quantile(a1, q) * 1.05),
        "weight_range_2": float(np.max(np.abs(W2))),
        "adc_range_2": float(np.quantile(np.abs(pre2), q) * 1.05),
        "calibration_samples": int(x_cal.shape[0]),
        "calibration_quantile": q,
        "calibration_margin": 1.05,
    }
    if ranges["adc_range_1"] <= 0 or ranges["input_range_2"] <= 0 or ranges["adc_range_2"] <= 0:
        raise ValueError("calibration produced a non-positive range")
    return ranges


def layer_configs(ranges: dict, layer: int, *, noise: bool = False, R: int = 1000):
    if layer == 1:
        kwargs = dict(rows=784, cols=64, dac_bits=8, adc_bits=8, digital_bits=8,
                      output_bits=8, R=R, input_range=ranges["input_range_1"],
                      weight_range=ranges["weight_range_1"],
                      adc_range=ranges["adc_range_1"], output_range=ranges["adc_range_1"])
    else:
        kwargs = dict(rows=64, cols=10, dac_bits=8, adc_bits=8, digital_bits=8,
                      output_bits=8, R=R, input_range=ranges["input_range_2"],
                      weight_range=ranges["weight_range_2"],
                      adc_range=ranges["adc_range_2"], output_range=ranges["adc_range_2"])
    if noise:
        kwargs.update(d2d_rel_sigma=0.002, c2c_rel_sigma=0.002,
                      read_noise_rel_std=0.0001, iv_nonlinearity=0.005)
    return make_config(**kwargs)


def predict_mlp(x: np.ndarray, params, cfg1, cfg2, *, mode: str,
                chunk: int = 250, seed_base: int = 10000, return_logits: bool = False):
    """mode is 'analog' or 'digital' (the explicit-movement digital pipeline)."""
    W1, b1, W2, b2 = params
    preds = []
    logits_out = []
    for start in range(0, x.shape[0], chunk):
        stop = min(start + chunk, x.shape[0])
        xb = x[start:stop].astype(np.float64)
        r1 = run_gemv(W1, xb, cfg1, seed=seed_base + start)
        y1 = r1.y_analog if mode == "analog" else r1.y_digital
        h1 = np.maximum(y1 + b1, 0.0)
        r2 = run_gemv(W2, h1, cfg2, seed=seed_base + start + 1)
        logits = (r2.y_analog if mode == "analog" else r2.y_digital) + b2
        preds.append(logits.argmax(axis=1))
        logits_out.append(logits)
    if return_logits:
        return np.concatenate(preds), np.concatenate(logits_out)
    return np.concatenate(preds)


def error_summary(logits: np.ndarray, logits_float: np.ndarray, y_true: np.ndarray) -> dict:
    return {
        "accuracy": float((logits.argmax(axis=1) == y_true).mean()),
        "logit_rmse_vs_float": float(np.sqrt(np.mean((logits - logits_float) ** 2))),
        "prediction_disagreements_vs_float": int(
            (logits.argmax(axis=1) != logits_float.argmax(axis=1)).sum()
        ),
    }


def energy_for_batch(x_batch: np.ndarray, params, cfg1_analog, cfg2_analog,
                     cfg1_digital, cfg2_digital, seed: int = 123):
    W1, b1, W2, b2 = params
    # Candidate analog pipeline.
    a1 = run_gemv(W1, x_batch, cfg1_analog, seed=seed)
    h1a = np.maximum(a1.y_analog + b1, 0.0)
    a2 = run_gemv(W2, h1a, cfg2_analog, seed=seed + 1)
    e_analog = combine_energy_ledgers([a1.analog_energy, a2.analog_energy])
    # Explicit-movement digital pipeline with its own activations.
    d1 = run_gemv(W1, x_batch, cfg1_digital, seed=seed)
    h1d = np.maximum(d1.y_digital + b1, 0.0)
    d2 = run_gemv(W2, h1d, cfg2_digital, seed=seed + 1)
    e_digital = combine_energy_ledgers([d1.digital_energy, d2.digital_energy])
    budget = conversion_budget(e_digital, e_analog)
    return e_analog, e_digital, budget


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--retrain", action="store_true")
    args = parser.parse_args()
    RESULTS.mkdir(parents=True, exist_ok=True)

    x_train, y_train, x_test, y_test = load_mnist()
    params, history = train_or_load(x_train, y_train, x_test, y_test, args.retrain)
    W1, b1, W2, b2 = params

    logits_float = np.maximum(x_test.astype(np.float64) @ W1 + b1, 0.0) @ W2 + b2
    acc_float = float((logits_float.argmax(axis=1) == y_test).mean())

    ranges = calibrate(params, x_train[:2000])
    cfg1 = layer_configs(ranges, 1)
    cfg2 = layer_configs(ranges, 2)
    # Mild and strong perturbations use the same deterministic seeds.
    mild_noise = dict(d2d_rel_sigma=0.002, c2c_rel_sigma=0.002,
                      read_noise_rel_std=0.0001, iv_nonlinearity=0.005)
    strong_noise = dict(d2d_rel_sigma=0.008, c2c_rel_sigma=0.008,
                        read_noise_rel_std=0.0005, iv_nonlinearity=0.03)
    cfg1_noise = layer_configs(ranges, 1, noise=True)
    cfg2_noise = layer_configs(ranges, 2, noise=True)
    cfg1_noise_strong = replace(cfg1_noise, **strong_noise)
    cfg2_noise_strong = replace(cfg2_noise, **strong_noise)
    print("ranges:", json.dumps(ranges), flush=True)

    started = time.time()
    pred_d, logits_d = predict_mlp(x_test, params, cfg1, cfg2, mode="digital",
                                   return_logits=True)
    digital_summary = error_summary(logits_d, logits_float, y_test)
    acc_digital = digital_summary["accuracy"]
    print(f"digital pipeline accuracy {acc_digital:.4f} in {time.time()-started:.1f}s", flush=True)
    started = time.time()
    pred_a, logits_a = predict_mlp(x_test, params, cfg1, cfg2, mode="analog",
                                   return_logits=True)
    analog_summary = error_summary(logits_a, logits_float, y_test)
    acc_analog = analog_summary["accuracy"]
    print(f"analog pipeline accuracy {acc_analog:.4f} in {time.time()-started:.1f}s", flush=True)
    started = time.time()
    _, logits_n = predict_mlp(x_test, params, cfg1_noise, cfg2_noise, mode="analog",
                              return_logits=True)
    mild_summary = error_summary(logits_n, logits_float, y_test)
    print(f"analog + mild noise accuracy {mild_summary['accuracy']:.4f} in {time.time()-started:.1f}s",
          flush=True)
    started = time.time()
    _, logits_ns = predict_mlp(x_test, params, cfg1_noise_strong, cfg2_noise_strong,
                               mode="analog", return_logits=True)
    strong_summary = error_summary(logits_ns, logits_float, y_test)
    print(f"analog + strong noise accuracy {strong_summary['accuracy']:.4f} in {time.time()-started:.1f}s",
          flush=True)

    # Energy sample: one batch of 100 test images. R=1000 amortises one-time
    # programming over 1000 such batches; report both per-batch and per-sample.
    batch_size = 100
    x_batch = x_test[:batch_size].astype(np.float64)
    e_a, e_d, budget = energy_for_batch(x_batch, params, cfg1, cfg2, cfg1, cfg2)
    e_an, _, _ = energy_for_batch(x_batch, params, cfg1_noise, cfg2_noise, cfg1, cfg2)

    result = {
        "warning": "Synthetic energy scenario S1; not measured hardware. Task-quality validation only.",
        "dataset": "MNIST IDX (60k train / 10k test)",
        "model": "784-64-10 ReLU MLP; float biases kept in digital domain",
        "hidden_units": 64,
        "epochs": 10,
        "seed": 42,
        "training_history": history,
        "accuracy_float": acc_float,
        "accuracy_digital_pipeline": acc_digital,
        "accuracy_analog_8bit": acc_analog,
        "digital_pipeline_vs_float": digital_summary,
        "analog_8bit_vs_float": analog_summary,
        "analog_mild_noise_vs_float": mild_summary,
        "analog_strong_noise_vs_float": strong_summary,
        "accuracy_drop_float_to_analog": acc_float - acc_analog,
        "accuracy_drop_digital_to_analog": acc_digital - acc_analog,
        "calibrated_ranges": ranges,
        "energy_batch_size": batch_size,
        "energy_R": cfg1.write_schedule.R,
        "energy_analog_per_batch_pj": e_a.e_total,
        "energy_digital_per_batch_pj": e_d.e_total,
        "energy_analog_per_sample_pj": e_a.e_total / batch_size,
        "energy_digital_per_sample_pj": e_d.e_total / batch_size,
        "conversion_headroom_per_batch_pj": budget.headroom,
        "chi_C": budget.ratio,
        "net_win": budget.passes,
        "energy_analog_noisy_per_batch_pj": e_an.e_total,
        "energy_analog_components_per_batch_pj": {
            "act": e_a.e_act, "move": e_a.e_move, "conv": e_a.e_conv,
            "write": e_a.e_write, "oh": e_a.e_oh, "setup_amortized": e_a.e_setup_amortized,
        },
        "energy_digital_components_per_batch_pj": {
            "act": e_d.e_act, "move": e_d.e_move, "conv": e_d.e_conv,
            "write": e_d.e_write, "oh": e_d.e_oh, "setup_amortized": e_d.e_setup_amortized,
        },
        "noise_settings": {
            "mild": mild_noise,
            "strong": strong_noise,
            "energy_note": "Noise changes numerical quality, not E_conv in this v0.2 model.",
        },
        "energy_provenance": S1_ENERGY.provenance,
    }
    RESULT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: result[k] for k in (
        "accuracy_float", "accuracy_digital_pipeline", "accuracy_analog_8bit",
        "chi_C", "net_win", "energy_analog_per_sample_pj", "energy_digital_per_sample_pj",
    )}, ensure_ascii=False, indent=2))
    print(json.dumps({
        "mild_noise": mild_summary,
        "strong_noise": strong_summary,
    }, ensure_ascii=False, indent=2))
    print("wrote", RESULT)


if __name__ == "__main__":
    main()
