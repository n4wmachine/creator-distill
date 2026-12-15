# Reddit Post Draft

**Suggested Subreddits:** `r/ClaudeAI`, `r/codex`, `r/vibecoding`  
**Title:** Built a two-skill setup (`creator-distill` + `creator`) to turn a YouTube channel into a reusable agent context. Looking for feedback.

---

I built a small open-source skill setup (`creator-distill` + `creator`) that works in Claude Code, Codex, and Antigravity.

The goal wasn't to build another YouTube summarizer. When you find someone on YouTube who clearly knows their craft, a flat summary of their videos doesn't give you an agent you can actually work with. I wanted a structured context that a fresh chat can load so you can work *with* that creator's methods: plan a workflow, stress-test an idea, or get direct feedback based on how they actually make decisions.

### How the pipeline works

1. **Catalog and approval (`yt-dlp`):** Pass a channel, playlist, or single video URL. It pulls the video list, filters out Shorts and announcements, and stops with a table so you can pick which videos to include and which mode to use (`transcript`, `hybrid`, or `full-visual` via `/watch`).
2. **Parallel extraction (one fresh subagent per video):** Each video goes into its own file under `raw/` using a 7-part extraction schema: mental models, places where the creator pushes back against standard advice, if-then decision rules, concrete workflows with parameters, small tactical nuances, mistakes with real numbers, and the diagnostic questions they ask first. It also flags `visual_signal: high|low` when the speaker points to on-screen settings.
3. **Multi-stage synthesis:** Fresh agents group the raw extracts into topic playbooks (`playbooks/*.md`) and compile a short entry file (`BRAIN.md`, 150 to 250 lines) with progressive disclosure routing, plus `heuristics.md`, `voice-and-lens.md`, and `changelog.md` to track when their advice changed over time.
4. **Calibration check and cleanup:** A fresh agent loads only the compiled files and answers three domain questions plus one out-of-scope trap question. A critic checks those answers against `BRAIN.md` and `heuristics.md` and fails the run if the agent behaves like a quote bot, slips into forced roleplay, or makes up an answer to the trap question. Once it passes, `.cache/` is wiped and only Markdown files and cleaned transcripts stay on disk.

### Daily use and updates

- `/creator <slug>` loads `BRAIN.md` in your current chat and pulls in only the matching playbook so you can run their workflows or get direct feedback.
- `/creator <slug> --subagent` runs the same brain in an isolated subagent so your main session stays clean.
- `/creator-distill update <slug>` diffs the channel for new uploads, extracts only the new videos, merges the changes, and logs revised positions in `changelog.md`.
- If you start cheap in `--mode transcript`, running `--upgrade-visual --only-high-signal` later re-extracts only the screen-heavy videos visually.

**Repo (MIT, Python stdlib + `yt-dlp`):** `https://github.com/<your-username>/creator-distill`

I've tested it on a handful of channels so far and the outputs held up much better than I expected once the calibration gate was in place. I'd love honest feedback from people who build or use agent skills:

- Do you see any weak spots in the extraction/synthesis split?
- How would you harden the calibration check so longer channels don't drift back toward generic LLM advice?
- Would you keep this YouTube-only or add podcast/blog sources next?
