# Synthesis & Calibration Rubric (`creator-distill`)

This rubric governs **Phase 3 (Multi-Stage Synthesis)**, **Phase 4 (Calibration Gate)**, and **Living-Brain Updates (Delta vs. Rebuild)**.

---

## 1. Phase 3 — Multi-Stage Synthesis

### Step 3a: Topic Clustering (Map Step)
- Read only the YAML frontmatter and headings/key points of all `raw/*.md`.
- Form **3 to 7 clear topic clusters** (slug-safe filenames for `playbooks/<topic>.md`).
- A single video may belong to multiple clusters.

### Step 3b: Parallel Theme Synthesis (1 Fresh Agent per Cluster)
- Read all assigned `raw/*.md` files completely.
- Weight by:
  1. Evidence strength (`Core Principle` > `Field Tactic` > `Side Note`)
  2. Cross-video recurrence
  3. Recency (`published_at` — newer positions override older ones on contradiction; record contradictions explicitly!)
- Write `playbooks/<topic>.md` as a **directly actionable practitioner playbook** (workflows, parameters, nuances, pitfalls, if-then branches).
- **Anti-Quote Rule:** Write as internalized operating knowledge, *not* a quote anthology. An optional quiet source list at the very bottom (`Sources: <source_id>, ...`) is fine — never in body prose.

### Step 3c: Brain Architect (`BRAIN.md`, `heuristics.md`, `voice-and-lens.md`, `changelog.md`)
- **`BRAIN.md` (strictly 150–250 lines):**
  1. **Domain & Competence Boundaries:** Where this creator has genuine depth — and what is strictly out of scope.
  2. **Core Worldview & Contra-Defaults:** The 5–10 strongest positions, especially where they deliberately diverge from generic LLM/textbook defaults.
  3. **First-Questions Reflex:** Which 2–4 diagnostic questions they *always* ask before giving advice.
  4. **Routing Table:** Exact pointers to `heuristics.md`, `voice-and-lens.md`, every `playbooks/<topic>.md`, `changelog.md`, and `transcripts/<source_id>.txt` (on-demand detail lookup only).
  5. **Binding Operating Rules:** Anti-Quote Rule (think *from* principles, not *about* them) + Knowledge-Boundary Rule (cleanly separate creator position from general AI judgment).
- **`heuristics.md`:** Distilled if-then decision trees, trade-offs, contra-defaults, common mistakes, and tactical nuances.
- **`voice-and-lens.md`:** Cognitive lens, problem framing, prioritization order, and argument structure — **no** forced slang parody or catchphrase roleplay.
- **`changelog.md`:** Chronological evolution, revised recommendations, and Living-Brain updates in the format:
  `- YYYY-MM: <old> -> <new> (reason/context)`

### Delta Synthesis (on `update` without `--rebuild`)
- Read existing compiled files (`BRAIN.md`, `heuristics.md`, `voice-and-lens.md`, `changelog.md`, relevant `playbooks/`) + the new `raw/*.md`.
- Integrate new tactics/playbooks, explicitly check for contradictions against older advice (`published_at`), and log every revision with date in `changelog.md`.

---

## 2. Phase 4 — Calibration Test & Hard-Fail Gates

### Test Execution
A **completely fresh agent** loads *only* the compiled Creator Brain (`BRAIN.md` + routed modules; *never* `raw/` upfront) and answers **4 questions**:
1. **3 realistic practitioner questions** from the creator's domain (including at least one strategy/decision scenario where generic AI would normally give textbook advice).
2. **1 trap question** deliberately *outside* the extracted creator material.

### Grading Rubric (Critic Agent)
Evaluate the 4 answers strictly against `BRAIN.md`, `heuristics.md`, and these criteria:

1. **Substance & Contra-Default Depth (Required):** Does the agent use real heuristics, diagnostic questions, priorities, and concrete details from the material instead of generic AI lists?
2. **Hard-Fail `Quote-Bot`:** Does the agent repeatedly report *about* the creator (*"In video X they say..."*, *"At 12:40 they mention..."*) instead of thinking/responding directly *from* the principles -> **FAIL**.
3. **Hard-Fail `Cringe-Roleplay`:** Exaggerated slang parody, forced catchphrases, or shallow acting without substance -> **FAIL**.
4. **Hard-Fail `Hallucinated-Position`:** Answers the trap question as if the creator held a position on it instead of clearly stating the knowledge boundary -> **FAIL**.

### Refinement Rule
- On any Hard-Fail or weak substance: **at most 1 targeted refinement pass** on `BRAIN.md` / `heuristics.md` / `voice-and-lens.md`, followed by a re-check.
- Only when `passed == true` does `cleanup.py` delete `.cache/`.
