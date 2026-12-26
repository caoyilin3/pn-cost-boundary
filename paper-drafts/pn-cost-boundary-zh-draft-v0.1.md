# 面向存算融合候选的形式化代价边界评估框架：双门、闭合账本与可复现仿真边界

**A Formal Cost-Boundary Evaluation Framework for Compute-in-Memory Candidates: Dual Gates, Closed Ledger, and Reproducible Simulation Boundaries**

**曹译霖 · 独立研究者**

> 工作稿 v0.1 · 2026-12-24 · 证据等级 **T2–T3**（S1 合成仿真 + 公共参数部分锚定）· **非芯片实测**  
> 写作工作台：每节动笔前的断言台账见 [CLAIM-LEDGER.md](CLAIM-LEDGER.md)；参考文献核对见 [REFERENCE-AUDIT.md](REFERENCE-AUDIT.md)；理论骨架与完整推导见 [02-四条理论支柱.md](../02-四条理论支柱.md)。  
> **冻结版本声明：** 本文数值、图与边界结论以 `results/frozen-v0.2/MANIFEST.json` 与 `results/frozen-v0.3/MANIFEST.json` 为准；本文不修改冻结快照，v0.4 未开启。  
> 本文档不声称提出新架构。本文是预印本工作稿；投稿双盲版本前需移除作者信息及可定位仓库链接。

## 摘要

后冯·诺依曼/存算融合讨论常把“算术发生在哪里”“数据搬运是否减少”“总能量是否更省”混成一个结论。本文提出一个面向存算融合候选的**形式化代价边界评估框架**：先把候选是否改变算术执行位置写成结构门，再把计入转换、写入/刷新、I/O 与 setup 摊销后能否严格节省能量写成收益门，并用闭合账本、转换余量 \(B_C\) 与转换预算比 \(\chi_C\) 给出预算等价式。我们在显式理想化（稠密方阵、无跳过/门控、每行 DAC、每列 ADC、指数位宽与线性主项）下推导 \(\chi_C(n,b)\) 的规模—位宽标度命题，列出全部假设与反例条件；进一步把“量化受限→提高位宽、独立随机读出受限→重复读取、确定性非线性受限→校准”写成带假设的引理组。v0.2/v0.3 的冻结实验（S1 合成能量情景）给出条件边界、负结果与对参数假设的敏感性；公共参数只对 host DRAM 与 8-bit ADC 两个能量点值做了部分锚定。本文不报告芯片能效，不主张模拟计算普遍优于数字，也不把存算边界与知识代谢/KMS 合并为统一理论。贡献的最高证据等级为 **T2–T3**。

**关键词：** 存算一体；形式化评估；转换预算；闭合账本；可复现研究；证据分层

**Abstract.** Discussions of post-von Neumann and compute-in-memory (CIM) systems often conflate where arithmetic happens, whether data movement decreases, and whether total energy is actually saved. This paper presents a formal cost-boundary evaluation framework for CIM candidates. We separate a structural gate (where MAC operations execute) from a benefit gate (whether a candidate is strictly cheaper after conversion, writes/refresh, I/O, and setup amortization are charged), and derive an equivalent budget condition using the closed ledger, conversion headroom \(B_C\), and budget ratio \(\chi_C\). Under explicit idealizations—dense square arrays, no skipping/gating, one DAC per row, one ADC per column, exponential bit-width scaling, and stated leading terms—we derive a scale–bit-width proposition for \(\chi_C(n,b)\) together with its assumptions and counterexample conditions. We also state conditional lemmas that couple error sources, mitigation actions, and their energy cost. Frozen v0.2/v0.3 experiments under the synthetic S1 scenario illustrate conditional boundaries, negative results, and sensitivity to two partially anchored public energy coefficients. The evidence level is T2–T3, not T4 silicon measurement. We make no claim of a new architecture, no universal advantage of analog computing, and no unification with knowledge-metabolism/KMS standards.

## 1. 引言

### 1.1 问题

“后冯·诺依曼”“存算融合”“CIM”常被用作同一组主张的缩写：算术离存储更近，数据搬运更少，所以系统会更省能。但这三句话是不同的命题。数据搬运是否原本就是主导项，是一个假设而不是公理；把 MAC 放进阵列改变了执行结构，并不自动等于扣除了 DAC/ADC、写入/刷新、I/O 与外围之后的净收益；系统总能量下降，也不自动意味着任务质量约束仍然成立。

本文所问的是：**对某个声明的候选、基线、工作负载与质量约束，在什么条件下可以说它既改变了执行结构，又真正节省能量？** 我们给出一个可审计、可复现、能被反例击倒的条件边界框架，并用冻结的 v0.2/v0.3 仿真说明它如何工作、在哪里失效、对哪些参数敏感。

### 1.2 现有评估缺口

1. **总能量口径不闭合。** 只报“模拟/数字总能量”会把转换器、写入/刷新、I/O、控制与一次性 setup 的归属藏起来；账本必须闭合，残差必须显式处理。
2. **质量与能量脱节。** 只看 top-1 或只比较均值，会漏掉 P99、翻转数、logit RMSE 与置信区间；质量不达标的“省能”不构成收益。
3. **单种子、单指标。** 单次负 \(\Delta Q\) 可能是抽样波动；确定性的噪声源又没有种子变异，其零宽 CI 不等于零风险。
4. **参数假设不透明。** 合成系数与真实测量常常混用；“只换两个公开系数就改变窗口”的敏感性本身是结果，但不能当成真实工艺阈值。

### 1.3 贡献

本文的六条贡献与后续章节对应如下：

1. **双门形式化（§2、§3）。** 把“存算值不值得”拆成结构门（算术发生在哪里、需要什么转换/读写路径）与收益门（扣除转换、写入/刷新、I/O 与 setup 后是否严格占优）；给出收益门的条件定义。
2. **闭合账本、转换余量与预算等价式（§2）。** 给出
   \[
   E^{\mathrm{total}}=E^{\mathrm{act}}+E^{\mathrm{mov}}+E^{\mathrm{conv}}+E^{\mathrm{wr}}+E^{\mathrm{oh}}+\frac{E^{\mathrm{setup}}}{R},
   \]
   定义 \(B_C:=E_B-(E_C-E_C^{\mathrm{conv}})\)、\(\chi_C:=E_C^{\mathrm{conv}}/B_C\)，并证明 \(B_C>0\) 时 \(E_C<E_B\iff\chi_C<1\)（命题 1.1）。
