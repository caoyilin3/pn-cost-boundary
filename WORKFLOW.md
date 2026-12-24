# 冻结纪律与版本工作流（v0.3 之后）

> 状态：v0.2 冻结于 2026-12-21；v0.3 冻结于 2026-12-23 21:42:56 +08:00。
> 本文件是 live 的流程约定，不属于任何已冻结快照；它约束后续修改的方式，但不修改旧快照。
> 相关入口：[v0.3 MANIFEST](results/frozen-v0.3/MANIFEST.json)、[v0.2 MANIFEST](results/frozen-v0.2/MANIFEST.json)、[文档勘误](ERRATA-v0.3.md)。
>
> **当前状态：v0.4 未开启。** v0.3 之后先做公开参数 sensitivity / 联合参数卡与论文写作；只有出现明确新问题、需要改代码/数据/图的 bug 修复或补充实验时才开 v0.4。不要为了“把 S1 拟合得更漂亮”开版本。没有 T4 实测资源时，论文定位停在“形式化评估框架 + 可复现仿真边界分析（T2/T3）”。

## 1. 硬规则

1. **冻结快照只读。** 不修改 `results/frozen-v0.2/`、`results/frozen-v0.3/` 下任何文件；不重写 `MANIFEST.json`、`SHA256SUMS.txt`，不用 `--force`-式操作覆盖快照。
2. **`--check-live` 失败不是要“修哈希”的信号。** 它说明 live v0.3 代码/数据/图或 v0.2 前置清单已偏离快照。先定位变更文件：若是无意修改，回退；若是必要 bug 修复或补充实验，开 **v0.4**，不原地改 v0.3。
3. **任何代码/数据/实验改动都开新版本。** 新实验、修复数值 bug、改仿真器/能量账/质量门槛/种子、重算或重新生成 v0.3 数据或图，全部进入 v0.4（或更高）的新前缀/新目录/新清单。即使输出“看上去一样”，也不要覆盖已冻结产物。
4. **live 文档可以演进，但快照文档副本不可变。** v0.3 manifest 中 `documents` 的 `live_locked` 为 `false`：理论纲领、定位文档（以及 live 的说明文档）可以后发修订；但 `results/frozen-v0.3/README.md`、`POSITIONING.md`、`02-四条理论支柱.md` 是冻结副本，不能编辑。文档修订不得被当作改写已冻结实验结果的许可。
5. **引用要带版本。** 引用 v0.3 数据、图与结果必须指 [results/frozen-v0.3/MANIFEST.json](results/frozen-v0.3/MANIFEST.json)（或 `--check` 验证通过的快照）；不要用后续 live 版本的数值冒充 v0.3。引用已在 live 修订的理论文本时，注明它是 post-v0.3 的文档修订；若内容影响 citable claim，更新 [ERRATA-v0.3.md](ERRATA-v0.3.md) 并在下一次冻结时纳入。
6. **文档级勘误不重开 v0.3。** 例如 v0.3 快照里的理论文档曾把 DAC/ADC 参考能量简写成同一个 `e_ref`；正确写法见 [ERRATA-v0.3.md](ERRATA-v0.3.md) 与 live [02-四条理论支柱.md](02-四条理论支柱.md)。快照副本保持原样，代码/数据未改。这种 docs-only 勘误不触发新实验版本；若修订需要改任何冻结的数据、图、代码或测试契约，就必须 v0.4。
7. **冻结副本里的旧环境路径保留（2026-12-24 决定）。** live README 与公开说明必须使用通用命令，不再写本机绝对路径；但已经冻结的 README 文档副本是历史快照，其字节受 manifest 保护。为遵守不可变纪律，**保留冻结副本原样、不改文档哈希、不重写 Git 历史**。读者运行命令应以 live README 为准，不要把冻结 README 的旧运行块当当前说明。未来的公开文档继续使用通用命令；若需要“完全零命中”的冻结版本，应在新的正式版本中处理，而不是回改旧快照。

## 2. 当前校验命令

```powershell
# v0.3：快照 / 快照 + live v0.3 数据、图、代码与 v0.2 前置哈希
python -m experiments.freeze_v0_3 --check
python -m experiments.freeze_v0_3 --check-live

# v0.2：快照 / 快照 + live v0.2 数据、图、代码
python -m experiments.freeze_v0_2 --check
python -m experiments.freeze_v0_2 --check-live

# 全部测试（包含 v0.3 snapshot 校验）
python -B -m unittest discover -s tests -v
```

