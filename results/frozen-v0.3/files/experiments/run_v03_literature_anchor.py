"""v0.3 partial public-parameter anchor (sensitivity, not a calibrated chip).

Replaces two S1 energy coefficients with public order-of-magnitude numbers:
  * host DRAM access: Horowitz ISSCC 2014, 1.3 nJ per 64-bit access (low end),
    i.e. 1.3e3/64 = 20.3125 pJ/bit;
  * ADC: Chan et al., VLSIC 2012, 3.8 mW at 1 GS/s, 8 bit -> 3.8 pJ/sample.
DAC, analog cell and all other coefficients remain S1 synthetic costs. This is a
partial energy anchor; it does not calibrate device noise, retention or circuits.
"""

from __future__ import annotations

import csv
import json
from dataclasses import replace
from pathlib import Path

from .scenario import S1_ENERGY, make_config
from pnmodel.crossbar import run_gemv

ROOT = Path(__file__).resolve().parents[1]
OUTDIR = ROOT / "results" / "v0.3"
OUT_CSV = OUTDIR / "literature_anchor_grid.csv"
OUT_JSON = OUTDIR / "literature_anchor_summary.json"

SHAPES = [(128, 32, 1), (256, 64, 4), (512, 128, 7)]  # shape_index matches v0.2 grid
BITS = [4, 6, 8, 9, 10, 11, 12, 13, 14]
OTHERS = {"e_host_pj_per_bit": 20.3125, "e_adc_pj_at_ref": 3.8}

SCENARIOS = {
    "S1": S1_ENERGY,
    "ADC_public": replace(S1_ENERGY, e_adc_pj_at_ref=3.8),
    "host_public": replace(S1_ENERGY, e_host_pj_per_bit=20.3125),
    "both_public": replace(
        S1_ENERGY, e_host_pj_per_bit=20.3125, e_adc_pj_at_ref=3.8,
    ),
}


def main() -> None:
    OUTDIR.mkdir(parents=True, exist_ok=True)
    import numpy as np

    rows: list[dict] = []
    for shape_index, (K, N, v02_shape_index) in enumerate(SHAPES):
        rng = np.random.default_rng(2026 + v02_shape_index)
        W = rng.uniform(-1.0, 1.0, size=(K, N))
        x = rng.uniform(-1.0, 1.0, size=(1, K))
        for name, energy in SCENARIOS.items():
            for bits in BITS:
                cfg = make_config(K, N, dac_bits=bits, adc_bits=bits, energy=energy)
                run_seed = 7000 + v02_shape_index * 100 + bits
                res = run_gemv(W, x, cfg, seed=run_seed)
                rows.append({
                    "scenario": name,
                    "shape": f"{K}x{N}",
                    "dac_bits": bits,
                    "adc_bits": bits,
                    "energy_provenance": energy.provenance,
                    "e_host_pj_per_bit": energy.e_host_pj_per_bit,
                    "e_adc_pj_at_ref": energy.e_adc_pj_at_ref,
                    "relative_l2_error": res.analog_relative_l2_error,
                    "quality_pass": bool(res.analog_relative_l2_error <= 0.01),
                    "E_analog_total_pj": res.analog_energy.e_total,
                    "E_digital_total_pj": res.digital_energy.e_total,
                    "E_analog_conv_pj": res.analog_energy.e_conv,
                    "E_analog_move_pj": res.analog_energy.e_move,
                    "chi_C": res.conversion_budget.ratio,
                    "net_win": res.conversion_budget.passes,
                    "both_gates": bool(res.analog_relative_l2_error <= 0.01
                                       and res.conversion_budget.passes),
                })
    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    windows: dict = {}
    for name in SCENARIOS:
        windows[name] = {}
        for _, (K, N, _) in enumerate(SHAPES):
            shape = f"{K}x{N}"
            subset = [r for r in rows if r["scenario"] == name and r["shape"] == shape]
            windows[name][shape] = {
                "quality_pass_bits": [r["dac_bits"] for r in subset if r["quality_pass"]],
                "net_win_bits": [r["dac_bits"] for r in subset if r["net_win"]],
                "both_gates_bits": [r["dac_bits"] for r in subset if r["both_gates"]],
                "chi": {str(r["dac_bits"]): r["chi_C"] for r in subset},
            }
    out = {
        "warning": (
            "v0.3 PARTIAL PUBLIC-PARAMETER ENERGY ANCHOR. Only host and ADC energies are "
            "replaced by public order-of-magnitude numbers; DAC, cell, instance, write "
            "and all functional/quality settings remain S1. Not a full calibration; not "
            "a measured chip result."
        ),
        "status": "sensitivity/benchmark-positioning anchor",
        "base_provenance": S1_ENERGY.provenance,
        "public_anchors": {
            "host_pj_per_bit": {
                "value": 20.3125,
                "source": "M. Horowitz, ISSCC 2014, DOI 10.1109/ISSCC.2014.6757323, slide 'Rough Energy Numbers (45nm)': DRAM 1.3-2.6 nJ per 64-bit access; lower bound 1.3 nJ / 64 bit.",
                "note": "Uses the lower bound (most favorable to the conventional baseline among the two quoted ends).",
            },
            "adc_pj_at_ref_8bit": {
                "value": 3.8,
                "source": "C.-H. Chan et al., Symposium on VLSI Circuits 2012, DOI 10.1109/VLSIC.2012.6243802: 8-bit 1 GS/s ADC at 3.8 mW -> 3.8 pJ/sample.",
                "note": "High-speed ADC rather than a CIM-specific low-speed per-column ADC; order-of-magnitude anchor only.",
            },
            "not_anchored": "DAC (S1 20 pJ at 8b), analog cell (S1 0.01 pJ), instance overhead, write/verify, digital MAC; device non-idealities (D2D/C2C/read/nonlinearity) are not calibrated.",
        },
        "design": {
            "shapes": [f"{k}x{n}" for k, n, _ in SHAPES],
            "bits": BITS,
            "other_config": "make_config defaults: input/weight 12 bit, output 16 bit, B=1, R=1000, no noise, per_row DAC/per_column ADC",
            "accuracy": "same W/x and v0.2 run seeds as the S1 grid for the three selected shapes",
            "files": {"grid_csv": str(OUT_CSV.relative_to(ROOT))},
        },
        "windows": windows,
        "interpretation": (
            "Changing only two energy anchors (ADC and host DRAM) changes the both-gates "
            "windows qualitatively relative to S1. The S1 threshold is therefore a "
            "contingent synthetic boundary, not a process limit."
        ),
        "rows": len(rows),
    }
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT_CSV.relative_to(ROOT), len(rows))
    print("wrote", OUT_JSON.relative_to(ROOT))
    for name in SCENARIOS:
        print(name)
        for shape, w in windows[name].items():
            print(" ", shape, "both", w["both_gates_bits"])


if __name__ == "__main__":
    main()
