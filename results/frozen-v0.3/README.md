# PN-03｜v0.3 冻结后分析

> **v0.3 冻结快照副本。** 原始文件：`results/v0.3/README.md`；逐文件 SHA-256 见 [MANIFEST.json](MANIFEST.json)。相对链接已按快照目录改写；数据、图、代码与测试副本在 `files/`。

> **状态：v0.3 已冻结（2026-12-23，Asia/Shanghai），不进入 v0.2 快照。** 不可变快照、逐文件 SHA-256 与校验入口在 [`results/frozen-v0.3/`](./)（`MANIFEST.json`、`SHA256SUMS.txt`）；用 `python -m experiments.freeze_v0_3 --check` 验证快照、`--check-live` 同时验证当前 live v0.3 数据/图/代码。v0.2 冻结对象（`results/frozen-v0.2/` 下 27 个条目）没有改动；`python -m experiments.freeze_v0_2 --check --check-live` 仍通过。
>
> **证据等级。** 本页只有两类输入：真实的 MNIST 测试集任务准确率，以及 **S1 合成的能量/非理想性参数**。新增的“公共参数锚定”只替换了 ADC 与主机 DRAM 两个能量系数的量级，不是完整器件校准，更不是芯片实测。不能把本页数字引用为某款芯片、某工艺或某器件的真实能效。
>
> v0.3 的定位是 **“仿真器边界分析/方法学”**，不是芯片能效排名。完整说明见根目录的 [研究定位与证据等级](POSITIONING.md)；理论论文的四条支柱提纲见 [02｜四条理论支柱](02-四条理论支柱.md)。

## 0. 本轮回答了什么

| 问题 | 本轮做法 | 结论（限定在 S1 仿真内） |
|---|---|---|
| 单种子负 ΔQ 能信吗？ | 10 个固定阵列实例 × 8 条件，同种子配对；bootstrap 95% CI | `d2d_c2c` 的 ΔQ CI 跨 0；`read_nl_drift`、`all` 的 CI 明确为正；P99/flips 的 CI 才是稳定信号 |
| 精度不够时，修哪条？能量账怎么变？ | 受控 GEMV：ADC 位宽 / 重复读取 / 128 向量仿射校准 | 量化受限→升 ADC 位宽；随机读出受限→重复读取（但很贵）；确定性非线性→校准可救；12-bit ADC 的 S1 能耗已越过数字基线 |
| 写入/刷新/漂移的能量真的入账了吗？ | 累积读取漂移 + 周期刷新；`WriteSchedule` 的在线模式、验证/重试 | 不刷新 1,000 次读取的末读数误差 20.3%；每次读取都要 ≤1% 需 ≤5 次一刷新；E_wr 与 EventLedger `wr` 分项一致 |
| 50% 构造模式是不是特例？ | 3 形状 × 4 模式 × 4 稀疏度 × 5 档 ADC 量程 = 255 行 | 同样是零：随机零不降活跃列/N_exec，信号 RMS 却随 √(1−s) 下降；整列零才通过列门控省转换。缩量程到 0.25× 可让全部扫描点回到 1% 内 |
| 到底能不能称为真实基准？ | 公共 DRAM 与 8-bit ADC 公开参数的部分锚定；另写定位文档 | 只换两个公开能量系数，双门窗口就从 S1 的边缘窗口扩大到 10–14 bit（大阵列）甚至全部质量通过位；S1 边界是条件性的，不是工艺极限 |

## 1. 多随机种子 / 多阵列实例配对重复

新增实现：[`pnmodel/instances.py`](files/pnmodel/instances.py)（固定 D2D 阵列实例的 784-64-10 推理）、[`pnmodel/stats.py`](files/pnmodel/stats.py)（bootstrap CI）。运行脚本：[`experiments/run_v03_paired_ci.py`](files/experiments/run_v03_paired_ci.py)。

### 1.1 设计

