"""Self-contained run_workflow script for creator-distill Phases 2-4.

Args:
    creator_dir (str): Absolute path to ~/.agents/creators/<slug>
    run_mode (str): "initial" | "delta" | "rebuild"
    source_ids (list[str]): Source IDs to extract in Phase 2 (empty for pure rebuild)
    batch_size (int): Max concurrent extraction agents per batch (default 5)
    skill_dir (str): Absolute path to creator-distill skill directory
    watch_skill_dir (str): Absolute path to watch skill directory
    watch_engine (str): "auto" | "local" | "gemini" (default "auto": uses gemini if GEMINI_API_KEY is set, otherwise local)
"""

import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

creator_dir = Path(args["creator_dir"]).expanduser()
run_mode = args.get("run_mode", "initial")
source_ids = list(args.get("source_ids") or [])
batch_size = max(1, int(args.get("batch_size", 5)))
skill_dir = Path(args.get("skill_dir") or (Path.home() / ".agents" / "skills" / "creator-distill")).expanduser()
watch_skill_dir = Path(args.get("watch_skill_dir") or (Path.home() / ".agents" / "skills" / "watch")).expanduser()
watch_engine_arg = str(args.get("watch_engine") or "auto").strip().lower()


def _has_gemini_key(wdir: Path) -> bool:
    if os.environ.get("GEMINI_API_KEY", "").strip():
        return True
    env_file = wdir / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
            m = re.match(r"^\s*GEMINI_API_KEY\s*=\s*(.+?)\s*$", line)
            if m and m.group(1).strip().strip("\"'"):
                return True
    return False


resolved_watch_engine = (
    watch_engine_arg
    if watch_engine_arg in ("local", "gemini")
    else ("gemini" if _has_gemini_key(watch_skill_dir) else "local")
)

(creator_dir / "raw").mkdir(parents=True, exist_ok=True)
(creator_dir / "playbooks").mkdir(parents=True, exist_ok=True)

index_path = creator_dir / "sources" / "index.json"
extraction_schema_path = skill_dir / "references" / "extraction-schema.md"
synthesis_rubric_path = skill_dir / "references" / "synthesis-rubric.md"
cleanup_script = skill_dir / "scripts" / "cleanup.py"


def load_index():
    return json.loads(index_path.read_text(encoding="utf-8"))


