"""Create or verify the immutable v0.2 result snapshot.

Usage:
    python -m experiments.freeze_v0_2            # create (refuses to overwrite)
    python -m experiments.freeze_v0_2 --check    # verify snapshot integrity
    python -m experiments.freeze_v0_2 --check-live  # also verify live v0.2 files

The snapshot intentionally excludes the post-freeze MNIST ablation outputs and
PN-E4. It copies v0.2 result data, v0.2 result figures, and the source/config/
test files needed to regenerate them into results/frozen-v0.2/.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
FROZEN = RESULTS / "frozen-v0.2"
PROVENANCE = "synthetic:PN-S1-illustrative-v0.1"
RELEASE = "v0.2"

# Frozen v0.2 result data (does NOT include post-freeze ablation outputs).
DATA_FILES = [
    "results/gemv_grid_sweep.csv",
    "results/gemv_noise_sweep.csv",
    "results/gemv_sparsity_sweep.csv",
    "results/gemv_summary.json",
    "results/window_decomposition.csv",
    "results/window_mechanism_summary.json",
    "results/mnist_mlp_checkpoint.npz",
    "results/mnist_mlp_results.json",
    "results/mnist_training_history.json",
]

FIGURE_FILES = [
    "figures/PN-E1-精度与转换预算边界.png",
    "figures/PN-E2-稀疏性与阵列利用率.png",
    "figures/PN-E3-v0.2-阵列规模窗口机制.png",
]

CODE_FILES = [
    "pnmodel/accounting.py",
    "pnmodel/crossbar.py",
    "pnmodel/__init__.py",
    "experiments/scenario.py",
    "experiments/run_gemv_controls.py",
    "experiments/run_mnist_mlp.py",
    "experiments/make_gemv_figures.py",
    "experiments/window_analysis.py",
    "experiments/make_window_figure.py",
    "figures/make_pn_f1.py",
    "experiments/__init__.py",
    "tests/test_accounting.py",
    "tests/test_crossbar.py",
    "requirements.txt",
    "experiments/freeze_v0_2.py",
]

DOC_SOURCE = "results/README.md"
POST_FREEZE_NOT_INCLUDED = [
    "results/mnist_ablation_results.json",
    "results/mnist_ablation_conditions.csv",
    "figures/PN-E4-MNIST消融与误差归因.png",
    "experiments/run_mnist_ablation.py",
    "experiments/make_mnist_ablation_figure.py",
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def v02_document(source: str) -> str:
    """Return the v0.2-only results document, excluding post-freeze sections."""
    marker = "\n---\n\n## 7. 冻结后追加"
    text = source.split(marker, 1)[0].rstrip() + "\n"
    text = re.sub(
        r"冻结后新增的 MNIST 消融见 \[第 7 节\]\(#[^)]+\)，它不属于 v0\.2 快照。",
        "", text,
    )
    text = text.replace("；它们的误差归因见冻结后的 §7", "")
    text = "\n".join(
        line for line in text.splitlines()
        if not line.startswith("- 冻结后新产生的消融不进入快照")
    ) + "\n"
    return text


def snapshot_doc(source: str) -> str:
    """Rewrite the few links that change when README sits at the snapshot root."""
    text = v02_document(source)
    text = text.replace("](../figures/", "](files/figures/")
    text = text.replace("(frozen-v0.2/README.md)", "(README.md)")
    text = text.replace("(frozen-v0.2/MANIFEST.json)", "(MANIFEST.json)")
    text = text.replace("(frozen-v0.2/)", "(./)")
    text = text.replace(
        "# PN-02 实验结果\n",
        "# PN-02 实验结果（v0.2 冻结快照）\n\n"
        "> 本文件是 `results/README.md` 在冻结时的副本；相对链接已改写到本快照目录。\n",
        1,
    )
    return text


def entries() -> list[tuple[str, str]]:
    all_items = DATA_FILES + FIGURE_FILES + CODE_FILES
    return [(p, f"files/{p}") for p in all_items]


def create() -> None:
    if FROZEN.exists():
        raise SystemExit(
            f"{FROZEN} already exists. Use --check to verify it. "
            "The snapshot is frozen and must not be overwritten."
        )
    missing = [p for p in DATA_FILES + FIGURE_FILES + CODE_FILES + [DOC_SOURCE]
               if not (ROOT / p).exists()]
    if missing:
        raise SystemExit("missing v0.2 artifacts: " + ", ".join(missing))

    FROZEN.mkdir(parents=True)
    manifest_entries = []
    for original, snapshot_path in entries():
        source_path = ROOT / original
        target = FROZEN / snapshot_path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, target)
        manifest_entries.append({
            "original_path": original,
            "snapshot_path": snapshot_path,
            "bytes": target.stat().st_size,
            "sha256": sha256_file(target),
        })

    original_doc = (ROOT / DOC_SOURCE).read_text(encoding="utf-8")
    original_v02_doc = v02_document(original_doc)
    frozen_doc = snapshot_doc(original_doc)
    (FROZEN / "README.md").write_text(frozen_doc, encoding="utf-8")

    tz8 = timezone(timedelta(hours=8))
    now_utc = datetime.now(timezone.utc).replace(microsecond=0)
    now_local = now_utc.astimezone(tz8)
    manifest = {
        "release": RELEASE,
        "status": "frozen",
        "frozen_at_utc": now_utc.isoformat().replace("+00:00", "Z"),
        "frozen_at_local": now_local.isoformat(),
        "provenance": PROVENANCE,
        "evidence_note": (
            "Synthetic S1 energy scenario, not measurements. Task accuracy for MNIST is "
            "on the real MNIST test split; energy is synthetic."
        ),
        "scope": "v0.2 controlled GEMV results, window decomposition, MNIST baseline result",
        "frozen_document": {
            "source_path": DOC_SOURCE,
            "snapshot_path": "README.md",
            "source_sha256_at_freeze": hashlib.sha256(original_v02_doc.encode("utf-8")).hexdigest(),
            "snapshot_sha256": sha256_file(FROZEN / "README.md"),
            "note": "Links were rewritten relative to the snapshot root; content otherwise unchanged.",
        },
        "artifact_count": len(manifest_entries),
        "artifacts": manifest_entries,
        "post_freeze_not_included": POST_FREEZE_NOT_INCLUDED,
        "verification_command": "python -m experiments.freeze_v0_2 --check",
        "verification_scope": (
            "Default --check verifies this snapshot against its manifest; "
            "--check-live also verifies the live copies of all v0.2 data, figures and code."
        ),
    }
    (FROZEN / "MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    sums = [f"{sha256_file(FROZEN / 'README.md')}  README.md"]
    for item in manifest_entries:
        sums.append(f"{item['sha256']}  {item['snapshot_path']}")
    (FROZEN / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    print("frozen", RELEASE, "at", manifest["frozen_at_local"])
    print("snapshot", FROZEN.relative_to(ROOT))
    print("artifacts", manifest["artifact_count"])
    print("document hash", manifest["frozen_document"]["source_sha256_at_freeze"])


def check(include_live: bool) -> None:
    manifest_path = FROZEN / "MANIFEST.json"
    if not manifest_path.exists():
        raise SystemExit("no frozen snapshot; run without --check first")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    bad: list[str] = []
    if sha256_file(FROZEN / "README.md") != manifest["frozen_document"]["snapshot_sha256"]:
        bad.append("README.md")
    for item in manifest["artifacts"]:
        path = FROZEN / item["snapshot_path"]
        if not path.exists():
            bad.append(f"missing snapshot {item['snapshot_path']}")
            continue
        if path.stat().st_size != item["bytes"] or sha256_file(path) != item["sha256"]:
            bad.append(f"snapshot mismatch {item['snapshot_path']}")
        if include_live:
            live = ROOT / item["original_path"]
            if not live.exists() or sha256_file(live) != item["sha256"]:
                bad.append(f"live mismatch {item['original_path']}")
    if bad:
        raise SystemExit("INTEGRITY FAILURE:\n" + "\n".join(bad))
    print("OK: frozen snapshot verified" + (" (and live v0.2 files)" if include_live else ""))
    print("release", manifest["release"], "artifacts", manifest["artifact_count"])
    print("frozen_at", manifest["frozen_at_local"])
    if include_live:
        # README is mutable after freeze (post-freeze appendix); do not require live equality.
        print("note: live results/README.md is allowed to gain a post-freeze appendix.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--check-live", action="store_true")
    args = parser.parse_args()
    if args.check_live:
        check(True)
    elif args.check:
        check(False)
    else:
        create()


if __name__ == "__main__":
    main()
