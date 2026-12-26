"""Build clean submission sources and PDFs from the working draft.

This is a theory-branch documentation helper, not part of frozen v0.2/v0.3.
Requirements: pypandoc_binary (pandoc 3.x), PyMuPDF, Google Chrome.
Run from anywhere:
    python paper-drafts/build_submission.py
"""

from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import hashlib
from pathlib import Path

import pymupdf
import pypandoc

HERE = Path(__file__).resolve().parent
DRAFT = HERE / "pn-cost-boundary-zh-draft-v0.1.md"
CSS = HERE / "print.css"
CHROME = Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")
PRE_MD = HERE / "pn-cost-boundary-zh-submission-v0.1.md"
PRE_PDF = HERE / "pn-cost-boundary-zh-submission-v0.1.pdf"
ANO_MD = HERE / "anonymous-review-zh-v0.1.md"
ANO_PDF = HERE / "anonymous-review-zh-v0.1.pdf"
TMP = Path(r"D:\tmp_pn_pdf_build")
PDF_DATE = "D:20261226080000Z"  # fixed document date; full-file SHA is build-specific

LOCAL_LINK = re.compile(r"(?<!!)\[([^\]]+)\]\(([^)]+)\)")
FOOTER_MARK = "\n---\n\n> 工作稿；数据与图以"

PRE_AVAIL = """

## 数据与代码可用性

代码、v0.2/v0.3 冻结结果、逐文件 SHA-256 与复现入口见 [https://github.com/caoyilin3/pn-cost-boundary](https://github.com/caoyilin3/pn-cost-boundary)。v0.2 与 v0.3 的冻结时间分别为 2026-12-21 与 2026-12-23；逐文件哈希分别在 `results/frozen-v0.2/MANIFEST.json` 与 `results/frozen-v0.3/MANIFEST.json`。本文不修改冻结快照；v0.4 未开启。
"""

ANO_AVAIL = """

## 数据与代码可用性

实验参数、随机种子、图表数据与复现说明见匿名补充材料。为遵守双盲要求，本文不提供可定位作者的代码仓库或外部链接。
"""


def clean_body(draft: str) -> str:
    body = draft[draft.index("## 摘要"):]
    if FOOTER_MARK in body:
        body = body.split(FOOTER_MARK, 1)[0].rstrip() + "\n"

    def drop_local_link(match: re.Match) -> str:
        target = match.group(2).strip()
        if target.startswith(("http://", "https://", "mailto:")):
            return match.group(0)
        return match.group(1)

    body = LOCAL_LINK.sub(drop_local_link, body)
    # The working draft footer says "工作稿"; the submission uses a data
    # availability statement instead. Keep the body otherwise identical.
    return body.rstrip() + "\n"


def make_sources() -> tuple[str, str, str, str]:
    draft = DRAFT.read_text(encoding="utf-8")
    title_cn, title_en = draft.splitlines()[0], draft.splitlines()[2]
    body = clean_body(draft)
    for forbidden in ("WT", "双门口", "\\parallel"):
        if forbidden in body:
            raise SystemExit(f"source still contains forbidden notation/phrase: {forbidden}")
    if body.count(r"B_C^{\mathrm{wr}}") < 2:
        raise SystemExit("expected wr-labelled write budget in §2.4 and A2.5")
    ref_marker = "\n## 参考文献\n"
    if ref_marker not in body:
        raise SystemExit("reference section marker not found")
    pre_header = "\n\n".join([
        title_cn,
        title_en,
        "**曹译霖 · 独立研究者**",
        "**预印本 v0.1 · 2026-12-26**  \n**证据等级：T2–T3（S1 合成仿真 + 公共参数部分锚定）· 非芯片实测**",
    ]) + "\n\n"
    ano_header = "\n\n".join([
        title_cn,
        title_en,
        "**匿名评审版本 · 2026-12-26**",
        "> 本文所有实验参数、随机种子、图表数据与复现说明均在匿名补充材料中提供；本文不依赖外部仓库链接。证据等级为 T2–T3（S1 合成仿真 + 公共参数部分锚定），非芯片实测。",
    ]) + "\n\n"
    pre_body = body.replace(ref_marker, PRE_AVAIL + ref_marker, 1)
    ano_body = body.replace("见数据与代码可用性", "见匿名补充材料")
    ano_body = ano_body.replace(ref_marker, ANO_AVAIL + ref_marker, 1)
    pre_md = pre_header + pre_body
    ano_md = ano_header + ano_body
    if "见数据与代码可用性" in ano_md:
        raise SystemExit("anonymous draft still points to a named availability section")
    for forbidden in ("v0.4", "冻结", "MANIFEST", "frozen", "caoyilin3"):
        if forbidden.lower() in ano_md.lower():
            raise SystemExit(f"anonymous source still contains governance/identity string: {forbidden}")
    PRE_MD.write_text(pre_md, encoding="utf-8")
    ANO_MD.write_text(ano_md, encoding="utf-8")
    return title_cn, title_en, pre_md, ano_md


