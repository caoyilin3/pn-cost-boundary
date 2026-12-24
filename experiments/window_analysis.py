"""Build the frozen-v0.2 window-movement decomposition from the existing grid.

This script reads results/gemv_grid_sweep.csv and writes:
  results/window_decomposition.csv
  results/window_mechanism_summary.json

It does not rerun the simulator and does not alter the v0.2 result tables.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
SOURCE = RESULTS / "gemv_grid_sweep.csv"
OUT_CSV = RESULTS / "window_decomposition.csv"
OUT_JSON = RESULTS / "window_mechanism_summary.json"

SHAPES = ["128x32", "256x64", "512x128"]
PLOT_BITS = [8, 9, 11, 10, 12, 13]  # sorted below; kept as a set-like list
ANALOG_TERMS = {
    "act": "E_analog_act_pj",
    "move": "E_analog_move_pj",
    "conv": "E_analog_conv_pj",
    "wr": "E_analog_write_pj",
    "oh": "E_analog_oh_pj",
    "setup_amortized": "E_analog_setup_amortized_pj",
}
DIGITAL_TERMS = {
    "act": "E_digital_act_pj",
    "move": "E_digital_move_pj",
    "conv": "E_digital_conv_pj",
    "wr": "E_digital_write_pj",
    "oh": "E_digital_oh_pj",
    "setup_amortized": "E_digital_setup_amortized_pj",
}


def load_rows() -> list[dict]:
    with SOURCE.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def build_decomposition(rows: list[dict]) -> tuple[list[dict], dict]:
    selected = sorted(
        [r for r in rows if r["shape"] in SHAPES and int(r["dac_bits"]) in set(PLOT_BITS)],
        key=lambda r: (SHAPES.index(r["shape"]), int(r["dac_bits"])),
    )
    out: list[dict] = []
    for r in selected:
        a_total = float(r["E_analog_total_pj"])
        d_total = float(r["E_digital_total_pj"])
        record = {
            "shape": r["shape"],
            "logical_rows": int(r["logical_rows"]),
            "logical_cols": int(r["logical_cols"]),
            "dac_bits": int(r["dac_bits"]),
            "adc_bits": int(r["adc_bits"]),
            "digital_bits": int(r["digital_bits"]),
            "R": int(r["R"]),
            "seed": int(r["seed"]),
            "analog_relative_l2_error": float(r["analog_relative_l2_error"]),
            "quality_pass": r["quality_pass"] == "True",
            "net_win": r["net_win"] == "True",
            "both_gates": r["both_gates"] == "True",
            "E_analog_total_pj": a_total,
            "E_digital_total_pj": d_total,
            "conversion_headroom_pj": float(r["conversion_headroom_pj"]),
            "chi_C": float(r["chi_C"]) if r["chi_C"] not in ("", "None") else None,
            "dac_conversion_events": int(float(r["dac_conversion_events"])),
            "adc_conversion_events": int(float(r["adc_conversion_events"])),
            "dac_active_instance_visits": int(float(r["dac_active_instance_visits"])),
            "adc_active_instance_visits": int(float(r["adc_active_instance_visits"])),
            "weight_read_bits_per_eval": int(r["logical_rows"]) * int(r["logical_cols"])
            * int(r["digital_bits"]),
        }
        for name, column in ANALOG_TERMS.items():
            value = float(r[column])
            record[column] = value
            record[f"share_analog_{name}"] = value / a_total if a_total else 0.0
        for name, column in DIGITAL_TERMS.items():
            value = float(r[column])
            record[column] = value
            record[f"share_digital_{name}"] = value / d_total if d_total else 0.0
        if abs(sum(record[f"share_analog_{n}"] for n in ANALOG_TERMS) - 1.0) > 1e-9:
            raise AssertionError("analog shares do not sum to 1")
        if abs(sum(record[f"share_digital_{n}"] for n in DIGITAL_TERMS) - 1.0) > 1e-9:
            raise AssertionError("digital shares do not sum to 1")
        out.append(record)

    mechanism_rows: list[dict] = []
    for shape in SHAPES:
        r = next(x for x in out if x["shape"] == shape and x["dac_bits"] == 10)
        mechanism_rows.append({
            "shape": shape,
            "K": r["logical_rows"],
            "N": r["logical_cols"],
            "dac_bits": r["dac_bits"],
            "adc_bits": r["adc_bits"],
            "weight_read_bits_per_eval": r["weight_read_bits_per_eval"],
            "conversion_events": r["dac_conversion_events"] + r["adc_conversion_events"],
            "E_digital_total_pj": r["E_digital_total_pj"],
            "E_conv_analog_pj": r["E_analog_conv_pj"],
            "conversion_headroom_pj": r["conversion_headroom_pj"],
            "chi_C": r["chi_C"],
            "conversion_share": r["share_analog_conv"],
            "both_gates": r["both_gates"],
            "quality_pass": r["quality_pass"],
            "net_win": r["net_win"],
        })

    def ratios(previous: dict, current: dict) -> dict:
        return {
            "weight_read_bits_x": current["weight_read_bits_per_eval"] / previous["weight_read_bits_per_eval"],
            "conversion_events_x": current["conversion_events"] / previous["conversion_events"],
            "E_digital_total_x": current["E_digital_total_pj"] / previous["E_digital_total_pj"],
            "E_conv_x": current["E_conv_analog_pj"] / previous["E_conv_analog_pj"],
            "headroom_x": current["conversion_headroom_pj"] / previous["conversion_headroom_pj"],
            "chi_C_x": current["chi_C"] / previous["chi_C"],
        }

    boundary_by_shape = {}
    for shape in SHAPES:
        grid_rows = [r for r in rows if r["shape"] == shape]
        grid_rows.sort(key=lambda r: int(r["dac_bits"]))
        boundary_by_shape[shape] = {
            "quality_pass_bits": [int(r["dac_bits"]) for r in grid_rows if r["quality_pass"] == "True"],
            "net_win_bits": [int(r["dac_bits"]) for r in grid_rows if r["net_win"] == "True"],
            "both_gates_bits": [int(r["dac_bits"]) for r in grid_rows if r["both_gates"] == "True"],
        }

    summary = {
        "warning": (
            "SYNTHETIC S1 ILLUSTRATION ONLY. Derived from frozen v0.2 results; "
            "not a measurement and not a universal scaling law."
        ),
        "source": "results/gemv_grid_sweep.csv",
        "provenance": "synthetic:PN-S1-illustrative-v0.1",
        "evidence_tier": "descriptive arithmetic on v0.2 synthetic simulation output",
        "plot_bits": sorted(PLOT_BITS),
        "selected_shapes": SHAPES,
        "mechanism_at_10bit": mechanism_rows,
        "ratios_for_doubling_both_dimensions": {
            f"{mechanism_rows[i-1]['shape']} -> {mechanism_rows[i]['shape']}": ratios(mechanism_rows[i-1], mechanism_rows[i])
            for i in range(1, len(mechanism_rows))
        },
        "boundaries_by_shape": boundary_by_shape,
        "reading": (
            "At fixed 10-bit converters, doubling K and N raises baseline weight-read bits about 4x "
            "and headroom about 4x, while converter events and E_conv rise about 2x. Chi_C therefore "
            "halves and the energy upper boundary moves one bit wider. Quality lower boundary is the "
            "same 10 bits for these three shapes. E_wr is zero because every run is static inference "
            "with refresh_fraction_per_eval=0."
        ),
    }
    return out, summary


def main() -> None:
    rows = load_rows()
    decomposition, summary = build_decomposition(rows)
    fieldnames: list[str] = []
    for row in decomposition:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)
    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in decomposition:
            writer.writerow(row)
    OUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT_CSV.relative_to(ROOT), f"({len(decomposition)} rows)")
    print("wrote", OUT_JSON.relative_to(ROOT))
    for row in summary["mechanism_at_10bit"]:
        print(row["shape"], "chi", row["chi_C"], "conv share", round(row["conversion_share"], 4))


if __name__ == "__main__":
    main()
