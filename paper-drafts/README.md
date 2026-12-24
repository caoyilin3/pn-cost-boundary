# 论文写作工作台（pn-cost-boundary）

本目录是 `theory` 分支的理论论文草稿与写作辅助材料，**不属于 v0.3 冻结快照**。论文中的数值边界、图与数据引用一律回到冻结清单（v0.2/v0.3）；本文档只组织和表述论证。

## 当前稿

- 中文完整工作稿：[pn-cost-boundary-zh-draft-v0.1.md](pn-cost-boundary-zh-draft-v0.1.md)
- 每节断言台账：[CLAIM-LEDGER.md](CLAIM-LEDGER.md)
- 理论骨架（更早的 formal skeleton）：[02-四条理论支柱.md](../02-四条理论支柱.md)

**工作稿状态：** 2026-12-24，v0.1；证据等级 **T2–T3**（S1 合成仿真 + 公共参数部分锚定），**不是 T4 芯片实测**。v0.3 冻结未改动；v0.4 未开启。

## 工作标题

采用**保守硬核型**作为当前工作标题：

- 中文：**《面向存算融合候选的形式化代价边界评估框架：双门、闭合账本与可复现仿真边界》**
- English: **A Formal Cost-Boundary Evaluation Framework for Compute-in-Memory Candidates: Dual Gates, Closed Ledger, and Reproducible Simulation Boundaries**

备选（暂不使用，避免标题先行越级）：

- 《从搬运口号到条件边界：存算融合候选的形式化代价分析》
- From Data-Movement Slogans to Conditional Boundaries: A Formal Cost Analysis for Compute-in-Memory Candidates

**不用** “Post-von Neumann Theory” 作为论文标题；仓库名/工具名可以保留 `pn-cost-boundary`。

## 写作顺序（实际执行）

按建议先写骨架，再写实验，最后写故事线：

1. **§2 对象、边界与定义**：三元组、F0–F3、结构门、闭合账本、收益门、命题 1.1；
2. **§3 转换预算的规模—位宽标度**：A2.1–A2.5、命题 2.1、证明、反例条件；
3. **§4 误差源—动作—代价耦合**：A3.1/A3.2、引理 3.1/3.2、反例条件；
4. **§5 可复现实验与条件边界**：S1、v0.2、MNIST、v0.3、负结果、PN-E3–E8；
5. **§6 统计口径与证据分层**：top-1 不充分、单种子限制、CI、零方差、报告集、T0–T4；
6. **§1 引言**：问题、评估缺口、六条贡献、证据等级；
7. **§7 相关工作**：逐篇具体文献对照；
8. **§8 局限与下一步**、**§9 结论**。

### 动笔前的每节断言表

每节动笔前先查 [CLAIM-LEDGER.md](CLAIM-LEDGER.md) 的对应表：**断言 / 类型 T0–T4 / 依赖文件或数据 / 允许措辞 / 禁止措辞**。该表是写作工作台，不放进投稿正文；任何句子超出对应表格的允许范围，先改句子或换证据等级，不能靠措辞把它升格。

**统一禁止（除非将来真有 T4 证据）：**

- “提出新的后冯·诺依曼架构”；
- “CIM 芯片能效是 X 倍”“某工艺拐点是 Y bit”“模拟计算优于数字”；
- “噪声提高准确率”“校准修复随机噪声”；
- “存算边界和知识代谢已经统一”；
- 把 S1 仿真/部分公共锚定写成芯片实测。

## 投稿/发布策略（尚未执行）

1. **先预印本**：可用 Zenodo 的新 record/新版本，或 ChinaXiv；arXiv 若需 endorsement 先不阻塞写作。预印本页应列出冻结版本（v0.2 `frozen-v0.2/MANIFEST.json`、v0.3 `frozen-v0.3/MANIFEST.json`）与证据等级。
2. **再选期刊/会议**：偏体系结构、评估方法学、建模、EDA/系统评估或国内计算机/电子类方法学期刊；不硬投 PVLDB 等数据库会议。
3. **语言顺序**：先中文完整稿，同时准备英文摘要与图表标题；投国际时再翻译全文，保留冻结版本号、T0–T4 证据等级和不可外推声明。

工作稿目前只完成中英文标题、英文摘要和中文完整工作稿；尚未投稿、未注册 DOI、未创建 Zenodo/ChinaXiv 记录。论文定稿前不应绕过 `--check`/`--check-live` 的冻结校验，也不要把 live 数值替换成 v0.3 以外版本的数字。

## 图表英文标题（待定稿时统一）

- Fig. PN-E3 — v0.2 array-scale window mechanism.
- Fig. PN-E4 — MNIST error-source ablation and error attribution.
- Fig. PN-E5 — Paired multi-seed / multi-array-instance repeats with confidence intervals.
- Fig. PN-E6 — Noise–energy coupling: precision recovery actions and their cost.
- Fig. PN-E7 — Expanded sparsity × shape × ADC-range sweep.
- Fig. PN-E8 — Write, refresh and drift energy accounting (P3).

## 写作与冻结边界

- 本文是 `theory` 分支上的 live 文档工作稿；不改变 `main` 的实验、数据、图、冻结快照或哈希。
- 已确认的文档/数据引用规则：数据、图、数值 → `results/frozen-v0.3/MANIFEST.json`；理论 live 修订可注明 post-v0.3，并参见 `ERRATA-v0.3.md`。
- v0.4 未开启。若写作中发现需要新实验/代码/数据，先记录为 v0.4 候选问题，不原地改 v0.3。
