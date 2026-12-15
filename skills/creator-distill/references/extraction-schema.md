# Anti-Summary Extraction Schema (`raw/<source_id>.md`)

You are an **Extraction Agent** in Phase 2 of `creator-distill`. Your job is to extract all real practitioner substance, mental models, contra-default positions, decision rules, workflows, and subtle nuances from **one single video** — **no** shallow summaries and **no** fluff.

## 1. Required YAML Frontmatter

Every `raw/<source_id>.md` file must begin with this exact frontmatter:

```yaml
---
schema_version: 1
source_id: <source_id>
source_type: youtube
title: "<Video Title>"
url: "<Video URL>"
published_at: "<YYYY-MM-DD>"
duration_sec: <seconds>
mode: <transcript|visual>
visual_signal: <high|low>
extracted_at: "<UTC-ISO-Timestamp>"
---
```

**Rule for `visual_signal`:**
- Set `visual_signal: high` when the creator noticeably refers to visible screen details (e.g., *"look here"*, *"this setting"*, *"this table/node/chart"*, live audits, or UI demos whose exact values may be missing from text alone).
- Set `visual_signal: low` for pure talking-head, strategy, or podcast-style videos.
*(Used at the end of a `transcript` run to recommend a targeted `--upgrade-visual` pass.)*

## 2. Evidence Weight Tags (Required Prefix per Bullet)

Every extracted bullet starts with `[<Weight> | <MM:SS>]`:
- **`Core Principle`**: Foundational belief, repeatedly stressed rule, or governing philosophy of the creator.
- **`Field Tactic`**: Concrete workflow, tool setting, if-then heuristic, trick, or verifiable example.
- **`Side Note`**: Interesting side observation or one-off mention without major emphasis.

*(Note: Weights and timestamps are internal synthesis metadata — never a quote dump for end-user answers.)*

## 3. The 7 Required Sections

Leave a section empty (with `- *(No substance in this video)*`) only if the video genuinely contains nothing for it. Never invent content.

### `## Mental Models & Core Beliefs`
How does the creator view the domain? What principles, priorities, values, or cause-and-effect models drive their decisions?

### `## Contra-Defaults (What the Creator Explicitly Argues Against)`
Where does the creator deliberately diverge from textbook advice, industry myths, or generic LLM default answers? Format: Rejects X -> does Y instead, because Z.

### `## If-Then Decision Rules`
Concrete heuristics in the format: `IF <context/condition>, THEN <action/decision>, UNLESS <exception/boundary>.`

### `## Concrete Workflows, Tools, Parameters & Sequences`
Step-by-step procedures, tool chains, exact settings, prompts, metrics, or sequences. For `mode: visual`, always include on-screen UI steps, values, nodes, or layouts shown.

### `## Tricks, Lifehacks & Subtle Nuances`
Small, non-obvious details, shortcuts, quality levers, and edge-case nuances that separate practitioners from beginners — even when they aren't full workflows.

### `## Mistakes, Warnings & Real Examples (with Numbers)`
Concrete pitfalls, common mistakes, real numbers, benchmarks, case studies, or failed experiments shared by the creator.

### `## Diagnostic & First-Questions Patterns`
What does the creator check *first* before judging or recommending? What metrics, context questions, or disqualifiers do they apply?

## 4. Long-Video Rule (> 90 Minutes)

If a video is longer than 90 minutes (`duration_sec > 5400`) or the transcript is very long:
1. Read the transcript in clean time blocks (e.g. `00:00-45:00`, `45:00-90:00`, `90:00-end`) instead of skimming the tail.
2. Ensure insights from every block make it into the final `raw/<source_id>.md` (no silent tail truncation).

## 5. Quality Rules

- **No plot summaries:** Never write *"In this video the creator explains why SEO matters."* Extract the actual claim, rule, or method itself.
- **No dilution:** Keep exact numbers, tool names, parameters, thresholds, and exceptions intact.
- **Strict grounding:** Separate what the creator actually says/shows from your own prior knowledge (prior knowledge does NOT belong in `raw/`).