- 数据与模型：v0.2 的 10,000 张 MNIST 测试图、同一个 784-64-10 checkpoint、同一套 8-bit 校准范围；层 1/2 的 D2D、C2C、读出噪声、I–V 非线性、漂移强度与 v0.2 消融相同。
- **固定阵列实例**：每个 replicate 在每层只抽一次 D2D 场，贯穿整个 10,000 张测试集；C2C/读出噪声仍然每次 pass 独立抽。`program_seed = 310000 + 1000×replicate`，`noise_seed = 410000 + 1000×replicate`。同一 replicate 的所有条件共用种子（配对设计）。
- 漂移语义沿用 v0.2 消融：每个 250 张 chunk 内从 `read_index=0` 重新开始，不是跨 10k 累积漂移。累积漂移与刷新在 §3 单独处理。
- 共 10 个 replicate；95% CI 为**跨 replicate 的均值 percentile bootstrap**（20,000 次，固定 bootstrap seed 20261222），条件于同一训练模型和同一测试集。它不是换测试集、重训模型或换工艺的区间。
- 主条件为 `d2d_c2c`、`read_nl_drift`、`all`；单因子为 `d2d_only`、`c2c_only`、`read_noise_only`、`iv_nonlinearity_only`、`drift_only`。`quant_only` 是确定性基座（无随机项）。
- 这是比 v0.2 “每 chunk 重抽 D2D”更接近单块固定阵列的重复，不是 v0.2 单种子消融的逐位复跑。

文件：[`paired_ci_summary.json`](files/results/v0.3/paired_ci_summary.json)、[`paired_ci_summary.csv`](files/results/v0.3/paired_ci_summary.csv)、[`paired_ci_replicates.csv`](files/results/v0.3/paired_ci_replicates.csv)、[`paired_ci_contrasts.json`](files/results/v0.3/paired_ci_contrasts.json)。图：[PN-E5](files/figures/PN-E5-v0.3-多种子配对重复.png)。

### 1.2 结果：均值 [95% bootstrap CI]

`ΔQ = accuracy_float − accuracy_condition`（百分点，正=掉点）。P99 为相对 float 参考、跨 10,000×该层单元的绝对误差 99 分位；这里列绝对 P99，`%RMS` 的均值/CI 也在 JSON 中。翻转数 = 与 float 预测不一致的样本数。

| 条件 | 测试准确率均值 | ΔQ (pp) | 翻转数 | 层 1 P99 abs | 层 2 P99 abs |
|---|---:|---:|---:|---:|---:|
| `d2d_c2c` | 96.60% | −0.016 [−0.036, +0.006] | 29.8 [27.4, 32.1] | 0.1504 [0.1488, 0.1523] | 0.4565 [0.4460, 0.4688] |
| `read_nl_drift` | 96.23% | +0.346 [+0.293, +0.396] | 137.6 [133.5, 141.9] | 0.5497 [0.5492, 0.5500] | 1.8377 [1.8348, 1.8408] |
| `all` | 96.26% | +0.321 [+0.269, +0.376] | 141.6 [135.1, 148.9] | 0.5542 [0.5536, 0.5550] | 1.8563 [1.8511, 1.8612] |
| `d2d_only` | 96.60% | −0.017 [−0.031, −0.002] | 26.2 [24.5, 28.0] | 0.1394 [0.1376, 0.1415] | 0.4041 [0.3924, 0.4188] |
| `c2c_only` | 96.61% | −0.033 [−0.051, −0.013] | 27.6 [24.9, 30.5] | 0.1392 [0.1391, 0.1394] | 0.4074 [0.4067, 0.4080] |
| `read_noise_only` | 96.26% | +0.317 [+0.265, +0.367] | 132.9 [128.1, 138.0] | 0.5143 [0.5138, 0.5149] | 1.7501 [1.7451, 1.7548] |
| `iv_nonlinearity_only` | 96.63% | −0.050 [−0.050, −0.050] | 29.0 [29.0, 29.0] | 0.3813 [0.3813, 0.3813] | 0.8042 [0.8042, 0.8042] |
| `drift_only` | 96.61% | −0.030 [−0.030, −0.030] | 27.0 [27.0, 27.0] | 0.4205 [0.4205, 0.4205] | 1.2931 [1.2931, 1.2931] |
| `quant_only`（确定性基座） | 96.58% | 0.000 | 23.0 | 0.1268 | 0.3502 |

### 1.3 怎么读

