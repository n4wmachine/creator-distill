---
name: creator-distill
description: >-
  Distills a YouTube creator's real-world expertise in a 4-phase multi-agent pipeline
  into a reusable, updatable Creator Brain under ~/.agents/creators/<slug>/.
  Supports initial runs (transcript, hybrid, full-visual) and Living-Brain updates
  (update, single URLs, --reextract, --upgrade-visual, --rebuild). Use for
  "/creator-distill", "distill this YouTube channel", or "update creator brain".
---

# /creator-distill — YouTube Creator Distillation Pipeline

Builds or updates a source-grounded, reusable **Creator Brain** under `~/.agents/creators/<slug>/`.

## Paths (Platform-Agnostic)

- `SKILL_DIR`: Directory containing this `SKILL.md` (default: `~/.agents/skills/creator-distill`)
- `WATCH_SKILL_DIR`: `~/.agents/skills/watch` (optional; only needed for `visual` mode or captionless fallback)
- `CREATORS_ROOT`: `~/.agents/creators`

*(Works on macOS, Linux, and Windows with `python` or `python3`.)*

## Supported Commands

1. **Initial run:** `/creator-distill <youtube-channel-playlist-or-video-url> [--mode transcript|hybrid|full-visual] [--slug <name>]`
   - Default mode: `hybrid` (transcripts for all + visual `/watch --engine gemini` for screen-workflow videos).
   - Passing a single video URL automatically resolves the creator's channel and pre-selects that video.
2. **Living-Brain update (channel diff):** `/creator-distill update <slug>`
3. **Living-Brain update (specific URLs):** `/creator-distill update <slug> <video-url...>`
4. **Upgrade one video to visual:** `/creator-distill update <slug> --reextract <source_id> --mode visual`
5. **Batch-upgrade transcript videos to visual:** `/creator-distill update <slug> --upgrade-visual [--only-high-signal]`
6. **Full synthesis rebuild:** `/creator-distill update <slug> --rebuild`

---

## Workflow

### Phase 1: Discovery, Preflight & Mandatory User-Gate

1. **Catalog or diff** (requires network access for `yt-dlp`):
   ```bash
   # Initial run
   python "<SKILL_DIR>/scripts/catalog.py" --url "<URL>" --mode hybrid

   # Channel update diff
   python "<SKILL_DIR>/scripts/catalog.py" --slug "<slug>" --update

   # Feed specific new video URLs
   python "<SKILL_DIR>/scripts/catalog.py" --slug "<slug>" --update --url "<URL1>" "<URL2>"

   # Re-extract one video visually
   python "<SKILL_DIR>/scripts/catalog.py" --slug "<slug>" --reextract "<source_id>" --reextract-mode visual

   # Batch-upgrade extracted transcript videos (or only visual_signal=high) to visual
   python "<SKILL_DIR>/scripts/catalog.py" --slug "<slug>" --upgrade-visual --only-high-signal
   ```
   *(On `--upgrade-visual`, run Phase 2b on `upgraded_source_ids` + Phase 3 as `rebuild`; on pure `--rebuild`, jump directly to Phase 3.)*

2. **Preflight for `visual` videos (only when `hybrid`, `full-visual`, `--reextract --mode visual`, or `--upgrade-visual` is used):**
   - First check if `<WATCH_SKILL_DIR>/scripts/setup.py` exists. If `/watch` is not installed, tell the user clearly that `hybrid`/`full-visual` requires the optional `/watch` skill (`https://github.com/bradautomates/claude-video`) and offer to either install it first or continue right away in pure `transcript` mode (which needs only Python + `yt-dlp` and can be visually upgraded later).
   - Otherwise run:
     ```bash
     python "<WATCH_SKILL_DIR>/scripts/setup.py" --json
     ```
   - If `gemini_key_present` is `false`: **do not block** on a Gemini API key. `/watch --engine local` works out of the box without any API key (extracts keyframes + transcript locally). Briefly let the user know that `visual` videos will run with `/watch --engine local` by default (and mention they can optionally set a `GEMINI_API_KEY` for faster cloud video analysis or switch to `transcript`-only mode).

3. **Curation & Mandatory User-Gate (NEVER skip):**
   - Filter obvious fluff (Shorts `< 120s`, announcements, duplicates) from `candidates`, propose 15–40 high-substance videos (on `update`: only new videos), and mark screen-demo/workflow videos as `visual` in `hybrid` mode.
   - Present a compact table: `# | source_id | Date | Duration | Mode (transcript/visual) | Title`.
   - **STOP and wait for user approval**, removals, additions, or mode toggles.

4. **Persist selection in `sources/index.json`:**
   - Set approved videos to `status: "selected"` with their chosen `mode` (`transcript` or `visual`), and unchosen ones to `status: "skipped"`.

---

### Phase 2a: Fetch Cleaned Transcripts (Kept Permanently)

Fetch cleaned, timestamped plaintext transcripts into `<creator_dir>/transcripts/<source_id>.txt`:

```bash
python "<SKILL_DIR>/scripts/fetch_transcript.py" --creator-dir "<CREATORS_ROOT>/<slug>" --all-selected
```

Existing transcripts are skipped automatically (resume-safe). Original-language captions (`*-orig.*`) and regional manual tracks are prioritized over machine-translated captions. Individual videos without subtitles are logged as `failed` without aborting the batch (and missing captions on `visual` videos do not mark them `failed`, since Phase 2b runs `/watch --engine gemini`).

