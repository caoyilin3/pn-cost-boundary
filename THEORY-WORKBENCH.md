# 理论工作区（pn-cost-boundary-theory）

这个目录是 [`pn-cost-boundary`](https://github.com/caoyilin3/pn-cost-boundary) 的独立 **Git worktree**：

- 目录形态：独立 Git worktree（由 `origin/theory` 跟踪）
- 分支：`theory`（从 `main` 的 `188810bcd54f1ab0895921034f6e597bab693951` 切出）
- 用途：**只做理论写作与论证**——不是改动 v0.2/v0.3 实验、数据、图或冻结快照的地方。

## 从哪里开始

0. [中文完整工作稿 v0.1](paper-drafts/pn-cost-boundary-zh-draft-v0.1.md) + [每节断言台账](paper-drafts/CLAIM-LEDGER.md) + [写作顺序与投稿计划](paper-drafts/README.md)：按保守型标题与九节论文结构起草。已导出的干净文件：[预印本 PDF](paper-drafts/pn-cost-boundary-zh-submission-v0.1.pdf)（含作者）与 [匿名评审 PDF](paper-drafts/anonymous-review-zh-v0.1.pdf)；实查记录见 [EXPORT-NOTES.md](paper-drafts/EXPORT-NOTES.md)。
1. [02｜四条理论支柱](02-四条理论支柱.md)：正式论文骨架（§1–§8，含假设 A2.1–A2.5、命题 1.1/2.1、引理 3.1/3.2、T0–T4、具体 related work、v0.4 计划）。
2. [POSITIONING.md](POSITIONING.md)：研究定位、证据等级、两条研究线边界（不把存算边界与 KMS 硬合成大一统）。
3. [00｜核心理论](00-核心理论.md) 与 [01｜形式模型](01-形式模型.md)：更早的理论基础与形式模型。
4. [WORKFLOW.md](WORKFLOW.md) 与 [ERRATA-v0.3.md](ERRATA-v0.3.md)：冻结纪律、v0.4 触发条件、v0.3 文档勘误。
5. 引用 v0.3 数据/图时，只使用 [results/frozen-v0.3/MANIFEST.json](results/frozen-v0.3/MANIFEST.json) 对应的冻结版本。

## 本分支的规则

- v0.3 的 **33 个 artifacts**（数据/图/代码/测试）是冻结的：不要在本文件夹修改它们，也不要为了“文档改了”去改 manifest/hash。
- 理论文本可以在此 `theory` 分支演进；若影响可引用主张，同步更新 `ERRATA` 或版本注记，并说明是 post-v0.3 修订。
- 任何代码/数据/补充实验需求 → 开 **v0.4**，不要原地改 v0.3（见 [WORKFLOW.md](WORKFLOW.md)）。v0.4 目前未开启。
- 本 worktree 未复制被忽略的 `data/` 缓存；如需重跑数据实验，请在原工作区或单独准备数据。冻结校验 `--check` 不需要它。

## 下一步（来自论文骨架 §8）

1. 把 §4 命题 2.1 的证明和 A2.1–A2.5 的取等/误差界写成正式附录。
2. 把 §5 引理 3.1/3.2 的误差结构、相关矩阵、校准类与反例条件写成可检查附录。
3. 扩展 §7 related work（逐篇对照现有 CIM benchmark、ADC/DAC 模型、roofline 与统计评估），保持“我们差在哪 / 保留什么边界”。
4. 优先做公开参数 sensitivity / 联合参数卡；在没有 T4 实测资源时，论文定位保持“形式化评估框架 + 可复现仿真边界分析（T2/T3）”。
5. 暂不为“把 S1 拟合得更漂亮”开 v0.4。

## 工作子目录（本 worktree 本地）

- `notes/`：阅读笔记、推导草稿、审稿问题。
- `paper-drafts/`：章节草稿、摘要、投稿前版本。
- `submissions/`：投稿版本与材料。

> 这份说明是 `theory` 分支的本地文档，不属于 v0.3 冻结快照。远端 `main` 已有完整的 v0.3 代码、数据、冻结清单与理论骨架。
