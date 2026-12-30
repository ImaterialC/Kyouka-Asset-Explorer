"""Risk-tiered unittest runner for Kyouka Asset Explorer.

Tiers:
- Tier 0 (smoke-only): assets, GUI/UI modules, docs, version-only bumps.
  Compile + import checks run in CI; unit tests are skipped.
- Tier 1 (core safety): path/runtime safety, manifests, version discovery,
  downloader, SQLite URI, filters, worker policy, release publication.
- Tier 2 (parsers & CLI contracts): Tier 1 + binary parsers (Coneshell/CDB,
  Story, Spine cysp2skel), bundle renamer, and downstream CLI contracts.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import unittest
from pathlib import Path

TIER1_MODULES: tuple[str, ...] = (
    "tests.test_path_safety",
    "tests.test_runtime_state_paths",
    "tests.test_manifest_integrity",
    "tests.test_version_finder",
    "tests.test_downloader",
    "tests.test_sqlite_uri",
    "tests.test_exclude_filter",
    "tests.test_worker_policy",
    "tests.test_release_publication",
)

TIER2_MODULES: tuple[str, ...] = (
    "tests.test_coneshell_v3",
    "tests.test_story_deserializer",
    "tests.test_cysp2skel",
    "tests.test_bundle_renamer",
    "tests.test_cli_exit_codes",
    "tests.test_cli_update_master_db",
    "tests.test_cli_bundle_json",
)

_TIER0_PREFIXES: tuple[str, ...] = (
    "assets/",
    "src/ui/",
    "docs/",
)

_TIER0_SUFFIXES: tuple[str, ...] = (
    ".md",
    ".txt",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".svg",
)

_TIER0_EXACT: frozenset[str] = frozenset(
    {
        ".gitignore",
        "LICENSE",
        "THIRD_PARTY_NOTICES.md",
        "run_gui.bat",
        "run_cli.bat",
        "run_gui.sh",
        "src/__init__.py",
        ".github/FUNDING.yml",
        ".github/copilot-instructions.md",
    }
)

_TIER2_PREFIXES: tuple[str, ...] = (
    "src/cli.py",
    "src/coneshell",
    "src/cdb",
    "src/story_",
    "src/cysp",
    "src/bundle_renamer.py",
    "src/db_updater.py",
    "src/asset_inventory.py",
    "src/bundle_content",
    "src/files/",
    "tests/test_cli_",
    "tests/test_coneshell",
    "tests/test_story_",
    "tests/test_cysp",
    "tests/test_bundle_renamer",
)

_TIER2_EXACT: frozenset[str] = frozenset(
    {
        ".github/workflows/quality.yml",
        "tests/run_tier.py",
    }
)

_ZERO_SHA = "0" * 40


def classify_path(raw_path: str) -> int:
    path = raw_path.strip().replace("\\", "/").lstrip("./")
    if not path:
        return 0
    if (
        path in _TIER0_EXACT
        or path.startswith(_TIER0_PREFIXES)
        or path.lower().endswith(_TIER0_SUFFIXES)
    ):
        return 0
    if path in _TIER2_EXACT or path.startswith(_TIER2_PREFIXES):
        return 2
    return 1


def detect_changed_files(base: str | None) -> list[str] | None:
    candidates: list[list[str]] = []
    cleaned_base = (base or "").strip()
    if cleaned_base and cleaned_base != _ZERO_SHA:
        candidates.append(["git", "diff", "--name-only", f"{cleaned_base}...HEAD"])
        candidates.append(["git", "diff", "--name-only", cleaned_base, "HEAD"])
    else:
        candidates.append(["git", "diff", "--name-only", "HEAD~1", "HEAD"])

    for cmd in candidates:
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        except OSError:
            return None
        if proc.returncode == 0:
            files = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
            if files:
                return files
    return None


def resolve_tier(requested: str, base: str | None) -> tuple[str, list[str] | None]:
    if requested != "auto":
        return requested, None
    changed = detect_changed_files(base)
    if not changed:
        return "1", None
    level = max(classify_path(p) for p in changed)
    return str(level), changed


def build_suite(tier: str) -> unittest.TestSuite:
    loader = unittest.defaultTestLoader
    if tier == "1":
        return loader.loadTestsFromNames(list(TIER1_MODULES))
    if tier == "2":
        return loader.loadTestsFromNames(list(TIER1_MODULES) + list(TIER2_MODULES))
    if tier == "all":
        tests_dir = Path(__file__).resolve().parent
        return loader.discover(str(tests_dir), pattern="test_*.py")
    return unittest.TestSuite()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Kyouka tests by risk tier.")
    parser.add_argument(
        "--tier",
        choices=("auto", "0", "1", "2", "all"),
        default=os.environ.get("TEST_TIER") or "auto",
        help="Tier to execute (default: $TEST_TIER or auto from git diff).",
    )
    parser.add_argument(
        "--base",
        default=os.environ.get("BASE_SHA", ""),
        help="Base git ref/SHA for --tier auto (default: $BASE_SHA).",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="Verbose unittest output.",
    )
    args = parser.parse_args(argv)

    tier, changed = resolve_tier(args.tier, args.base)
    if changed is not None:
        print(f"[run_tier] Auto-detected tier {tier} from {len(changed)} changed file(s).")
    else:
        print(f"[run_tier] Selected tier {tier}.")

    if tier == "0":
        print("[run_tier] Tier 0 (smoke-only): skipping unit tests for asset/UI/docs-only change.")
        return 0

    suite = build_suite(tier)
    runner = unittest.TextTestRunner(verbosity=2 if args.verbose else 1)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
