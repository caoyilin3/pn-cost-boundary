"""v0.3 P3 cost arm: writes, refresh and drift actually enter the ledger.

Two controlled-GEMV experiments:
  A. Sequential-read drift + block refresh. A refresh every P reads is charged
     as refresh_fraction_per_eval=1/P in the write schedule. Drift uses the
     same linear read-decay as crossbar_gemv (drift_per_read=2e-4).
  B. Write-policy ledger cases: static vs online-per-batch/sample, full/partial
     updates, verification+retry on/off, explicit setup amortisation over R=1000.

Energy is S1 synthetic. No SGD/training accuracy is claimed.
"""

from __future__ import annotations

import csv
import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from pnmodel.crossbar import (
    WriteSchedule,
    crossbar_gemv,
    run_gemv,
    weights_to_conductance,
)

from .scenario import make_config

ROOT = Path(__file__).resolve().parents[1]
OUTDIR = ROOT / "results" / "v0.3"
OUT_JSON = OUTDIR / "p3_results.json"
REFRESH_CSV = OUTDIR / "p3_refresh_points.csv"
WRITE_CSV = OUTDIR / "p3_write_policies.csv"

K, N = 256, 64
SEED = 8610
DRIFT_PER_READ = 0.0002
R = 1000
REFRESH_PERIODS = [1, 5, 10, 20, 50, 100, 200, 500, 1000, None]
B_WRITE = 32


def base_config_with_schedule(schedule: WriteSchedule, b: int | None = None):
    # make_config's B is set by the input batch passed to run_gemv; schedule
    # freshness and bit widths are explicit here.
    return make_config(
        K, N, dac_bits=10, adc_bits=10, input_bits=12, weight_bits=12,
        output_bits=16, write_schedule=schedule,
    )


