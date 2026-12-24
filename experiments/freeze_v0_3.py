"""Create or verify the immutable v0.3 analysis snapshot.

Usage:
    python -m experiments.freeze_v0_3              # create (refuses to overwrite)
    python -m experiments.freeze_v0_3 --check      # verify the snapshot
    python -m experiments.freeze_v0_3 --check-live # verify snapshot + live v0.3 artifacts + v0.2 prereq

The snapshot covers all v0.3 result data, v0.3 figures, the v0.3 helper modules,
runner/figure/test scripts, the v0.3 report, POSITIONING.md and the four-pillar
theory memo. v0.2 is recorded as a verified prerequisite; this script does not
modify or duplicate the v0.2 snapshot.

--check verifies the immutable snapshot. --check-live additionally verifies
that the live v0.3 data/figures/code still match the snapshot and that the
prerequisite v0.2 manifest hash is unchanged. Documents are snapshotted copies;
live docs are allowed to gain later post-freeze material and are not required
to remain byte-identical.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
FROZEN = RESULTS / "frozen-v0.3"
V02 = RESULTS / "frozen-v0.2"
RELEASE = "v0.3"
S1_PROVENANCE = "synthetic:PN-S1-illustrative-v0.1"

DATA_FILES = [
    "results/v0.3/paired_ci_replicates.csv",
    "results/v0.3/paired_ci_summary.csv",
    "results/v0.3/paired_ci_summary.json",
    "results/v0.3/paired_ci_contrasts.json",
    "results/v0.3/coupling_points.csv",
    "results/v0.3/coupling_results.json",
    "results/v0.3/p3_refresh_points.csv",
    "results/v0.3/p3_write_policies.csv",
    "results/v0.3/p3_results.json",
    "results/v0.3/sparsity_grid.csv",
    "results/v0.3/sparsity_summary.json",
    "results/v0.3/literature_anchor_grid.csv",
    "results/v0.3/literature_anchor_summary.json",
]

FIGURE_FILES = [
    "figures/PN-E5-v0.3-多种子配对重复.png",
    "figures/PN-E6-v0.3-噪声能量耦合.png",
    "figures/PN-E7-v0.3-稀疏度形状量程.png",
    "figures/PN-E8-v0.3-写入刷新漂移.png",
]

CODE_FILES = [
    "pnmodel/instances.py",
    "pnmodel/policy.py",
    "pnmodel/stats.py",
    "experiments/run_v03_paired_ci.py",
    "experiments/derive_v03_contrasts.py",
    "experiments/run_v03_coupling.py",
    "experiments/run_v03_p3.py",
    "experiments/run_v03_sparsity.py",
    "experiments/run_v03_literature_anchor.py",
    "experiments/make_v03_paired_ci_figure.py",
    "experiments/make_v03_coupling_figure.py",
    "experiments/make_v03_sparsity_figure.py",
    "experiments/make_v03_p3_figure.py",
    "experiments/freeze_v0_3.py",
    "tests/test_policy_v03.py",
    "tests/test_v03_artifacts.py",
]

# role, original_path, snapshot_path
DOCUMENTS = [
    ("v0.3 report", "results/v0.3/README.md", "README.md"),
    ("research positioning", "POSITIONING.md", "POSITIONING.md"),
    ("four-pillar theory memo", "02-四条理论支柱.md", "02-四条理论支柱.md"),
]

DEPENDENCY_FILES = [
    "results/frozen-v0.2/MANIFEST.json",
    "results/frozen-v0.2/SHA256SUMS.txt",
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _prepend_banner(text: str, original_path: str) -> str:
    banner = (
        f"> **v0.3 冻结快照副本。** 原始文件：`{original_path}`；逐文件 SHA-256 见 "
        "[MANIFEST.json](MANIFEST.json)。相对链接已按快照目录改写；数据、图、代码与测试副本在 `files/`。"
    )
    lines = text.splitlines()
    if lines and lines[0].startswith("# "):
        lines[1:1] = ["", banner]
    else:
        lines[0:0] = [banner, ""]
    return "\n".join(lines).rstrip() + "\n"


def _rewrite_report_links(text: str) -> str:
    out = text
    for original in DATA_FILES:
        name = Path(original).name
        out = out.replace(f"]({name})", f"](files/results/v0.3/{name})")
    for prefix in ("pnmodel/", "experiments/", "figures/", "tests/"):
        out = out.replace(f"](../../{prefix}", f"](files/{prefix}")
    out = out.replace("](../../POSITIONING.md)", "](POSITIONING.md)")
    out = out.replace("](../../02-四条理论支柱.md)", "](02-四条理论支柱.md)")
    out = out.replace("](../frozen-v0.3/)", "](./)")
    out = out.replace("](../frozen-v0.3/MANIFEST.json)", "](MANIFEST.json)")
    return out


def _rewrite_positioning_links(text: str) -> str:
    out = text
    for name in ("literature_anchor_summary.json", "literature_anchor_grid.csv"):
        out = out.replace(f"](results/v0.3/{name})", f"](files/results/v0.3/{name})")
    out = out.replace("](results/v0.3/README.md)", "](README.md)")
    out = out.replace("](results/frozen-v0.3/MANIFEST.json)", "](MANIFEST.json)")
    out = out.replace("](results/README.md)", "](../../results/README.md)")
    out = out.replace("](results/frozen-v0.2/)", "](../../results/frozen-v0.2/)")
    return out


def _rewrite_theory_links(text: str) -> str:
    out = text
    out = out.replace("](results/v0.3/README.md)", "](README.md)")
    out = out.replace("](results/frozen-v0.3/MANIFEST.json)", "](MANIFEST.json)")
    out = out.replace("](01-形式模型.md)", "](../../01-形式模型.md)")
    out = out.replace("](00-核心理论.md)", "](../../00-核心理论.md)")
    return out


def snapshot_documents() -> list[dict]:
    rewriters = {
        "README.md": _rewrite_report_links,
        "POSITIONING.md": _rewrite_positioning_links,
        "02-四条理论支柱.md": _rewrite_theory_links,
    }
    docs = []
    for role, original, snapshot in DOCUMENTS:
        source_text = (ROOT / original).read_text(encoding="utf-8")
        rewritten = rewriters[snapshot](source_text)
        frozen_text = _prepend_banner(rewritten, original)
        target = FROZEN / snapshot
        target.write_text(frozen_text, encoding="utf-8")
        docs.append({
            "role": role,
            "original_path": original,
            "snapshot_path": snapshot,
            "bytes": target.stat().st_size,
            "source_sha256_at_freeze": sha256_bytes(source_text.encode("utf-8")),
            "snapshot_sha256": sha256_file(target),
            "live_locked": False,
            "note": "Snapshot copy with links rewritten for this directory; live docs may evolve.",
        })
    return docs


def entries() -> list[tuple[str, str]]:
    return [(p, f"files/{p}") for p in DATA_FILES + FIGURE_FILES + CODE_FILES]


def dependency_info() -> dict:
    manifest_path = V02 / "MANIFEST.json"
    if not manifest_path.exists():
        raise SystemExit("v0.2 prerequisite snapshot is missing: " + str(manifest_path))
    v02_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    return {
        "release": v02_manifest.get("release", "v0.2"),
        "snapshot_path": "results/frozen-v0.2",
        "manifest_path": "results/frozen-v0.2/MANIFEST.json",
        "manifest_sha256": sha256_file(manifest_path),
        "sha256sums_path": "results/frozen-v0.2/SHA256SUMS.txt",
        "sha256sums_sha256": sha256_file(V02 / "SHA256SUMS.txt"),
        "artifact_count": v02_manifest.get("artifact_count"),
        "frozen_at_local": v02_manifest.get("frozen_at_local"),
        "verification_command": "python -m experiments.freeze_v0_2 --check --check-live",
        "note": (
            "v0.3 scripts import v0.2 pnmodel modules and read v0.2 MNIST checkpoint/"
            "calibration and frozen parameters. The v0.2 snapshot remains the immutable "
            "source for those prerequisites; its manifest and SHA256SUMS are copied in "
            "dependencies/ for this release."
        ),
    }


def _write_sums(manifest: dict) -> None:
    lines = []
    for path in ["README.md", "POSITIONING.md", "02-四条理论支柱.md"]:
        lines.append(f"{sha256_file(FROZEN / path)}  {path}")
    for item in manifest["artifacts"]:
        lines.append(f"{item['sha256']}  {item['snapshot_path']}")
    for item in manifest["dependency_copies"]:
        lines.append(f"{item['sha256']}  {item['snapshot_path']}")
    (FROZEN / "SHA256SUMS.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def create() -> None:
    if FROZEN.exists():
        raise SystemExit(
            f"{FROZEN} already exists. Use --check to verify it. "
            "The snapshot is frozen and must not be overwritten."
        )
    missing = [p for p in DATA_FILES + FIGURE_FILES + CODE_FILES + DEPENDENCY_FILES
               + [d[1] for d in DOCUMENTS] if not (ROOT / p).exists()]
    if missing:
        raise SystemExit("missing v0.3 artifacts: " + ", ".join(missing))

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

    dep_copies = []
    for original in DEPENDENCY_FILES:
        if Path(original).name == "MANIFEST.json":
            target_name = "v0.2-MANIFEST.json"
        else:
            target_name = "v0.2-SHA256SUMS.txt"
        target = FROZEN / "dependencies" / target_name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / original, target)
        dep_copies.append({
            "original_path": original,
            "snapshot_path": str(target.relative_to(FROZEN)).replace("\\", "/"),
            "bytes": target.stat().st_size,
            "sha256": sha256_file(target),
        })
    docs = snapshot_documents()

    tz8 = timezone(timedelta(hours=8))
    now_utc = datetime.now(timezone.utc).replace(microsecond=0)
    now_local = now_utc.astimezone(tz8)
    manifest = {
        "release": RELEASE,
        "status": "frozen",
        "frozen_at_utc": now_utc.isoformat().replace("+00:00", "Z"),
        "frozen_at_local": now_local.isoformat(),
        "primary_provenance": S1_PROVENANCE,
        "public_anchor_scope": (
            "partial: host DRAM (Horowitz 2014) and 8-bit ADC (Chan et al. 2012) only; "
            "DAC, cell, instance, write/verify and all device nonidealities remain S1 synthetic"
        ),
        "evidence_note": (
            "Synthetic S1 energy/device scenario, with a partial public-parameter anchor. "
            "MNIST accuracy is on the real test split; nonidealities and energy are simulated. "
            "Not a chip measurement and not a complete device calibration."
        ),
        "scope": (
            "v0.3 post-v0.2 analysis: paired multi-seed CI, noise-energy coupling, "
            "P3 write/refresh/drift, expanded sparsity/range sweep, partial public anchor"
        ),
        "v02_prerequisite": dependency_info(),
        "artifact_count": len(manifest_entries),
        "artifacts": manifest_entries,
        "dependency_copies": dep_copies,
        "document_count": len(docs),
        "documents": docs,
        "cover_readme": {
            "snapshot_path": "README.md",
            "description": "Frozen copy of results/v0.3/README.md, links rewritten.",
        },
        "verification_command": "python -m experiments.freeze_v0_3 --check",
        "verification_scope": (
            "Default --check verifies this snapshot against its manifest; --check-live also "
            "verifies live v0.3 data/figures/code AND the v0.2 prerequisite manifest hash. "
            "Live documents may evolve; snapshot document copies stay immutable."
        ),
    }
    # Normalize paths from Windows separator.
    for item in manifest["artifacts"]:
        item["snapshot_path"] = item["snapshot_path"].replace("\\", "/")
    (FROZEN / "MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    _write_sums(manifest)
    print("frozen", RELEASE, "at", manifest["frozen_at_local"])
    print("snapshot", FROZEN.relative_to(ROOT))
    print("artifacts", manifest["artifact_count"], "documents", len(docs))
    print("v0.2 dependency manifest sha256", manifest["v02_prerequisite"]["manifest_sha256"])


def verify(include_live: bool = False) -> list[str]:
    manifest_path = FROZEN / "MANIFEST.json"
    if not manifest_path.exists():
        return ["missing MANIFEST.json"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    bad: list[str] = []
    if manifest.get("release") != RELEASE or manifest.get("status") != "frozen":
        bad.append("manifest release/status is not v0.3/frozen")
    # Snapshot artifacts.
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
    # Snapshot docs.
    for doc in manifest.get("documents", []):
        path = FROZEN / doc["snapshot_path"]
        if not path.exists():
            bad.append(f"missing snapshot document {doc['snapshot_path']}")
            continue
        if path.stat().st_size != doc["bytes"] or sha256_file(path) != doc["snapshot_sha256"]:
            bad.append(f"snapshot document mismatch {doc['snapshot_path']}")
    # Copied dependency metadata.
    for item in manifest.get("dependency_copies", []):
        path = FROZEN / item["snapshot_path"]
        if not path.exists() or sha256_file(path) != item["sha256"]:
            bad.append(f"dependency copy mismatch {item['snapshot_path']}")
    # Live v0.2 prerequisite check.
    if include_live:
        dep = manifest.get("v02_prerequisite", {})
        v02_manifest = ROOT / dep.get("manifest_path", "results/frozen-v0.2/MANIFEST.json")
        if not v02_manifest.exists() or sha256_file(v02_manifest) != dep.get("manifest_sha256"):
            bad.append("v0.2 prerequisite manifest hash mismatch")
        v02_sums = ROOT / dep.get("sha256sums_path", "results/frozen-v0.2/SHA256SUMS.txt")
        if not v02_sums.exists() or sha256_file(v02_sums) != dep.get("sha256sums_sha256"):
            bad.append("v0.2 prerequisite SHA256SUMS hash mismatch")
    return bad


def check(include_live: bool) -> None:
    bad = verify(include_live)
    if bad:
        raise SystemExit("INTEGRITY FAILURE:\n" + "\n".join(bad))
    manifest = json.loads((FROZEN / "MANIFEST.json").read_text(encoding="utf-8"))
    print("OK: v0.3 frozen snapshot verified" + (" (and live v0.3 files + v0.2 prerequisite)" if include_live else ""))
    print("release", manifest["release"], "artifacts", manifest["artifact_count"],
          "documents", manifest["document_count"])
    print("frozen_at", manifest["frozen_at_local"])
    print("prerequisite:", manifest["v02_prerequisite"]["verification_command"])
    if include_live:
        print("note: live documents (README/POSITIONING/theory memo) may evolve; snapshot copies are immutable.")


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