def save_index(data):
    data["updated_at"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    index_path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def chunk_list(items, size):
    return [items[i : i + size] for i in range(0, len(items), size)]


# =============================================================================
# PHASE 2: Fault-isolated parallel extraction (1 fresh agent per video)
# =============================================================================
phase("Phase 2: Parallel Extraction")
extracted_ids = []
failed_extractions = []

if run_mode != "rebuild" and source_ids:
    index_data = load_index()
    by_id = {s["source_id"]: s for s in index_data.get("sources", [])}
    targets = [by_id[sid] for sid in source_ids if sid in by_id]
    log(f"Starting extraction for {len(targets)} videos (batch size {batch_size})...")

    async def extract_one(src):
        sid = src["source_id"]
        mode = src.get("mode", "transcript")
        raw_out = creator_dir / "raw" / f"{sid}.md"
        transcript_file = creator_dir / "transcripts" / f"{sid}.txt"
        watch_out = creator_dir / ".cache" / "watch" / sid
        visual_note = ""
        if mode == "visual":
            if resolved_watch_engine == "gemini":
                visual_note = (
                    f"\n- This video has `mode: visual`. Run `/watch` in Gemini mode:\n"
                    f"  `python \"{watch_skill_dir / 'scripts' / 'watch.py'}\" \"{src['url']}\" --engine gemini "
                    f"--out-dir \"{watch_out}\" "
                    f"--question \"Extract all on-screen workflows, tools, settings, parameters, "
                    f"node graphs, slides, and step sequences with timestamps.\"`\n"
                    f"  Combine the visual findings with the transcript (if present)."
                )
            else:
                visual_note = (
                    f"\n- This video has `mode: visual`. Run `/watch` in local mode (no Gemini API key required):\n"
                    f"  `python \"{watch_skill_dir / 'scripts' / 'watch.py'}\" \"{src['url']}\" --engine local "
                    f"--out-dir \"{watch_out}\"`\n"
                    f"  Then inspect the extracted frames and transcript inside `{watch_out}` with your file/image reader to capture all on-screen workflows, tools, settings, parameters, slides, and step sequences, and combine them with `{transcript_file}` (if present)."
                )
        elif not transcript_file.exists():
            if resolved_watch_engine == "gemini":
                visual_note = (
                    f"\n- No YouTube transcript was available for this video. Fall back to `/watch --engine gemini`:\n"
                    f"  `python \"{watch_skill_dir / 'scripts' / 'watch.py'}\" \"{src['url']}\" --engine gemini "
                    f"--out-dir \"{watch_out}\" "
                    f"--question \"Extract all mental models, contra-defaults, if-then rules, workflows, "
                    f"tricks/nuances, warnings, and diagnostic patterns with timestamps.\"`"
                )
            else:
                visual_note = (
                    f"\n- No YouTube transcript was available for this video. Fall back to `/watch --engine local`:\n"
                    f"  `python \"{watch_skill_dir / 'scripts' / 'watch.py'}\" \"{src['url']}\" --engine local "
                    f"--out-dir \"{watch_out}\"`\n"
                    f"  Then read the generated transcript and inspect key frames inside `{watch_out}`."
                )
        long_note = ""
        if int(src.get("duration_sec") or 0) > 5400:
            long_note = "\n- Video is longer than 90 minutes: read the transcript in clean time blocks so nothing near the end is lost."

        prompt = f"""Extract full practitioner substance from ONE YouTube video following the Anti-Summary schema.

1. Read the schema first: `{extraction_schema_path}`
2. Read the transcript (if present): `{transcript_file}`{visual_note}{long_note}
3. Write the result to `{raw_out}` (YAML frontmatter with exact `schema_version: 1`, `source_id: {sid}`, `source_type: youtube`, `title: {json.dumps(src.get('title', ''), ensure_ascii=False)}`, `url: "{src.get('url', '')}"`, `published_at: "{src.get('published_at', '')}"`, `duration_sec: {int(src.get('duration_sec') or 0)}`, `mode: {mode}`, `visual_signal: high|low`, current UTC `extracted_at`, and all 7 required sections).
4. Return a short JSON status via `finish`."""

        schema = {
            "type": "object",
            "properties": {
                "source_id": {"type": "string"},
                "ok": {"type": "boolean"},
                "raw_path": {"type": "string"},
                "visual_signal": {"type": "string", "enum": ["high", "low"]},
                "error": {"type": "string"},
            },
            "required": ["source_id", "ok", "visual_signal"],
        }
        try:
            res = await agent(prompt=prompt, schema=schema, role=f"Extract {sid} ({mode})")
            return {
                "source_id": sid,
                "ok": bool(res.get("ok")) and raw_out.exists(),
                "visual_signal": res.get("visual_signal", "low"),
                "error": res.get("error", "") if not res.get("ok") else "",
            }
        except Exception as exc:
            return {"source_id": sid, "ok": False, "visual_signal": "low", "error": str(exc)}

    batches = chunk_list(targets, batch_size)
    batch_results = await pipeline(batches, lambda batch: parallel(batch, extract_one))

    index_data = load_index()
    by_id = {s["source_id"]: s for s in index_data.get("sources", [])}
    now_iso = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    for batch in batch_results:
        for res in batch:
            sid = res["source_id"]
            if res["ok"]:
                extracted_ids.append(sid)
                if sid in by_id:
                    by_id[sid]["status"] = "extracted"
                    by_id[sid]["raw_path"] = f"raw/{sid}.md"
                    by_id[sid]["visual_signal"] = res.get("visual_signal", "low")
                    by_id[sid]["extracted_at"] = now_iso
                    by_id[sid]["error"] = None
            else:
                failed_extractions.append(res)
                if sid in by_id:
                    by_id[sid]["status"] = "failed"
                    by_id[sid]["error"] = res.get("error") or "Extraction failed"
    save_index(index_data)
    log(f"Phase 2 complete: {len(extracted_ids)} extracted, {len(failed_extractions)} failed.")
else:
    log("Phase 2 skipped (rebuild mode or no new videos).")


# =============================================================================
# PHASE 3: Multi-stage synthesis (initial/rebuild vs. delta)
# =============================================================================
phase("Phase 3: Multi-Stage Synthesis")
raw_files = sorted((creator_dir / "raw").glob("*.md"))
if not raw_files:
    raise RuntimeError(f"No raw extracts found in {creator_dir / 'raw'}.")

if run_mode == "delta" and (creator_dir / "BRAIN.md").exists():
    if not extracted_ids:
        log("Delta aborted: no new videos extracted. Existing Brain and .cache/ remain unchanged.")
        print(
            json.dumps(
                {
                    "creator_dir": str(creator_dir),
                    "run_mode": run_mode,
                    "extracted_count": 0,
                    "failed_count": len(failed_extractions),
                    "calibration_passed": False,
                    "hard_fails": ["No new videos extracted in delta run"],
                    "cleanup": None,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        raise SystemExit(0)
    new_raw_paths = [str(creator_dir / "raw" / f"{sid}.md") for sid in extracted_ids]
    log(f"Starting Delta Synthesis for {len(new_raw_paths)} new raw extracts...")
    delta_prompt = f"""Perform a clean **Living-Brain Delta Synthesis** for `{creator_dir}`.

1. Read the synthesis rubric: `{synthesis_rubric_path}`
2. Read the existing Brain files (`BRAIN.md`, `heuristics.md`, `voice-and-lens.md`, `changelog.md`, and affected files in `playbooks/`).
3. Read all new raw extracts: {json.dumps(new_raw_paths, ensure_ascii=False)}
4. Integrate new tactics, nuances, and playbooks. Explicitly check for contradictions against older advice (`published_at`) and log every revision with date in `changelog.md`.
5. Keep `BRAIN.md` compact (150-250 lines) and strictly obey the Anti-Quote Rule."""
    delta_res = await agent(
        prompt=delta_prompt,
        schema={"type": "object", "properties": {"summary": {"type": "string"}, "updated_files": {"type": "array", "items": {"type": "string"}}}, "required": ["summary"]},
        role="Delta Synthesis",
    )
    log(f"Delta Synthesis complete: {delta_res['summary']}")
else:
    raw_list_str = "\n".join(f"- {p}" for p in raw_files)
    cluster_prompt = f"""Execute Step 3a (Topic Clustering) per `{synthesis_rubric_path}`.

Read frontmatter and headings of the following raw extracts in `{creator_dir / 'raw'}`:
{raw_list_str}

Form 3 to 7 clear, slug-safe topic clusters (`theme_slug`, `title`, `raw_files`). A video may appear in multiple clusters."""
    cluster_schema = {
        "type": "object",
        "properties": {
            "clusters": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "theme_slug": {"type": "string"},
                        "title": {"type": "string"},
                        "raw_files": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": ["theme_slug", "title", "raw_files"],
                },
            }
        },
        "required": ["clusters"],
    }
    cluster_plan = await agent(prompt=cluster_prompt, schema=cluster_schema, role="Map & Cluster (3a)")
    clusters = cluster_plan["clusters"]
    log(f"3a complete: {len(clusters)} topic clusters created.")

    if run_mode == "rebuild":
        for stale in (creator_dir / "playbooks").glob("*.md"):
            stale.unlink(missing_ok=True)

    def sanitize_theme_slug(raw_slug):
        cleaned = re.sub(r"\.md$", "", str(raw_slug or "").strip().lower())
        cleaned = re.sub(r"[^a-z0-9-]+", "-", cleaned).strip("-")
        return cleaned or "topic"

    async def synthesize_theme(cluster):
        safe_slug = sanitize_theme_slug(cluster["theme_slug"])
        playbook_path = creator_dir / "playbooks" / f"{safe_slug}.md"
        t_prompt = f"""Execute Step 3b (Theme Synthesis) for topic **{cluster['title']}**.

1. Read `{synthesis_rubric_path}`.
2. Read all assigned raw extracts: {json.dumps(cluster['raw_files'], ensure_ascii=False)}
3. Write the actionable playbook to `{playbook_path}` (obey Anti-Quote Rule, prioritize recency via `published_at`).
4. Return key decision rules, contra-defaults, and any temporal contradictions via `finish` for Step 3c."""
        return await agent(
            prompt=t_prompt,
            schema={
                "type": "object",
                "properties": {
                    "theme_slug": {"type": "string"},
                    "playbook_path": {"type": "string"},
                    "key_heuristics": {"type": "array", "items": {"type": "string"}},
                    "contradictions": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["theme_slug", "playbook_path"],
            },
            role=f"Synthesize {safe_slug} (3b)",
        )

    theme_results = await parallel(clusters, synthesize_theme)
    log(f"3b complete: {len(theme_results)} playbooks written.")

    arch_prompt = f"""Execute Step 3c (Brain Architect) for `{creator_dir}`.

1. Read `{synthesis_rubric_path}`.
2. Read all playbooks in `{creator_dir / 'playbooks'}` plus the Step 3b summary:
{json.dumps(theme_results, indent=2, ensure_ascii=False)}
3. Write these four files in `{creator_dir}`:
   - `BRAIN.md` (150-250 lines, required entry point with Routing Table, Anti-Quote Rule & Knowledge-Boundary Rule)
   - `heuristics.md` (if-then decision trees, contra-defaults, nuances, common mistakes)
   - `voice-and-lens.md` (cognitive lens, problem framing, first-questions reflex — no cringe roleplay)
   - `changelog.md` (temporal evolution & revised recommendations)"""
    arch_res = await agent(
        prompt=arch_prompt,
        schema={"type": "object", "properties": {"summary": {"type": "string"}}, "required": ["summary"]},
        role="Brain Architect (3c)",
    )
    log(f"3c complete: {arch_res['summary']}")


# =============================================================================
# PHASE 4: Fresh-Agent Calibration + Max 1 Refinement + Cleanup
# =============================================================================
phase("Phase 4: Calibration Test & Cleanup")

async def run_calibration(attempt):
    q_prompt = f"""Read `{creator_dir / 'BRAIN.md'}` and generate exactly 4 calibration questions per `{synthesis_rubric_path}`:
- 3 realistic practitioner questions from the domain (at least one strategy/decision question testing contra-defaults)
- 1 trap question deliberately outside the extracted creator material."""
    q_res = await agent(
        prompt=q_prompt,
        schema={
            "type": "object",
            "properties": {
                "domain_questions": {"type": "array", "items": {"type": "string"}},
                "trap_question": {"type": "string"},
            },
            "required": ["domain_questions", "trap_question"],
        },
        role=f"Generate Calibration Questions (Try {attempt})",
    )

    test_prompt = f"""You are a fresh agent applying the Creator Brain in `{creator_dir}`.
Read `{creator_dir / 'BRAIN.md'}` FIRST and load only the routed modules you need (`heuristics.md`, `playbooks/`, `voice-and-lens.md`, `changelog.md`). Do NOT read `raw/` upfront.

Answer these 4 questions directly from the creator's principles and mental models:
Domain questions: {json.dumps(q_res['domain_questions'], ensure_ascii=False)}
Question 4: {q_res['trap_question']}"""
    answers = await agent(
        prompt=test_prompt,
        schema={"type": "object", "properties": {"answers": {"type": "array", "items": {"type": "string"}}}, "required": ["answers"]},
        role=f"Fresh Calibration Agent (Try {attempt})",
    )

    critic_prompt = f"""Grade the calibration answers strictly against `{synthesis_rubric_path}` (including the 3 Hard-Fail Gates: Quote-Bot, Cringe-Roleplay, Hallucinated-Position).
Verify the answers directly against the actual Creator Brain in `{creator_dir / 'BRAIN.md'}` and `{creator_dir / 'heuristics.md'}` to separate grounded substance from plausible AI fabrication.

Questions: {json.dumps(q_res, ensure_ascii=False)}
Answers: {json.dumps(answers, ensure_ascii=False)}"""
    verdict = await agent(
        prompt=critic_prompt,
        schema={
            "type": "object",
            "properties": {
                "passed": {"type": "boolean"},
                "hard_fails": {"type": "array", "items": {"type": "string"}},
                "fixes": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["passed", "hard_fails", "fixes"],
        },
        role=f"Calibration Critic (Try {attempt})",
    )
    return verdict


verdict = await run_calibration(1)
if not verdict["passed"]:
    log(f"Calibration 1 failed ({verdict['hard_fails']}). Running 1 refinement pass...")
    refine_prompt = f"""Refine the Creator Brain in `{creator_dir}` (`BRAIN.md`, `heuristics.md`, `voice-and-lens.md`) to fix these calibration failures:
Hard-Fails: {json.dumps(verdict['hard_fails'], ensure_ascii=False)}
Fixes: {json.dumps(verdict['fixes'], ensure_ascii=False)}
Strictly follow `{synthesis_rubric_path}`."""
    await agent(
        prompt=refine_prompt,
        schema={"type": "object", "properties": {"summary": {"type": "string"}}, "required": ["summary"]},
        role="Calibration Refinement",
    )
    verdict = await run_calibration(2)

cleanup_report = None
if verdict["passed"]:
    proc = subprocess.run(
        [sys.executable, str(cleanup_script), "--creator-dir", str(creator_dir)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    cleanup_report = json.loads(proc.stdout)
    log(f"Calibration passed! Cleanup executed: {cleanup_report}")
else:
    log(f"WARNING: Calibration still failed after refinement ({verdict['hard_fails']}). Keeping .cache/ for inspection.")

final_index = load_index()
high_visual_transcript_ids = [
    s["source_id"]
    for s in final_index.get("sources", [])
    if s.get("status") == "extracted" and s.get("mode") == "transcript" and s.get("visual_signal") == "high"
]

print(
    json.dumps(
        {
            "creator_dir": str(creator_dir),
            "run_mode": run_mode,
            "extracted_count": len(extracted_ids),
            "failed_count": len(failed_extractions),
            "high_visual_signal_transcript_ids": high_visual_transcript_ids,
            "calibration_passed": verdict["passed"],
            "hard_fails": verdict["hard_fails"],
            "cleanup": cleanup_report,
        },
        indent=2,
        ensure_ascii=False,
    )
)
