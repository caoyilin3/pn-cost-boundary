from __future__ import annotations

import csv
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
FROZEN = RESULTS / "frozen-v0.2"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class FrozenV02ArtifactTests(unittest.TestCase):
    def test_snapshot_manifest_hashes_and_scope(self) -> None:
        manifest = json.loads((FROZEN / "MANIFEST.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["release"], "v0.2")
        self.assertEqual(manifest["status"], "frozen")
        self.assertEqual(
            sha256(FROZEN / "README.md"),
            manifest["frozen_document"]["snapshot_sha256"],
        )
        for item in manifest["artifacts"]:
            snapshot = FROZEN / item["snapshot_path"]
            self.assertTrue(snapshot.is_file(), item["snapshot_path"])
            self.assertEqual(snapshot.stat().st_size, item["bytes"])
            self.assertEqual(sha256(snapshot), item["sha256"])
        # The frozen documentation must not absorb the post-freeze ablation.
        frozen_readme = (FROZEN / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("## 7. 冻结后追加", frozen_readme)
        self.assertNotIn("mnist_ablation_results.json", frozen_readme)
        snapshot_paths = {item["original_path"] for item in manifest["artifacts"]}
        self.assertFalse(any("ablation" in path for path in snapshot_paths))

    def test_window_decomposition_is_closed_and_wr_is_zero(self) -> None:
        with (RESULTS / "window_decomposition.csv").open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 18)
        for row in rows:
            shares = sum(
                float(row[f"share_analog_{name}"])
                for name in ("act", "move", "conv", "wr", "oh", "setup_amortized")
            )
            self.assertAlmostEqual(shares, 1.0, places=9)
            self.assertEqual(float(row["E_analog_write_pj"]), 0.0)
        summary = json.loads(
            (RESULTS / "window_mechanism_summary.json").read_text(encoding="utf-8")
        )
        self.assertEqual(summary["provenance"], "synthetic:PN-S1-illustrative-v0.1")


class PostFreezeAblationArtifactTests(unittest.TestCase):
    def test_main_conditions_have_identical_energy(self) -> None:
        data = json.loads((RESULTS / "mnist_ablation_results.json").read_text(encoding="utf-8"))
        self.assertIn("POST-FREEZE", data["warning"])
        totals = [
            c["energy_batch100_pj"]["analog_total"]
            for c in data["conditions"]
            if c["group"] in ("main_base", "main_group")
        ]
        self.assertEqual(len(totals), 4)
        self.assertEqual(max(totals) - min(totals), 0.0)
        self.assertAlmostEqual(data["energy_attribution"]["ratio_analog_over_digital"],
                               1.9532978478111227, places=10)
        attr = data["energy_attribution"]["delta_terms_pj"]
        reconstructed = (
            attr["conversion_plus"] - attr["act_saving"] - attr["move_saving"]
            + attr["write_difference"] + attr["oh_difference"]
            + attr["setup_amortized_difference"]
        )
        self.assertAlmostEqual(reconstructed, data["energy_attribution"]["delta_total_pj"],
                               places=5)

    def test_ablation_has_p99_and_delta_q_for_every_condition(self) -> None:
        data = json.loads((RESULTS / "mnist_ablation_results.json").read_text(encoding="utf-8"))
        for item in data["conditions"] + data["supplemental_conditions"]:
            metrics = item["metrics"]
            self.assertIn("delta_Q_percentage_points", metrics)
            self.assertIn("p99_abs", metrics["layer1_hidden"])
            self.assertIn("p99_abs_over_float_rms", metrics["layer1_hidden"])
            self.assertIn("p99_abs", metrics["layer2_logits"])
            self.assertIn("p99_abs_over_float_rms", metrics["layer2_logits"])


class ResultFigureLabelContractTests(unittest.TestCase):
    def test_result_figure_generators_keep_synthetic_label(self) -> None:
        generators = {
            "make_gemv_figures.py": "SYNTHETIC",
            "make_window_figure.py": "SYNTHETIC",
            "make_mnist_ablation_figure.py": "SYNTHETIC",
        }
        for filename, token in generators.items():
            source = (ROOT / "experiments" / filename).read_text(encoding="utf-8")
            self.assertIn(token, source, filename)
            self.assertIn("非实测" if filename != "make_gemv_figures.py" else "不是芯片实测",
                          source, filename)
        for name in (
            "PN-E1-精度与转换预算边界.png",
            "PN-E2-稀疏性与阵列利用率.png",
            "PN-E3-v0.2-阵列规模窗口机制.png",
            "PN-E4-MNIST消融与误差归因.png",
        ):
            self.assertTrue((ROOT / "figures" / name).is_file(), name)


if __name__ == "__main__":
    unittest.main()