3. **规模—位宽标度命题（§3）。** 在显式的 A2.1–A2.5 理想化下推导 \(\chi_C(n,b)\) 的主项、规模/位宽推论与反例条件；明确哪些假设被违反后结论失效，不能外推到工艺极限。
4. **误差源—动作—代价耦合引理（§4）。** 给出引理 3.1（独立零均值同协方差读出下 \(\mathbb E\|\bar\varepsilon_r\|^2=\operatorname{Tr}(C)/r\)；固定 D2D/给定输入量化/确定性非线性不衰减；重复读取账本）与引理 3.2（位宽只作用于量化主项，校准只吸收其函数类可表示的确定性分量，最低代价动作依赖误差源），并附 A3.1/A3.2、证明与反例条件。
5. **可复现实验与条件边界（§5）。** 用冻结的 v0.2/v0.3 实验展示：受控 GEMV 的位宽窗口与稀疏/量程边界；MNIST top-1 持平但 S1 能量约 1.95×；10 实例配对 CI、噪声—能量耦合、P3 写入/刷新、稀疏×量程与公共参数部分锚定；并单列负结果。
6. **统计口径与证据分层（§6）。** 给出最低报告集、置信区间抽样单位、零方差解释与 T0–T4 证据分层；明确本文最高证据为 T2–T3，不含 T4 芯片实测。

### 1.4 证据等级与不做的声明

本文的 MNIST **任务准确率**来自真实测试集；能量、DAC/ADC、非理想性与权值映射是 **S1 合成情景**，另有一部分公共能量锚定。所有 v0.2/v0.3 数据、图与数值以 `results/frozen-v0.2/MANIFEST.json`、`results/frozen-v0.3/MANIFEST.json` 为准。

本文**不**声称：提出新的后冯·诺依曼架构；某 CIM 芯片能效是 X 倍；某工艺的拐点是 Y bit；模拟计算优于数字；噪声提高准确率或校准修复随机噪声；存算边界已经与知识代谢/KMS 统一；或者把 S1/部分公共锚定写成芯片实测。知识代谢/KMS 是另一条研究线，不在此框架的检验范围内（见 [POSITIONING.md](../POSITIONING.md) 与 [02 理论骨架附录 B](../02-四条理论支柱.md)）。

## 2. 对象、边界与定义

### 2.1 三元组与融合向量

本文的评估对象是

\[
(\mathcal W,\mathcal A_0,\mathcal A_C;\mathcal G),
\]

其中 \(\mathcal W\) 是声明边界内的工作负载（形状、批大小、稀疏、映射、调用次数、推理或更新、软件/主机边界），\(\mathcal A_0\) 是常规基线，\(\mathcal A_C\) 是候选，\(\mathcal G\) 是质量约束、参数来源与 T0–T4 证据等级。

对每个实际执行的 MAC 阶段按 [01 形式模型](../01-形式模型.md) 记 F0–F3 执行位置，并定义

\[
\Phi(W,A)=\left(f_{F0},f_{F1},f_{F2},f_{F3}\right),\qquad
f_{Fi}=\frac{N^{\mathrm{exec}}_{Fi}}{\sum_jN^{\mathrm{exec}}_{Fj}}.
\]

F3 要求存储单元/阵列直接参与 MAC；F2 是存储堆叠内独立 PE 的显式读—算—写；F1 是近存专用引擎；否则为 F0。融合向量描述**结构位置**，不是收益结论。

### 2.2 结构门

候选通过结构门 \(S(W,A_C)=1\)，当且仅当：（i）至少一个有效 MAC 由声明为 F1–F3 的路径完成，且 `direct_executor`/`operand_path`/`boundary_removed` 可复核；（ii）对 CIM 候选，至少一个 MAC 的乘加由阵列或读出直接参与（F3），不是读出后由分离 ALU 代替；（iii）转换、外围、数字修正与写入路径已声明并进入候选账本。结构门不说明是否省能或是否准确。

### 2.3 闭合账本

对基线与候选用同一边界、同一质量约束、同一重复数 \(R\) 计账：

\[
E^{\mathrm{total}}_X=E^{\mathrm{act}}_X+E^{\mathrm{mov}}_X+E^{\mathrm{conv}}_X
+E^{\mathrm{wr}}_X+E^{\mathrm{oh}}_X+\frac{E^{\mathrm{setup}}_X}{R}.
\tag{2.1}
\]

定义未解释残差

\[
\mathcal R_E:=E^{\mathrm{measured\ or\ declared\ total}}
-\sum_{k\in\{\mathrm{act,mov,conv,wr,oh}\}}E^k-\frac{E^{\mathrm{setup}}}{R}.
\tag{2.2}
\]

闭合要求 \(\mathcal R_E=0\)，或逐项列出未归类项并说明。仿真实现中由事件级审计支撑：每个事件有唯一 `event_id`、类别、域、边界与类型，重复事件拒绝入账；汇总必须回收到相应字段。每个 \(E^k\) 在声明边界内只计一次；\(R\) 对各条件一致，一次性 setup 不能按不同 R 摊销后比较（实现见 [pnmodel/accounting.py](../pnmodel/accounting.py) 与 v0.2 实验说明）。

### 2.4 收益门与预算等价式

在质量约束通过的前提下，记候选去掉转换项后的总能量 \(E_C^{\mathrm{other}}:=E_C^{\mathrm{total}}-E_C^{\mathrm{conv}}\)，定义

\[
B_C:=E_B^{\mathrm{total}}-E_C^{\mathrm{other}},\qquad
\chi_C:=\frac{E_C^{\mathrm{conv}}}{B_C}\quad(B_C>0).
\tag{2.3}
\]

\(B_C\) 是“不计转换时，候选还能把多少钱付给转换器”的余量；\(\chi_C\) 是转换花掉的比例。收益门要求 \(E_C^{\mathrm{total}}<E_B^{\mathrm{total}}\) 且质量约束成立。

**命题 1.1（预算等价式）。** 对同一已声明评估，若 \(B_C>0\)，则

\[
E_C^{\mathrm{total}}<E_B^{\mathrm{total}}\iff\chi_C<1.
\]

若 \(B_C=0\)，只有 \(E_C^{\mathrm{conv}}=0\) 时打平，严格收益不存在；若 \(B_C<0\)，即使转换零成本，候选也不能优于基线。

**证明。** 由 \(E_C-E_B=E_C^{\mathrm{conv}}-B_C=B_C(\chi_C-1)\)（\(B_C>0\)）取符号可得。\(B_C\le0\) 时 \(E_C^{\mathrm{conv}}\ge0\) 直接给出。∎

这是**定义性恒等式**，不是经验定律；经验内容在于实际系统里 \(B_C\) 与 \(\chi_C\) 的数值以及是否越界。写入也可定义同形的 \(B_C^{\mathrm{wr}}:=E_B-(E_C-E_C^{\mathrm{wr}})\)，但只用于归因，不能替代总收入门。多层预算须对同一边界下 ledger 求和后再算，不能平均 \(\chi_C\)。

