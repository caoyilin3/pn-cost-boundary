# 论文写作工作台（pn-cost-boundary）

本目录是 `theory` 分支的理论论文草稿与写作辅助材料，**不属于 v0.3 冻结快照**。论文中的数值边界、图与数据引用一律回到冻结清单（v0.2/v0.3）；本文档只组织和表述论证。

## 当前稿

- 中文完整工作稿：[pn-cost-boundary-zh-draft-v0.1.md](pn-cost-boundary-zh-draft-v0.1.md)
- 预印本投稿源（含作者）：[pn-cost-boundary-zh-submission-v0.1.md](pn-cost-boundary-zh-submission-v0.1.md)
- 预印本 PDF（含作者，16 页）：[pn-cost-boundary-zh-submission-v0.1.pdf](pn-cost-boundary-zh-submission-v0.1.pdf)
- 匿名评审源：[anonymous-review-zh-v0.1.md](anonymous-review-zh-v0.1.md)
- 匿名评审 PDF（16 页）：[anonymous-review-zh-v0.1.pdf](anonymous-review-zh-v0.1.pdf)
- 每节断言台账：[CLAIM-LEDGER.md](CLAIM-LEDGER.md)
- 参考文献逐条核对：[REFERENCE-AUDIT.md](REFERENCE-AUDIT.md)
- 导出与实查记录：[EXPORT-NOTES.md](EXPORT-NOTES.md)
- 本次发布的 PDF 哈希：[PDF-SHA256SUMS.txt](PDF-SHA256SUMS.txt)
- 防同名附件缓存的带时间快照：[verified-release-20261226T1616/README.md](verified-release-20261226T1616/README.md)
- 导出脚本：[build_submission.py](build_submission.py) + [print.css](print.css)
- 理论骨架（更早的 formal skeleton）：[02-四条理论支柱.md](../02-四条理论支柱.md)

**工作稿状态：** 2026-12-26，v0.1；证据等级 **T2–T3**（S1 合成仿真 + 公共参数部分锚定），**不是 T4 芯片实测**。v0.3 冻结未改动；v0.4 未开启。预印本稿和匿名稿均已导出为 16 页 PDF。

## 工作标题

采用**保守硬核型**作为当前工作标题：

- 中文：**《面向存算融合候选的形式化代价边界评估框架：双门、闭合账本与可复现仿真边界》**
- English: **A Formal Cost-Boundary Evaluation Framework for Compute-in-Memory Candidates: Dual Gates, Closed Ledger, and Reproducible Simulation Boundaries**

备选（暂不使用，避免标题先行越级）：

- 《从搬运口号到条件边界：存算融合候选的形式化代价分析》
- From Data-Movement Slogans to Conditional Boundaries: A Formal Cost Analysis for Compute-in-Memory Candidates

**不用** “Post-von Neumann Theory” 作为论文标题；仓库名/工具名可以保留 `pn-cost-boundary`。

## 引文格式与作者信息

- 本中文工作稿采用 **GB/T 7714—2015 顺序编码制**：正文用 `[n]`，文末按正文首次引用顺序编号。18 条文献的题名、作者、年份、DOI/URL 已逐条核对，见 [REFERENCE-AUDIT.md](REFERENCE-AUDIT.md)。若投英文预印本，可统一改回作者-年份或保留编号，但不能中英混用。
- 当前稿首页放预印本作者信息：**曹译霖，独立研究者**。预印本阶段可使用真实作者与仓库链接。
- 已单独生成匿名版：删除作者信息、作者仓库链接与可定位致谢，并检查 PDF 元数据作者字段。匿名稿的正文中没有 `曹译霖`、`caoyilin3` 或可定位的作者仓库路径；但论文本身仍放在公开的 `theory` 分支，真正的双盲投稿应通过投稿系统提交匿名文件，并避免公开预印本与双盲投稿同时暴露身份。
- 首页/正文分层：预印本首页只保留作者、证据等级与非芯片实测，冻结版本声明和 v0.4 说明只在“数据与代码可用性”；匿名版首页改用匿名补充材料声明，正文不出现 `v0.4`、`冻结`、`MANIFEST` 等版本治理词。
- `02-四条理论支柱.md` 是设计期的 formal skeleton，使用作者-年份风格；投稿正文以本工作稿的编号文献为准。
- 正文图路径为 `../figures/PN-E3...` 至 `PN-E8...`，均指冻结资产；本 theory worktree 含 `figures/`，已检查六条相对路径均可解析，导出 PDF/Word 时仍需确认嵌入图片并保留图注。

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
4. **DOI 不混用**：发表新论文时使用新的 Zenodo record/版本（或 ChinaXiv 记录），不要复用 KMS 的论文 DOI；若 ChinaXiv/arXiv 与 Zenodo 有版本关系，应明确写“同一稿的哪一版本”，不要用同一 DOI 指代两篇不同研究线。

已完成中英文标题、英文摘要、中文完整稿、干净预印本 PDF 与匿名评审 PDF；尚未投稿、未注册 DOI、未创建 Zenodo/ChinaXiv 记录。论文定稿前不应绕过 `--check`/`--check-live` 的冻结校验，也不要把 live 数值替换成 v0.3 以外版本的数字。

## 图表英文标题（已统一）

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
