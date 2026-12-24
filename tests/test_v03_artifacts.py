from __future__ import annotations

import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
V03 = ROOT / "results" / "v0.3"
FIGURES = ROOT / "figures"


class V03ArtifactContractTests(unittest.TestCase):
    def test_paired_summary_ci_contract(self) -> None:
        data = json.loads((V03 / "paired_ci_summary.json").read_text(encoding="utf-8"))
        self.assertEqual(data["design"]["n_replicates"], 10)
        self.assertEqual(len(data["conditions"]), 8)
        self.assertAlmostEqual(
            data["design"]["quant_only_baseline_point_metrics"]["accuracy"], 0.9658
        )
        for cid, info in data["conditions"].items():
            self.assertEqual(info["n_replicates"], 10)
            self.assertEqual(sum(info["delta_Q_sign_counts"].values()), 10)
            for metric in ("delta_Q_pp", "layer2_p99_abs", "flips"):
                summary = info["metrics"][metric]
                self.assertLessEqual(summary["ci_low"], summary["mean"], cid)
                self.assertGreaterEqual(summary["ci_high"], summary["mean"], cid)
                self.assertEqual(summary["n"], 10, cid)

    def test_coupling_headers_are_consistent(self) -> None:
        data = json.loads((V03 / "coupling_results.json").read_text(encoding="utf-8"))
        self.assertEqual(data["design"]["regimes"].keys(),
                         {"quantization", "random_read", "nonlinearity"})
        for point in data["points"]:
            components = (point["E_act_pj"] + point["E_mov_pj"] + point["E_conv_pj"]
                          + point["E_wr_pj"] + point["E_oh_pj"]
                          + point["E_setup_amortized_pj"]
                          + point["calibration_amortized_per_eval_pj"])
            self.assertAlmostEqual(point["E_policy_total_pj"], components)
            self.assertLess(point["relative_l2_error"], 0.2)
            if point["policy"] == "base":
                self.assertEqual(point["repeats"], 1)

    def test_p3_verify_retry_ledger(self) -> None:
        data = json.loads((V03 / "p3_results.json").read_text(encoding="utf-8"))
        by = {p["policy"]: p for p in data["write_policies"]}
        self.assertAlmostEqual(by["static_verify"]["E_wr_pj"], 0.0)
        self.assertAlmostEqual(by["online_batch_u1"]["E_wr_pj"], 23592.96)
        self.assertAlmostEqual(by["online_batch_u1_noverify"]["E_wr_pj"], 16384.0)
        self.assertAlmostEqual(by["online_batch_u1"]["E_setup_amortized_pj"], 23.59296)
        self.assertAlmostEqual(by["online_batch_u1_noverify"]["E_setup_amortized_pj"], 16.384)
        self.assertTrue(all(p["event_wr_equals_ledger"] for p in data["write_policies"]))

    def test_sparsity_and_anchor_files(self) -> None:
        sp = json.loads((V03 / "sparsity_summary.json").read_text(encoding="utf-8"))
        self.assertEqual(sp["rows"], 255)
        self.assertEqual(len(sp["design"]["shapes"]), 3)
        anchor = json.loads((V03 / "literature_anchor_summary.json").read_text(encoding="utf-8"))
        self.assertEqual(set(anchor["windows"]),
                         {"S1", "ADC_public", "host_public", "both_public"})
        self.assertEqual(anchor["windows"]["S1"]["256x64"]["both_gates_bits"], [10, 11])

    def test_v03_result_figures_and_labels_exist(self) -> None:
        figures = [
            FIGURES / "PN-E5-v0.3-多种子配对重复.png",
            FIGURES / "PN-E6-v0.3-噪声能量耦合.png",
            FIGURES / "PN-E7-v0.3-稀疏度形状量程.png",
            FIGURES / "PN-E8-v0.3-写入刷新漂移.png",
        ]
        for path in figures:
            self.assertTrue(path.exists(), path)
            self.assertGreater(path.stat().st_size, 100_000, path)
        for script in ("make_v03_paired_ci_figure.py", "make_v03_coupling_figure.py",
                       "make_v03_sparsity_figure.py", "make_v03_p3_figure.py"):
            source = (ROOT / "experiments" / script).read_text(encoding="utf-8")
            self.assertIn("SYNTHETIC", source, script)

    def test_v03_snapshot_and_live_verify(self) -> None:
        from experiments import freeze_v0_3

        self.assertEqual(freeze_v0_3.verify(include_live=True), [])


if __name__ == "__main__":
    unittest.main()
