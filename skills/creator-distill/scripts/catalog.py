"""Discover and diff YouTube channel/playlist/video sources via yt-dlp."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, urlparse

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from index_store import (
    creator_dir,
    load_or_init_index,
    mark_reextract,
    mark_upgrade_visual,
    merge_discovered_sources,
    save_index,
    slugify,
    update_source_state,
)

Runner = Callable[[list[str]], str]


def default_runner(cmd: list[str]) -> str:
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    return proc.stdout


def is_single_video_url(url: str) -> bool:
    parsed = urlparse(url.strip())
    host = parsed.netloc.lower()
    if "youtu.be" in host:
        return bool(parsed.path.strip("/"))
    if "youtube.com" in host:
        if parsed.path.startswith("/watch"):
            return "v" in parse_qs(parsed.query)
        if parsed.path.startswith("/shorts/") or parsed.path.startswith("/live/"):
            return True
    return False


def _normalize_channel_videos_url(url: str) -> str:
    clean = url.strip().rstrip("/")
    parsed = urlparse(clean)
    if "youtube.com" not in parsed.netloc.lower():
        return clean
    if "list=" in parsed.query or parsed.path.endswith(("/videos", "/streams", "/playlists")):
        return clean
    if re.match(r"^/(@[^/]+|channel/[^/]+|c/[^/]+|user/[^/]+)$", parsed.path):
        return f"{clean}/videos"
    return clean


def _format_upload_date(raw: str | None) -> str:
    if not raw:
        return ""
    digits = re.sub(r"\D", "", str(raw))
    if len(digits) == 8:
        return f"{digits[0:4]}-{digits[4:6]}-{digits[6:8]}"
    return str(raw)


def resolve_channel_from_video(
    video_url: str,
    runner: Runner = default_runner,
) -> tuple[str, str, dict[str, Any]]:
    out = runner(
        ["yt-dlp", "--no-playlist", "--dump-single-json", "--skip-download", "--no-warnings", video_url]
    )
    meta = json.loads(out.strip().splitlines()[-1])
    video_id = str(meta.get("id") or "")
    channel_url = str(meta.get("channel_url") or meta.get("uploader_url") or "")
    creator_name = str(meta.get("channel") or meta.get("uploader") or "")
    if not channel_url:
        raise ValueError(f"Could not resolve channel URL from video: {video_url}")
    starter_entry = {
        "source_id": video_id,
        "source_type": "youtube",
        "title": str(meta.get("title") or ""),
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "published_at": _format_upload_date(meta.get("upload_date")),
        "duration_sec": int(meta.get("duration") or 0),
        "view_count": int(meta.get("view_count") or 0),
    }
    return channel_url, creator_name, starter_entry


def fetch_channel_entries(
    target_url: str,
    max_videos: int = 150,
    runner: Runner = default_runner,
) -> tuple[str, list[dict[str, Any]]]:
    playlist_url = _normalize_channel_videos_url(target_url)
    cmd = [
        "yt-dlp",
        "--flat-playlist",
        "--dump-json",
        "--no-warnings",
        "--playlist-end",
        str(max_videos),
        playlist_url,
    ]
    out = runner(cmd)
    entries: list[dict[str, Any]] = []
    detected_name = ""

    for line in out.splitlines():
        line = line.strip()
        if not line:
            continue
        item = json.loads(line)
        vid = str(item.get("id") or "")
        if not vid:
            continue
        if not detected_name:
            detected_name = str(
                item.get("playlist_channel")
                or item.get("channel")
                or item.get("playlist_uploader")
                or item.get("uploader")
                or ""
            )
        duration = int(item.get("duration") or 0)
        entries.append(
            {
                "source_id": vid,
                "source_type": "youtube",
                "title": str(item.get("title") or ""),
                "url": f"https://www.youtube.com/watch?v={vid}",
                "published_at": _format_upload_date(item.get("upload_date")),
                "duration_sec": duration,
                "view_count": int(item.get("view_count") or 0),
                "is_short_candidate": 0 < duration < 120,
            }
        )

    return detected_name, entries


def _infer_slug_from_url(url: str) -> str:
    parsed = urlparse(url)
    parts = [p for p in parsed.path.split("/") if p]
    for part in parts:
        if part.startswith("@"):
            return slugify(part[1:])
    return slugify(parts[-1] if parts else "creator")


def run_catalog(
    *,
    url: str | None = None,
    urls: list[str] | None = None,
    slug: str | None = None,
    mode: str = "hybrid",
    update: bool = False,
    reextract_id: str | None = None,
    reextract_mode: str = "visual",
    upgrade_visual: bool = False,
    only_high_signal: bool = False,
    creators_root: Path | None = None,
    max_videos: int = 150,
    runner: Runner = default_runner,
) -> dict[str, Any]:
    starter_video_id: str | None = None
    starter_entry: dict[str, Any] | None = None
    creator_name = ""
    url_list = [u for u in (urls or []) if u]
    if url:
        url_list = [url] + url_list
    channel_url = url_list[0] if url_list else ""

    if upgrade_visual:
        if not slug:
            raise ValueError("--slug is required with --upgrade-visual")
        cdir = creator_dir(slug, creators_root)
        index = load_or_init_index(cdir, slug)
        upgraded = mark_upgrade_visual(index, only_high_signal=only_high_signal)
        save_index(cdir, index)
        return {
            "creator_slug": index["creator_slug"],
            "creator_dir": str(cdir),
            "only_high_signal": only_high_signal,
            "upgraded_source_ids": upgraded,
        }

    if reextract_id:
        if not slug:
            raise ValueError("--slug is required with --reextract")
        cdir = creator_dir(slug, creators_root)
        index = load_or_init_index(cdir, slug)
        mark_reextract(index, reextract_id, mode=reextract_mode)
        save_index(cdir, index)
        return {
            "creator_slug": index["creator_slug"],
            "creator_dir": str(cdir),
            "reextracted": reextract_id,
            "mode": reextract_mode,
        }

    if update and not url_list:
        if not slug:
            raise ValueError("Provide --url or --slug for --update")
        cdir = creator_dir(slug, creators_root)
        existing = load_or_init_index(cdir, slug)
        channel_url = existing.get("channel_url", "")
        if not channel_url:
            raise ValueError(f"No channel_url recorded in {cdir / 'sources' / 'index.json'}")
        url_list = [channel_url]

    if not url_list:
        raise ValueError("A YouTube URL is required")

    if len(url_list) == 1 and is_single_video_url(channel_url) and not update:
        channel_url, creator_name, starter_entry = resolve_channel_from_video(channel_url, runner=runner)
        starter_video_id = starter_entry["source_id"]

    default_source_mode = "visual" if mode == "full-visual" else "transcript"

    if update and all(is_single_video_url(u) for u in url_list):
        entries = []
        detected_name = ""
        for single_url in url_list:
            out = runner(
                ["yt-dlp", "--no-playlist", "--dump-single-json", "--skip-download", "--no-warnings", single_url]
            )
            meta = json.loads(out.strip().splitlines()[-1])
            vid = str(meta["id"])
            entries.append(
                {
                    "source_id": vid,
                    "source_type": "youtube",
                    "title": str(meta.get("title") or ""),
                    "url": f"https://www.youtube.com/watch?v={vid}",
                    "published_at": _format_upload_date(meta.get("upload_date")),
                    "duration_sec": int(meta.get("duration") or 0),
                    "view_count": int(meta.get("view_count") or 0),
                }
            )
            if not detected_name:
                detected_name = str(meta.get("channel") or meta.get("uploader") or "")
    else:
        detected_name, entries = fetch_channel_entries(channel_url, max_videos=max_videos, runner=runner)

    if starter_entry and not any(e["source_id"] == starter_entry["source_id"] for e in entries):
        entries.insert(0, starter_entry)

    creator_name = creator_name or detected_name
    resolved_slug = slugify(slug or creator_name or _infer_slug_from_url(channel_url))
    cdir = creator_dir(resolved_slug, creators_root)
    index = load_or_init_index(
        cdir,
        resolved_slug,
        creator_name=creator_name or resolved_slug,
        channel_url=channel_url,
    )

    index, new_ids = merge_discovered_sources(index, entries, default_mode=default_source_mode)
    if starter_video_id:
        update_source_state(index, starter_video_id, status="selected")

    save_index(cdir, index)

    candidates = [
        s
        for s in index["sources"]
        if (s["source_id"] in new_ids if update else s["status"] in ("discovered", "selected"))
    ]
    return {
        "creator_slug": index["creator_slug"],
        "creator_name": index["creator_name"],
        "creator_dir": str(cdir),
        "channel_url": index["channel_url"],
        "global_mode": mode,
        "starter_video_id": starter_video_id,
        "total_sources": len(index["sources"]),
        "new_source_ids": new_ids,
        "candidates": candidates,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Catalog or diff YouTube videos for creator-distill.")
    parser.add_argument("--url", nargs="+", help="One or more YouTube channel, playlist, or video URLs")
    parser.add_argument("--slug", help="Creator slug override")
    parser.add_argument("--mode", choices=["transcript", "hybrid", "full-visual"], default="hybrid")
    parser.add_argument("--update", action="store_true", help="Diff against existing sources/index.json")
    parser.add_argument("--reextract", dest="reextract_id", help="Reset a single source_id for re-extraction")
    parser.add_argument("--reextract-mode", choices=["transcript", "visual"], default="visual")
    parser.add_argument("--upgrade-visual", action="store_true", help="Upgrade extracted transcript videos to visual mode")
    parser.add_argument("--only-high-signal", action="store_true", help="With --upgrade-visual: upgrade only videos flagged visual_signal=high")
    parser.add_argument("--creators-root", type=Path, default=None)
    parser.add_argument("--max-videos", type=int, default=150)
    args = parser.parse_args(argv)

    result = run_catalog(
        urls=args.url,
        slug=args.slug,
        mode=args.mode,
        update=args.update,
        reextract_id=args.reextract_id,
        reextract_mode=args.reextract_mode,
        upgrade_visual=args.upgrade_visual,
        only_high_signal=args.only_high_signal,
        creators_root=args.creators_root,
        max_videos=args.max_videos,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