**结构门 × 收益门。** \(S=1\) 且 \(E_C<E_B\) 才是双门通过；\(S=1\) 但收益门不过，则结构上融合、经济性未过；\(S=0\) 的常规优化可以更省，但不是融合候选。该定义使“结构上像 CIM”与“经济性上过收益门”成为两个可分别被反驳的命题。

## 3. 转换预算的规模—位宽标度

### 3.1 假设 A2.1–A2.5

以下命题是条件命题，依赖显式理想化。

- **A2.1（几何与数据）。** 稠密 \(n\times n\) 权重方阵，一次单向量评估全行/列活跃，无跳过/列门控/填充，输入与权重位宽固定。
- **A2.2（转换拓扑）。** 每 pass 每行一个 DAC、每列一个 ADC，每个活跃实例一次转换并计一次实例开销，无不规则共享。把每活跃行/列的动态与实例开销合并为有效单位成本 \(e_{\mathrm{DAC}}(b_{\mathrm{in}})\)、\(e_{\mathrm{ADC}}(b_{\mathrm{out}})\)；其他线性项并入 \(O(n)\) 或余项，非线性项显式写出。若存在分时共享，本命题失效。
- **A2.3（指数位宽）。**
  \[
  e_{\mathrm{DAC}}(b_{\mathrm{in}})=e_{\mathrm{DAC}}^{\mathrm{ref}}2^{b_{\mathrm{in}}-b_{\mathrm{ref}}},\qquad
  e_{\mathrm{ADC}}(b_{\mathrm{out}})=e_{\mathrm{ADC}}^{\mathrm{ref}}2^{b_{\mathrm{out}}-b_{\mathrm{ref}}}.
  \tag{3.1}
  \]
  **不默认两个参考能量相等。** 下文简写 \(b_{\mathrm{in}}=b_{\mathrm{out}}=b\)；一般情形分别代入。只有显式假设二者相等时，才可把和写成 \(2e_{\mathrm{ref}}\)。
- **A2.4（主项）。** 基线总能量的 \(n^2\) 主项为 \(b_w e_{\mathrm{host}}+e_{\mathrm{mac}}\)（若不单列基线数字计算，取 \(e_{\mathrm{mac}}=0\)），候选逐插槽激活主项为 \(n^2e_{\mathrm{cell}}\)，其余为 \(O(n)\) 或更低。定义
  \[
  \Delta:=b_w e_{\mathrm{host}}+e_{\mathrm{mac}}-e_{\mathrm{cell}}>0.
  \tag{3.2}
  \]
  其他与 \(n^2\) 同阶的项必须并入 \(\Delta\)，不能省略。
- **A2.5（写入与设置）。** 这是静态推理的标度命题；在线更新、刷新与首次编程或为 \(O(n)\) 以下，或在 (2.1) 中另行计入。若更新频率随规模或评估次数增长，必须用 \(B_C^{\mathrm{wr}}\) 重新推导。

### 3.2 命题 2.1 与推论

**命题 2.1.** 在 A2.1–A2.5 下，对足够大的 \(n\) 且 \(B_C>0\)，

\[
\chi_C(n,b)=
\frac{\bigl(e_{\mathrm{DAC}}^{\mathrm{ref}}+e_{\mathrm{ADC}}^{\mathrm{ref}}\bigr)
2^{\,b-b_{\mathrm{ref}}}}
{n\,\Delta}+O(n^{-2}).
\tag{3.3}
\]

**推论。** (i) 固定位宽与工艺系数，方阵边长 \(n\) 加倍时主项 \(\chi_C\) 约乘 1/2；\(K,N\) 同乘 \(q\) 的无填充矩形版本中约为 \(1/q\)。一般地，基线主项随 \(K\cdot N\) 增长，每 pass 转换账单随 \(K+N\) 增长。(ii) 固定规模，位宽加 1 使指数项乘 2，\(\chi_C\) 主项约翻倍；转换预算允许的极值位宽为

\[
b_{\chi}(n)\approx b_{\mathrm{ref}}+
\log_2\frac{n\,\Delta}{e_{\mathrm{DAC}}^{\mathrm{ref}}+e_{\mathrm{ADC}}^{\mathrm{ref}}}.
\tag{3.4}
\]

真正的双门窗口还要与质量约束允许的 \(b_Q\) 取交集，\(b\lesssim\min(b_Q,b_\chi)\)。这不是质量阈值公式，只是转换预算的右边界。(iii) 任一 A2.1–A2.5 被违反时，结论失效或需改写。

### 3.3 证明

由 A2.1–A2.3，方阵一次转换账单为

\[
E_C^{\mathrm{conv}}
=n\bigl(e_{\mathrm{DAC}}(b)+e_{\mathrm{ADC}}(b)\bigr)+o(n)
=n\bigl(e_{\mathrm{DAC}}^{\mathrm{ref}}+e_{\mathrm{ADC}}^{\mathrm{ref}}\bigr)2^{\,b-b_{\mathrm{ref}}}+o(n).
\tag{3.5}
\]

由 A2.4，\(E_B=n^2(b_w e_{\mathrm{host}}+e_{\mathrm{mac}})+O(n)\)，\(E_C^{\mathrm{other}}=n^2e_{\mathrm{cell}}+O(n)\)，故 \(B_C=n^2\Delta+O(n)\)，且充分大的 \(n\) 使 \(B_C>0\)。A2.5 保证未计入的写入/设置不产生同阶正项。记 \(S:=e_{\mathrm{DAC}}^{\mathrm{ref}}+e_{\mathrm{ADC}}^{\mathrm{ref}}\)，则

\[
\chi_C=\frac{nS2^{\,b-b_{\mathrm{ref}}}+o(n)}{n^2\Delta+O(n)}
=\frac{S2^{\,b-b_{\mathrm{ref}}}}{n\Delta}+O(n^{-2}).
\]

令 \(\chi_C=1\) 解出 \(b\) 得 (3.4)。若**显式**假设 \(e_{\mathrm{DAC}}^{\mathrm{ref}}=e_{\mathrm{ADC}}^{\mathrm{ref}}=e_{\mathrm{ref}}\)，则 \(S=2e_{\mathrm{ref}}\)；否则必须保留和式。∎

### 3.4 假设的反例与不可外推声明

| 假设 | 被什么反驳 | 改写方式 |
|---|---|---|
| A2.1 稠密/无跳过 | 零跳过或列门控、填充、映射不匹配使活跃行列为 \(o(n^2)\)/\(o(n)\) | 以 \(K_{\mathrm{active}}N_{\mathrm{active}}\) 与活跃行列重代入（v0.3 稀疏扫描即此） |
| A2.2 每行 DAC/每列 ADC | 跨列分时共享、合并转换器或不同并行度 | 按真实转换事件/实例重算 |
| A2.3 指数位宽 | 实测不满足每 +1 约 ×2 | 用实测 \(e(b)\) 替换 (3.1)，重算 \(\chi_C\) |
| A2.4 主项 | 与 \(n^2\) 同阶的数字能耗、接口复制、阵列激活/漏电未计入；或 \(\Delta\le0\) | 将项并入 \(\Delta\) 或直接用账本；不能删不利项 |
| A2.5 静态推理 | 写入/刷新频率随规模或评估次数增长；R 不同 | 用 WriteSchedule 的 E_wr 重新核算 |

