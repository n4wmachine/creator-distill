# creator-distill

**Turn any practitioner YouTube channel into a structured, source-grounded AI Brain — without watching 100 hours of video, and without turning your agent into a cringe roleplay bot.**

Works with **Claude Code**, **Codex**, and **Antigravity** (macOS, Linux, Windows).

---

## Why This Exists

You find a genuine domain practitioner on YouTube (an SEO strategist, an AI filmmaker, a CS2 coach, a SaaS operator) — not a fake guru, someone with real field-tested mental models. You don't have 80 hours to watch their back catalog, and naive "summarize all videos into one prompt" scripts fail because summaries compress away the exact things that matter:

- **Contra-defaults** (where the practitioner *explicitly disagrees* with textbook / generic LLM advice)
- **If-then decision rules** (context -> action -> exception)
- **Small nuances, parameters, and failure modes**
- **Temporal evolution** (2026 advice overriding 2023 advice)
- **Honest knowledge boundaries** (saying *"not covered in the material"* instead of hallucinating)

`creator-distill` solves this with a **4-phase, fresh-context multi-agent pipeline** and a lightweight daily-use `/creator` skill.

---

## How It Works (4 Phases + Living Brain)

```text
YouTube Channel / Playlist / Single Video
        │
        ▼
[Phase 1] Discovery & Curation (yt-dlp + Mandatory User-Gate)
        │  Filter Shorts/fluff, pick 15–40 high-substance videos,
        │  choose mode: transcript | hybrid | full-visual
        ▼
[Phase 2] Parallel Extraction (1 fresh subagent per video, batches of 5)
        │  Anti-Summary Schema (7 buckets + evidence weights + visual_signal)
        │  -> raw/<video_id>.md + permanent cleaned transcripts/<video_id>.txt
        ▼
[Phase 3] Multi-Stage Synthesis (fresh agents)
        │  3a Map/Cluster -> 3b Parallel Playbooks -> 3c Brain Architect
        │  -> BRAIN.md (150–250 lines), heuristics.md, voice-and-lens.md,
        │     playbooks/*.md, changelog.md
        ▼
[Phase 4] Fresh-Agent Calibration Gate & Cleanup
           3 domain questions + 1 out-of-scope trap question
           Hard-Fail Gates: Quote-Bot | Cringe-Roleplay | Hallucinated-Position
           On pass -> deletes .cache/ (keeps lightweight Markdown + transcripts)
```

### Living Brain (Incremental Updates)
Creators keep publishing. Instead of re-running everything from scratch:
- `raw/<source_id>.md` files are immutable ground truth.
- `/creator-distill update <slug>` diffs the channel, extracts **only new videos**, runs a delta synthesis, and logs opinion shifts in `changelog.md`.
- Start cheap in `--mode transcript`, see which videos had `visual_signal: high` (screen demos/settings), and upgrade just those with `--upgrade-visual --only-high-signal`.

---

## Installation

### Prerequisites
- **Python 3.10+** (runtime scripts use Python stdlib only — zero pip dependencies)
- **`yt-dlp`** on `PATH`
- *(Optional, for `hybrid` / `full-visual` mode)* The [`/watch`](https://github.com/bradautomates/claude-video) skill installed under `~/.agents/skills/watch`

### Install the Two Skills
Copy both skill folders into your global skills directory (`~/.agents/skills/`):

```bash
git clone https://github.com/n4wmachine/creator-distill.git
mkdir -p ~/.agents/skills
cp -r creator-distill/skills/creator-distill ~/.agents/skills/
cp -r creator-distill/skills/creator ~/.agents/skills/
```

Windows PowerShell:
```powershell
git clone https://github.com/n4wmachine/creator-distill.git
New-Item -ItemType Directory -Force -Path "$HOME\.agents\skills" | Out-Null
Copy-Item -Recurse -Force creator-distill\skills\creator-distill "$HOME\.agents\skills\"
Copy-Item -Recurse -Force creator-distill\skills\creator "$HOME\.agents\skills\"
```

---

## Quickstart Commands

### 1. Distill a New Creator (`/creator-distill`)
```text
# Hybrid mode (default): transcripts for all + visual /watch for screen-demo videos
/creator-distill https://www.youtube.com/@some-creator

# Start from a single video (auto-resolves channel & pre-selects starter video)
/creator-distill https://www.youtube.com/watch?v=VIDEO_ID

# Fast & free text-only mode (great for talking-head / strategy / podcasts)
/creator-distill https://www.youtube.com/@some-creator --mode transcript

# Full-visual mode (every curated video watched with video + audio)
/creator-distill https://www.youtube.com/@some-creator --mode full-visual
```

### 2. Update an Existing Brain (Living Brain)
```text
# Check channel for new uploads and merge only new videos
/creator-distill update <slug>

# Feed one or more specific video URLs
/creator-distill update <slug> https://www.youtube.com/watch?v=ID1

# Upgrade a single video to visual
/creator-distill update <slug> --reextract <source_id> --mode visual

# Batch-upgrade transcript videos flagged with visual_signal=high to visual
/creator-distill update <slug> --upgrade-visual --only-high-signal

# Full clean re-synthesis from all existing raw/*.md
/creator-distill update <slug> --rebuild
```

### 3. Use in Daily Work (`/creator`)
```text
# List all distilled Creator Brains
/creator list

# Use directly in your current chat (sparring OR execution)
/creator <slug> How would you structure a local SEO strategy for a small roofing business?

# Run as an isolated subagent (keeps your main chat context clean)
/creator <slug> --subagent Tear apart my landing page plan in plan.md honestly.

# Optional personal memory across chats (persisted in ~/.agents/creators/<slug>/memory.md)
# Tell the agent "save my progress" after a session — future /creator <slug> chats load it automatically alongside BRAIN.md (pass --fresh to skip memory completely).
```

---

## Output Structure (`~/.agents/creators/<slug>/`)

Only compact text files remain permanently (~1–3 MB even for 50+ videos); `.cache/` is automatically deleted after Phase 4 passes:

```text
~/.agents/creators/<slug>/
├── BRAIN.md              # Required entry point (150–250 lines, worldview, contra-defaults, routing)
├── heuristics.md         # If-then decision trees, trade-offs, pitfalls, nuances
├── voice-and-lens.md     # Cognitive lens & first-questions reflex (no cringe roleplay)
├── playbooks/            # Directly actionable step-by-step workflows
│   └── <topic>.md
├── changelog.md          # Opinion shifts & Living-Brain updates over time
├── memory.md             # Optional: personal user context, baselines & session log (untouched by /creator-distill)
├── sources/
│   └── index.json        # Master index (status, dates, modes, visual_signal)
├── raw/                  # Immutable anti-summary extracts per video
│   └── <source_id>.md
└── transcripts/          # Cleaned timestamped plaintext transcripts (on-demand lookup)
    └── <source_id>.txt
```

---

## Running Tests

```bash
python -m pytest tests -v
```

---

## Feedback Welcome

This is an early public release — I'd love feedback on:
- The Anti-Summary extraction schema & Phase 4 Hard-Fail calibration gates (`Quote-Bot`, `Cringe-Roleplay`, `Hallucinated-Position`)
- Cross-platform ergonomics across Claude Code, Codex, and Antigravity
- Ideas for additional source types (`sources/index.json` already carries `source_type` to support podcasts/blogs later)

## License

MIT — see [LICENSE](LICENSE).