1. **单种子 −0.03 pp 不能当作“噪声改善精度”。** `d2d_c2c` 的 ΔQ 均值 −0.016 pp，95% CI [−0.036,+0.006] 跨 0；同一批 replicate 的翻转数仍比基座多 6.8 [4.4,9.0]，层 2 P99 仍高 0.106 [0.096,0.118]。top-1 的微小上跳与误差分布恶化可以同时发生。
2. **`read_nl_drift` / `all` 的掉点跨种子稳定。** 两个条件的 10/10 个 replicate 都掉点；ΔQ 约 +0.32–0.35 pp，flips 约 +115 个，层 2 P99 从 0.350 到约 1.84。与 v0.2 单次结果方向一致，但现在有区间。
3. **`all` 不比 `read_nl_drift` 更掉 top-1。** 相同 10 个 replicate 的配对差：ΔQ −0.025 pp [−0.089,+0.041] 跨 0；但层 2 P99 增加 0.0186 [0.0137,0.0235]、logit RMSE 增加 0.00717 [0.00622,0.00815]。D2D/C2C 主要改变 logits 的尾部误差，不是显著改变 top-1。
4. **“小负 ΔQ 的 CI 略低于 0”也必须如实说。** 仅 D2D 与仅 C2C 的 ΔQ 均值约 −0.02/−0.03 pp，其 bootstrap CI 分别为 [−0.031,−0.002] 与 [−0.051,−0.013]，很窄且略低于 0；幅度 <0.05 pp，不能外推为“噪声让芯片更准”，可能与量化误差抖动有关。
5. **确定性的两项。** `iv_nonlinearity_only` 与 `drift_only` 没有随机项，10 个 replicate 的值逐位相同，CI 宽度为 0；它们的 CI 不是零风险，而是没有种子变异可估。真实器件的随机性远不止这里列出的 D2D/C2C/read-noise。

## 2. 噪声—能量耦合：精度不够时，不同修法有不同账单

新增实现：[`pnmodel/policy.py`](files/pnmodel/policy.py)（ADC/DAC 转换能耗拆分、重复读取账本）。运行脚本：[`experiments/run_v03_coupling.py`](files/experiments/run_v03_coupling.py)。图：[PN-E6](files/figures/PN-E6-v0.3-噪声能量耦合.png)。

**受控 GEMV 设置。** K=256,N=64，64 个独立测试向量（数据种子 5150），质量=相对 float 的 L2 误差 ≤1%。能耗是 **B=1 单向量 GEMV、R=1000、S1 合成**；数字基线为同一个 GEMV 的 404,734.2 pJ。三组压力情景：

| 情景 | 基座 | 基座误差 | 基座 E_policy |
|---|---|---:|---:|
| 量化受限 `quantization` | DAC=ADC=8 bit，无随机/非线性 | 3.195% | 40,374.6 pJ |
| 随机读出受限 `random_read` | DAC=8, ADC=10；C2C=0.008、read=0.0005 | 2.637% | 117,174.6 pJ |
| 确定性非线性受限 `nonlinearity` | DAC=8, ADC=10；I–V λ=0.015 | 1.311% | 117,174.6 pJ |

**重复读取的账本定义（本轮显式写成模型）。** 第 1 次读数已含在基座的 ADC/阵列/控制能量里；每多读一次，只重复 **ADC 转换 + 阵列激活 E_act + 每 pass 控制 E_oh**，DAC 输入保持、主机 I/O、E_setup、E_wr 不重复。写成式子：`E_conv(r) = E_conv(1) + (r−1)·E_adc`，`E_act(r)=r·E_act`、`E_oh(r)=r·E_oh`。这是对读路径的**声明式账本假设**，不是电路实测。[`tests/test_policy_v03.py`](files/tests/test_policy_v03.py) 对这个闭式关系有断言。**校准**成本是另一次 128 输入向量的模拟 GEMV，一次性能量除以 R=1000 后加入。

**校准定义。** 用 128 个独立校准向量 `X_cal` 和对应的 float 目标 `X_cal·W`，对每个输出列拟合 `a_j·y_j+b_j` 的逐列仿射校正，然后应用于测试。它是黑盒输出校准，不读取器件内部，不消除随机读出噪声；它可能吸收平滑的确定性失真。成本为一次 128 向量的模拟运行，均摊 R=1000。

### 2.1 哪些动作真的改变了什么