v0.2 在 10 bit 下观察到的转换份额约 93%，\(\chi_C≈0.625\to0.312\to0.156\)（128×32→256×64→512×128）与 \(1/n\) 主项方向一致。v0.3 对两个公开能量系数的部分锚定只改变常数，不是验证 A2.3 在真实工艺上的普遍性；它支持“S1 窗口对两个系数敏感”，**不能反推真实工艺阈值**（[v0.3 报告](../results/v0.3/README.md) §5）。

## 4. 误差源—动作—代价耦合

### 4.1 状态、动作与质量可行集

状态 \(\theta\) 为非理想性/工作负载状态（位宽、D2D、C2C、读出噪声、非线性、漂移、映射等）。动作集 \(\mathcal A\) 至少包括：\(a_{\mathrm{bits}}(b)\)（改 DAC/ADC 位宽）、\(a_{\mathrm{rep}}(r)\)（保持 DAC 输入独立读并平均 \(r\) 次）、\(a_{\mathrm{cal}}\)（声明函数的校准，如逐列仿射，一次性成本按 R 均摊）以及写入/刷新动作。质量向量为 \(Q=(A,\Delta Q,P99_1,P99_2,\mathrm{flips},\mathrm{RMSE}_{\mathrm{logit}},\ldots)\)，其中 \(\Delta Q=A^\ast-A\) 正为掉点。质量可行集 \(\mathcal A_{\mathcal G}(\theta)=\{a\in\mathcal A:Q(\theta,a)\text{ 通过声明约束}\}\)。定义最低代价达标动作

\[
a^\star(\theta)\in\arg\min_{a\in\mathcal A_{\mathcal G}(\theta)}E^{\mathrm{total}}(\theta,a).
\tag{4.1}
\]

### 4.2 引理 3.1（重复读取的方差收益）—假设—反例条件

**假设 A3.1（误差结构与相关结构）。** 对固定实例与输入 \(x\)，第 \(j\) 次读出

\[
e_j=e_{\mathrm{static}}+e_{\mathrm{quant}}(b,x)+\varepsilon_j,\qquad j=1,\ldots,r,
\tag{4.2}
\]

其中 \(e_{\mathrm{static}}\) 是固定 D2D/系统偏差，\(e_{\mathrm{quant}}\) 是给定输入/位宽的确定性量化项，\(\varepsilon_j\) 是随机读出项，满足**两两不相关、零均值、同协方差矩阵 \(C\)**。相关结构必须显式声明。本仓库 v0.3 的 `crossbar_gemv` 将 C2C 与读出噪声按每次 pass 独立抽样，故归入 \(\varepsilon_j\)；若 C2C 在同一实例的重复窗口内相关或固定（慢漂移同理），必须归入静态/相关误差项，**不得**直接套用 \(1/r\)。

**引理 3.1.** 在 A3.1 下，\(\bar e_r=e_{\mathrm{static}}+e_{\mathrm{quant}}+\bar\varepsilon_r\)，且

\[
\mathbb E\|\bar\varepsilon_r\|_2^2=\frac{\operatorname{Tr}(C)}{r}=\frac{\sigma_{\mathrm{rand}}^2}{r}.
\tag{4.3}
\]

固定 D2D、给定输入的量化码字与确定性非线性项不被平均掉。若仅重复读路径（DAC 保持），额外账本为

\[
\Delta E_{\mathrm{rep}}(r)=(r-1)\bigl(E_{\mathrm{adc}}+E_{\mathrm{act}}+E_{\mathrm{oh}}\bigr),
\tag{4.4}
\]

主机 I/O、写入/刷新与 setup 不重复；这是读路径的声明式账本模型，不是电路实测。若 \(\varepsilon_j\) 相关或有偏，\(\operatorname{Tr}(C)/r\) 不再成立，收益可能很小甚至为零。

**证明。** \(\bar\varepsilon_r=r^{-1}\sum_j\varepsilon_j\)；两两不相关与零均值给出 \(\mathbb E\|\bar\varepsilon_r\|^2=r^{-2}\sum_j\operatorname{Tr}(C)=\operatorname{Tr}(C)/r\)。固定项在平均下不变。其余由账本定义。∎

**反例条件。** 若重复读取显著降低固定 D2D 或给定输入的确定性非线性；或相关/有偏读出的均方仍按 \(1/r\) 下降，则 A3.1 被违反，引理须改写。它不是“重复读治所有误差”的定理。

### 4.3 引理 3.2（动作—误差源分离）—假设—反例条件

**假设 A3.2（动作作用面与校正类）。** 在 A3.1 下再假设：(i) 质量误差有平方和主项结构

\[
\|e(\theta,a)\|_2^2\approx e_{\mathrm{quant}}^2(b)+e_{\mathrm{random}}^2/r+e_{\mathrm{static}}^2+e_{\mathrm{model}}^2+\text{交互项};
\tag{4.5}
\]

(ii) 提高位宽只通过 \(e_{\mathrm{quant}}(b)\) 改变质量主项，账单按 A2.3 的指数项增长；(iii) 校准用声明函数类 \(\Phi\)（如逐列仿射）拟合，校准样本与测试独立，成本按 R 均摊；(iv) 系统限于声明的位宽、映射和量程内。

**引理 3.2.** (1) 位宽只通过 \(e_{\mathrm{quant}}(b)\) 改变质量主项；若瓶颈为 \(e_{\mathrm{random}}^2/r\) 或 \(e_{\mathrm{model}}^2\)，升位宽无主项作用却增转换账单；(2) 重复读取按引理 3.1 只作用于满足 A3.1 的随机项；(3) 校准只吸收 \(\Phi\) 可表示的确定性分量，对独立零均值随机读出噪声期望上不能消除，对不在拟合范围内的量化/非线性不能保证消除，成本须入账；(4) 有限动作集内，质量瓶颈不同则 \(a^\star(\theta)\) 可不同，不存在一种动作对所有误差源最优的定理。

**证明。** 由 (4.5) 与 A3.2(ii)–(iv)，分别考察各项对 \(a\) 的依赖；由引理 3.1 得重复读取只作用于随机项；由 \(\Phi\) 的拟合类定义，校准残差为到 \(\Phi\) 的近似误差且不改变独立零均值随机项的条件期望。成本进入 (2.1)；(4) 由有限集最小值定义。∎

**反例条件。** 若重复读取显著降低确定性 D2D/非线性或相关读出误差；若位宽在控账后仍显著降低独立读出噪声；若校准无需额外假设就消除独立零均值误差，则相应结论被证伪；若 (4.5) 交互项不可忽略，须改写为联合误差模型。

