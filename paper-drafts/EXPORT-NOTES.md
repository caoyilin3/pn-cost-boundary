# PDF 导出与实查记录（2026-12-26）

## 成品

| 版本 | Markdown 源 | PDF | 页数 |
|---|---|---:|---:|
| 预印本（含作者、公开数据链接） | [pn-cost-boundary-zh-submission-v0.1.md](pn-cost-boundary-zh-submission-v0.1.md) | [pn-cost-boundary-zh-submission-v0.1.pdf](pn-cost-boundary-zh-submission-v0.1.pdf) | 16 |
| 匿名评审版 | [anonymous-review-zh-v0.1.md](anonymous-review-zh-v0.1.md) | [anonymous-review-zh-v0.1.pdf](anonymous-review-zh-v0.1.pdf) | 16 |

工作稿（含工作台链接）仍为 [pn-cost-boundary-zh-draft-v0.1.md](pn-cost-boundary-zh-draft-v0.1.md)。提交用的两个干净源不包含 CLAIM-LEDGER、REFERENCE-AUDIT、写作工作台或投稿策略说明。

## 实际导出方式

- Markdown → HTML：pandoc 3.9（`pypandoc_binary`；`--standalone --mathml --embed-resources`），图片和 CSS 以 data URI 嵌入。
- HTML → PDF：Chrome 158.0 headless（`--print-to-pdf`，禁用浏览器页眉页脚）。
- 版式：[print.css](print.css)。每个图片块由脚本包成 `.figure-block`，其 `break-inside: avoid` 防止图片跨页被截断。
- 元数据与页码：PyMuPDF。PDF 有 16 页，页脚 `n / 16`；标题去掉 Markdown `#`。
- 复现命令：`python paper-drafts/build_submission.py`。该脚本从工作稿重新生成干净源并重建两个 PDF；它只写 theory 分支的 paper-drafts 文件，不碰 v0.2/v0.3 冻结件。

> 导出依赖（`pypandoc_binary`、`pymupdf`、Chrome）是本次论文排版工具，不是冻结实验的运行依赖。

## 实查结果（不是只看 Markdown 链接）

- **作者-年份残留：** 两份干净源与 PDF 正文（不含文末参考文献）的作者-年份模式扫描均为 0；正文只有 `[1]`–`[18]` 编号引用。18 条文献表编号与正文引用一一对应。
- **图片嵌入：** 两个 PDF 各有且仅有 **6 个嵌入 PNG xref**；PN-E3–E8 各自落在第 **7、8、9、10、11、12 页**，一页一张，图片完整、未跨页。每张图中英文图注与对应图片同页。PN-E7 已排到 PN-E8 前，图号顺序为 E3→E8。
- **图注：** 与 [README.md](README.md) 的 `Fig. PN-E…` 英文标题逐条一致；中文图注为图内标题。
- **公式：** 实查第 4–5 页：命题 2.1、证明、引理 3.1/3.2 的 MathML 实际渲染正常；`\mathrm{RMSE}_{\mathrm{logit}}`、`\operatorname{Tr}(C)/r`、`e_{\mathrm{DAC}}^{\mathrm{ref}}+e_{\mathrm{ADC}}^{\mathrm{ref}}` 均可见，没有残留原始 LaTeX 源码（PDF 文本抽取中 `\mathrm`/`\operatorname` 为 0）。范数在贡献 4、引理 3.1 与证明三处统一为 \(\mathbb E\|\bar{\varepsilon}_r\|_2^2\)（PDF 抽取的范数两侧均为 `∥`）；第 5 页放大检查 `P99_1, P99_2` 显示为下标 1、2；贡献 2 与 §2.4 的 \(B_C\) 定义统一使用 \(E_B^{\mathrm{total}}\)、\(E_C^{\mathrm{total}}\)。
- **符号/交叉引用：** 当前源码、两份 PDF 的 `WT` 与“双门口”均为 0；“双门窗口”出现 2 次；§2.4 与 A2.5 的写入预算角标统一为 `wr`。匿名版全文“见匿名补充材料”为 2 处（§5 与末尾数据可用性节），“见数据与代码可用性”为 0；预印本保留该节指引。源码无 `\parallel`，三处范数均只用 `\|`。`build_submission.py` 已加断言，今后重建若重新引入 `WT`、`双门口`、`\parallel` 或匿名版指向仓库小节会直接失败。
- **表格：** 第 4–5 页假设反例表跨页时重复表头，内容未被裁切；第 13 页 T0–T4 表完整且清晰。全部表格经 PyMuPDF 渲染图目视检查。
- **工作台痕迹：** 两个 PDF 正文均无 `CLAIM-LEDGER`、`REFERENCE-AUDIT`、`写作工作台`、`工作标题`、`投稿策略`、`WORKFLOW.md`、`01 形式模型`、`02 理论骨架`、`POSITIONING.md`、`pnmodel/accounting.py`、`本仓库`。投稿源中已将这些改为自包含的论文表述或普通说明。
- **预印本元数据：** 标题为论文中文标题，Author 为“曹译霖”，Creator 为 `pn-cost-boundary`；首页只保留证据等级与非芯片实测，不再放冻结路径或 v0.4 声明；冻结版本声明和“v0.4 未开启”只在后面的“数据与代码可用性”一节出现，且该节给出公开仓库。
- **匿名版元数据：** 首页使用匿名补充材料声明（“所有实验参数、随机种子、图表数据与复现说明均在匿名补充材料中提供；本文不依赖外部仓库链接”），不含内部目录、冻结或版本治理词；Author 字段为空（PyMuPDF 与 pypdf 均核对），Creator 为 `anonymous`，XMP 为空；正文中 `v0.4`、`冻结`、`MANIFEST`、`frozen`（含大小写）均为 0，且不含“曹译霖”“caoyilin3”“pn-cost-boundary”或作者仓库链接。匿名文件名不含项目名；参考文献列表仍有 Murmann 的公开 ADC survey GitHub 链接，这是他人资源，不是作者仓库。
- **匿名版边界：** PDF 本身已脱名，但文件位于公开 theory 仓库时仍可通过仓库历史定位作者。真正的双盲投稿应提交匿名文件到投稿系统，不要把公开预印本/仓库当作匿名渠道。
- **年份说明：** [7] 以所引 v2 写 `2026（首版 2025；本文引用 v2）`；[14] 按原书出版年 `2018（按原书出版年；Crossref 索引 2019）`，两者与 [REFERENCE-AUDIT.md](REFERENCE-AUDIT.md) 一致。

