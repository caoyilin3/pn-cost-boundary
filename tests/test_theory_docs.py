from __future__ import annotations

import unittest
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TheoryDocumentContractTests(unittest.TestCase):
    def setUp(self) -> None:
        self.theory = (ROOT / "02-四条理论支柱.md").read_text(encoding="utf-8")

    def test_pillar2_uses_sum_of_reference_energies(self) -> None:
        self.assertIn("e_{\\mathrm{DAC}}^{\\mathrm{ref}}+e_{\\mathrm{ADC}}^{\\mathrm{ref}}", self.theory)
        # The unqualified single-reference shorthand that was frozen in v0.3
        # must not appear as the main coefficient in the live revision.
        self.assertNotIn("\\frac{2\\,e_{\\mathrm{ref}}\\,2^{\\,b-b_{\\mathrm{ref}}}}", self.theory)
        self.assertIn("不默认 DAC 与 ADC 的参考能量相等", self.theory)

    def test_pillar3_has_explicit_lemma_assumption_counterexample(self) -> None:
        for required in ("引理 3.1", "假设 A3.1", "引理 3.2", "假设 A3.2", "反例条件"):
            self.assertIn(required, self.theory)
        self.assertIn("若实验中的 C2C 在同一实例的重复窗口内相关或固定", self.theory)
        self.assertIn("对独立零均值随机读出噪声，期望上不能消除", self.theory)

    def test_t3_boundary_is_not_promoted_to_chip_claim(self) -> None:
        self.assertIn("不能反推任何真实工艺阈值", self.theory)
        self.assertIn("DAC、模拟单元、转换器实例、写入验证与非理想性数值仍是 S1", self.theory)

    def test_freeze_discipline_requires_v04_for_code_or_data_changes(self) -> None:
        workflow = (ROOT / "WORKFLOW.md").read_text(encoding="utf-8")
        self.assertIn("任何代码/数据/实验改动都开新版本", workflow)
        self.assertIn("v0.4", workflow)
        self.assertIn("--check-live", workflow)
        self.assertIn("保留冻结副本原样、不改文档哈希、不重写 Git 历史", workflow)
        errata = (ROOT / "ERRATA-v0.3.md").read_text(encoding="utf-8")
        self.assertIn("仅文档符号", errata)
        self.assertIn("不改变 v0.3 的代码、数据、图、测试或任何数值结果", errata)

    def test_live_readmes_use_environment_neutral_python_commands(self) -> None:
        for rel in ("README.md", "results/README.md", "results/v0.3/README.md"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertIn("在装有 NumPy/Pillow 的 Python 环境中运行以下命令", text, rel)
            self.assertNotIn("DSH", text, rel)
            self.assertNotIn("dsh-runtimes", text, rel)
            self.assertIn("pip install -r requirements.txt", text, rel)

    def test_formal_paper_skeleton_order_and_specific_related_work(self) -> None:
        headings = re.findall(r"^## §(\d+) ([^\n]+)$", self.theory, flags=re.MULTILINE)
        self.assertEqual([n for n, _ in headings], ["1", "2", "3", "4", "5", "6", "7", "8"])
        expected = ["问题与对象", "定义与闭合账本", "结构门", "规模—位宽标度",
                    "误差源—动作—代价", "统计与可证伪口径", "与现有工作的差异", "局限与 v0.4 计划"]
        for (_, title), prefix in zip(headings, expected):
            self.assertIn(prefix, title)
        self.assertIn("v0.4 目前没有开启", self.theory)
        self.assertIn("公开参数 sensitivity", self.theory)
        refs = self.theory.split("## 参考文献", 1)[1]
        for source in ("Shafiee", "Chi, P.", "Chen, P.-Y.", "Read, J.", "Houshmand",
                       "Fan, Z.", "Chowdhury", "Horowitz", "Chan, C.-H.", "Williams, S.",
                       "Sze, V.", "Bouthillier", "Guo, C.", "Efron", "Sebastian", "Barroso"):
            self.assertIn(source, refs, source)


if __name__ == "__main__":
    unittest.main()
