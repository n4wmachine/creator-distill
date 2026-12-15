"""Safely remove temporary cache and /watch media directories after Phase 4 passes."""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
from pathlib import Path
from typing import Any


def _is_within(child: Path, parent: Path) -> bool:
    try:
        child.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


def _is_allowed_extra_temp(target: Path, cache_dir: Path) -> bool:
    resolved = target.resolve()
    if _is_within(resolved, cache_dir):
        return True
    sys_temp = Path(tempfile.gettempdir()).resolve()
    if _is_within(resolved, sys_temp) and resolved != sys_temp and "watch" in str(resolved).lower():
        return True
    return False


def cleanup_creator_temp(
    creator_path: Path,
    extra_temp_dirs: list[Path] | None = None,
) -> dict[str, Any]:
    cdir = Path(creator_path).resolve()
    cache_dir = cdir / ".cache"

    permanent_before = [
        p
        for p in [
            cdir / "BRAIN.md",
            cdir / "heuristics.md",
            cdir / "voice-and-lens.md",
            cdir / "changelog.md",
            cdir / "sources" / "index.json",
            cdir / "raw",
            cdir / "transcripts",
            cdir / "playbooks",
        ]
        if p.exists()
    ]

    removed: list[str] = []
    refused: list[str] = []

    if cache_dir.exists():
        shutil.rmtree(cache_dir)
        removed.append(str(cache_dir))

    for extra in extra_temp_dirs or []:
        extra_path = Path(extra)
        if not _is_allowed_extra_temp(extra_path, cache_dir):
            refused.append(str(extra_path.resolve()))
            continue
        if extra_path.exists():
            if extra_path.is_dir():
                shutil.rmtree(extra_path)
            else:
                extra_path.unlink()
            removed.append(str(extra_path.resolve()))

    preserved_ok = all(p.exists() for p in permanent_before)
    return {
        "removed": removed,
        "refused": refused,
        "preserved_ok": preserved_ok,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Clean temporary media/cache dirs for creator-distill.")
    parser.add_argument("--creator-dir", type=Path, required=True)
    parser.add_argument("--extra-temp", nargs="*", type=Path, default=[])
    args = parser.parse_args(argv)

    result = cleanup_creator_temp(args.creator_dir, extra_temp_dirs=args.extra_temp)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