**v0.3 模型内示例。** 受控 GEMV 的三个压力情景只作机制演示：量化受限时 ADC 8→10 bit，误差 3.195%→0.896%，总能量 40.4k→117.2k pJ（双门过）；再升 12 bit 的 424.4k pJ 已过数字基线 404.7k。随机读出受限时 10→12 bit 仅 2.637%→2.544%；重复 16 次才到 0.776%，但总 E=1.661M pJ=4.10× 基线（质量过、收益门不过）。非线性受限时升位与重复无效，128 向量逐列仿射校准 1.311%→0.950%、总 E 132.1k pJ（双门过）。这些不是通用最优策略，校准也不是芯片级器件校准。

## 5. 可复现实验与条件边界

本节所有数值均对应冻结版本：[v0.2 MANIFEST](../results/frozen-v0.2/MANIFEST.json)、[v0.3 MANIFEST](../results/frozen-v0.3/MANIFEST.json)；完整参数、种子与运行产物分别见 [v0.2 结果说明](../results/frozen-v0.2/README.md) 与 [v0.3 报告](../results/v0.3/README.md)。下文所有数字化结果属于 T2/T3，不是 T4。

### 5.1 S1 合成情景

S1 以显式合成系数定义能量（provenance `synthetic:PN-S1-illustrative-v0.1`）：host 搬运 2 pJ/bit；数字 MAC 0.2 pJ；模拟单元激活 0.01 pJ；8-bit DAC 20 pJ、8-bit ADC 400 pJ；DAC/ADC 各 2/5 pJ 的实例开销；转换能量显式按 \(2^{b-8}\) 缩放；每权重写入 \(1.44\) pJ（写入+验证、1.2 次尝试）；每 pass 控制 50 pJ；setup 按 R=1000 摊销。除两个公共锚点外，这些值均**不是实测**，只是为测试账本一致性而设。完整参数台账见 [v0.2 实验说明](../results/frozen-v0.2/README.md)。

### 5.2 v0.2 受控 GEMV 与窗口机制

v0.2 扫描了形状×位宽、噪声与稀疏。256×64 的代表性边界是：8–9 bit 虽有 \(\chi_C<1\)，但相对 L2 误差未过 1%；10–11 bit 双门通过；12 bit 起质量过但 \(\chi_C\ge1\)。同一位宽下，K、N 各翻倍使基线权重搬运与转换余量约 ×4，DAC+ADC 事件数与 \(E_{\mathrm{conv}}\) 只约 ×2，因此 \(\chi_C\) 约减半；这不等于“大阵列天然更优”，而是两类成本标度不同。[PN-E3](../figures/PN-E3-v0.2-阵列规模窗口机制.png) 给出 128×32/256×64/512×128 的转换份额与窗口机制。

![PN-E3：v0.2 阵列规模窗口机制](../figures/PN-E3-v0.2-阵列规模窗口机制.png)

*Fig. PN-E3 — v0.2 array-scale window mechanism.*

### 5.3 MNIST 任务级验证

784-64-10 MLP（60k 训练 / 10k 测试；10 epoch，seed42）在 8-bit 名义模拟与数字基线均为 96.58% top-1；但 8-bit 量化基座的 logit RMSE 已为 0.1396、层 2 P99≈5.34% RMS。v0.2 S1 下模拟/数字总能量为 6.399 M/3.276 M pJ = **1.953×**，\(\chi_C=2.796\)；模拟多出的 3.123 M pJ 中，\(E_{\mathrm{conv}}\) 增加 4.863 M、而 \(E_{\mathrm{act}}\)/\(E_{\mathrm{mov}}\) 分别节省约 0.927 M/0.812 M。**精度持平不等于收益门通过。** 消融进一步显示：九个主条件的总能耗不变（噪声/非线性不改 S1 能量），但层 2 P99、翻转数随误差源变化；8-bit 基座本身有 23 个预测翻转。见 [PN-E4](../figures/PN-E4-MNIST消融与误差归因.png)。

![PN-E4：MNIST 消融与误差归因](../figures/PN-E4-MNIST消融与误差归因.png)

*Fig. PN-E4 — MNIST error-source ablation and error attribution.*

### 5.4 v0.3：重复、耦合、写入与稀疏

**配对重复。** v0.3 用 10 个固定 D2D 阵列实例贯穿 10k 测试（每 replicate 每层 D2D 只抽一次，同种子跨条件配对），bootstrap 95% CI：`d2d_c2c` 的 ΔQ 均值 −0.016 pp [−0.036,+0.006] 跨 0，但 flips +6.8 [4.4,9.0]、层 2 P99 +0.106 [0.096,0.118]；`read_nl_drift` ΔQ +0.346 pp [0.293,0.396]（10/10 replicate 掉点），`all` +0.321 pp [0.269,0.376]。仅 D2D/C2C 的小负值 CI 略低于 0（<0.05 pp），不代表“噪声让芯片更准”；仅非线性/漂移是确定性源，CI 宽度 0 只表示无种子变异。见 [PN-E5](../figures/PN-E5-v0.3-多种子配对重复.png)。

![PN-E5：多种子配对重复](../figures/PN-E5-v0.3-多种子配对重复.png)

*Fig. PN-E5 — Paired multi-seed / multi-array-instance repeats with confidence intervals.*

**噪声—能量耦合。** 受控 GEMV（K=256,N=64；64 向量；B=1 能量；质量门槛相对 L2≤1%；S1 数字基线 404.7k pJ）中：量化受限时 ADC 8→10 bit 使 3.195%→0.896%、E 40.4k→117.2k pJ（双门过）；12 bit 虽 0.448% 但 424.4k pJ 越界。随机读出受限时 10→12 bit 仅 2.637%→2.544%；重复 16 次才到 0.776%，E 1.661M pJ=4.10× 基线（质量过、收益门不过）。非线性受限时 128 向量仿射校准 1.311%→0.950%，均摊 +14.9k pJ/次，总 132.1k pJ（双门过）。一图见 [PN-E6](../figures/PN-E6-v0.3-噪声能量耦合.png)。这些支持“先辨认误差源，再选动作”，但三情景不是通用成本排序。

![PN-E6：噪声—能量耦合](../figures/PN-E6-v0.3-噪声能量耦合.png)

*Fig. PN-E6 — Noise–energy coupling: precision recovery actions and their cost.*

