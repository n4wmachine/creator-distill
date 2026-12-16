"""Download and clean YouTube subtitles into timestamped plaintext transcripts."""

from __future__ import annotations

import argparse
import html
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from index_store import load_or_init_index, save_index, update_source_state

Runner = Callable[[list[str]], str]

TIMESTAMP_RE = re.compile(
    r"^(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})\s*-->\s*(?:(\d{1,2}):)?(\d{2}):(\d{2})[.,](\d{3})"
)
INLINE_TAG_RE = re.compile(r"<[^>]+>")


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


def _format_marker(total_seconds: int) -> str:
    hours, rem = divmod(total_seconds, 3600)
    minutes, seconds = divmod(rem, 60)
    if hours > 0:
        return f"[{hours}:{minutes:02d}:{seconds:02d}]"
    return f"[{minutes:02d}:{seconds:02d}]"


def _strip_cue_line(raw: str) -> str:
    cleaned = INLINE_TAG_RE.sub("", raw)
    cleaned = html.unescape(cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


def clean_vtt_to_plaintext(vtt_text: str, marker_interval_sec: int = 30) -> str:
    text_no_bom = vtt_text.lstrip("\ufeff")
    lines = text_no_bom.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    output_blocks: list[str] = []
    seen_recent: list[str] = []
    current_start_sec: int | None = None
    last_marker_sec: int | None = None
    current_lines: list[str] = []
    skip_block = False

    def flush_block() -> None:
        nonlocal last_marker_sec
        if not current_lines:
            return
        text = " ".join(current_lines).strip()
        current_lines.clear()
        if not text:
            return
        if current_start_sec is not None and (
            last_marker_sec is None or (current_start_sec - last_marker_sec) >= marker_interval_sec
        ):
            output_blocks.append(f"{_format_marker(current_start_sec)} {text}")
            last_marker_sec = current_start_sec
        else:
            if output_blocks:
                output_blocks[-1] = f"{output_blocks[-1]} {text}"
            else:
                output_blocks.append(text)

    for raw in lines:
        stripped = raw.strip()
        if not stripped:
            skip_block = False
            flush_block()
            continue
        if skip_block:
            continue
        if stripped.startswith(("NOTE", "STYLE", "REGION")):
            skip_block = True
            continue
        if stripped.startswith(("WEBVTT", "Kind:", "Language:")):
            continue
        if stripped.isdigit():
            continue

        match = TIMESTAMP_RE.match(stripped)
        if match:
            flush_block()
            h = int(match.group(1) or 0)
            m = int(match.group(2))
            s = int(match.group(3))
            current_start_sec = h * 3600 + m * 60 + s
            continue

        cleaned = _strip_cue_line(stripped)
        if not cleaned:
            continue
        if cleaned in seen_recent:
            continue
        # Handle 1-line and 2-line rollup extensions across recent lines
        matched_idx = None
        matched_len = 0
        for idx, prev in enumerate(seen_recent):
            if cleaned.startswith(prev) and len(prev) > matched_len:
                matched_idx = idx
                matched_len = len(prev)
        if matched_idx is not None:
            delta = cleaned[matched_len:].strip()
            seen_recent[matched_idx] = cleaned
            if not delta:
                continue
            cleaned = delta
        else:
            seen_recent.append(cleaned)
            if len(seen_recent) > 6:
                seen_recent.pop(0)

        current_lines.append(cleaned)

    flush_block()
    return "\n\n".join(output_blocks).strip() + ("\n" if output_blocks else "")


def _pick_best_subtitle_file(subs_dir: Path, source_id: str, languages: tuple[str, ...]) -> Path | None:
    patterns = (f"{source_id}.*.vtt", f"{source_id}.vtt", f"{source_id}.*.srt", f"{source_id}.srt")
    candidates: list[Path] = []
    for pat in patterns:
        for p in sorted(subs_dir.glob(pat)):
            if p not in candidates:
                candidates.append(p)
    if not candidates:
        return None
    # 1. Prioritize original spoken language tracks (*-orig.*) matching preferred languages
    for lang in languages:
        ll = lang.lower()
        for path in candidates:
            name = path.name.lower()
            if "-orig." in name and (f".{ll}-orig." in name or f".{ll}-" in name):
                return path
    # 2. Fall back to any other *-orig.* track (e.g. non-English channel with default languages)
    for path in candidates:
        if "-orig." in path.name.lower():
            return path
    # 3. Preferred language non-orig tracks
    for lang in languages:
        ll = lang.lower()
        for path in candidates:
            name = path.name.lower()
            if f".{ll}." in name or f".{ll}-" in name:
                return path
    return candidates[0]


def fetch_one_transcript(
    creator_path: Path,
    source_id: str,
    url: str,
    languages: tuple[str, ...] = ("en",),
    runner: Runner = default_runner,
) -> dict[str, Any]:
    transcripts_dir = Path(creator_path) / "transcripts"
    transcripts_dir.mkdir(parents=True, exist_ok=True)
    target = transcripts_dir / f"{source_id}.txt"
    rel_path = f"transcripts/{source_id}.txt"

    if target.exists() and target.read_text(encoding="utf-8").strip():
        return {"source_id": source_id, "ok": True, "skipped": True, "transcript_path": rel_path, "error": None}

    subs_dir = Path(creator_path) / ".cache" / "subs"
    subs_dir.mkdir(parents=True, exist_ok=True)
    manual_lang_arg = ",".join(f"{l}.*,{l}" for l in languages)
    preferred_orig_arg = ",".join(f"{l}-orig,{l}.*-orig" for l in languages)
    fallback_auto_lang_arg = ",".join(languages)
    out_tmpl = str(subs_dir / f"{source_id}.%(ext)s")

    # Try manual subtitles first, then preferred-language *-orig auto-captions, then preferred-language auto-captions,
    # and only fall back to any *-orig track (e.g. non-English channels) if nothing matched.
    # If yt-dlp exits non-zero on a secondary track (e.g. HTTP 429 on a translated track), salvage any valid file already downloaded.
    last_exc: Exception | None = None
    attempts = (
        ("--write-sub", manual_lang_arg),
        ("--write-auto-sub", preferred_orig_arg),
        ("--write-auto-sub", fallback_auto_lang_arg),
        ("--write-auto-sub", ".*-orig"),
    )
    sub_file: Path | None = None
    for sub_flag, lang_arg in attempts:
        try:
            runner(
                [
                    "yt-dlp",
                    "--skip-download",
                    sub_flag,
                    "--sub-langs",
                    lang_arg,
                    "--sub-format",
                    "vtt/srt/best",
                    "--no-warnings",
                    "-o",
                    out_tmpl,
                    url,
                ]
            )
        except Exception as exc:
            last_exc = exc
        sub_file = _pick_best_subtitle_file(subs_dir, source_id, languages)
        if sub_file is not None:
            break

    if sub_file is None:
        return {
            "source_id": source_id,
            "ok": False,
            "skipped": False,
            "transcript_path": None,
            "error": str(last_exc) if last_exc is not None else f"No subtitles downloaded for {source_id}",
        }

    try:
        cleaned = clean_vtt_to_plaintext(sub_file.read_text(encoding="utf-8-sig", errors="replace"))
        if not cleaned.strip():
            return {
                "source_id": source_id,
                "ok": False,
                "skipped": False,
                "transcript_path": None,
                "error": f"Subtitle file for {source_id} was empty after cleaning",
            }
        target.write_text(cleaned, encoding="utf-8")
        return {"source_id": source_id, "ok": True, "skipped": False, "transcript_path": rel_path, "error": None}
    except Exception as exc:
        return {
            "source_id": source_id,
            "ok": False,
            "skipped": False,
            "transcript_path": None,
            "error": str(exc),
        }


def fetch_batch_transcripts(
    creator_path: Path,
    source_ids: list[str] | None = None,
    all_selected: bool = False,
    languages: tuple[str, ...] = ("en",),
    delay_sec: float = 0.0,
    runner: Runner = default_runner,
) -> dict[str, Any]:
    cdir = Path(creator_path)
    index = load_or_init_index(cdir, cdir.name)
    by_id = {s["source_id"]: s for s in index["sources"]}

    if source_ids:
        targets = [sid for sid in source_ids if sid in by_id]
    elif all_selected:
        targets = [s["source_id"] for s in index["sources"] if s.get("status") == "selected"]
    else:
        targets = []

    succeeded: list[str] = []
    failed: list[dict[str, Any]] = []

    for i, sid in enumerate(targets):
        entry = by_id[sid]
        res = fetch_one_transcript(cdir, sid, entry["url"], languages=languages, runner=runner)
        if res["ok"]:
            succeeded.append(sid)
            new_status = "selected" if entry.get("status") == "failed" else None
            update_source_state(index, sid, status=new_status, transcript_path=res["transcript_path"], error=None)
        else:
            failed.append({"source_id": sid, "error": res["error"]})
            # Visual-mode videos do not fail on missing captions — Phase 2b runs /watch --engine gemini
            if entry.get("mode") == "visual":
                update_source_state(index, sid, error=None)
            else:
                update_source_state(index, sid, status="failed", error=res["error"])
        if delay_sec > 0 and not res.get("skipped") and i < len(targets) - 1:
            time.sleep(delay_sec)

    save_index(cdir, index)
    return {"succeeded": succeeded, "failed": failed}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fetch and clean YouTube transcripts for creator-distill.")
    parser.add_argument("--creator-dir", type=Path, required=True)
    parser.add_argument("--source-ids", help="Comma-separated source IDs")
    parser.add_argument("--all-selected", action="store_true")
    parser.add_argument("--languages", default="en")
    parser.add_argument("--delay-sec", type=float, default=0.5)
    args = parser.parse_args(argv)

    sids = [s.strip() for s in args.source_ids.split(",") if s.strip()] if args.source_ids else None
    langs = tuple(l.strip() for l in args.languages.split(",") if l.strip()) or ("en",)
    report = fetch_batch_transcripts(
        args.creator_dir,
        source_ids=sids,
        all_selected=args.all_selected,
        languages=langs,
        delay_sec=args.delay_sec,
    )
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
