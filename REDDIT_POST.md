# Reddit Post Draft (Feedback-First, Zero Hype)

**Suggested Subreddits:** `r/ClaudeAI`, `r/codex`, `r/vibecoding`  
**Title options:**
1. *I built a 4-phase agent skill that distills a YouTube practitioner's channel into a reusable "Creator Brain" (without cringe roleplay) — looking for feedback*
2. *Stop watching 80 hours of YouTube to learn one practitioner's mental models: built `creator-distill` (Claude Code / Codex / Antigravity) — feedback welcome*

---

## Body

I kept running into the same problem: I'd stumble onto a genuine practitioner on YouTube (an SEO strategist, an AI filmmaker, a CS2 coach — someone who clearly has real field experience, not a fake guru), and I wanted to internalize how they actually think and make decisions, without spending 60+ hours watching their back catalog.

Naive "summarize their transcripts into one markdown file" prompts never worked for me. Summaries flatten out the exact stuff that separates a practitioner from generic LLM advice:
- Where they **explicitly disagree** with textbook / default AI answers
- Their **if-then decision trees** and edge-case exceptions
- Small tactical nuances and parameters
- How their opinion changed between 2023 and 2026

So I built a two-skill setup (`creator-distill` + `creator`) that runs a 4-phase, fresh-context pipeline and compiles a modular folder under `~/.agents/creators/<slug>/`:

1. **Discovery + User-Gate (`yt-dlp`):** Catalogs the channel (or resolves the channel from a single video URL), filters Shorts/fluff, and pauses for you to approve the list and mode (`transcript`, `hybrid`, or `full-visual` via `/watch`).
2. **Parallel Extraction (1 fresh subagent per video):** Extracts into a strict 7-bucket Anti-Summary schema (mental models, contra-defaults, if-then rules, workflows, subtle nuances, mistakes with numbers, diagnostic first-questions) + flags `visual_signal: high|low` if the creator points at on-screen settings.
3. **Multi-Stage Synthesis:** Clusters into 3–7 topic playbooks, then compiles a compact `BRAIN.md` (150–250 lines) with progressive disclosure routing, `heuristics.md`, `voice-and-lens.md`, and `changelog.md`.
4. **Fresh-Agent Calibration Gate + Cleanup:** A brand-new agent loads *only* the compiled Brain and answers 3 domain questions + 1 out-of-scope trap question. A critic checks for 3 hard-fail modes: **Quote-Bot** (*"In video X at 12:40 they say..."*), **Cringe-Roleplay**, and **Hallucinated-Position** on the trap question. Once it passes, `.cache/` is wiped and only clean Markdown + cleaned transcripts remain.

It also works as a **Living Brain** (`/creator-distill update <slug>` only extracts new uploads and logs opinion shifts in `changelog.md`, and `--upgrade-visual --only-high-signal` upgrades only the screen-heavy videos later).

Repo (MIT, Python stdlib + `yt-dlp`, works on Claude Code, Codex, and Antigravity):  
`https://github.com/<your-username>/creator-distill`

I've tested it on a couple of real channels (including a CS2 pro/analyst channel — worked way better than expected), and I'm mainly looking for **honest feedback** from people who build/use agent skills:
- Anything brittle in the extraction/synthesis split?
- How would you improve the calibration gate so it never regresses into generic LLM advice?
- Would you want podcast/blog sources next, or keep it focused?