**P3 写入/刷新/漂移。** 1,000 次连续读取、漂移 2e-4/read：不刷新时最坏相对 L2 20.27%、均值 10.07%；若要求每次读取都≤1%，需每 P≤5 次整阵刷新（E_wr=4,718.6 pJ/次、E_total=137,253.2 pJ，比不刷新 +3.6%）；若只按均值≤1%，P=10 也可（均值 0.976%、最坏 1.026%）。验证/重试使每权重写入 1.44→1.00 pJ；online per-sample（B=32）全量更新的 E_wr=754,975 pJ/批，占该设置总能耗 15.2%。这些 online 行只是写入调度账本，**不含真实训练**。见 [PN-E8](../figures/PN-E8-v0.3-写入刷新漂移.png)。

![PN-E8：写入、刷新、漂移](../figures/PN-E8-v0.3-写入刷新漂移.png)

*Fig. PN-E8 — Write, refresh and drift energy accounting (P3).*

**稀疏×形状×ADC 量程。** 3 形状×4 模式×4 稀疏度×5 量程 + dense = 255 行（DAC=ADC=10 bit，无随机/非线性，量程同时缩 adc_range/output_range）。1× base、256×64、50% 零时，权重随机零仍有 64 活跃列、N_exec 16,320、ADC 事件 64、误差 1.09%；整列零降为 32 列、N_exec 8,160、ADC 事件 32、误差 0.98%。机制是随机零把输出 RMS 约按 \(\sqrt{1-s}\) 压低，而固定 ADC LSB 不变；整列零才真正减少转换。把量程缩到 0.25× 后该档全部扫描点≤1%（全表最大 0.847%）；0.125× 的饱和与 2× 的过大量程都会使 dense 失败。见 [PN-E7](../figures/PN-E7-v0.3-稀疏度形状量程.png)。

![PN-E7：稀疏度、形状、ADC 量程](../figures/PN-E7-v0.3-稀疏度形状量程.png)

*Fig. PN-E7 — Expanded sparsity × shape × ADC-range sweep.*

**公共参数部分锚定（T3）。** 只把 host DRAM 换成 Horowitz [1] 的 20.3125 pJ/bit（1.3 nJ/64-bit 低端）与 8-bit ADC 换成 Chan 等 [2] 的 3.8 pJ/sample，其余仍 S1。双门窗口从 S1 的 128×32:10 / 256×64:10–11 / 512×128:10–12，扩为仅 ADC 锚定的 10–13 / 10–14 / 10–14；仅 host 或两者均 10–14；质量通过位宽本身不变。它证明的是 S1 窗口对两个系数敏感、**不是工艺极限**；DAC、cell、instance、写入验证与非理想性仍未校准，不能反推任何真实工艺阈值。

### 5.5 负结果单列

1. **随机稀疏不省转换。** 50% 随机权重零仍保持 64 活跃列与 64 个 ADC 事件；它压低输出 RMS，反而使固定量程下相对误差升高（1.09% vs dense 0.89%）。整列零才通过列门控降低转换。
2. **重复读取昂贵。** 随机读出受限时，重复 16 次才达到 1% 以内，但总账是数字基线的 4.10×；其质量过、收益门不过；重复读取也不能修复静态/确定性误差。
3. **校准不是万能。** 128 向量仿射校准只对非线性受限有用（1.311%→0.950%），对量化/随机读出无实质作用；它是黑盒模拟校准，不是器件校准。
4. **确定性源的零宽 CI 不代表零风险。** 仅 I–V 非线性与仅漂移的 10 个 replicate 值相同；CI 只覆盖实例/种子变异，不含参数、模型、测试集或工艺不确定性。
5. **高精度也可能过不了收益门。** 12-bit ADC 在量化情景质量很好，但在 S1 下总能量已超过数字基线；精度达标与收益门通过是两件事。

## 6. 统计口径与证据分层

### 6.1 质量不是单一数字

令 \(A^\ast\) 为 float 准确率，\(A_{c,i}\) 为条件 \(c\) 的第 \(i\) 个独立阵列/噪声实例准确率，\(\Delta Q_{c,i}=A^\ast-A_{c,i}\)。**top-1 不是质量分布的充分统计量：** 两个模型可有相同 top-1 而 P99、flip 数、logit RMSE 不同；v0.2 的 8-bit 基座是一例（同 96.58%，已有 23 个翻转、层 2 P99≈5.34% RMS）。要求同时报告 accuracy、\(\Delta Q\)、逐层 P99（绝对与 /RMS）、flips、logit RMSE。仅有 accuracy 的报告不足以支撑“质量不变”的主张。

### 6.2 单次种子、CI 与零方差

单个 \(\Delta Q_{c,i}\) 混合了实例变异、噪声与选择效应；CI 跨 0 时，单次负值不能作为“改善”证据。v0.3 的 `d2d_c2c` 均值 −0.016 pp [−0.036,+0.006] 跨 0，而 flips 与 P99 的 CI 稳定为正。CI 的抽样单位是 **10 个模拟阵列实例/噪声种子**，条件于固定训练模型和固定 10k 测试集；不覆盖重训、换测试集或换工艺。置信区间只约束它抽样的对象。

若条件无随机项（仅 I–V 非线性、仅漂移），bootstrap CI 宽度 0 仅表示没有种子变异；模型形式、参数、温度、工艺、漂移强度与测试集变化仍是不确定性来源。CI 均为逐点 95% bootstrap、20,000 次重采，未作 8 个条件的多重比较校正；应视为探索性、机制性重复，而不是确证性总体检验。

### 6.3 最低报告集与 T0–T4

最低报告集：(1) W、模型/权重版本、数据、测试集、边界、R、批大小、位宽、稀疏结构、写入/刷新；(2) accuracy 与 ΔQ 及 CI 单位；(3) 逐层 P99（两版）、flips、logit RMSE；(4) 实例数 n、随机种子规则、配对设计与 CI 方法；(5) 能量分项与质量门槛、\(\chi_C\)；(6) 参数来源/证据等级、未建模项。

| 层级 | 含义 | 本文中的例子 |
|---|---|---|
| **T0 定义/恒等** | 账本恒等、条件等价式、定义 | 闭合账本、命题 1.1；事件唯一性 |
| **T1 条件命题** | 在明确假设下可推导 | 命题 2.1；引理 3.1/3.2 的方差与分离 |
| **T2 S1 仿真** | 合成情景下的可复现边界 | v0.2/v0.3 窗口、配对 CI、耦合、稀疏 |
| **T3 部分公共锚定** | 仅替换两个公开能量点值的敏感性 | host DRAM + 8-bit ADC 的窗口外移 |
| **T4 校准/实测** | 同工艺、同架构、同边界测量 | **本文未达到**；需预注册、校准、不确定性与独立复现 |

**T3 的硬边界。** 只换两个系数只能说明“S1 边界是条件性的，不是工艺极限”；DAC、cell、instance、写入验证与非理想性仍为 S1。不得把 T2/T3 写成 T4。

## 7. 相关工作

> 逐篇对照而非类别表；以下给出代表性工作的具体差异与保留边界。完整文献见文末。

