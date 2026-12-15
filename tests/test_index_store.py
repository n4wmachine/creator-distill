import pytest
from index_store import (
    slugify,
    load_or_init_index,
    save_index,
    merge_discovered_sources,
    mark_reextract,
    mark_upgrade_visual,
    update_source_state,
)


def test_slugify_normalizes_unicode_and_symbols():
    assert slugify("Max Müller — AI Filmmaking!") == "max-muller-ai-filmmaking"


def test_init_and_roundtrip_schema_version_1(tmp_path):
    idx = load_or_init_index(
        tmp_path,
        "alex-seo",
        creator_name="Alex SEO",
        channel_url="https://youtube.com/@alex",
    )
    assert idx["schema_version"] == 1
    assert idx["creator_slug"] == "alex-seo"
    assert idx["sources"] == []
    save_index(tmp_path, idx)
    reloaded = load_or_init_index(tmp_path, "alex-seo")
    assert reloaded["creator_name"] == "Alex SEO"


def test_merge_is_idempotent_and_preserves_extracted_status(tmp_path):
    idx = load_or_init_index(tmp_path, "alex-seo")
    v1 = {"source_id": "abc123", "source_type": "youtube", "title": "V1", "url": "https://youtu.be/abc123", "published_at": "2026-01-01", "duration_sec": 600, "view_count": 1000}
    v2 = {"source_id": "def456", "source_type": "youtube", "title": "V2", "url": "https://youtu.be/def456", "published_at": "2026-02-01", "duration_sec": 900, "view_count": 2000}
    idx, added = merge_discovered_sources(idx, [v1])
    assert added == ["abc123"]
    update_source_state(idx, "abc123", status="extracted", raw_path="raw/abc123.md")

    idx, added2 = merge_discovered_sources(idx, [v1, v2])
    assert added2 == ["def456"]
    assert len(idx["sources"]) == 2
    by_id = {s["source_id"]: s for s in idx["sources"]}
    assert by_id["abc123"]["status"] == "extracted"
    assert by_id["def456"]["status"] == "discovered"


def test_mark_reextract_resets_only_target_source(tmp_path):
    idx = load_or_init_index(tmp_path, "alex-seo")
    merge_discovered_sources(
        idx,
        [
            {"source_id": "v1", "source_type": "youtube", "title": "V1", "url": "u1", "published_at": "2026-01-01", "duration_sec": 500, "view_count": 10},
            {"source_id": "v2", "source_type": "youtube", "title": "V2", "url": "u2", "published_at": "2026-01-02", "duration_sec": 500, "view_count": 20},
        ],
    )
    update_source_state(idx, "v1", status="extracted", mode="transcript")
    update_source_state(idx, "v2", status="extracted", mode="transcript")

    mark_reextract(idx, "v1", mode="visual")
    by_id = {s["source_id"]: s for s in idx["sources"]}
    assert by_id["v1"]["status"] == "selected"
    assert by_id["v1"]["mode"] == "visual"
    assert by_id["v2"]["status"] == "extracted"
    with pytest.raises(KeyError):
        mark_reextract(idx, "missing", mode="visual")


def test_mark_upgrade_visual_upgrades_all_or_only_high_signal(tmp_path):
    idx = load_or_init_index(tmp_path, "alex-seo")
    merge_discovered_sources(
        idx,
        [
            {"source_id": "t_high", "source_type": "youtube", "title": "High", "url": "u1", "published_at": "2026-01-01", "duration_sec": 600, "view_count": 10},
            {"source_id": "t_low", "source_type": "youtube", "title": "Low", "url": "u2", "published_at": "2026-01-02", "duration_sec": 600, "view_count": 10},
            {"source_id": "v_done", "source_type": "youtube", "title": "Vis", "url": "u3", "published_at": "2026-01-03", "duration_sec": 600, "view_count": 10},
            {"source_id": "t_skip", "source_type": "youtube", "title": "Skip", "url": "u4", "published_at": "2026-01-04", "duration_sec": 600, "view_count": 10},
        ],
    )
    update_source_state(idx, "t_high", status="extracted", mode="transcript", visual_signal="high")
    update_source_state(idx, "t_low", status="extracted", mode="transcript", visual_signal="low")
    update_source_state(idx, "v_done", status="extracted", mode="visual", visual_signal="high")
    update_source_state(idx, "t_skip", status="skipped", mode="transcript")

    assert mark_upgrade_visual(idx, only_high_signal=True) == ["t_high"]
    assert mark_upgrade_visual(idx, only_high_signal=False) == ["t_low"]