def main() -> None:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    W = rng.uniform(-1.0, 1.0, size=(K, N))
    x_one = rng.uniform(-1.0, 1.0, size=(1, K))
    y_ref = x_one @ W

    base_no_drift = base_config_with_schedule(
        WriteSchedule(mode="static_inference", R=R, initial_program=True,
                      include_verify_retry=True, refresh_fraction_per_eval=0.0)
    )
    G = weights_to_conductance(W, base_no_drift)

    refresh_rows: list[dict] = []
    for period in REFRESH_PERIODS:
        fraction = 0.0 if period is None else 1.0 / period
        cfg = replace(base_no_drift,
                      drift_per_read=DRIFT_PER_READ,
                      write_schedule=WriteSchedule(
                          mode="static_inference", R=R, initial_program=True,
                          include_verify_retry=True,
                          refresh_fraction_per_eval=fraction))
        errors = []
        for t in range(R):
            read_index = t if period is None else (t % period)
            y = crossbar_gemv(x_one, G, cfg,
                               rng=np.random.default_rng(SEED + 1000 + t),
                               read_index=read_index)
            errors.append(float(np.linalg.norm(y - y_ref) / np.linalg.norm(y_ref)))
        # Energy per single-vector evaluation at this refresh duty cycle.
        e = run_gemv(W, x_one, cfg, seed=SEED + 7)
        refresh_rows.append({
            "refresh_period_reads": period if period is not None else "none",
            "refresh_fraction_per_eval": fraction,
            "R_reads": R,
            "drift_per_read": DRIFT_PER_READ,
            "mean_relative_l2": float(np.mean(errors)),
            "max_relative_l2": float(np.max(errors)),
            "last_relative_l2": float(errors[-1]),
            "quality_pass_mean_1pct": bool(np.mean(errors) <= 0.01),
            "quality_pass_max_1pct": bool(np.max(errors) <= 0.01),
            "E_act_pj": e.analog_energy.e_act,
            "E_mov_pj": e.analog_energy.e_move,
            "E_conv_pj": e.analog_energy.e_conv,
            "E_wr_pj": e.analog_energy.e_write,
            "E_oh_pj": e.analog_energy.e_oh,
            "E_setup_amortized_pj": e.analog_energy.e_setup_amortized,
            "E_total_pj": e.analog_energy.e_total,
            "E_wr_share": e.analog_energy.e_write / e.analog_energy.e_total,
            "event_wr_total_pj": e.analog_events.totals()["wr"],
            "event_setup_total_pj": e.analog_events.totals()["setup"],
        })
        print("refresh", period, "maxerr", f"{np.max(errors):.4f}",
              "Ewr", f"{e.analog_energy.e_write:.1f}", flush=True)

    # Write-policy ledger cases at B=32 (per-batch energy; R=1000 repeats).
    X32 = np.tile(x_one, (B_WRITE, 1))
    write_specs = [
        ("static_verify", "static R=1000，验证/重试开", WriteSchedule(
            mode="static_inference", R=R, initial_program=True,
            include_verify_retry=True, refresh_fraction_per_eval=0.0)),
        ("static_noverify", "static R=1000，验证/重试关", WriteSchedule(
            mode="static_inference", R=R, initial_program=True,
            include_verify_retry=False, refresh_fraction_per_eval=0.0)),
        ("static_refresh_10", "static，每10次评估整阵刷新", WriteSchedule(
            mode="static_inference", R=R, initial_program=True,
            include_verify_retry=True, refresh_fraction_per_eval=0.1)),
        ("online_batch_u1", "每 batch 全量更新1次，验证开", WriteSchedule(
            mode="online_per_batch", R=R, weights_per_update=K * N,
            updates_per_batch=1, updates_per_sample=1, initial_program=True,
            include_verify_retry=True, refresh_fraction_per_eval=0.0)),
        ("online_batch_u10", "每 batch 全量更新10次，验证开", WriteSchedule(
            mode="online_per_batch", R=R, weights_per_update=K * N,
            updates_per_batch=10, updates_per_sample=1, initial_program=True,
            include_verify_retry=True, refresh_fraction_per_eval=0.0)),
        ("online_batch_u1_noverify", "每 batch 全量更新1次，验证关", WriteSchedule(
            mode="online_per_batch", R=R, weights_per_update=K * N,
            updates_per_batch=1, updates_per_sample=1, initial_program=True,
            include_verify_retry=False, refresh_fraction_per_eval=0.0)),
        ("online_sample_u1", "每样本全量更新1次（B=32），验证开", WriteSchedule(
            mode="online_per_sample", R=R, weights_per_update=K * N,
            updates_per_sample=1, updates_per_batch=1, initial_program=True,
            include_verify_retry=True, refresh_fraction_per_eval=0.0)),
        ("online_sample_u1_noverify", "每样本全量更新1次（B=32），验证关", WriteSchedule(
            mode="online_per_sample", R=R, weights_per_update=K * N,
            updates_per_sample=1, updates_per_batch=1, initial_program=True,
            include_verify_retry=False, refresh_fraction_per_eval=0.0)),
        ("online_batch_u1_nofirst", "每 batch 全量更新1次，无首次编程", WriteSchedule(
            mode="online_per_batch", R=R, weights_per_update=K * N,
            updates_per_batch=1, updates_per_sample=1, initial_program=False,
            include_verify_retry=True, refresh_fraction_per_eval=0.0)),
    ]
    write_rows: list[dict] = []
    for pid, label, sched in write_specs:
        cfg = base_config_with_schedule(sched)
        res = run_gemv(W, X32, cfg, seed=SEED + 19)
        a = res.analog_energy
        totals = res.analog_events.totals()
        if abs(totals["wr"] - a.e_write) > 1e-6 or abs(totals["setup"] - a.e_setup) > 1e-6:
            raise AssertionError(f"event ledger does not reproduce write/setup totals for {pid}")
        write_rows.append({
            "policy": pid,
            "label": label,
            "mode": sched.mode,
            "R": sched.R,
            "B": B_WRITE,
            "weights_per_update": sched.weights_per_update,
            "updates_per_sample": sched.updates_per_sample,
            "updates_per_batch": sched.updates_per_batch,
            "initial_program": sched.initial_program,
            "include_verify_retry": sched.include_verify_retry,
            "refresh_fraction_per_eval": sched.refresh_fraction_per_eval,
            "E_act_pj": a.e_act,
            "E_mov_pj": a.e_move,
            "E_conv_pj": a.e_conv,
            "E_wr_pj": a.e_write,
            "E_oh_pj": a.e_oh,
            "E_setup_amortized_pj": a.e_setup_amortized,
            "E_total_pj": a.e_total,
            "E_wr_share": a.e_write / a.e_total,
            "E_digital_total_pj": res.digital_energy.e_total,
            "E_analog_over_digital": a.e_total / res.digital_energy.e_total,
            "event_wr_equals_ledger": True,
            "event_setup_equals_ledger": True,
        })
        print(pid, "Ewr", round(a.e_write, 1), "share", round(a.e_write/a.e_total, 3),
              "total", round(a.e_total, 1), flush=True)

    with REFRESH_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(refresh_rows[0]))
        writer.writeheader()
        writer.writerows(refresh_rows)
    with WRITE_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(write_rows[0]))
        writer.writeheader()
        writer.writerows(write_rows)

    out = {
        "warning": (
            "v0.3 P3 cost arm, S1 synthetic; no measured chip, no SGD training accuracy. "
            "The online-update rows are write-policy ledger scenarios, not trained networks."
        ),
        "provenance": "synthetic:PN-S1-illustrative-v0.1",
        "design": {
            "K": K, "N": N, "input_bits": 12, "weight_bits": 12, "output_bits": 16,
            "dac_bits": 10, "adc_bits": 10,
            "data_seed": SEED, "R": R,
            "drift_per_read": DRIFT_PER_READ,
            "write_attempts": 1.2,
            "B_write_ledger": B_WRITE,
            "refresh_semantics": (
                "Block refresh every P sequential single-vector reads; per-eval energy uses "
                "refresh_fraction_per_eval=1/P. Between refreshes, pass t uses "
                "read_index=t mod P in crossbar_gemv, so conductance multiplier is "
                "1 - drift_per_read*(read_index). P=none means no refresh and t=0..R-1."
            ),
            "write_policy_semantics": (
                "E_wr is computed by the frozen v0.2 write schedule and verified against "
                "the EventLedger 'wr' category. Initial program is charged to E_setup and "
                "amortised by R; verify/retry toggles the per-weight cost 1.44 -> 1.00 pJ. "
                "No optimizer, no weight updates in the accuracy sense."
            ),
        },
        "refresh_points": refresh_rows,
        "write_policies": write_rows,
        "files": {
            "refresh_csv": str(REFRESH_CSV.relative_to(ROOT)),
            "write_policies_csv": str(WRITE_CSV.relative_to(ROOT)),
        },
    }
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT_JSON.relative_to(ROOT))


if __name__ == "__main__":
    main()
