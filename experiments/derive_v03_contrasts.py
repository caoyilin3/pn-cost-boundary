"""Paired contrasts from the v0.3 repeated-MNIST replicates.

Writes results/v0.3/paired_ci_contrasts.json. Uses the same percentile-bootstrap
across the 10 paired replicate seeds as the main summary.
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

from pnmodel.stats import bootstrap_mean_ci

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / "results" / "v0.3" / "paired_ci_replicates.csv"
OUT = ROOT / "results" / "v0.3" / "paired_ci_contrasts.json"


def main():
    with CSV.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    by_condition = defaultdict(dict)
    for row in rows:
        by_condition[row["condition"]][int(row["replicate"])] = row
    reps = sorted(by_condition["d2d_c2c"])
    contrasts = {}
    for left, right in [("all", "read_nl_drift"), ("d2d_c2c", "d2d_only"),
                        ("d2d_c2c", "c2c_only")]:
        entry = {}
        for key in ("delta_Q_pp", "flips", "layer2_p99_abs", "logit_rmse_vs_float"):
            diffs = [float(by_condition[left][r][key]) - float(by_condition[right][r][key])
                     for r in reps]
            entry[key] = bootstrap_mean_ci(
                diffs, seed=20261222 + len(contrasts) * 10 + len(entry),
                n_resamples=20000, level=0.95,
            )
        contrasts[f"{left}_minus_{right}"] = {
            "n_pairs": len(reps),
            "metrics": entry,
        }
    OUT.write_text(json.dumps({
        "note": "Post-hoc paired contrasts on the same 10 replicates; bootstrap CI across replicates.",
        "pairs": contrasts,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
