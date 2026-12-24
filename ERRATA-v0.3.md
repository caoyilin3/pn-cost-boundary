# v0.3 文档勘误（live，不改冻结快照）

> 本文件是冻结后的文档级勘误记录，不是 v0.4 实验发布，也不修改 `results/frozen-v0.3/`。
> 冻结时间：2026-12-23 21:42:56 +08:00；[v0.3 MANIFEST](results/frozen-v0.3/MANIFEST.json)。

## E-01｜支柱二的 DAC/ADC 参考能量符号

**位置。** v0.3 冻结快照中的 [02-四条理论支柱.md](results/frozen-v0.3/02-四条理论支柱.md)，§2.2 的 \(\chi_C(n,b)\) 主导近似式与 \(b_{\max}(n)\) 式（live 论文骨架重排后对应 §4.2–4.3）。

**问题。** 冻结副本先分别写

\[
e_{\mathrm{DAC}}(b)=e_{\mathrm{DAC}}^{\mathrm{ref}}2^{b-b_{\mathrm{ref}}},
\qquad
e_{\mathrm{ADC}}(b)=e_{\mathrm{ADC}}^{\mathrm{ref}}2^{b-b_{\mathrm{ref}}},
\]

随后在主项里用了 \(2e_{\mathrm{ref}}2^{b-b_{\mathrm{ref}}}\)。除非两个参考能量相等，否则不能把两个不同的 \(e_{\mathrm{ref}}\) 合并成一个；审稿人会据此质疑符号自洽性。

**更正。** 一般形式应为

\[
\bigl(e_{\mathrm{DAC}}^{\mathrm{ref}}+e_{\mathrm{ADC}}^{\mathrm{ref}}\bigr)
2^{\,b-b_{\mathrm{ref}}}.
\]

只有明确声明 \(e_{\mathrm{DAC}}^{\mathrm{ref}}=e_{\mathrm{ADC}}^{\mathrm{ref}}=:e_{\mathrm{ref}}\) 时，才可化简为 \(2e_{\mathrm{ref}}2^{b-b_{\mathrm{ref}}}\)。相应地，\(b_{\max}\) 的分母也应为 \((\,e_{\mathrm{DAC}}^{\mathrm{ref}}+e_{\mathrm{ADC}}^{\mathrm{ref}}\,)\)。

**处理。** [live 理论论文骨架](02-四条理论支柱.md) 的命题 2.1（§4.2）与证明（§4.3）已按一般形式更正，并加入显式说明：不默认两个参考值相等；DAC、ADC 位宽不同时分别代入。v0.3 冻结快照保留原副本不变。

**影响范围。** 仅文档符号；不改变 v0.3 的代码、数据、图、测试或任何数值结果。v0.3 `--check` / `--check-live` 仍须通过。

## E-02｜支柱三的引理条件（已按正式三段式重写）

**位置。** 同上，旧 §3.2（live 论文骨架重排后为 §5.2–5.3）。

**问题。** 原文把“独立、零均值、同分布读出 → 随机项均方按 \(1/r\) 降”与“固定 D2D/量化/非线性不衰减”写成一段说明；正式论文中容易被误读为重复读取可治所有误差。

**处理。** live 理论骨架将 §3.2 拆成：

- **引理 3.1（重复读取的方差收益）—假设 A3.1—反例条件**：显式区分固定 D2D、给定输入的量化/确定性项、随机读出项；写明 \(\mathbb E\|\bar\varepsilon_r\|^2=\operatorname{Tr}(C)/r\) 需要两两不相关、零均值、同协方差矩阵。**本仓库把每次 pass 独立抽样的 C2C 与读出噪声归入随机项；若某实验中的 C2C 在重复窗口内相关或固定，则不得套用 \(1/r\) 结论，应归入静态/相关误差项。**
- **引理 3.2（动作—误差源分离）—假设 A3.2—反例条件**：位宽只作用于量化项并增加转换账单；校准只能吸收声明函数类能表示的确定性分量、不能消除独立随机噪声；最低代价达标动作依赖误差源，没有普适最优动作。
- v0.3 的三个压力情景仍只作**模型内机制示例**，不是普遍最优声明。

**影响范围。** 仅 live 理论文档的结构化改写；v0.3 数据/代码未变。

## E-03｜冻结文档副本保留旧环境路径（刻意不修）

**现象。** 公开仓库 live README 里的本机 Python 绝对路径已在 `main` 的 `0560e1b` 清除；但 v0.2/v0.3 冻结快照内的 README 文档副本仍是冻结时的字节，仍含旧的运行环境命令。`results/frozen-v0.2/README.md`、`results/frozen-v0.3/README.md` 受各自 `MANIFEST.json` 的文档哈希保护。

**决定（2026-12-24）。** 保留冻结快照，不修改文档哈希，不重写 Git 历史。原因是这些文档副本是可复现冻结版本的一部分；为了清除本机路径而改动它们会破坏已公开的校验链。运行说明应以 live [README.md](README.md)、[results/README.md](results/README.md) 与 [results/v0.3/README.md](results/v0.3/README.md) 为准，它们均使用通用 `pip` / `python -m` 命令。

**影响范围。** 公开仓库当前树仍会在这两份冻结 README 中找到旧环境路径；这是被记录的、接受的历史残留，不是未完成的哈希修复，也不构成修改冻结链的理由。具体规则见 [WORKFLOW.md](WORKFLOW.md) 第 1 节第 7 条。

## 引用建议

- **v0.3 数据、图与实验结果**：引用 [results/frozen-v0.3/MANIFEST.json](results/frozen-v0.3/MANIFEST.json) 对应的冻结版本；不要用 live 文档中的修正反推 v0.3 快照已改。
- **理论符号与引理表述**：引用 live [02-四条理论支柱.md](02-四条理论支柱.md) 的 post-v0.3 修订，并注明 v0.3 冻结副本保留了 E-01/E-02 之前的措辞；下一次冻结应把本勘误纳入新版本。
- **任何代码/数据修订或补充实验**：必须开 **v0.4**，不得原地修改 v0.3。流程见 [WORKFLOW.md](WORKFLOW.md)。

-- 记录：文档级勘误（docs-only），不改冻结快照。
