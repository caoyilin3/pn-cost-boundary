# pn-cost-boundary

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25654257.svg)](https://doi.org/10.5281/zenodo.25654257)

**Post-von Neumann 候选的形式化代价边界评估框架**

本框架不主张取代存储程序式架构；它评估的是异构系统中哪些工作负载/算子从 F0 迁到 F1–F3，以及代价是否闭合。

这不是一份“存算一体、类脑计算、量子计算”的技术盘点。这个项目只审问一类主张：当计算与存储开始融合，我们怎样判断它改的是体系结构，还是只把旧结构做得更近、更快？

## 先读哪一篇

1. **[00｜核心理论：问题边界与两道门](00-核心理论.md)**：为什么从“数据搬运”出发，但又不把它当作不证自明的前提。
2. **[01｜形式模型：把融合与搬运写成可记账的变量](01-形式模型.md)**：本项目的脊柱。定义成本账本、转换预算、融合向量、配置强制字段与四条待检验命题。
3. **[02｜四条理论支柱](02-四条理论支柱.md)**：正式论文骨架（§1–§8，附 18 条具体文献）：双门形式化、闭合账本与转换预算的完整标度证明、误差源—动作—代价引理、统计证据与可证伪口径、逐篇 related work、局限与 v0.4 计划；并明确与知识代谢/KMS 的边界。
4. **[受控 GEMV 与 MNIST 实验结果](results/README.md)**：v0.2 冻结配置台账、可复现实验、合成参数、边界与负面结果；含冻结后的窗口机制和 MNIST 消融。v0.3 的多种子配对 CI、噪声—能量耦合、P3、稀疏扩展与公共参数部分锚定见 [v0.3 报告](results/v0.3/README.md)；v0.3 已冻结在 [`results/frozen-v0.3/`](results/frozen-v0.3/MANIFEST.json)。
5. **[研究定位与证据等级](POSITIONING.md)**：应把贡献写成方法学/仿真器边界分析，而不是芯片能效排名；附公开参数锚定范围与下一步升级证据的优先级，并区分“存算代价边界理论”与“知识代谢/KMS 标准”两条线。
6. **[架构图 PN-F1](figures/PN-F1-架构层级与代价.png)**：NMC / PIM / CIM 的数据路径、转换开销和噪声来源。
7. **[冻结纪律与版本工作流](WORKFLOW.md)**：v0.3 已冻结；任何代码/数据 bug 修复或补充实验开 v0.4，不原地改 v0.3；live 文档可演进但快照副本不可变。文档级勘误见 [ERRATA-v0.3.md](ERRATA-v0.3.md)。

v0.2 的结果已于 2026-12-21 冻结（快照与逐文件哈希在 `results/frozen-v0.2/`）；PN-E3 窗口机制图和 PN-E4 MNIST 消融是冻结后追加的分析，不进入 v0.2 快照。v0.3 已于 2026-12-23 单独冻结（[`results/frozen-v0.3/MANIFEST.json`](results/frozen-v0.3/MANIFEST.json)；`python -m experiments.freeze_v0_3 --check --check-live`）：新增 10-instance 配对重复、噪声—能量耦合、P3、稀疏×量程和公共参数部分锚定（PN-E5–E8，见 [v0.3 报告](results/v0.3/README.md)）。项目仍没有芯片实测结果，不把合成参数当作实证发现。

## 当前决定的三个关键口径

- **“搬运主导”是假设，不是公理。** 用暴露的搬运时间占比和搬运能量占比去检验；若占比很小，就应承认旧架构优化可能已经足够。
- **“真正的 Post-von Neumann”不是纯度鉴定。** 分成结构门（算术发生在哪里）与收益门（扣除 ADC/DAC、写入、刷新、I/O 后是否仍占优）。CIM 是最高融合层级，不等于自动过收益门；NMC 是较低的 F1，也可能在该层级通过两门。
- **架构标签不落在整颗芯片上。** 用工作负载的融合向量 \(\Phi(W)=(f_{F0},f_{F1},f_{F2},f_{F3})\) 报告；一颗芯片可以对某些层是 CIM，对另一些层仍是 F0。

## 可运行内容

在装有 NumPy/Pillow 的 Python 环境中运行以下命令（还没有环境时，请先创建/激活自己的环境，再执行 `pip install -r requirements.txt`）：

```bash
pip install -r requirements.txt

python -m unittest discover -s tests -v
python -m experiments.run_gemv_controls
python -m experiments.make_gemv_figures
python -m experiments.run_mnist_mlp
python -m experiments.window_analysis
python -m experiments.make_window_figure
python -m experiments.run_mnist_ablation
python -m experiments.make_mnist_ablation_figure
python -m experiments.freeze_v0_2 --check

# v0.3（配对 CI 约 9 分钟）
python -m experiments.run_v03_paired_ci
python -m experiments.derive_v03_contrasts
python -m experiments.run_v03_coupling
python -m experiments.run_v03_p3
python -m experiments.run_v03_sparsity
python -m experiments.run_v03_literature_anchor
python -m experiments.make_v03_paired_ci_figure
python -m experiments.make_v03_coupling_figure
python -m experiments.make_v03_sparsity_figure
python -m experiments.make_v03_p3_figure
python -m experiments.freeze_v0_3 --check --check-live
```

- `pnmodel/accounting.py`：能量/延迟账本、只降低搬运时的上界、转换预算、融合向量，以及带 `event_id/domain/boundary/event_type` 且拒绝重复事件的 `EventLedger`。
- `pnmodel/crossbar.py`：`CrossbarConfig`、量化器、差分电导对、欧姆-KCL 阵列仿真、D2D/C2C/读出噪声、漂移、I–V 非线性、ADC/DAC、稀疏三分、转换器共享、`WriteSchedule`、显式搬运基线。
- `tests/`：账本、仿真规则、冻结快照、v0.3 重复读取账本/置信区间与结果图表契约，以及理论文档/冻结纪律检查，当前 59 项全部通过。`experiments/run_gemv_controls.py` 跑位宽/形状、噪声和稀疏扫描；`experiments/make_gemv_figures.py` 画边界图；`experiments/run_mnist_mlp.py` 训练并评估 784-64-10 MLP。
- `results/`：CSV、JSON、MNIST checkpoint、`frozen-v0.2/` 快照与[实验说明](results/README.md)。冻结后新增 `mnist_ablation_results.json` / `mnist_ablation_conditions.csv`；v0.3 数据在 [`results/v0.3/`](results/v0.3/)；v0.3 冻结快照在 [`results/frozen-v0.3/`](results/frozen-v0.3/MANIFEST.json)（`freeze_v0_3.py --check`）。
- `pnmodel/instances.py` / `policy.py` / `stats.py`：v0.3 的固定阵列实例推理、重复读取能量账本与 bootstrap CI 辅助；没有改动冻结的 `accounting.py` / `crossbar.py`。
- `figures/make_pn_f1.py`：PN-F1 架构图的可复现绘制脚本，依赖 Pillow。

## 路线图的当前位置

| 模块 | 状态 | 说明 |
|---|---|---|
| 00 核心理论 | v0.2，可讨论 | 问题、范围、两道门、自我证伪条件 |
| 01 形式模型 | v0.2，可运算 | 账本、分类法、指标、P1–P4；稀疏/写入/共享强制字段；Horowitz 2014 引文 |
| 架构图 PN-F1 | v0.1 | 按运算位置与数据路径绘制，未被本轮仿真结果改写 |
| 代价账本内核 | 通过测试 | 事件级防重复记账；不包含真实器件参数 |
| 交叉阵列仿真器 | v0.2，通过测试 | 欧姆定律 + KCL + DAC/ADC + 噪声/非线性；**无电路级 ADC、IR drop、潜行路径或训练** |
| v0.2 结果冻结 | 2026-12-21 | 9 个数据文件、3 张结果图、27 个快照条目；SHA-256 与校验脚本 |
| 受控 GEMV | 已完成 | 72 行形状×位宽、35 行噪声、16 行稀疏扫描；全部标为合成 S1 |
| MNIST MLP | 已完成任务级验证 | 784-64-10；名义 8-bit 模拟与数字基线同为 96.58%；S1 下能量 `χ_C=2.796`，收益门不过 |
| 窗口机制分解 PN-E3 | 冻结后追加 | 对 128×32 / 256×64 / 512×128 的 6 项能量份额；机制为 `K·N` 余量 vs `K+N` 转换账单 |
| MNIST 消融 PN-E4 | 冻结后追加 | 9 个主条件 + 1 个高精度端口隔离条件；逐层 P99、ΔQ、1.953× 的逐项归因 |
| 02 四条理论支柱 | v0.3，理论纲领 | 双门、闭合账本/转换预算、误差源—动作—代价、统计证据与可证伪口径 |
| v0.3 结果冻结 | 2026-12-23 | `results/frozen-v0.3/`：数据/图/代码/测试/文档快照，SHA-256、`--check` 与 `--check-live` |
| v0.3 配对 CI PN-E5 | v0.3 已冻结 | 10 个固定 D2D 阵列实例 × 8 条件；bootstrap CI 覆盖 ΔQ、逐层 P99、flips |
| v0.3 噪声—能量耦合 PN-E6 | v0.3 已冻结 | 量化/随机读出/非线性三情景；ADC 位宽、重复读取、仿射校准的能源账本 |
| v0.3 P3 写入刷新 PN-E8 | v0.3 已冻结 | 累积漂移 + 周期刷新；E_wr、refresh_fraction、验证/重试进 EventLedger |
| v0.3 稀疏×量程 PN-E7 | v0.3 已冻结 | 3 形状×4 模式×4 稀疏度×5 量程；随机零不省转换而压 RMS |
| v0.3 公共参数部分锚定 | v0.3 已冻结 | 仅替换 host DRAM 与 8-bit ADC；双门窗口明显外扩 |
| 研究定位 | v0.3，已冻结口径 | 方法学/仿真器边界分析，不是芯片能效排名；与 KMS 分两条线；见 POSITIONING.md |
| PNMS 标准草案 | 之后 | 先用实测/校准参数把字段固定下来，不先定口号 |

## 本版的关键实验事实（均为合成 S1，不是芯片实测）

- 在 256×64 的受控 GEMV 里：8–9 bit 虽然 `χ_C<1`，但相对 L2 误差未过 1%；10–11 bit 才双门通过；12 bit 起精度过了，但 `χ_C≥1`。
- 同样 50% 权重零：随机稀疏让所有 64 列保持活跃，`N_exec` 没有下降；整列 50% 零在列门控下把 ADC 事件从 64 降到 32、`N_exec` 从 16320 降到 8160。
- MNIST MLP 的 8-bit 名义模拟路径没有损失 top-1 准确率（与 float、数字基线同为 96.58%），但 S1 下模拟能耗约为数字基线的 1.95 倍，主要被 ADC/DAC 吃掉。这同时说明：**精度持平不等于过收益门**。
- 窗口右移的原因不是“大阵列天然更好”：同一位宽下，K、N 各翻倍使基线权重搬运与转换余量约 ×4，DAC+ADC 事件与 `E_conv` 只约 ×2，所以 `χ_C` 减半；位宽每 +1，合成转换能量约 ×2。所有显示运行的 `E_wr=0`。
- MNIST 消融：九个主条件的总能耗完全不变（随机/非线性开关不改 v0.2 能耗）；模拟比数字多出的 `3.123 M pJ` 中 `+4.863 M` 是 `E_conv`，`−0.927 M` 来自 `E_act`、`−0.812 M` 来自 `E_mov`。8-bit 量化基座已有 logit RMSE 0.140 与层 2 P99≈5.34% RMS；读出噪声是单因子最大项（ΔQ +0.31 pp），D2D/C2C 只把层 2 P99 从 5.34% 推到 7.01% 且本次抽样 top-1 未降。
- **v0.3 配对重复**：`d2d_c2c` 的 ΔQ 均值 −0.016 pp [−0.036,+0.006] 跨 0；`read_nl_drift` +0.346 pp [0.293,0.396]、`all` +0.321 pp [0.269,0.376]。P99/flips 的 CI 都不含基座；单独 D2D/C2C 的微小负 ΔQ（<0.05 pp）CI 略低于 0，不能当“噪声让芯片更准”。
- **v0.3 噪声—能量耦合**：量化受限时 ADC 8→10 bit 把误差 3.195%→0.896%（40.4k→117.2k pJ，双门过），12 bit E=424.4k pJ 超过数字基线 404.7k；随机读出受限时 10→12 bit 几乎无效，重复 16 次才到 0.776% 但 E=1.661M pJ=4.10× 基线；非线性受限时校准 1.311%→0.950%、E=132.1k pJ（双门过）。**精度不够时先看误差源，再谈位宽。**
- **v0.3 P3**：无刷新 1,000 次读取末误差 20.27%；每次读取≤1% 需刷新间隔 P≤5（E_wr=4,719 pJ/次，总 E+3.6%）；P=10 仅平均过（最坏 1.026%）。验证/重试 1.44→1.00 pJ/权重；online per-sample（B=32）全量更新的 E_wr 占该设置总能量 15.2%。这些是在线写入账本情景，不是训练精度。
- **v0.3 稀疏×量程**：1× base、256×64、50% 零时，权重随机零仍是 64 活跃列、N_exec 16,320 且误差 1.09%，整列零降为 32 列/N_exec 8,160/误差 0.98%；随机零把输出 RMS 压约 √(1−s) 而固定 LSB 不变。缩到 0.25× 量程时该档扫描全部≤1%；量程、结构和活跃列必须一起报。
- **公共参数部分锚定**：只把 host DRAM 换成 Horowitz 2014 的 20.3125 pJ/bit、ADC 换成 Chan 2012 的 3.8 pJ/8b-sample 后，三形状双门窗口就从 S1 的 10 / 10–11 / 10–12 扩成（仅 ADC）10–13 / 10–14 / 10–14，仅 host 或两者均 10–14。S1 边界是条件性的，不是工艺极限。

详细表格、注意事项和运行产物见 [results/README.md](results/README.md)。

## 本版没有做什么

没有把合成参数伪装成实测；没有电路级 ADC/DAC、IR drop 或潜行路径；没有真实在线训练（P3 只做了写入调度账本）；没有完整器件校准（公共参数只锚定了 DRAM 与 ADC 两个能量点值）；没有做工艺/温度/器件相关性的联合测量。MNIST 只作为任务级质量验证，不是排行榜。也没有把“后冯·诺依曼”扩张成量子、超导、脉冲神经网络的大伞；那些路线可以有各自的意义，但不在本框架的初始适用域内。本版不把“存算代价边界理论”与“知识代谢/KMS 标准”硬拧成一个未经证实的“大一统理论”；这是两条证据等级不同的研究线。

**冻结后的理论文档修订：** 2026-12-23 冻结后，[02｜四条理论支柱](02-四条理论支柱.md) 的 live 版本按正式论文骨架扩展，并修正了 DAC/ADC 参考能量符号与引理条件。v0.3 快照中对应文档副本保持原样，详见 [ERRATA-v0.3.md](ERRATA-v0.3.md)。这只涉及 live 文档；v0.3 的代码/数据/图未变，v0.3 冻结链未被改写。

**v0.4 目前不开启。** 下一步优先是公开参数 sensitivity / 联合参数卡与提交论文；不要为了把 S1 拟合得更漂亮而开版本。暂无可用的 T4 实测资源时，定位明确停在“形式化评估框架 + 可复现仿真边界分析（T2/T3）”，不硬冲芯片能效排名。详见 [02 理论骨架](02-四条理论支柱.md) §8 与 [WORKFLOW.md](WORKFLOW.md)。

---

**许可：** 代码与实验脚本：Apache License 2.0（见 [LICENSE](LICENSE)）；理论文档与报告：CC BY 4.0（见 [LICENSES/CC-BY-4.0.txt](LICENSES/CC-BY-4.0.txt)）。