- `--check` 不依赖 live 状态，只验证快照内文件与 manifest 哈希。
- `--check-live` 还会绑定 live v0.3 的 **33 个**数据/图/代码/测试 artifact 和 v0.2 前置 manifest 哈希；文档不是 live-locked。
- 若需要在冻结后查看快照引用，可直接读 `results/frozen-v0.3/README.md`（冻结报告副本），不要编辑它。

## 3. 变更分类

| 变更 | 允许的处理 | 不允许的捷径 |
|---|---|---|
| 文档措辞/符号/文献补充，未改变 v0.3 数值结果 | 修改 live 文档；若影响引用，更新 `ERRATA-v0.3.md` 并在下一次 release 纳入；不动快照副本 | 编辑 `results/frozen-v0.3/` 内文档；把 live 文档当快照 |
| 代码 bug、能量账公式、随机种子、位宽/质量门槛、补充实验、重算图/数据 | **开 v0.4**，新产物前缀、新 manifest、新测试/校验入口 | 改 `experiments/run_v03_*.py`、`pnmodel/*.py`、`results/v0.3/*` 或图后“更新”v0.3 manifest |
| 修复 v0.3 快照发现的不一致 | 先保留证据，开 v0.4 并在发布说明中写明 v0.3 的缺陷；旧快照不修 | 重新计算 v0.3 哈希使其通过；删除旧快照 |
| 增加只读审计/文档测试，不改变任何 v0.3 结果 | 可放新的测试文件（如 `tests/test_theory_docs.py`）；确保冻结时的 53 项旧测试与新增文档测试、`--check-live` 均仍通过 | 修改快照已包含的测试文件；借文档测试改冻结产物 |
| 需要新质量指标/新误差源/新种子 | v0.4 的新结果目录、图号（从 PN-E9 起）、manifest | 在 v0.3 目录追加同名文件或覆盖旧行 |

## 4. 开 v0.4 的最小步骤

> 前提触发条件（缺一不可）：(a) 已有明确、可写下的新问题或已确认的 bug；(b) 该变更无法仅靠 live 文档解决；(c) 愿意把它当作新版本、单独完成复现与校验。若只是把 S1 调得像某芯片、或没有预注册问题，不开 v0.4。

1. 在本文件/新文档写明 v0.4 的问题、假设、质量门槛与停止条件；不要先跑再看能不能挑出结论。
2. 新建 `results/v0.4/`（或新前缀）与新图编号；**不写** `results/v0.3/` 与既有图。
3. 以 `experiments/freeze_v0_3.py` 为模板复制为 `experiments/freeze_v0_4.py`，修改 `RELEASE`、`FROZEN`、artifact/document 列表与前置依赖；不要把旧 `v0.3` manifest 的路径指向新结果。
4. 新版本至少包含：可复现代码、数据、图、测试、精确源/证据等级、manifest、SHA256SUMS、`--check` 与 `--check-live`。
5. 新版本文档要说明与 v0.3 的差异、前置依赖（v0.3 manifest 哈希）、破坏性变化（如有）及旧结论是否仍成立。
6. 先跑旧快照校验（v0.2、v0.3 仍须通过）+ 新版本测试 + `freeze_v0_4 --check --check-live`；通过后才创建新冻结并更新 README 的版本表。

## 5. 冻结后的 v0.3 记录

- `release`: v0.3
- `frozen_at_local`: 2026-12-23T21:42:56+08:00
- `artifact_count`: 33（13 数据 + 4 图 + 16 代码/测试脚本）
- `documents`: 3（v0.3 报告、POSITIONING、02-四条理论支柱）
- 依赖：v0.2 manifest SHA-256 `19d79891fb8f149c23b16599abee90f31a1e0b31cfc1372ec6fb711881308a63`；依赖副本在 `results/frozen-v0.3/dependencies/`。
- `--check-live` 的文档策略：live docs 可变；snapshot docs 不可变（见 manifest 的 `documents[].live_locked=false`）。
- 公开仓库清理记录：live README 的机器特定解释器路径已在 `main` 的 `0560e1b` 替换为 `pip` / `python -m` 通用命令；冻结副本按上述第 7 条保持原样。