def run_pandoc(md: Path, html: Path, title: str, anonymous: bool) -> None:
    pandoc = pypandoc.get_pandoc_path()
    args = [
        pandoc, str(md), "-f", "markdown+tex_math_single_backslash+tex_math_dollars",
        "-t", "html5", "--standalone", "--mathml", "--embed-resources",
        "--css", str(CSS), "--metadata", f"pagetitle={title}",
        "--metadata", "lang=zh-CN", "-o", str(html),
    ]
    if not anonymous:
        args += ["--metadata", "author=曹译霖"]
    # Relative figure paths (../figures/...) must resolve from paper-drafts/.
    result = subprocess.run(args, cwd=HERE, capture_output=True, text=True,
                            encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise SystemExit("pandoc failed: " + result.stderr[:2000])
    text = html.read_text(encoding="utf-8", errors="replace")
    if "data:image/png;base64," not in text:
        raise SystemExit("pandoc HTML has no embedded image data")
    if "\\mathrm" in text and "<math" not in text:
        raise SystemExit("math was not converted to MathML")
    # Keep each raster figure, its Chinese caption, and its English caption
    # in one block so Chrome cannot split the image across a page boundary.
    text, wrapped = re.subn(
        r'(<figure>.*?</figure>\s*<p><em>Fig\. PN-E[3-8].*?</em></p>)',
        r'<div class="figure-block">\1</div>',
        text,
        flags=re.S,
    )
    if wrapped != 6:
        raise SystemExit(f"expected 6 figure blocks, wrapped {wrapped}")
    html.write_text(text, encoding="utf-8")
    print("wrote", html.name, "images", text.count("data:image/png;base64,"))


def chrome_pdf(html: Path, pdf: Path) -> None:
    if not CHROME.exists():
        raise SystemExit("Chrome not found")
    profile = TMP / (html.stem + "_profile")
    if profile.exists():
        shutil.rmtree(profile)
    args = [
        str(CHROME), "--headless=new", "--disable-gpu", "--no-sandbox",
        "--disable-extensions", "--no-pdf-header-footer",
        f"--user-data-dir={profile}", "--virtual-time-budget=15000",
        "--run-all-compositor-stages-before-draw",
        f"--print-to-pdf={pdf}", html.resolve().as_uri(),
    ]
    result = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if not pdf.exists() or pdf.stat().st_size < 10000:
        raise SystemExit("Chrome did not produce PDF: " + result.stderr[-2000:])
    print("wrote", pdf.name, pdf.stat().st_size, "bytes")


def set_metadata(pdf: Path, title: str, author: str | None, anonymous: bool) -> None:
    doc = pymupdf.open(pdf)
    meta = dict(doc.metadata or {})
    meta["title"] = title
    meta["subject"] = (
        "Anonymous review copy; evidence levels T2-T3; simulation boundary analysis"
        if anonymous else
        "Preprint working paper; evidence levels T2-T3; simulation boundary analysis"
    )
    meta["keywords"] = "compute-in-memory; post-von Neumann; cost-boundary; formal evaluation; reproducible research"
    meta["creator"] = "anonymous" if anonymous else "pn-cost-boundary"
    meta["creationDate"] = PDF_DATE
    meta["modDate"] = PDF_DATE
    # Keep the Chrome producer, but make the author field explicit.
    if author:
        meta["author"] = author
    else:
        meta["author"] = ""
    doc.set_metadata(meta)
    # Add plain page numbers in the bottom margin (outside the text block).
    n = doc.page_count
    for i, page in enumerate(doc, 1):
        rect = page.rect
        label = f"{i} / {n}"
        page.insert_text(
            (rect.width / 2 - 9, rect.height - 12), label,
            fontsize=8, fontname="helv", color=(0.35, 0.35, 0.35), overlay=True,
        )
    tmp = pdf.with_suffix(".tmp.pdf")
    doc.save(tmp, garbage=3, deflate=True)
    doc.close()
    tmp.replace(pdf)


def write_checksums() -> None:
    lines = [
        "# SHA-256 sums for the final, text-verified PDFs (2026-12-26).",
        "# Verify from paper-drafts/: sha256sum -c PDF-SHA256SUMS.txt",
    ]
    for pdf in (PRE_PDF, ANO_PDF):
        lines.append(f"{hashlib.sha256(pdf.read_bytes()).hexdigest()}  {pdf.name}")
    (HERE / "PDF-SHA256SUMS.txt").write_bytes(("\n".join(lines) + "\n").encode("utf-8"))


def main() -> None:
    TMP.mkdir(exist_ok=True)
    title_cn, title_en, _, _ = make_sources()
    clean_title = title_cn.removeprefix("# ").strip()
    print("sources ready")
    for md, name, pdf, anonymous in [
        (PRE_MD, "preprint", PRE_PDF, False),
        (ANO_MD, "anonymous", ANO_PDF, True),
    ]:
        html = TMP / (name + ".html")
        run_pandoc(md, html, clean_title, anonymous)
        chrome_pdf(html, pdf)
        set_metadata(pdf, clean_title, None if anonymous else "曹译霖", anonymous)
        print("done", pdf.name)
    write_checksums()
    print("wrote PDF-SHA256SUMS.txt")


if __name__ == "__main__":
    main()
