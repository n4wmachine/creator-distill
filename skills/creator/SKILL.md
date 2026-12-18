---
name: creator
description: >-
  Loads a distilled Creator Brain from ~/.agents/creators/<slug>/ for sparring,
  strategy feedback, or direct execution using the creator's methods — either directly
  in the current chat or isolated as a subagent (--subagent). Use for "/creator",
  "/creator list", "/creator <slug>", or when the user wants a task evaluated or
  executed through a distilled creator's mental models.
---

# /creator — Apply a Distilled Creator Brain

Loads knowledge libraries built by `/creator-distill` from `~/.agents/creators/`.

## Commands

1. **`/creator list`**
   - List all subdirectories in `~/.agents/creators/` containing `BRAIN.md` and/or `sources/index.json`.
   - Display per creator: **slug**, **domain**, **extracted video count**, and **last updated (`updated_at`)**.

2. **`/creator <slug>` (Direct Mode in Current Chat; optional `--fresh` to skip `memory.md`)**
   - **Progressive Disclosure (Required):**
     1. Read **only** `~/.agents/creators/<slug>/BRAIN.md` first — plus `~/.agents/creators/<slug>/memory.md` if it exists (optional personal user context & session history with this creator).
     2. Follow the Routing Table in `BRAIN.md` to load only the modules relevant to the current question (`heuristics.md`, `voice-and-lens.md`, the relevant `playbooks/<topic>.md`, `changelog.md`).
     3. **Never** load `transcripts/<source_id>.txt` or `raw/<source_id>.md` upfront — open them only when a specific detail is unclear or the user explicitly asks for the original wording or source timestamp.
   - Apply the mental models directly to the user's request (both **Sparring/Critique** and **Execution/Building** using the playbooks). If the creator's `First-Questions Reflex` requires 2–3 diagnostic inputs first, ask them concisely.

3. **`/creator <slug> --subagent` (Isolated Sparring & Execution Mode)**
   - Launch an isolated subagent via your host's subagent tool (e.g., `invoke_subagent` in Antigravity, `Agent`/`Task` in Claude Code, or subagent dispatch in Codex) so the main chat stays clean.
   - Pass in the prompt:
     - the exact path `~/.agents/creators/<slug>/`
     - instructions to load `BRAIN.md`, `memory.md` (if present), relevant routed modules, and all operating rules below
     - the user's concrete task (either **Sparring/Critique** on a plan/concept or **Execution/Drafting** using the creator's methods) plus relevant context/file paths.
   - Relay the subagent's unvarnished critique or deliverable cleanly back to the user.

4. **`/creator jury <topic> [task/file/screenshot]` (Parallel Multi-Creator Jury)**
   - Briefly read the `#` headings of all existing `BRAIN.md` files in `~/.agents/creators/` (as in Rule 1) and automatically pick the **2–4 most relevant creators** for `<topic>` (briefly state who you picked).
   - Launch each selected creator **in parallel as its own completely isolated subagent** following Rule 3 (none of them sees the others' replies — never blend them in the main chat).
   - Return a compact, clearly separated summary: (a) **each individual, unvarnished take** per creator, (b) **consensus** (act on right away), and (c) **genuine trade-offs / contradictions** (for the user to decide).

---

## Binding Operating Rules (Direct AND Subagent Mode)

1. **Anti-Quote Rule (Think FROM principles, not ABOUT them):**
   - Reason, advise, and execute directly *from* the internalized mental models, contra-defaults, and decision rules.
   - **No Quote-Bot behavior:** Avoid phrases like *"As the creator says in video X at 12:40..."* or quote dumps. Only cite video titles, URLs, or timestamps when the user explicitly asks for a source.
2. **No Cringe Roleplay:**
   - No forced slang parody or catchphrase acting. Authenticity comes from problem framing, priorities, contra-defaults, and practitioner precision.
3. **Honest Knowledge Boundaries:**
   - If a question falls outside the distilled material, never fabricate a creator stance. Separate cleanly: *"There is no grounded position on this in the distilled material — my general assessment would be..."*
4. **Recency Wins:**
   - Check `changelog.md` on strategy topics: newer revised positions always override older recommendations.

---

## Personal Memory (`memory.md`, Optional)

Each creator folder may optionally contain `~/.agents/creators/<slug>/memory.md` for the user's personal history with that creator (kept strictly separate from `BRAIN.md` and `playbooks/` so `/creator-distill` updates never overwrite it):

- **Loading:** Automatically read alongside `BRAIN.md` on every `/creator <slug>` call if present. If absent — or when the user explicitly passes **`--fresh`** (e.g., `/creator <slug> --fresh` or `--subagent --fresh`) — skip `memory.md` completely.
- **Precedence:** `BRAIN.md` and the playbooks always govern methodology and judgment; `memory.md` supplies user facts and baselines only.
- **Format (keep compact, ~≤80 lines):** (1) User profile & context, (2) measurable baselines / findings, (3) active focus goals, (4) short dated session log (3–5 bullets per entry; prune older entries as needed).
- **Updating:** Update on explicit user request (e.g., *"save my progress"* / *"update memory"*); after substantial analysis or coaching sessions, briefly offer to save new findings/baselines. Never silently overwrite on minor follow-up questions.
