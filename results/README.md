# PN-02 实验结果

> **v0.2 已冻结（2026-12-21，Asia/Shanghai）；v0.3 已单独冻结（2026-12-23，Asia/Shanghai）。** 本文件是冻结配置台账与结果读法；v0.2 的不可变快照、逐文件 SHA-256 和校验入口在 [`frozen-v0.2/`](frozen-v0.2/README.md) 与 [`frozen-v0.2/MANIFEST.json`](frozen-v0.2/MANIFEST.json)，v0.3 的在 [`frozen-v0.3/MANIFEST.json`](frozen-v0.3/MANIFEST.json)（`python -m experiments.freeze_v0_3 --check`）。冻结后新增的 MNIST 消融见 [第 7 节](#7-冻结后追加mnist-误差源消融)。v0.3 的多种子配对 CI、噪声—能量耦合、P3、稀疏扩展与公共参数部分锚定见 [第 8 节](#8-v03-冻结后分析不入-v02-快照)，详细报告在 [`v0.3/README.md`](v0.3/README.md)。这些都不属于 v0.2 快照。
>
> **证据等级：合成情景 S1，不是实测芯片。** 所有受控 GEMV 能耗数字都由 `experiments/scenario.py` 的假设参数算出；MNIST 的任务准确率来自真实测试集，其能耗仍是 S1 合成数。结果用来测试仿真器和定位模型内部边界，不能引用为某款芯片、器件或工艺的真实能效，也不能外推为 P1/P2 已被实证确认。

复现环境为带 NumPy 与 Pillow 的 DSH Python（默认 `python` 没有这两个包）：

```powershell
$py = 'C:\Users\dell\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'
& $py -m unittest discover -s tests -v
& $py -m experiments.run_gemv_controls
& $py -m experiments.make_gemv_figures
& $py -m experiments.run_mnist_mlp
# 由冻结扫描派生窗口机制数据与图（不重跑仿真）：
& $py -m experiments.window_analysis
& $py -m experiments.make_window_figure
```

## 0. 冻结登记与完整配置

### 0.1 冻结范围、版本与哈希

- 冻结版本：`PN-02 results v0.2`；配置/结果 provenance：`synthetic:PN-S1-illustrative-v0.1`。
- 冻结对象：下列 9 个结果数据文件与 3 张 v0.2 结果图；另复制生成它们的关键代码、配置与测试源文件（逐项列在 `MANIFEST.json`）。
- 数据文件：`gemv_grid_sweep.csv`、`gemv_noise_sweep.csv`、`gemv_sparsity_sweep.csv`、`gemv_summary.json`、`window_decomposition.csv`、`window_mechanism_summary.json`、`mnist_mlp_checkpoint.npz`、`mnist_mlp_results.json`、`mnist_training_history.json`。
- 图：`figures/PN-E1-精度与转换预算边界.png`、`figures/PN-E2-稀疏性与阵列利用率.png`、`figures/PN-E3-v0.2-阵列规模窗口机制.png`。这三张图都带 `SYNTHETIC` 标签。
- 快照目录为 [`frozen-v0.2/`](frozen-v0.2/README.md)：包含冻结时本说明的副本、数据/图/代码副本、`MANIFEST.json` 和 `SHA256SUMS.txt`。`python -m experiments.freeze_v0_2 --check` 重新校验快照。
- 冻结后新产生的消融不进入快照，单独放在 `results/mnist_ablation_*` 与 `results/frozen-v0.2/` 之外；`figures/PN-E4-*` 属冻结后补充图。
- 运行环境：Python 3.12.14、NumPy 2.3.5、Pillow 12.3.0、Windows 11 x64。环境仅用于复现，不改变模型定义。

### 0.2 S1 合成情景：唯一能量参数来源

以下所有系数均以 pJ 计，并且**全部是作者为测试内部一致性而手工设定的合成值**。来源字段是 `synthetic:PN-S1-illustrative-v0.1`；没有一项取自芯片实测、器件数据表或 Horowitz 2014。Horowitz 只作为“搬运、计算、转换处在不同数量级”的背景引用，不能为这些数字背书。

| 参数 | S1 值 | 作用位置 |
|---|---:|---|
| `e_host_pj_per_bit` | 2.0 | 主机可见边界每移动 1 bit |
| `e_digital_mac_pj` | 0.2 | 数字基线每个实际执行的 MAC |
| `e_digital_control_pj_per_pass` | 50.0 | 数字基线每个 pass 的发射/控制 |
| `e_analog_cell_pj` | 0.01 | 模拟阵列每个被激活的（驱动行×转换列）槽位 |
| `e_analog_control_pj_per_pass` | 50.0 | 模拟候选每个 pass 的控制 |
| `e_dac_pj_at_ref` | 20.0 | 每个 DAC 转换样本，基准 8 bit |
| `e_adc_pj_at_ref` | 400.0 | 每个 ADC 转换样本，基准 8 bit |
| `converter_ref_bits` | 8 | 上述转换基准位宽 |
| `converter_energy_exp2` | `True` | 转换能量按 `2^(bits−8)` 缩放（显式假设） |
| `e_dac_instance_pj` | 2.0 | 每个活跃 DAC 实例、每个 pass 的实例开销 |
| `e_adc_instance_pj` | 5.0 | 每个活跃 ADC 实例、每个 pass 的实例开销 |
| `e_weight_program_pj` | 1.0 | 每权重每次编程 |
| `e_weight_verify_pj` | 0.2 | 每权重每次验证 |
| `write_attempts` | 1.2 | 含重试的期望写入尝试数 |

换算关系：含验证/重试的单权重写入成本为 `(1.0 + 0.2) × 1.2 = 1.44 pJ`；DAC 的 `e_DAC(b)=20·2^(b−8)` pJ，ADC 为 `400·2^(b−8)` pJ。`E_conv` 还包含实例开销：v0.2 的默认共享方式是 DAC `per_row`、ADC `per_column`（没有分时共享结果），因此每次转换对应一个活跃实例访问。

### 0.3 四组实验的位宽、位向量、阵列与开关

| 实验 | 逻辑阵列形状 | 输入/权重/输出位宽 | DAC/ADC 位宽 | 批大小 B | R | 共享与稀疏开关 |
|---|---|---|---:|---:|---:|---|
| 形状×位宽网格（PN-E1/E3） | 8 个形状，见 §0.4 | 12 / 12 / 16 bit | 同步扫 `4, 6, 8, 9, 10, 11, 12, 13, 14` | 1 | 1000 | DAC `per_row`、ADC `per_column`；零输入跳过=关；列门控=关 |
| 噪声扫描 | 256×64 | 12 / 12 / 16 bit | DAC=ADC=11 bit | 1 | 1000 | 同上；噪声设置见 §0.4 |
| 稀疏扫描 | 256×64 | 12 / 12 / 16 bit | DAC=ADC=10 bit | 1 | 1000 | `dense_drive`: 两项均关；`sparse_aware`: 两项均开；基线 dense/CSR |
| MNIST MLP | 层 1 `784×64`，层 2 `64×10` | 8 / 8 / 8 bit（两层） | DAC=ADC=8 bit（两层） | 准确率：每个 `run_gemv` chunk=250；能耗：100 | 1000 | DAC `per_row`、ADC `per_column`；稀疏开关均关 |

补充：

- 受控 GEMV 的物理阵列 `rows=K, cols=N`，无 padding；`input_range=weight_range=1.0`；`adc_range=output_range=max(64, 8·sqrt(rows/3))` 是归一化电流/激活量程。这个量程规则是 v0.2 扫描的共同输入；形状越大，量程越大。
- `g_min=0.05`、`g_max=1.0`；权重按有符号对称 8/12 bit 量化后映射到差分电导对 `G+−G−`；零权重映射到 `G+=G−=g_min`，不是物理零电导。
- 噪声扫描默认值是：`d2d_rel_sigma=0`、`c2c_rel_sigma=0`、`read_noise_rel_std=0`、`iv_nonlinearity=0`、`drift_per_read=0`；网格、稀疏、MNIST 名义条件都使用这些零值。v0.2 **没有**漂移实验结果。
- MNIST 校准：使用训练集前 2,000 张（`x_train[:2000]`）的 float64 预激活/激活；`|pre|` 或 ReLU 激活的 0.9999 分位乘 1.05。冻结值：`input_range_1=1.0`，`weight_range_1=0.5658124685`，`adc_range_1=23.1176814414`，`input_range_2=21.4709374592`，`weight_range_2=0.8687180281`，`adc_range_2=30.7324127806`；`output_range=adc_range`（逐层）。完整精度见 `mnist_mlp_results.json` 的 `calibrated_ranges`。
- MNIST 模型：784→64 ReLU→10；偏置在数字域用 float 加法；训练 10 epoch、全 60k、batch=128、Adam `lr=1e-3`、β=(0.9,0.999)、ε=1e-8、He 初始化、无 weight decay、平均交叉熵；无早停，取第 10 epoch。训练/测试为 MNIST 60,000/10,000 张，像素先 `pixels/127.5−1` 变到 `[−1,1]`。

### 0.4 基线、写入调度与归属规则

- 基线配置 `BaselineConfig`：`reads_weights_per_call=True`、`skip_zero_macs=True`、`sparse_weight_storage=False`（网格/噪声/MNIST）；稀疏扫描额外跑 `sparse_weight_storage=True` 的 CSR 压缩权重基线。稠密权重每调用读取 `K·N·weight_bits` 位；CSR 读数为 `nnz·(weight_bits+列索引位)+(K+1)·行指针位`，具体取整见 `pnmodel.crossbar._weight_read_bits`。批内权重只读一次，输入 `B·K·input_bits` 位、输出 `B·N·output_bits` 位。
- 数字基线能量：`E_act = n_exec × 0.2 pJ`，`E_mov = (主机输入+输出+权重) × 2 pJ/bit`，`E_conv=0`，`E_oh = B × 50 pJ`，`E_wr=0`，`E_setup=0`。`n_exec=N_use`（`skip_zero_macs=True`）。
- 模拟候选能量：`E_act=n_exec×0.01 pJ`，`E_oh=B×50 pJ`，`E_mov=(主机输入+输出+K·N·weight_bits/R × 1_{initial_program})×2 pJ/bit`，`E_conv` 按 §0.2 逐转换事件与实例访问相加，`E_setup=K·N×1.44 pJ`（再除 R 计入每评估），`E_wr=0`（static inference、`refresh_fraction_per_eval=0`）。
- 写入调度（所有 v0.2 扫描固定）：`mode="static_inference"`、`R=1000`、`initial_program=True`、`include_verify_retry=True`、`refresh_fraction_per_eval=0.0`、`weights_per_update=0`（不适用）。所以 v0.2 **没有**在线写入/刷新代价实验；P3 未被检验。P2 的位置/能量结论仅到静态推理。
- 归属：`E_setup` 只由模拟候选首次编程产生（基线把权重视为已在主存，不计 setup，却每次调用计权重搬运）。`E_mov` 中模拟候选的首次权重下载按 `1/R` 摊到每次评估；数字基线权重搬运不摊销。`E_wr=0` 是实际计算出来的 0，不是省略项。`E_unexplained` 在合成模型里若出现即报错/不生成结果；本报告全部账本由 `EventLedger` 分项生成。
- 零输入/零权重/稀疏的定义按 `01-形式模型.md §2.5`：`N_use` 是数字量化后输入和权重都非零的 MAC；`N_exec` 是每 pass 驱动行×转换列；`E_wconv` 的每个 DAC/ADC 事件都计入，即使对应零权重。

### 0.5 随机种子登记

所有 RNG 是 `numpy.random.default_rng`（PCG64）；输入/权重独立于运行噪声种子生成。`gemv_*_sweep.csv` 的 `seed` 列是**运行**种子；数据生成种子按下表复算。

| 实验 | 数据生成种子 | 运行种子 | 备注 |
|---|---|---|---|
| 形状×位宽网格 | `default_rng(2026 + i)`，`i=0..7` | `7000 + 100·i + bits` | 每个形状先生成 `W~U(−1,1; K×N)`，再生成 `x~U(−1,1; 1×K)`；位宽 `bits∈{4,6,8,9,10,11,12,13,14}` |
| 噪声扫描 | `default_rng(809)` | 每个条件 `4400` | 先生成 `W~U(256×64)`，再生成 `x~U(1×256)`；所有族使用同一 run seed |
| 稀疏扫描 | `default_rng(1010)` | 每个条件 `5500` | 先生成 `W_dense~U(256×64)`，再生成 `x_dense~U(1×256)`；再按顺序调用零掩码 RNG（见下） |
| MNIST 训练 | `default_rng(42)` | — | 同一 RNG 依次：He 初始化 W1、W2；每 epoch 的样本置换；Adam 无随机性；无 dropout |
| MNIST 推理 | 不用 RNG 生成数据 | chunk 起点 `s=0,250,…,9750`：层 1 `seed=10000+s`，层 2 `seed=10000+s+1` | 逐 chunk 调用 `run_gemv`；每个 chunk 的 D2D 数组由该 chunk 的 run seed 重新抽样 |
| MNIST 能耗样本 | 测试集前 100 张 | `energy_for_batch(seed=123)`：层 1=123，层 2=124 | 与准确率所用的 chunk 种子不同；配对的两条流水线共用同一组调用种子 |

形状索引：`0=64×32，1=128×32，2=128×64，3=256×32，4=256×64，5=256×128，6=512×64，7=512×128`。因此例如 256×64、10 bit 的运行种子是 `7000+400+10=7410`；CSV 可逐行核对。

噪声扫描的递增水平（所有 run seed=4400）：

- D2D 与 C2C：`0, 0.001, 0.002, 0.003, 0.004, 0.006, 0.010, 0.016`（无量纲相对标准差）。
- 读出噪声：`0, 0.00005, 0.0001, 0.0002, 0.0005, 0.001, 0.002`（相对满量程，`read_full_scale=g_unit·input_range·rows·weight_range`）。
- I–V 非线性：`0, 0.002, 0.005, 0.010, 0.020, 0.040, 0.080`（`V_eff=V·(1+λ·(V/input_range)^2)`）。
- 组合五档（四元组按 D2D, C2C, read, I–V）：`none=(0,0,0,0)`；`mild=(.001,.001,.00005,.002)`；`medium=(.002,.002,.0001,.005)`；`strong=(.004,.004,.0002,.01)`；`extreme=(.008,.008,.0004,.02)`。注意这是**受控 GEMV 扫描**的 strong，与 MNIST 的 strong 数值不同。
- 稀疏零掩码的 RNG 调用顺序（会改变结果，禁止重排）：先 `_zero_random(x_dense, 0.5, rng)` 得 `input_random_zero_50`，再 `_zero_random(W_dense, 0.5, rng)` 得 `weight_random_zero_50`；`weight_columns_zero_50` 直接把 `W_dense` 的第 `0..31` 列置零（N=64）。
- MNIST 噪声（v0.2）：`mild=(.002,.002,.0001,.005)`，`strong=(.008,.008,.0005,.03)`（D2D, C2C, read, I–V）；均为两层同开、`drift=0`。**D2D 不是整场测试共用同一块阵列**：因为每个 250 张 chunk 用新 run seed，D2D 数组逐 chunk 重抽；C2C/读出噪声按每次读取抽样。这是 v0.2 的离散试验约定，不是同一实体芯片的长时测试。

### 0.6 结果读法的固定约定

- 受控 GEMV 质量门：相对 L2 误差 ≤1%（`analog_relative_l2_error`）；收益门：`E_analog < E_digital` ⇔ `χ_C<1`。两门同时成立才 `both_gates=True`。
- `E_digital` 使用同形状、同位宽、同批大小、同输入/输出的显式搬运基线；不是“零搬运”假想。数字基线和模拟候选都做输入/权重/输出量化，只有模拟路径额外经过 DAC/ADC（网格中 DAC/ADC 与数字位宽分别声明）。
- 所有能耗分解之和等于 `E_total`，不含任何 `unexplained` 项（0 项）；`E_conv_share_analog` 可直接复算。
- 图标签：PN-E1、PN-E2、PN-E3 均带 `SYNTHETIC` 标牌与 `SYNTHETIC SCENARIO S1` 页眉；PN-F1 是概念架构示意图，不是数据结果图，不在此列。

## 1. 受控 GEMV：精度门槛与转换预算门槛

![PN-E1：精度与转换预算边界](../figures/PN-E1-精度与转换预算边界.png)

数据：`gemv_grid_sweep.csv`，8 个形状 × 9 个 DAC/ADC 位宽 = 72 次运行；无噪声；DAC/ADC 位宽同步变化（均按 §0.3/0.5 的种子）。

| 形状 K×N | 质量过门位宽（≤1%） | `χ_C<1` 的位宽 | 双门通过位宽 |
|---|---:|---:|---:|
| 128×32 | 10–14 | 4、6、8–10 | **10** |
| 256×64 | 10–14 | 4、6、8–11 | **10–11** |
| 512×128 | 10–14 | 4、6、8–12 | **10–12** |

完整 8 个形状的结果见 `gemv_summary.json`。64×32 在扫描范围内**没有**双门通过点：8 bit 的 χ_C=0.29 但误差 6.7% 不达标；11 bit 的误差 0.69% 达标，但 χ_C=2.28、转换成本已经超过余量。更大的形状把“质量可行 + 净收益”的窗口向右拓宽。这是合成模型内的结果，不能证明真实工艺的转换器阈值就是 11/12 bit。

### 1.1 为什么窗口会移动：不是“更大的阵列更神”，而是两类成本缩放不同

![PN-E3：阵列规模窗口移动机制](../figures/PN-E3-v0.2-阵列规模窗口机制.png)

`window_decomposition.csv` 由冻结网格派生（3 个形状 × 6 个位宽 = 18 行，逐项列出模拟候选的 `E_act / E_mov / E_conv / E_wr / E_oh / E_setup/R` 绝对值与份额，以及基线分项）；`window_mechanism_summary.json` 记录 10 bit 的规模账。**所有显示的运行 E_wr=0**（static inference、无刷新）；E_oh 只有 50 pJ/pass，E_act 与 E_setup/R 也很小，故份额图上主要看到紫色的 E_conv 与橙色的 E_mov。

10 bit 时同一转换位宽下的三项数额：

| 形状 | 基线权重搬运 bits/次 | DAC+ADC 事件 | E_conv / pJ | 转换余量 B_C / pJ | χ_C | 双门窗口 |
|---|---:|---:|---:|---:|---:|---:|
| 128×32 | 49,152 | 160 | 61,856.0 | 98,978.0 | 0.625 | 10 |
| 256×64 | 196,608 | 320 | 123,712.0 | 395,898.4 | 0.312 | 10–11 |
| 512×128 | 786,432 | 640 | 247,424.0 | 1,583,644.8 | 0.156 | 10–12 |

同一位宽、10 bit 时模拟候选的能量份额（行和因四舍五入为 100%）：

| 形状 | E_act | E_mov | E_conv | E_wr | E_oh | E_setup/R |
|---|---:|---:|---:|---:|---:|---:|
| 128×32 | 0.062% | 6.341% | **93.513%** | 0.000% | 0.076% | 0.009% |
| 256×64 | 0.124% | 6.478% | **93.343%** | 0.000% | 0.038% | 0.018% |
| 512×128 | 0.246% | 6.746% | **92.953%** | 0.000% | 0.019% | 0.035% |

`window_decomposition.csv` 有 8、9、10、11、12、13 bit 的全部份额：8 bit 时 E_conv 约 77–79%、E_mov 约 21–22%；13 bit 时 E_conv 已 >99%、E_mov <1%。表中占位较大的 E_act 仍只有 0.06–0.25%，E_oh 50 pJ/pass 与 E_setup/R 更小；E_wr 在所有行精确为 0。

机制只有三条（都来自 S1 的显式假设，不是普适物理定律）：

1. **规模使余量以约 `K·N` 增长，但使转换账单以 `K+N` 增长。** 基线每次调用搬 `K·N` 个权重，K、N 各翻倍时权重搬运比特与转换余量约 ×4；而驱动行数 `K` 加转换列数 `N` 只是 ×2，DAC+ADC 事件与 `E_conv` 也约 ×2。于是同一位宽下 `χ_C=E_conv/B_C` 约减半，收益门的右侧上界每次多走约 1 bit（10→11→12）。
2. **位宽每 +1，转换账单约 ×2，基线不变。** S1 中 `e_DAC(b), e_ADC(b) ∝ 2^(b−8)`（显式假设），而 `E_B` 不吃 DAC/ADC 位数；所以 `χ_C` 每升 1 bit 约翻倍，直到越过 1。E_conv 在显示份额中从 8 bit 的约 77–79% 升到 13 bit 的 99% 以上；E_mov 从约 21% 缩到 <1%。`E_act`、`E_oh`、`E_setup/R` 合计通常 <1%。
3. **质量门给出左边界，转换预算给出右边界。** 本网格的三形状在 9 bit 时相对 L2 仍 >1%、10 bit 起才过质量门；10 bit 之后精度继续改善，但 `χ_C` 升高并越过 1。窗口的移动主要是右边界移动，不是质量门槛变化。三个形状的 `E_wr` 都是 0，因此“写入/刷新”不是这条窗口的解释项——这要等 P3 类在线写入调度真正打开时才进入。

需要注意的反事实条件：如果基线不是每次搬大权重（例如权重复用/片上驻留改变），或者转换器能量不按 `2^(b−8)` 而是别的规律，窗口数值都会变。PN-E3 只是在**冻结的 S1、R=1000、B=1、12/16-bit 数字口、默认共享方式**下解释这份冻结数据。

## 2. 噪声与非线性：先过质量门，才能谈能效

数据：`gemv_noise_sweep.csv`；256×64；DAC=ADC=11 bit；无噪声基准相对 L2 误差 0.419%，`χ_C=0.623`，双门通过。每次只打开一个噪声源，另加逐步加强的组合扰动。相对误差随扰动增强而上升：

| 扰动族 | 首个质量失败的声明强度 | 该点相对 L2 误差 |
|---|---:|---:|
| D2D 相对标准差 | 0.010 | 1.26% |
| C2C 相对标准差 | 0.010 | 1.25% |
| 读出噪声（相对满量程） | 0.0002 | 1.20% |
| I–V 非线性系数 | 0.020 | 1.57% |
| 四者组合 | strong | 1.57% |

**关键限制：** v0.2 的噪声只改变数值结果，不改 `E_conv`；没有模拟“为恢复精度而提高位数、重复读取或增加校正”的能量。因此这张表只检验 **P2 的质量支路**，还没有检验“非线性会抬高转换能量”的能效支路。`noise_first_failed_level` 在 `gemv_summary.json` 中，完整曲线在 CSV。

## 3. 稀疏：同样 50% 零，被跳过的阵列工作不同

![PN-E2：稀疏性与阵列利用率](../figures/PN-E2-稀疏性与阵列利用率.png)

数据：`gemv_sparsity_sweep.csv`；256×64；10-bit 转换；对照表取 `array_mode=sparse_aware`（跳过零输入行 + 门控全零权列）与 `baseline_storage=csr_weight_storage`（数字基线用 CSR 权重压缩）。`N_use` 是数字量化后输入与权重都非零的有效 MAC；`N_exec` 是被驱动行×转换列的阵列槽位。

| 变体 | N_use | 活跃权重列 | N_exec | DAC 事件 | ADC 事件 | χ_C | 相对 L2 | 质量 ≤1% |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 稠密 | 16378 | 64 | 16320 | 255 | 64 | 0.206 | 0.683% | 是 |
| 输入随机 50% 零 | 8061 | 64 | 8064 | 126 | 64 | 0.189 | 1.25% | **否** |
| 权重随机 50% 零 | 8099 | 64 | 16320 | 255 | 64 | 0.413 | 1.21% | **否** |
| 权重整列 50% 零 | 8188 | 32 | 8160 | 255 | 32 | 0.239 | 0.644% | 是 |

- 随机权重零后每列几乎仍有非零值，`column_gating` 无法省 ADC 或阵列槽位，N_exec 与稠密配置相同。同一稀疏度下改用整列零，活跃列和 ADC 事件从 64 降到 32，N_exec 降到约一半。
- 输入零只有在 `skip_zero_input_rows=True` 时才减少驱动行与 DAC 事件；`skip_zero_input_rows=False` 时阵列仍逐行驱动，不能把数字基线的零跳过当作模拟阵列也自动跳过。`skip_zero_input_rows` 与 `column_gating` 都在配置与结果中明确记录。
- 权重零映射到 G⁺=G⁻=g_min>0；在 `tests/test_crossbar.py` 中专门验证了“零权重不是零电导”。独立 C2C/D2D 会让差分对不平衡并留下残余电流。
- 固定 ADC 量程下，输入/权重随机零把输出方差压小，相对误差升到 1.25%/1.21%，于是质量门先失败。这不是“稀疏必然更准”的反例，而是**稀疏、量化动态范围、质量约束必须一起报**的例子。把 ADC 量程或质量门槛换掉，边界也会变。

注意：这一扫描只用了 50% 的构造性模式，不能代替多种稀疏度、多种矩阵形状的完整 P1 检验；目前只能说明仿真器把三种稀疏机制分开，并给出一个清晰的结构化反例。

## 4. 小规模 MNIST MLP：任务质量通过，但 S1 能量账没赢

数据：`mnist_mlp_results.json`；标准 MNIST 60k 训练 / 10k 测试；MLP 784→64（ReLU）→10；10 epoch；偏置保留在数字域；权重/输入/DAC/ADC/输出均按 8 bit 量化。校准细节见 §0.3。完整训练与推理可复现（种子 42 与 §0.5 的 chunk 种子）。

| 路径 | 测试准确率 | 对 float 的 logit RMSE | 对 float 的预测不一致数 |
|---|---:|---:|---:|
| float 参考 | 96.58% | — | — |
| 显式搬运数字基线 | 96.58% | 0.140 | 23 |
| 模拟 CIM（无噪声） | 96.58% | 0.140 | 23 |
| 模拟 CIM（mild 噪声） | 96.58% | 0.201 | 41 |
| 模拟 CIM（strong 噪声） | 96.38% | 0.732 | 153 |

- 在**无噪声且量化网格相同**的 8-bit 设置里，模拟路径与数字基线得到同一组 logits；它们与 float 有 23/10000 个预测不一致，但总准确率恰好相同。这不是“CIM 更准”。
- mild/strong 扰动按 §0.5（D2D, C2C, read, I–V）：`(0.002,0.002,0.0001,0.005)` 和 `(0.008,0.008,0.0005,0.03)`。强扰动使准确率降到 96.38%，logit RMSE 升到 0.732；这是固定种子下的单次任务级验证，不是窄置信区间的结论。
- **能耗：** 取一批 100 张测试图，`R=1000`、`static_inference`，一次编程摊销到 1000 个这样的 batch。模拟候选 6,399,502 pJ/batch（63,995 pJ/样本），数字基线 3,276,255 pJ/batch（32,763 pJ/样本）；模拟/数字 = **1.953×**，**χ_C=2.796，收益门不过**。模拟候选的 `E_conv=4,862,600 pJ` 占 76.0%，主要来自两层合计 84,800 个 DAC 转换和 7,400 个 ADC 转换（batch 100）。噪声/非线性开关不改变 v0.2 的任何能耗分项；它们的误差归因见冻结后的 §7。
- 此结果**不支持**“CIM 在 MNIST 上更差”的一般结论。它只说明：在这组 8-bit、batch=100、S1 合成参数下，转换器成本把收益门吃掉了；基线通过批内复用摊薄权重搬运、模拟候选每样本逐向量 pass，这些是明示的模型条件。换位宽、阵列、批或更真实的 ADC 电路模型都应重算。

## 5. v0.2 输出文件

| 文件 | 内容 |
|---|---|
| `gemv_grid_sweep.csv` | 受控 GEMV 的形状×DAC/ADC 位宽扫描，72 行 |
| `gemv_noise_sweep.csv` | D2D、C2C、读出噪声、I–V 非线性及组合扰动，35 行 |
| `gemv_sparsity_sweep.csv` | 4 种稀疏变体 × 2 种阵列策略 × 2 种基线存储，16 行 |
| `gemv_summary.json` | 扫描汇总、位宽窗口、S1 参数、首个质量失败水平 |
| `window_decomposition.csv` | 3 个形状 × 6 个位宽的能量绝对值/份额与基线分项，18 行 |
| `window_mechanism_summary.json` | 10-bit 规模账、形状翻倍比率、边界汇总 |
| `mnist_mlp_results.json` | 准确率、logit 误差、能量分解、校准范围 |
| `mnist_mlp_checkpoint.npz` | 784-64-10 权重与偏置（float64 保存；训练权重先以 float32 更新后转存） |
| `mnist_training_history.json` | 前 2000 张测试图上的逐 epoch 诊断 |

图：`figures/PN-E1-精度与转换预算边界.png`、`figures/PN-E2-稀疏性与阵列利用率.png`、`figures/PN-E3-v0.2-阵列规模窗口机制.png`。三张结果图均带 `SYNTHETIC` 标签；PN-F1 是概念架构图，不计入结果图。

## 6. v0.2 没有做到什么

没有电路级 DAC/ADC、IR drop、潜行路径、交叉阵列寄生或晶体管级代价；没有训练过程（P3 的写入强度扫描尚未做）；没有漂移实验结果；没有把噪声与转换能量耦合；没有用实测器件参数校准；没有把 MNIST 当排行榜。所有“结果”都只属于合成情景 S1 和这版仿真器。

---

## 7. 冻结后追加：MNIST 误差源消融

> **状态：冻结后追加，不属于 `frozen-v0.2`；证据等级仍是“真实 MNIST 测试准确率 + S1 合成能耗”。** 数据：`mnist_ablation_results.json`、`mnist_ablation_conditions.csv`；图：`figures/PN-E4-MNIST消融与误差归因.png`。模型权重、数据划分、8-bit 位宽、校准范围与推理 chunk 种子沿用 v0.2；本实验不重训模型、不改冻结快照。

**设计。** 主实验以 v0.2 的 **8-bit 量化基座**（输入/权重/输出和 DAC/ADC 都是 8 bit，无随机/非线性）为公共起点，分别在基座上只追加一组非理想性：

- `quant_only`：量化基座，无随机/非线性项；
- `d2d_c2c`：只加 D2D 与 C2C；
- `read_nl_drift`：只加读出噪声、I–V 非线性、漂移；
- `all`：五类全开。

另把五个单因子分别打开（`d2d_only / c2c_only / read_noise_only / iv_nonlinearity_only / drift_only`），以拆开组内贡献。这里“只开 X”指**相对 8-bit 基座只增加 X**；8-bit 量化始终在底座里，因为 v0.2 的模拟路径本来就不能绕过这些量化器。为了直接回应字面上的“只留 DAC/ADC 量化”，另做一条**高精度端口隔离** `dac_adc_only_hp`：数字输入/权重/输出改为 24 bit、DAC/ADC 仍 8 bit、无随机项；它换了数字端口位宽，因此其能耗不等于 1.953× 配置的能耗，只用于质量归因。

本消融的强扰动固定为 `D2D=0.008`、`C2C=0.008`、`read_noise=0.0005`（相对满量程）、`I–V 非线性=0.03`、`drift_per_read=0.0002`。D2D/C2C/读出/非线性取 v0.2 的 strong 档；v0.2 没有漂移实验，这里的漂移强度是冻结后**新声明**的合成强度。`drift_per_read` 的语义是：每个 250 张 chunk 内第 b 次读取乘 `max(0,1−0.0002·b)`，`run_gemv` 每个 chunk 从 `read_index=0` 重新开始；D2D 在该 chunk 的 run seed（`10000+chunk_start`）下生成，因此不同 chunk 是不同 D2D 抽样，不是同一块物理阵列的整场测试。全 10k 测试、chunk=250、层 1/2 的种子沿用 §0.5。

**指标定义。** `P99_abs` 是层输出相对 float64 参考的绝对逐元素误差的 99 分位（跨 10,000 样本×该层单元；线性插值）；层 1 是 ReLU 后 hidden，层 2 是含偏置的 logits。表中 `%RMS` 为 P99 除以该层 float 输出的 RMS。`ΔQ = accuracy_float − accuracy_condition`，**正=掉点，负=本次抽样里略升**。这是单次固定种子消融，没有置信区间。

### 7.1 主条件：P99 变了，top-1 才不一定动

![PN-E4：MNIST 消融与误差归因](../figures/PN-E4-MNIST消融与误差归因.png)

| 条件 | 测试准确率 | ΔQ (pp) | logit RMSE | 层 1 P99 abs / %RMS | 层 2 P99 abs / %RMS | 对 float 预测翻转数 |
|---|---:|---:|---:|---:|---:|---:|
| `quant_only` | 96.58% | 0.00 | 0.1396 | 0.1268 / 3.69% | 0.3502 / 5.34% | 23 |
| `d2d_c2c` | 96.61% | −0.03 | 0.1756 | 0.1508 / 4.38% | 0.4600 / 7.01% | 30 |
| `read_nl_drift` | 96.25% | **+0.33** | 0.7112 | 0.5497 / 15.98% | 1.8450 / 28.13% | 151 |
| `all` | 96.41% | **+0.17** | 0.7176 | 0.5543 / 16.12% | 1.8716 / 28.54% | 154 |

### 7.2 单因子：读出噪声是最大项，但 ΔQ 不与 P99 同序

| 条件 | 准确率 | ΔQ (pp) | logit RMSE | 层 1 P99 abs / %RMS | 层 2 P99 abs / %RMS | 翻转数 |
|---|---:|---:|---:|---:|---:|---:|
| `read_noise_only` | 96.27% | +0.31 | 0.6810 | 0.5144 / 14.96% | 1.7403 / 26.53% | 141 |
| `drift_only` | 96.61% | −0.03 | 0.3820 | 0.4205 / 12.23% | 1.2931 / 19.72% | 27 |
| `iv_nonlinearity_only` | 96.63% | −0.05 | 0.2856 | 0.3813 / 11.09% | 0.8042 / 12.26% | 29 |
| `d2d_only` | 96.60% | −0.02 | 0.1592 | 0.1394 / 4.05% | 0.4126 / 6.29% | 30 |
| `c2c_only` | 96.60% | −0.02 | 0.1579 | 0.1391 / 4.04% | 0.4061 / 6.19% | 25 |
| `quant_only`（基座，重复列出） | 96.58% | 0.00 | 0.1396 | 0.1268 / 3.69% | 0.3502 / 5.34% | 23 |

`dac_adc_only_hp`（24-bit 数字端口、只留 8-bit DAC/ADC）：准确率 **96.62%**、ΔQ **−0.04 pp**、logit RMSE 0.1243、层 1 P99/RMS 2.59%、层 2 4.65%；它说明基座里一部分 logit 误差来自输入/权重/输出位宽本身。其能耗（同一合成参数、换了端口位宽）为模拟/数字 =1.186、`χ_C=1.432`，**不可**与 1.953× 的同架构比例直接比较。

### 7.3 “1.953× 能耗”和“精度持平”分别由什么贡献

1. **1.953× 不是任何随机/非线性开关造成的。** 九个主条件的 `E_analog_total` 在数值上全部相同（6,399,502.23104 pJ/batch；`max−min=0`），`E_digital_total` 也全同（3,276,255.2 pJ/batch）。在 v0.2 的能量模型里，D2D/C2C/读出噪声/I–V 非线性/漂移只进入数值分支，不改变 `E_act/E_mov/E_conv/E_wr/E_oh/E_setup`。
2. **差额是静态转换账单减去计算/搬运节省。** 以 v0.2 同一 batch=100、R=1000 的配对账本：
   - 模拟比数字多花 `E_conv = +4,862,600 pJ`（占模拟总能耗 76.0%）；
   - 省下 `E_act = −927,183.2 pJ`、`E_mov = −812,242.944 pJ`；
   - 加回首次编程摊销 `+73.175 pJ`；`E_wr` 与 `E_oh` 的差为 0。
   - 合计 `+3,123,247.031 pJ`；`6,399,502.231 / 3,276,255.2 = 1.9533×`，`χ_C=2.796`，收益门不过。
3. **“精度持平”是 top-1 这个粗分辨率指标的现象，不是误差消失。** 8-bit 量化基座的 logits 已相对 float 有 RMSE 0.1396、23 个预测翻转，只是总准确率碰巧仍是 96.58%；它的层 2 P99 已是 float RMS 的 5.34%。只加 D2D/C2C 后 P99 继续升到 7.01%、RMSE 0.1756、翻转 30 个，但 top-1 仍为 96.61%。读出噪声把 flips 推到 141、准确率降到 96.27%（ΔQ +0.31pp）；漂移和 I–V 非线性各自的 P99 效应也不小，但它们在这一随机抽样里部分翻转的是原本就错的样本，所以 ΔQ 可出现负值。`all` 的 ΔQ +0.17pp 小于 `read_nl_drift` 的 +0.33pp 也是同一个抽样事实，不应读成“D2D/C2C 能纠错”。
4. **因此 v0.2 的“精度持平”主要说明 top-1 很稳，不说明模拟误差结构稳定；1.953× 则是与噪声无关的转换器结构账。** 若要把它变成对 P2 的统计检验，下一步需要多随机种子/多阵列实例的配对重复和漂移/读出噪声的能量代价模型；当前单次消融不能提供置信区间或因果外推。

### 7.4 冻结后新增文件

| 文件 | 内容 |
|---|---|
| `mnist_ablation_conditions.csv` | 9 个主条件 + 1 个高精度端口隔离条件；逐行含字段、准确率、ΔQ、逐层 P99、能耗与 χ_C |
| `mnist_ablation_results.json` | 完整消融定义、逐层误差统计、9 条件能耗不变量检查、1.953× 的逐项归因、种子与漂移语义 |
| `figures/PN-E4-MNIST消融与误差归因.png` | 分组 P99、单因子 P99/ΔQ、能耗归因瀑布图；带 `SYNTHETIC ENERGY` 标牌 |

复现：`& $py -m experiments.run_mnist_ablation`，然后 `& $py -m experiments.make_mnist_ablation_figure`。该脚本读取 v0.2 checkpoint 与校准范围，仅写冻结后新增文件，不改 v0.2 数据文件。

## 8. v0.3 冻结后分析（不入 v0.2 快照）

> **状态：v0.3 已冻结（2026-12-23，Asia/Shanghai），不与 v0.2 共用快照；v0.2 的 27 个快照条目和本节之前的冻结分析都不动。** v0.3 的不可变快照、逐文件 SHA-256 与校验在 [`frozen-v0.3/MANIFEST.json`](frozen-v0.3/MANIFEST.json)、[`frozen-v0.3/SHA256SUMS.txt`](frozen-v0.3/SHA256SUMS.txt)；`python -m experiments.freeze_v0_3 --check` 验证快照，`--check-live` 同时验证 live v0.3 数据/图/代码。证据等级仍是“真实 MNIST 准确率 + S1 合成能量/非理想性”。完整设计、表格、来源与局限见 [`v0.3/README.md`](v0.3/README.md)；理论纲领见 [`../02-四条理论支柱.md`](../02-四条理论支柱.md)；研究定位见 [`../POSITIONING.md`](../POSITIONING.md)。
>
> **后冻结文档纪律。** 任何 v0.3 代码/数据/图 bug 修复或补充实验必须开 v0.4，不得原地修改 v0.3；`--check-live` 失败不得靠改哈希解决。文档 live 可演进、快照文档副本不可变。见 [`../WORKFLOW.md`](../WORKFLOW.md) 与 [`../ERRATA-v0.3.md`](../ERRATA-v0.3.md)。

- **配对重复（PN-E5）**：10 个固定 D2D 阵列实例 × 8 条件，同 replicate 种子；bootstrap 95% CI。`d2d_c2c` 的 ΔQ 均值 −0.016 pp [−0.036,+0.006] 跨 0，但翻转数 +6.8 [4.4,9.0]、层 2 P99 +0.106 [0.096,0.118]；`read_nl_drift` ΔQ +0.346 pp [0.293,0.396]、10/10 个 replicate 掉点；`all` +0.321 pp [0.269,0.376]。仅 D2D / 仅 C2C 的小负值 CI 略低于 0（<0.05 pp），可能是量化抖动，不能推广为“噪声提高精度”。数据：[`v0.3/paired_ci_summary.json`](v0.3/paired_ci_summary.json)、[`v0.3/paired_ci_replicates.csv`](v0.3/paired_ci_replicates.csv)。
- **噪声—能量耦合（PN-E6）**：受控 GEMV，质量门槛相对 L2≤1%，B=1 能量。量化受限时 ADC 8→10 bit 由 3.195%→0.896%，E 40.4k→117.2k pJ（双门过）；再升 12 bit E=424.4k pJ 已过数字基线 404.7k pJ。随机读出受限时 10→12 bit 仅 2.637%→2.544%；重复 16 次才到 0.776%，但 E=1.661 M pJ=4.10× 基线（质量过、能量门不过）。非线性受限时升位/重复无效，128 向量逐列仿射校准 1.311%→0.950%，均摊 +14.9k pJ/次（总 132.1k pJ，双门过）。数据：[`v0.3/coupling_results.json`](v0.3/coupling_results.json)、[`v0.3/coupling_points.csv`](v0.3/coupling_points.csv)。
- **P3 写入/刷新/漂移（PN-E8）**：1,000 次连续读取、漂移 2e-4/read；无刷新末读数误差 20.27%，平均 10.07%。若要求每次读取≤1%，需 P≤5 次一刷新：E_wr=4,718.6 pJ/次、E_total=137,253 pJ（+3.6%）；若只按平均≤1%，P=10 也过（最坏 1.026%）。验证/重试 1.44→1.00 pJ/权重；online per-sample（B=32）全量更新 E_wr=754,975 pJ/批，占该设置总能量 15.2%。脚本已核对 EventLedger `wr`/`setup` 与账本分项一致；online 行不包含真实训练。数据：[`v0.3/p3_results.json`](v0.3/p3_results.json)。
- **扩展稀疏（PN-E7）**：3 形状 × 5 量程 × 4 模式 × 4 稀疏度 + dense = 255 行。1× base、256×64、50% 零时，权重随机零保持 64 活跃列/N_exec 16,320/ADC 事件 64，误差 1.09%；整列零降为 32 列/N_exec 8,160/ADC 事件 32，误差 0.98%。随机零压缩输出 RMS 约 ∝√(1−s)，固定量程下相对误差上升；缩到 0.25× 基准后 255 行中该档全部≤1%。数据：[`v0.3/sparsity_grid.csv`](v0.3/sparsity_grid.csv)、[`v0.3/sparsity_summary.json`](v0.3/sparsity_summary.json)。
- **公共参数部分锚定**：仅替换 host DRAM=20.3125 pJ/bit（Horowitz 2014 的 1.3 nJ/64 bit 低端）与 8-bit ADC=3.8 pJ/sample（Chan et al. 2012，1 GS/s、3.8 mW），其余仍 S1。三种形状的双门窗口从 S1 的 128×32:10 / 256×64:10–11 / 512×128:10–12 扩为仅 ADC 锚定的 10–13/10–14/10–14，仅 host 或两者均为 10–14；质量通过位宽本身不变。DAC、器件噪声、写入等未校准，不是完整参数校准。数据：[`v0.3/literature_anchor_summary.json`](v0.3/literature_anchor_summary.json)。

图（均带 `SYNTHETIC` 标牌，不属于 v0.2 冻结图）：[PN-E5](../figures/PN-E5-v0.3-多种子配对重复.png)、[PN-E6](../figures/PN-E6-v0.3-噪声能量耦合.png)、[PN-E7](../figures/PN-E7-v0.3-稀疏度形状量程.png)、[PN-E8](../figures/PN-E8-v0.3-写入刷新漂移.png)。所有运行脚本与精确来源见 [`v0.3/README.md`](v0.3/README.md) §6。