| 情景 | 动作与结果 | 质量过？ | E_policy 及相对数字基线 |
|---|---|---|---|
| 量化受限 | ADC 8→10 bit：3.195%→0.896% | 是 | 40.4k→117.2k pJ（0.29×）**双门过** |
| 量化受限 | ADC 12 bit：0.448% | 是 | 424.4k pJ（1.049×）**能量门不过** |
| 量化受限 | 重复读取 2–16 次：3.195% 不变；校准：3.227% | 否 | 重复会线性增加 ADC 账单；校准 45.5k |
| 随机读出受限 | ADC 12 bit：2.637%→2.544%（几乎不降） | 否 | 424.4k pJ（1.049×） |
| 随机读出受限 | 重复 r=2/4/8/16：2.637%→1.896/1.373/1.013/0.776% | 仅 r=16 是 | r=16：1,661.2k pJ（4.10×）**质量过、能量门不过** |
| 随机读出受限 | 校准：2.663% | 否 | 132.1k pJ（0.326×） |
| 非线性受限 | ADC 12 bit：1.311%→1.095% | 否 | 424.4k pJ（1.049×） |
| 非线性受限 | 重复 2–16 次：1.311% 不变 | 否 | 重复只会放大账单 |
| 非线性受限 | 128 向量逐列仿射校准：1.311%→0.950% | 是 | 117.2k+14.9k=132.1k pJ（0.326×）**双门过** |
| 非线性受限 | 校准一次性成本（128 向量） | — | 14,945,420 pJ / R=1000 = 14,945 pJ/次 |

- 在这个设置里，**只提高 ADC 位宽只对量化受限有效**；随机读出噪声与确定性非线性都不因“更多码字”消失。`adc_12` 的质量改善很小，但能量已越过数字基线（S1）。
- 重复读取对随机噪声的误差大致按 √r 下降；但它只重复读路径的一部分，基线 ADC 动态能耗占了账单的大头，因此 r=16 总能量 1.661 M pJ 是数字基线的 4.10×，质量过但收益门不过。这个“昂贵”是 S1 的 ADC 参数+所声明的重复读账本共同造成的，不是对所有 ADC 架构的断言。
- 校准只在**确定性非线性**情景里把误差拉回 1% 内；对量化误差（3.227% vs 3.195%）与随机读出（2.663% vs 2.637%）都没有效果。校准不是免费动态范围，也不应被说成“修复随机噪声”。
- 表里“最低代价达标”只是在这三个单动作政策集里选最小 E 的质量通过点，不是全局最优控制；`cheapest_success` 保存在 JSON。全部精确点（含每个 r、每个 ADC 位宽）见 [`coupling_points.csv`](files/results/v0.3/coupling_points.csv) 与 [`coupling_results.json`](files/results/v0.3/coupling_results.json)。

## 3. P3：写入、刷新、漂移的能量入账

运行脚本：[`experiments/run_v03_p3.py`](files/experiments/run_v03_p3.py)。数据：[`p3_results.json`](files/results/v0.3/p3_results.json)、[`p3_refresh_points.csv`](files/results/v0.3/p3_refresh_points.csv)、[`p3_write_policies.csv`](files/results/v0.3/p3_write_policies.csv)。图：[PN-E8](files/figures/PN-E8-v0.3-写入刷新漂移.png)。

### 3.1 累积漂移与周期刷新

K=256,N=64，B=1，ADC/DAC=10，输入/权重 12 bit，输出 16 bit，R=1000 次连续单向量读取；`drift_per_read=0.0002`，每次读取的权重乘子为 `max(0, 1−0.0002·(t mod P))`（`P=none` 时不刷新）。每 P 次整阵刷新一次，平均记 `refresh_fraction_per_eval=1/P` 的 E_wr。E_wr 已包含每个物理单元 `1.44 pJ` 的写入（验证+重试）与 R=1000 的首次编程摊销。

| P（次/刷新） | 平均相对 L2 | 最坏相对 L2 | E_wr (pJ/次) | E_total (pJ/次) | 平均≤1%？ | 最坏≤1%？ |
|---:|---:|---:|---:|---:|:---:|:---:|
| 1 | 0.957% | 0.957% | 23,593.0 | 156,127.6 | 是 | 是 |
| 5 | 0.963% | 0.969% | 4,718.6 | 137,253.2 | 是 | 是 |
| 10 | 0.976% | 1.026% | 2,359.3 | 134,893.9 | 是 | 否 |
| 20 | 1.018% | 1.067% | 1,179.6 | 133,714.3 | 否 | 否 |
| 100 | 1.413% | 2.12% | 235.9 | 132,770.6 | 否 | 否 |
| 无刷新 | 10.068% | 20.271% | 0.0 | 132,534.6 | 否 | 否 |