## 2026-12-26 16:16 最新重建与发布哈希

- 本地重新运行 `python paper-drafts/build_submission.py` 后，以 **pypdf、PyMuPDF、pdftotext 4.06（UTF-8）与 PDFium（pypdfium2）** 分别核对两份 PDF：`WT`=0、`双门口`=0、`\parallel`=0、`双门窗口`=2；匿名版 `见数据与代码可用性`=0、`见匿名补充材料`=2。2026-12-26 17:03 对 `verified-release-20261226T1616` 中的匿名 PDF 实测 SHA-256=`cf4cf2b3667f33dde62be8edb0bf7556a5f8bf17e2b65bf424ad21226a1b0601`，在快照目录中 `sha256sum -c PDF-SHA256SUMS.txt` 两份均 OK；对两份提交 Markdown 源运行 `grep -nE 'WT|双门口|\\parallel'` 无匹配（退出 1）。
- 当前发布文件：[PDF-SHA256SUMS.txt](PDF-SHA256SUMS.txt) 记录本次两份 PDF 的完整 SHA-256；脚本每次重建都会重写该清单。
- 最新实测：预印本 PDF 2,755,172 bytes，SHA-256 `223394bd6bf955652fd3a7c113c0658f61c789adbcdaea9c9fccba7928bc14bd`；匿名版 PDF 2,751,590 bytes，SHA-256 `cf4cf2b3667f33dde62be8edb0bf7556a5f8bf17e2b65bf424ad21226a1b0601`。
- PDF 的完整文件哈希含 Chrome 生成的 PDF 对象标识，重新构建即使文本相同也可能得到不同文件哈希；内容核对以多种抽取器的文本结果与 `PDF-SHA256SUMS.txt` 为准。
- 此前下载或附件缓存若是旧哈希，请以本轮哈希和重新导出的文件为准。
- 若同名附件仍被缓存，请使用与上述 PDF 字节完全相同的带时间文件名副本：[verified-release-20261226T1616/](verified-release-20261226T1616/README.md)，该目录另有 `PDF-SHA256SUMS.txt` 可通过 `sha256sum -c` 校验。

## 尚未做

- 尚未将论文挂到 Zenodo/ChinaXiv，未创建新 DOI；也未按具体期刊模板转 Word/LaTeX。
- 预印本/匿名版均为 work 草稿的排版版本；若修改内容，重新运行 `build_submission.py` 并重查上述项目。