---

### Phases 2b–4: Parallel Extraction, Synthesis, Calibration & Cleanup

#### Path A — Hosts with `run_workflow` (e.g., Antigravity)

Invoke `run_workflow`:
- `ScriptPath`: `<SKILL_DIR>/workflows/distill_workflow.py`
- `Description`: `Creator Distillation (<slug>, <run_mode>)`
- `Args`:
  ```json
  {
    "creator_dir": "~/.agents/creators/<slug>",
    "run_mode": "initial",
    "source_ids": ["<id1>", "<id2>"],
    "batch_size": 5,
    "skill_dir": "~/.agents/skills/creator-distill",
    "watch_skill_dir": "~/.agents/skills/watch",
    "watch_engine": "auto"
  }
  ```
  - `run_mode`: `"initial"`, `"delta"` (Living-Brain update), or `"rebuild"`.
  - `watch_engine`: `"auto"` (default — uses `gemini` if `GEMINI_API_KEY` is configured, otherwise automatically uses `local`), `"local"`, or `"gemini"`.

#### Path B — Platform-Agnostic Fallback (Claude Code, Codex & Any Host Without `run_workflow`)

Run the exact same phases using your host's native parallel subagents (e.g., `Agent`/`Task` in Claude Code or Codex subagent dispatch):

1. **Phase 2b (Parallel Extraction — 1 fresh subagent per video, batches of up to 5):**
   - Ensure `<creator_dir>/raw/` exists.
   - Each subagent processes ONE video, reads `<SKILL_DIR>/references/extraction-schema.md` and `<creator_dir>/transcripts/<source_id>.txt` (if present), and writes `<creator_dir>/raw/<source_id>.md` (including `visual_signal: high|low`).
   - **Visual videos (`mode: visual`) and captionless fallbacks:** Run the installed `/watch` script directly — use `--engine local` by default when no `GEMINI_API_KEY` is configured (or `--engine gemini` if a key is present):
     ```bash
     # Default without API key (extracts frames + transcript into --out-dir for the subagent's image reader):
     python "<WATCH_SKILL_DIR>/scripts/watch.py" "<VIDEO_URL>" --engine local --out-dir "<creator_dir>/.cache/watch/<source_id>"

     # Optional faster cloud engine when GEMINI_API_KEY is configured:
     python "<WATCH_SKILL_DIR>/scripts/watch.py" "<VIDEO_URL>" --engine gemini --out-dir "<creator_dir>/.cache/watch/<source_id>" --question "Extract all on-screen workflows, tools, settings, parameters, slides, and step sequences with timestamps."
     ```
   - Update `sources/index.json` after each batch (`status: "extracted"`, `raw_path`, `visual_signal`, or `status: "failed"` + `error`).
2. **Phase 3 (Multi-Stage Synthesis with Fresh Subagents per `<SKILL_DIR>/references/synthesis-rubric.md`):**
   - On `initial` / `rebuild` (clear stale `playbooks/*.md` first on `rebuild`):
     - **3a (Map/Cluster):** Fresh subagent reads frontmatter + headings of all `raw/*.md` -> 3–7 topic clusters.
     - **3b (Playbooks):** Parallel 1 fresh subagent per cluster -> writes `playbooks/<topic>.md`.
     - **3c (Brain Architect):** Fresh subagent writes `BRAIN.md` (150–250 lines), `heuristics.md`, `voice-and-lens.md`, and `changelog.md`.
   - On `delta`: Only if at least 1 new video was extracted; 1 fresh delta subagent merges new `raw/*.md` into the existing Brain and updates `changelog.md`.
3. **Phase 4 (Calibration Gate + Cleanup):**
   - A fresh test subagent loads *only* `BRAIN.md` + routed modules (never `raw/` upfront) and answers 3 domain questions + 1 out-of-scope trap question.
   - A fresh critic subagent grades answers against `BRAIN.md`, `heuristics.md`, and `references/synthesis-rubric.md` (3 Hard-Fail Gates: `Quote-Bot`, `Cringe-Roleplay`, `Hallucinated-Position`). On fail: max 1 refinement pass + re-check.
   - After passing, clean `.cache/`:
     ```bash
     python "<SKILL_DIR>/scripts/cleanup.py" --creator-dir "<creator_dir>"
     ```

Both Path A and Path B guarantee:
- **Phase 2b:** 1 fresh extraction agent per video (fault-isolated per video, `>90-min` time-block chunking, strictly following `references/extraction-schema.md`).
- **Phase 3:** Map/Cluster (3a) -> parallel topic playbooks (3b) -> Brain Architect (3c), or Delta Synthesis with `changelog.md`.
- **Phase 4:** Fresh calibration agent + critic with Hard-Fail Gates, max 1 refinement pass, then automatic `cleanup.py` on `.cache/` (permanent Markdown files and `transcripts/` are preserved).

### Final Report to User
Briefly report:
- Creator slug & folder path (`~/.agents/creators/<slug>/`)
- Extracted vs. failed video counts
- Generated/updated playbooks & calibration status
- **Visual-upgrade hint (if `high_visual_signal_transcript_ids` is non-empty):** Mention how many transcript videos had strong on-screen references and offer `/creator-distill update <slug> --upgrade-visual --only-high-signal`.
- Quick usage reminder: `/creator <slug>` or `/creator <slug> --subagent`.