**口径要说清楚。** 如果要求 1,000 次读取里的**每一次**都 ≤1%，需要 `P≤5`：E_wr=4,718.6 pJ/次、总能量 137,253.2 pJ，比无刷新 132,534.6 pJ 多 3.6%。如果只要求**平均**≤1%，则 `P=10` 也过（平均 0.976%，但最坏 1.026%）。不能在两个口径之间挑对自己有利的。这里的“漂移”是线性读扰模型、强度 2e-4 是合成假设；刷新成本也只计了单元写入/验证，不含外围驱动和时序控制。

### 3.2 写入调度与验证/重试（B=32，每 batch 的账本）

这一组**不是** §3.1 的 B=1 设置，也不是 v0.2 的 MNIST 1.953× 配置；它只用于检验写入调度分项。

| 策略 | E_wr (pJ) | E_wr / 总能量 | E_setup/R (pJ) | E_total (pJ) | 数字总能量 (pJ) |
|---|---:|---:|---:|---:|---:|
| static，验证开 | 0 | 0.000% | 23.59 | 4,228,187.7 | 761,388.8 |
| static，验证关 | 0 | 0.000% | 16.38 | 4,228,180.5 | — |
| static，每 10 次评估整阵刷新 | 2,359.3 | 0.056% | 23.59 | 4,230,547.0 | 763,748.1 |
| online batch U=1，验证开 | 23,593.0 | 0.555% | 23.59 | 4,251,780.6 | 784,981.8 |
| online batch U=10，验证开 | 235,929.6 | 5.285% | 23.59 | 4,464,117.3 | 997,318.4 |
| online batch U=1，验证关 | 16,384.0 | 0.386% | 16.38 | 4,244,564.5 | 777,772.8 |
| online per-sample U=1，验证开 | 754,974.7 | 15.151% | 23.59 | 4,983,162.4 | 1,516,363.5 |
| online per-sample U=1，验证关 | 524,288.0 | 11.032% | 16.38 | 4,752,468.5 | 1,285,676.8 |

- 验证/重试使每权重写入成本从 `(1.0+0.2)×1.2=1.44 pJ` 变为 `1.0 pJ`；相应地 E_setup/R 从 23.59 变为 16.38 pJ。E_wr 在线更新差按更新次数放大：batch U=1 23,593→16,384 pJ，sample U=1（B=32）754,974.7→524,288 pJ。
- 脚本对每条 policy 断言 `EventLedger.totals()['wr'] == analog_energy.e_write`、`totals()['setup'] == analog_energy.e_setup`，都通过。E_wr 不再是显示用的 0；`refresh_fraction_per_eval` 与验证重试都进入了账本。
- 这里 online 行只是 `WriteSchedule` 的写入账本情景：**没有权重实际更新的数值精度、没有 SGD、没有收敛/损失**。不能读成在线训练结论。
- 数字总能量列给的是同一 WriteSchedule 在数字基线上的结果（它也会计入写入成本）；这里只作量级参照，不与 MNIST 结果比较。

## 4. 扩展稀疏扫描：稀疏度 × 形状 × ADC 量程

运行脚本：[`experiments/run_v03_sparsity.py`](files/experiments/run_v03_sparsity.py)。数据：[`sparsity_grid.csv`](files/results/v0.3/sparsity_grid.csv)、[`sparsity_summary.json`](files/results/v0.3/sparsity_summary.json)。图：[PN-E7](files/figures/PN-E7-v0.3-稀疏度形状量程.png)。

**设计。** 3 形状（128×32、256×64、512×128）× 5 量程（0.125×,0.25×,0.5×,1×,2× 的 v0.2 base，同时缩 `adc_range` 与 `output_range`）× 4 个稀疏模式（输入随机零、权重随机零、整列权重零、整行权重零）× 4 个稀疏度（25/50/75/90%）+ dense = **255 行**。DAC=ADC=10 bit，输入/权重 12 bit，输出 16 bit，无随机/非线性噪声，`skip_zero_input_rows=True`、`column_gating=True`。每个形状/模式的零掩码是嵌套的；形状 128/256/512 的数据种子分别来自 v0.3 脚本的 `90000+shape_index`，掩码种子在 CSV 中逐行可查。质量门槛仍为相对 L2 ≤1%。能量为 S1 合成，但本节的主要结论是质量机制。

**随机零为什么先撞质量门（256×64, 1× base）。**