**CIM 架构与器件评估。** ISAAC [3] 与 PRIME [4] 以交叉阵列为原位模拟/近存 MAC，并在各自架构模型中计入 peripheral conversion 开销；Sebastian 等 [5] 综述存储器件与存内计算原语。它们的贡献是架构与器件可行性/效率；**我们差在哪：**本文不提出新器件或架构，也不排名，而是将结构门与收益门分开，要求先声明质量、边界与参数等级，再用闭合账本与 \(B_C,\chi_C\) 判定成本主张。**保留的边界：** 本文 v0.2/v0.3 只有仿真，没有 T4；不能拿它们的芯片/模型数据替代本稿冻结的 S1 结果。

**CIM benchmark、仿真器与建模框架。** NeuroSim [6] 提供电路级宏模型（面积、时延、能量、非理想性），NeuroSim V1.5 [7] 扩展量化、噪声注入与器件支持；Houshmand 等 [8] 对模拟/数字 SRAM IMC 做解析能耗—吞吐建模与端到端调度；Fan 等 [9] 做边缘 CIM 的 test-time DNN adaptation benchmark；Rahman Chowdhury 等 [10] 的 MELISO 聚焦 RRAM VMM 的误差传播基准。**我们差在哪：**它们在具体器件/电路/体系结构模型内比较候选；本文提供元层——如何定义结构/收益门、如何闭合账本、如何给证据分级，不新增 leaderboard，也不替代 NeuroSim 等高保真仿真。**保留的边界：**若用它们的校准输出，应将证据升级；不能拿本文的简化 W/O 模型冒充器件模型。**互补：** 本框架的 \(B_C\)、质量向量与 T 分级可消费其输出，作为上层判定协议。

**ADC/DAC 与能量模型。** Horowitz [1] 给 45 nm 运算/访存的数量级，说明访存/转换能耗不可忽略；Chan 等 [2] 给出 8-bit、1 GS/s、3.8 mW ADC 实现；Murmann 的 ADC 性能调查 [11] 汇总跨设计取舍；ISAAC、PRIME、NeuroSim 等 [3,4,6] 把转换开销纳入架构/电路能量评估。**我们差在哪：**本文不是新器件测量，也不建立全局 ADC/DAC 回归；它把转换作为可声明、可归因的账本项，以 \(B_C\) 表示其它节省可为其支付的上限，并用敏感性分析显示结论如何随两个公开系数变化。**保留的边界：**S1 系数是合成的；public anchor 只有两个点，其中 Chan 是高速 ADC，不是 CIM 逐列 ADC；DAC、实例、写入验证与非理想性仍未校准，不能把原文的数值当全部 S1 参数背书。

**数据搬运、roofline 与系统边界核算。** Roofline [12] 把性能受限于带宽/算力；Sze 等 [13] 综述 DNN 数据流、存储层次与能量优化；Horowitz [1] 给出计算/访存的能耗数量级；Barroso 等 [14] 从仓库级系统总成本强调边界选择。**我们差在哪：**这些工作关注性能或系统成本；本文把“搬运主导”作为待验假设，用闭合账本的 \(E_{\mathrm{mov}},E_{\mathrm{conv}},E_{\mathrm{wr}}\) 检验，并把转换预算作为收益门的显式门槛。**保留的边界：**单轴 roofline 不是收益门；本文不做数据中心 TCO 外推，也没有系统级实测。

**误差统计与报告方法。** Bouthillier 等 [15] 系统展示随机种子/配置方差如何影响 ML benchmark 结论；Dodge 等 [16] 讨论实验结果应报告多随机种子下的分布，而非单次最优；Guo 等 [17] 说明高 accuracy 不自动保证概率校准；bootstrap 来自 Efron [18]。**我们差在哪：**本文不提出新统计算法，而是把配对实例、P99/flips/RMSE/CI、零方差解释与 T0–T4 组合为 CIM 条件边界的证据规范。**保留的边界：**v0.3 的 10 实例、固定模型/测试集、逐点 CI 与未作多重校正限制了外推；这些统计方法是借用工具，不是原创经验发现。

**本稿定位。** 与上述工作相比，本文的贡献不是新的 CIM 架构，而是可审计、可复现、可被反例击倒的条件边界评估协议；它与器件噪声仿真器和真实芯片测量互补，而不是替代。

## 8. 局限与下一步

1. **最高证据 T3，不是 T4。** 没有同工艺/同架构的芯片/器件联合实测；MNIST 准确率来自真实测试集，但非理想性、能量与权重映射是仿真；S1 是作者合成参数，公共锚定只覆盖 host DRAM 与 8-bit ADC。
2. **标度命题的条件性。** A2.1–A2.5 任一被违反，命题 2.1 需重写。不能从 S1/T3 反推工艺阈值；没有实测指数位宽或共享方式时，只能将其作为敏感性假设。
3. **误差引理假设有限。** \(\operatorname{Tr}(C)/r\) 依赖独立、零均值、同协方差读出；固定 D2D、给定输入量化、确定性非线性不按 \(1/r\) 衰减；相关/固定 C2C、慢漂移不适用。校准仅吸收声明函数类可表示的分量，不消除独立随机噪声。
4. **统计范围有限。** 10 个模拟实例、固定模型/测试集、逐点 CI、未多重校正；未覆盖重训、其他数据集、不同量程或工艺波动的总体不确定性。确定性源零方差仅代表无种子变异。
5. **未做芯片级/电路级/在线实验。** 无电路级 ADC/DAC、IR drop、潜行路径、在线训练；P3 online 行仅写入调度账本，无训练精度/收敛结论。KMS/知识代谢是独立研究线，本稿不称统一理论。
6. **不要用更漂亮的 S1 拟合替代校准。** 没有 T4 资源时，本文定位就是“形式化评估框架 + 可复现仿真边界分析（T2/T3）”。

**下一步优先级。** (i) 同工艺/同架构的联合参数卡，缺数据时先做公开数值的单因子/联合 sensitivity；(ii) 若资源允许推进 T4 测量与独立复现，预注册质量门槛、种子规则、多重比较与不确定性；(iii) 补全命题 2.1/引理 3.1–3.2 的形式附录与更完整 related work；(iv) v0.4 未开启，只有出现明确的新问题、代码/数据 bug 修复或必须重做的实验才按 `WORKFLOW.md` 新版本处理，不为 S1 调参开版本；(v) KMS 独立推进，若未来要谈上层的“信息系统价值—代价代谢框架”，只作为保留各自证据等级的待检验猜想。

## 9. 结论

