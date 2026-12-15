"""Master index storage and schema helpers for creator-distill."""

from __future__ import annotations

import json
import os
import re
import tempfile
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
VALID_STATUSES = ("discovered", "selected", "skipped", "extracted", "failed")
VALID_MODES = ("transcript", "visual")
VALID_VISUAL_SIGNALS = ("high", "low")
DEFAULT_CREATORS_ROOT = Path.home() / ".agents" / "creators"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def slugify(name: str) -> str:
    normalized = unicodedata.normalize("NFKD", name or "")
    ascii_only = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_only).strip("-")
    return slug or "creator"


def creator_dir(slug: str, creators_root: Path | None = None) -> Path:
    root = creators_root
    if root is None:
        env_root = os.environ.get("CREATORS_ROOT")
        root = Path(env_root) if env_root else DEFAULT_CREATORS_ROOT
    return Path(root) / slugify(slug)


def index_file_path(creator_path: Path) -> Path:
    return Path(creator_path) / "sources" / "index.json"


def load_or_init_index(
    creator_path: Path,
    slug: str,
    creator_name: str = "",
    channel_url: str = "",
    domain: str = "",
) -> dict[str, Any]:
    path = index_file_path(creator_path)
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        if creator_name and not data.get("creator_name"):
            data["creator_name"] = creator_name
        if channel_url and not data.get("channel_url"):
            data["channel_url"] = channel_url
        if domain and not data.get("domain"):
            data["domain"] = domain
        return data

    now = utc_now_iso()
    return {
        "schema_version": SCHEMA_VERSION,
        "creator_slug": slugify(slug),
        "creator_name": creator_name or slug,
        "channel_url": channel_url,
        "domain": domain,
        "created_at": now,
        "updated_at": now,
        "sources": [],
    }


def save_index(creator_path: Path, data: dict[str, Any]) -> Path:
    path = index_file_path(creator_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data["schema_version"] = SCHEMA_VERSION
    data["updated_at"] = utc_now_iso()

    fd, tmp_name = tempfile.mkstemp(prefix="index_", suffix=".tmp", dir=str(path.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise
    return path


def merge_discovered_sources(
    index: dict[str, Any],
    incoming: list[dict[str, Any]],
    default_mode: str = "transcript",
) -> tuple[dict[str, Any], list[str]]:
    if default_mode not in VALID_MODES:
        raise ValueError(f"Invalid mode: {default_mode!r}. Expected one of {VALID_MODES}")

    existing_ids = {entry["source_id"] for entry in index.get("sources", [])}
    new_ids: list[str] = []

    for item in incoming:
        sid = str(item["source_id"])
        if sid in existing_ids:
            continue
        existing_ids.add(sid)
        new_ids.append(sid)
        mode = item.get("mode", default_mode)
        if mode not in VALID_MODES:
            mode = default_mode
        index["sources"].append(
            {
                "source_id": sid,
                "source_type": item.get("source_type", "youtube"),
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "published_at": item.get("published_at", ""),
                "duration_sec": int(item.get("duration_sec") or 0),
                "view_count": int(item.get("view_count") or 0),
                "mode": mode,
                "status": "discovered",
                "visual_signal": None,
                "transcript_path": None,
                "raw_path": None,
                "extracted_at": None,
                "error": None,
            }
        )

    return index, new_ids


def _find_source(index: dict[str, Any], source_id: str) -> dict[str, Any]:
    for entry in index.get("sources", []):
        if entry["source_id"] == source_id:
            return entry
    raise KeyError(f"Unknown source_id: {source_id!r}")


def update_source_state(
    index: dict[str, Any],
    source_id: str,
    *,
    status: str | None = None,
    mode: str | None = None,
    visual_signal: str | None = ...,  # type: ignore[assignment]
    transcript_path: str | None = None,
    raw_path: str | None = None,
    extracted_at: str | None = None,
    error: str | None = ...,  # type: ignore[assignment]
) -> dict[str, Any]:
    entry = _find_source(index, source_id)
    if status is not None:
        if status not in VALID_STATUSES:
            raise ValueError(f"Invalid status: {status!r}")
        entry["status"] = status
    if mode is not None:
        if mode not in VALID_MODES:
            raise ValueError(f"Invalid mode: {mode!r}")
        entry["mode"] = mode
    if visual_signal is not ...:
        if visual_signal is not None and visual_signal not in VALID_VISUAL_SIGNALS:
            raise ValueError(f"Invalid visual_signal: {visual_signal!r}")
        entry["visual_signal"] = visual_signal
    if transcript_path is not None:
        entry["transcript_path"] = transcript_path
    if raw_path is not None:
        entry["raw_path"] = raw_path
    if extracted_at is not None:
        entry["extracted_at"] = extracted_at
    if error is not ...:
        entry["error"] = error
    return entry


def mark_reextract(index: dict[str, Any], source_id: str, mode: str) -> dict[str, Any]:
    if mode not in VALID_MODES:
        raise ValueError(f"Invalid mode: {mode!r}")
    return update_source_state(
        index,
        source_id,
        status="selected",
        mode=mode,
        error=None,
    )


def mark_upgrade_visual(index: dict[str, Any], *, only_high_signal: bool = False) -> list[str]:
    upgraded: list[str] = []
    for entry in index.get("sources", []):
        if entry.get("status") != "extracted" or entry.get("mode") != "transcript":
            continue
        if only_high_signal and entry.get("visual_signal") != "high":
            continue
        entry["status"] = "selected"
        entry["mode"] = "visual"
        entry["error"] = None
        upgraded.append(entry["source_id"])
    return upgraded