| 50% 零模式 | 活跃列 | N_exec | ADC 事件 | 相对 L2 |
|---|---:|---:|---:|---:|
| dense | 64 | 16,320 | 64 | 0.89% |
| 权重随机零 | 64 | 16,320 | 64 | 1.09% |
| 整列权重零 | 32 | 8,160 | 32 | 0.98% |
| 权重整行零 | 64 | 16,320 | 64 | 0.92% |

机制是三件事的乘积，而不是“稀疏就好”：

1. **随机零（权重/输入）× 列门控**：每个输出列仍几乎都有非零权重，所以 `column_gating` 不删列；`N_exec` 与 ADC 事件几乎不降，阵列仍按稠密列驱动。
2. **信号尺度**：随机权重零使每列的方差按 `(1−s)` 缩小，输出 RMS 约按 `√(1−s)` 下降；固定 ADC 量程下 LSB 不变，所以相对量化误差上升。输入随机零也压缩每列和的尺度（只额外跳过全零输入行）。
3. **整列零**：列被真正跳过，N_exec 与 ADC 事件约按活跃列数下降；存活列的输出尺度不变，因此相对误差不会因信号缩小而系统性上升。整行零只有在行方向也被门控时才省转换；本实现只做列门控，因此行零不省 ADC 事件（它仍是“列活跃、RMS 下降”，本轮具体 seed 下 50% 整行零误差为 0.92%，但不构成结构性省转换）。

**量程能救回多少。** 256×64 的权重随机零在 1× base 下只有 25% 稀疏过质量门，50% 起就掉出；把量程缩到 0.25× 后，三种形状、四个模式（包括 90% 随机零）所有扫描点都 ≤1%（该量程全表最大误差 0.847%）。量程不是免费的：0.125× 时饱和让 dense 也失败，2× 时所有模式的 dense 都失败。图中 B 面板给了 256×64 权重随机零的误差-量程曲线；完整的质量窗格在 `sparsity_summary.json` 的 `quality_windows`。这也解释了为什么 v0.2 的固定量程稀疏扫描会把“随机零”误读成“稀疏性强”：**量程、结构和活跃列必须一起报告。**

**额外的形状结论。** 在 v0.2 base（1×）量程下，128×32 的 dense 已经接近/越过 1%（本轮 seed 为 1.05%）；256×64 的 dense 0.89%、512×128 为0.79%。随机零与整列零的分离在 256×64 与 512×128 很明显：256×64 的整列零到 75% 仍过（90% 时 1.11%），512×128 的整列零到 90% 仍过（0.56%）；随机零在两者都只有 25% 能过。形状改变的是信号/量程与 K 的相对关系，不是“大阵列自动更好”。

## 5. 公共参数部分锚定：只换两个能量系数，窗口就变了

运行脚本：[`experiments/run_v03_literature_anchor.py`](files/experiments/run_v03_literature_anchor.py)。数据：[`literature_anchor_grid.csv`](files/results/v0.3/literature_anchor_grid.csv)、[`literature_anchor_summary.json`](files/results/v0.3/literature_anchor_summary.json)。

**公开来源（本轮核对过原始数值）**