本文没有提出新的后冯·诺依曼架构，也没有证明模拟计算优于数字。它提供的是一套**可审计、可复现、可被反例击倒的条件边界评估框架**：用结构门与收益门分开“结构上像 CIM”和“经济性上过收益门”；用闭合账本、\(B_C\) 与 \(\chi_C\) 把总能量口号改写成条件预算；用显式假设的规模—位宽命题和误差源—动作—代价引理说明边界怎样移动、如何被反驳；用 v0.2/v0.3 的冻结实验展示 S1 条件边界、负结果和对两个公开能量系数的敏感性；用 T0–T4 与最低报告集约束可引用的措辞。一句话：**不是“后冯赢了”，而是给后冯/存算候选一套可审计、可复现、可被反例击倒的条件边界框架。**

## 参考文献

参考文献按正文首次引用顺序编号，采用 GB/T 7714—2015 顺序编码制。中文稿正文用 [n]；如投英文预印本，可整体转为作者-年份或保留编号，但须全文一致。

[1] HOROWITZ M. Computing's energy problem (and what we can do about it)[C]//2014 IEEE International Solid-State Circuits Conference Digest of Technical Papers (ISSCC). 2014: 10-14. DOI: [10.1109/ISSCC.2014.6757323](https://doi.org/10.1109/ISSCC.2014.6757323).
[2] CHAN C H, ZHU Y, SIN S W, et al. A 3.8mW 8b 1GS/s 2b/cycle interleaving SAR ADC with compact DAC structure[C]//2012 Symposium on VLSI Circuits (VLSIC). 2012: 86-87. DOI: [10.1109/VLSIC.2012.6243802](https://doi.org/10.1109/VLSIC.2012.6243802).
[3] SHAFIEE A, NAG A, MURALIMANOHAR N, et al. ISAAC: A convolutional neural network accelerator with in-situ analog arithmetic in crossbars[C]//2016 ACM/IEEE 43rd Annual International Symposium on Computer Architecture (ISCA). 2016: 14-26. DOI: [10.1109/ISCA.2016.12](https://doi.org/10.1109/ISCA.2016.12).
[4] CHI P, LI S, XU C, et al. PRIME: A novel processing-in-memory architecture for neural network computation in ReRAM-based main memory[C]//2016 ACM/IEEE 43rd Annual International Symposium on Computer Architecture (ISCA). 2016: 27-39. DOI: [10.1109/ISCA.2016.13](https://doi.org/10.1109/ISCA.2016.13).
[5] SEBASTIAN A, LE GALLO M, KHADDAM-ALJAMEH R, et al. Memory devices and applications for in-memory computing[J]. Nature Nanotechnology, 2020, 15(7): 529-544. DOI: [10.1038/s41565-020-0655-z](https://doi.org/10.1038/s41565-020-0655-z).
[6] CHEN P Y, PENG X, YU S. NeuroSim: A circuit-level macro model for benchmarking neuro-inspired architectures in online learning[J]. IEEE Transactions on Computer-Aided Design of Integrated Circuits and Systems, 2018, 37(12): 3067-3080. DOI: [10.1109/TCAD.2018.2789723](https://doi.org/10.1109/TCAD.2018.2789723).
[7] READ J, LEE M Y, HUANG W H, et al. NeuroSim V1.5: Improved software backbone for benchmarking compute-in-memory accelerators with device- and circuit-level non-idealities[EB/OL]. arXiv:2505.02314v2, 2025. DOI: [10.48550/arXiv.2505.02314](https://doi.org/10.48550/arXiv.2505.02314).
[8] HOUSHMAND P, SUN J, VERHELST M. Benchmarking and modeling of analog and digital SRAM in-memory computing architectures[EB/OL]. arXiv:2305.18335, 2023. DOI: [10.48550/arXiv.2305.18335](https://doi.org/10.48550/arXiv.2305.18335).
[9] FAN Z, WAN Z, LIU C K, et al. Benchmarking test-time DNN adaptation at edge with compute-in-memory[J]. ACM Journal on Autonomous Transportation Systems, 2024, 1(3): Article 16. DOI: [10.1145/3665898](https://doi.org/10.1145/3665898).
[10] RAHMAN CHOWDHURY M T, NGUYEN VO H Q, RAMANAN P, et al. The lynchpin of in-memory computing: A benchmarking framework for vector-matrix multiplication in RRAMs[C]//2024 International Conference on Neuromorphic Systems (ICONS). 2024: 336-342. DOI: [10.1109/ICONS62911.2024.00058](https://doi.org/10.1109/ICONS62911.2024.00058).
[11] MURMANN B. ADC performance survey 1997–present[EB/OL]. [2026-12-26]. [https://github.com/bmurmann/ADC-survey](https://github.com/bmurmann/ADC-survey).
[12] WILLIAMS S, WATERMAN A, PATTERSON D. Roofline: An insightful visual performance model for multicore architectures[J]. Communications of the ACM, 2009, 52(4): 65-76. DOI: [10.1145/1498765.1498785](https://doi.org/10.1145/1498765.1498785).
[13] SZE V, CHEN Y H, YANG T J, et al. Efficient processing of deep neural networks: A tutorial and survey[J]. Proceedings of the IEEE, 2017, 105(12): 2295-2329. DOI: [10.1109/JPROC.2017.2761740](https://doi.org/10.1109/JPROC.2017.2761740).
[14] BARROSO L A, HÖLZLE U, RANGANATHAN P. The datacenter as a computer: Designing warehouse-scale machines[M]. 3rd ed. San Rafael, CA: Morgan & Claypool Publishers, 2018. DOI: [10.2200/S00874ED3V01Y201809CAC046](https://doi.org/10.2200/S00874ED3V01Y201809CAC046).
[15] BOUTHILLIER X, DELAUNAY P, BRONZI M, et al. Accounting for variance in machine learning benchmarks[C]//Proceedings of MLSys 2021. 2021. arXiv:2103.03098. URL: [https://arxiv.org/abs/2103.03098](https://arxiv.org/abs/2103.03098).
[16] DODGE J, GURURANGAN S, CARD D, et al. Show your work: Improved reporting of experimental results[C]//Proceedings of EMNLP-IJCNLP 2019. 2019: 2185-2194. DOI: [10.18653/v1/D19-1224](https://doi.org/10.18653/v1/D19-1224).
[17] GUO C, PLEISS G, SUN Y, et al. On calibration of modern neural networks[C]//Proceedings of the 34th International Conference on Machine Learning. PMLR 70, 2017: 1321-1330. URL: [https://proceedings.mlr.press/v70/guo17a.html](https://proceedings.mlr.press/v70/guo17a.html).
[18] EFRON B. Bootstrap methods: Another look at the jackknife[J]. The Annals of Statistics, 1979, 7(1): 1-26. DOI: [10.1214/aos/1176344552](https://doi.org/10.1214/aos/1176344552).

---

> 工作稿；数据与图以 `results/frozen-v0.2/MANIFEST.json` 与 `results/frozen-v0.3/MANIFEST.json` 为准。理论修订为 post-v0.3 live；不改变冻结快照。v0.4 未开启。证据最高 T2–T3，不是 T4。
