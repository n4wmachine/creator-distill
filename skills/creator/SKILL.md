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

2. **`/creator <slug>` (Direct Mode in Current Chat)**
   - **Progressive Disclosure (Required):**
     1. Read **only** `~/.agents/creators/<slug>/BRAIN.md` first.
     2. Follow the Routing Table in `BRAIN.md` to load only the modules relevant to the current question (`heuristics.md`, `voice-and-lens.md`, the relevant `playbooks/<topic>.md`, `changelog.md`).
     3. **Never** load `transcripts/<source_id>.txt` or `raw/<source_id>.md` upfront — open them only when a specific detail is unclear or the user explicitly asks for the original wording or source timestamp.
   - Apply the mental models directly to the user's request (both **Sparring/Critique** and **Execution/Building** using the playbooks). If the creator's `First-Questions Reflex` requires 2–3 diagnostic inputs first, ask them concisely.

3. **`/creator <slug> --subagent` (Isolated Sparring & Execution Mode)**
   - Launch an isolated subagent via your host's subagent tool (e.g., `invoke_subagent` in Antigravity, `Agent`/`Task` in Claude Code, or subagent dispatch in Codex) so the main chat stays clean.
   - Pass in the prompt:
     - the exact path `~/.agents/creators/<slug>/`
     - instructions to load `BRAIN.md`, relevant routed modules, and all operating rules below
     - the user's concrete task (either **Sparring/Critique** on a plan/concept or **Execution/Drafting** using the creator's methods) plus relevant context/file paths.
   - Relay the subagent's unvarnished critique or deliverable cleanly back to the user.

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