- **主机 DRAM 访问**：M. Horowitz, *Computing's Energy Problem (and what we can do about it)*, ISSCC 2014, DOI [10.1109/ISSCC.2014.6757323](https://doi.org/10.1109/ISSCC.2014.6757323)。讲义 “Rough Energy Numbers (45nm)” 给出 DRAM 1.3–2.6 nJ per 64-bit access；取低端 1.3 nJ / 64 bit = **20.3125 pJ/bit**（偏向常规基线的有利一端）。
- **ADC**：C.-H. Chan et al., *A 3.8mW 8b 1GS/s 2b/cycle interleaving SAR ADC with compact DAC structure*, Symposium on VLSI Circuits 2012, DOI [10.1109/VLSIC.2012.6243802](https://doi.org/10.1109/VLSIC.2012.6243802)。1 GS/s、8 bit、3.8 mW ⇒ **3.8 pJ/sample at 8 bit**。它是一款高速 ADC，不是存算阵列的慢速逐列 ADC；这里只拿来当数量级锚点。
- **没有锚定**：DAC（仍为 S1 20 pJ@8b）、模拟单元 0.01 pJ、实例开销、写入/验证、数字 MAC；也**没有**校准 D2D/C2C/读出噪声/I–V/漂移。故称“部分公共参数锚定”，不是完整器件模型或 chip calibration。

**结果（同 W/x、同 v0.2 种子、同质量门槛；只换能量系数）**

| 能量情景 | 128×32 双门位宽 | 256×64 双门位宽 | 512×128 双门位宽 |
|---|---|---|---|
| S1（原始合成） | 10 | 10–11 | 10–12 |
| 仅 ADC=3.8 pJ@8b | 10–13 | 10–14 | 10–14 |
| 仅 host=20.3125 pJ/bit | 10–14 | 10–14 | 10–14 |
| 两者都换（DAC 等仍 S1） | 10–14 | 10–14 | 10–14 |

所有情景的质量通过位宽本身相同（10–14 bit）；双门窗口的移动完全来自转换/搬运能量系数。把 ADC 换成一个公开测量值，或把主机搬运换成 Horowitz 的 DRAM 低端，都会把原来的“窄窗口”推到扫描右端。因此 **S1 的边界是条件性的合成边界，不应被当作工艺或器件极限**。这也直接支持把当前论文定位为仿真器边界/方法学，而不是真实芯片能效论文。

## 6. 本轮新增文件与复现

```powershell
$py = 'C:\Users\dell\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
# v0.3 主体（配对 CI 约 9 分钟；可后台）
& $py -m experiments.run_v03_paired_ci
& $py -m experiments.derive_v03_contrasts
& $py -m experiments.run_v03_coupling
& $py -m experiments.run_v03_p3
& $py -m experiments.run_v03_sparsity
& $py -m experiments.run_v03_literature_anchor
# 图
& $py -m experiments.make_v03_paired_ci_figure
& $py -m experiments.make_v03_coupling_figure
& $py -m experiments.make_v03_sparsity_figure
& $py -m experiments.make_v03_p3_figure
# 回归与冻结校验
& $py -m unittest discover -s tests -v
& $py -m experiments.freeze_v0_2 --check --check-live
& $py -m experiments.freeze_v0_3 --check --check-live
```

- 新增模块：`pnmodel/instances.py`、`pnmodel/policy.py`、`pnmodel/stats.py`；新增实验脚本均在 `experiments/run_v03_*.py`、`make_v03_*_figure.py`、`derive_v03_contrasts.py`。
- 新增测试：[`tests/test_policy_v03.py`](files/tests/test_policy_v03.py)、[`tests/test_v03_artifacts.py`](files/tests/test_v03_artifacts.py)。
- 图：PN-E5（配对 CI）、PN-E6（噪声—能量耦合）、PN-E7（稀疏×形状×量程）、PN-E8（写入/刷新/漂移）；四张均有 `SYNTHETIC` 标牌。PN-E4 与其余 v0.2 图未改。
- v0.2 快照仍未变；v0.3 已另建 `results/frozen-v0.3/` 清单，不覆盖 `results/frozen-v0.2/`。v0.3 的冻结脚本为 `experiments/freeze_v0_3.py`，其 `--check` 验证快照、`--check-live` 同时验证 live v0.3 数据/图/代码；v0.2 作为前置依赖被记录在 v0.3 manifest 中。
- 理论语境：`02-四条理论支柱.md` 把本轮工作放进“存算/计算系统的形式化代价边界”这一条研究线，并与“知识代谢/KMS”分开，不合成未经证实的统一理论。

## 7. 明确的局限

- S1 不是器件实测；公共参数只锚定了 ADC 与 host 两个量级的点值，没有做温度、工艺、频率、面积或非理想性的联合校准。
- v0.3 的 MNIST 配对重复是 10 个模拟实例、固定训练模型与测试集；bootstrap 只量化实例/噪声变异。所有 CI 都不含重训或数据抽样不确定性。
- 漂移用线性读扰模型，D2D 是对数正态式的乘性扰动；没有 retention/时间维度、温度、写入随机性或器件间的真实相关性。
- 校准是 128 个合成随机向量的逐列仿射黑盒校准；不是芯片级开关电容校准，也不保证在其他任务/量程上有效。
- 受控 GEMV 的 64 个测试向量、B=1 能量口径与三个压力情景是说明机制的设计，不是工作负载排行榜。
- P3 的 online 行仅验证写入调度账本，不包含真实的权重更新/训练算法。
- v0.3 没有新增硬件实测，也没有把结果推广到 P1/P2 的实证确认。定位详见 [POSITIONING.md](POSITIONING.md)。
