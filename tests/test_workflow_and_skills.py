import ast
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_DISTILL = REPO_ROOT / "skills" / "creator-distill"
SKILL_CREATOR = REPO_ROOT / "skills" / "creator"


def test_distill_workflow_parses_with_top_level_await():
    src = (SKILL_DISTILL / "workflows" / "distill_workflow.py").read_text(encoding="utf-8")
    compile(src, "distill_workflow.py", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
    for token in ["parallel(", "try:", "cleanup.py", "--engine gemini", "--out-dir", ".expanduser()", "BRAIN.md", "heuristics.md"]:
        assert token in src


def test_extraction_schema_has_all_seven_sections_and_frontmatter():
    text = (SKILL_DISTILL / "references" / "extraction-schema.md").read_text(encoding="utf-8")
    for required in [
        "schema_version: 1",
        "published_at",
        "visual_signal",
        "Mental Models",
        "Contra-Defaults",
        "If-Then Decision Rules",
        "Concrete Workflows",
        "Tricks, Lifehacks & Subtle Nuances",
        "Mistakes, Warnings",
        "Diagnostic & First-Questions Patterns",
        "Core Principle",
        "90",
    ]:
        assert required in text


def test_synthesis_rubric_has_hard_fail_gates():
    text = (SKILL_DISTILL / "references" / "synthesis-rubric.md").read_text(encoding="utf-8")
    for required in ["Quote-Bot", "Cringe-Roleplay", "Hallucinated-Position", "150", "250", "changelog.md"]:
        assert required in text


def test_both_skills_have_frontmatter_and_no_personal_paths():
    distill_md = (SKILL_DISTILL / "SKILL.md").read_text(encoding="utf-8")
    creator_md = (SKILL_CREATOR / "SKILL.md").read_text(encoding="utf-8")
    assert distill_md.startswith("---\nname: creator-distill")
    for token in ["transcript", "hybrid", "full-visual", "update", "--reextract", "--upgrade-visual", "--rebuild"]:
        assert token in distill_md
    assert creator_md.startswith("---\nname: creator")
    for token in ["BRAIN.md", "--subagent", "transcripts/", "Quote-Bot"]:
        assert token in creator_md
    # Ensure zero leaked personal Windows usernames across the release repo
    for path in REPO_ROOT.rglob("*"):
        if path.is_file() and path.suffix in {".md", ".py", ".json"}:
            content = path.read_text(encoding="utf-8", errors="ignore")
            assert "C:\\Users\\Privat" not in content, f"Personal path leaked in {path}"
