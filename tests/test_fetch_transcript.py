from fetch_transcript import (
    _pick_best_subtitle_file,
    clean_vtt_to_plaintext,
    fetch_batch_transcripts,
)
from index_store import (
    load_or_init_index,
    merge_discovered_sources,
    save_index,
    update_source_state,
)


SAMPLE_VTT = """WEBVTT
Kind: captions
Language: en

00:00:01.000 --> 00:00:03.500
<c>Hello</c> <00:00:01.500><c>everyone</c> &amp; welcome

00:00:03.500 --> 00:00:06.000
Hello everyone &amp; welcome
today we talk about SEO.

00:00:35.000 --> 00:00:38.000
The biggest mistake is keyword stuffing.
"""


def test_clean_vtt_strips_tags_deduplicates_and_adds_timestamps():
    text = clean_vtt_to_plaintext(SAMPLE_VTT, marker_interval_sec=30)
    assert "<c>" not in text
    assert "&amp;" not in text
    assert text.count("Hello everyone & welcome") == 1
    assert "[00:01]" in text
    assert "[00:35]" in text
    assert "The biggest mistake is keyword stuffing." in text


def test_fetch_batch_skips_existing_and_records_failures_without_crashing(tmp_path):
    idx = load_or_init_index(tmp_path, "demo")
    merge_discovered_sources(
        idx,
        [
            {"source_id": "have1", "source_type": "youtube", "title": "Have", "url": "https://youtu.be/have1", "published_at": "2026-01-01", "duration_sec": 300, "view_count": 1},
            {"source_id": "fail2", "source_type": "youtube", "title": "Fail", "url": "https://youtu.be/fail2", "published_at": "2026-01-02", "duration_sec": 300, "view_count": 1},
        ],
    )
    update_source_state(idx, "have1", status="selected")
    update_source_state(idx, "fail2", status="selected")
    save_index(tmp_path, idx)

    (tmp_path / "transcripts").mkdir()
    (tmp_path / "transcripts" / "have1.txt").write_text("[00:01] Existing text", encoding="utf-8")

    def failing_runner(cmd):
        raise RuntimeError("No subtitles available")

    report = fetch_batch_transcripts(tmp_path, source_ids=["have1", "fail2"], runner=failing_runner)
    assert report["succeeded"] == ["have1"]
    assert report["failed"][0]["source_id"] == "fail2"
    assert (tmp_path / "transcripts" / "have1.txt").read_text(encoding="utf-8") == "[00:01] Existing text"

    reloaded = load_or_init_index(tmp_path, "demo")
    by_id = {s["source_id"]: s for s in reloaded["sources"]}
    assert by_id["fail2"]["status"] == "failed"


def test_clean_vtt_handles_bom_multiline_style_note_and_two_line_rollup():
    vtt = (
        "\ufeffWEBVTT\n\n"
        "STYLE\n::cue {\n  color: yellow;\n}\n\n"
        "NOTE\nThis is a multi-line\ncomment block.\n\n"
        "00:00:02.000 --> 00:00:04.000\n"
        "First line\n"
        "Second line\n\n"
        "00:00:04.000 --> 00:00:06.000\n"
        "First line extended\n"
        "Second line\n"
    )
    text = clean_vtt_to_plaintext(vtt)
    assert "WEBVTT" not in text
    assert "::cue" not in text
    assert "comment block" not in text
    assert text.count("Second line") == 1
    assert "extended" in text


def test_pick_subtitle_prefers_orig_over_translated_and_avoids_prefix_collision(tmp_path):
    (tmp_path / "v10.de.vtt").write_text("wrong video", encoding="utf-8")
    (tmp_path / "v1.de.vtt").write_text("machine translated", encoding="utf-8")
    (tmp_path / "v1.en-orig.vtt").write_text("original english", encoding="utf-8")

    picked = _pick_best_subtitle_file(tmp_path, "v1", ("de", "en"))
    assert picked is not None
    assert picked.name == "v1.en-orig.vtt"


def test_pick_subtitle_prefers_requested_language_when_multiple_orig_tracks_exist(tmp_path):
    (tmp_path / "v2.bn-orig.vtt").write_text("bengali dub", encoding="utf-8")
    (tmp_path / "v2.de-orig.vtt").write_text("german dub", encoding="utf-8")
    (tmp_path / "v2.en-orig.vtt").write_text("english original", encoding="utf-8")

    picked = _pick_best_subtitle_file(tmp_path, "v2", ("en",))
    assert picked is not None
    assert picked.name == "v2.en-orig.vtt"


def test_visual_video_without_captions_stays_selected_and_retry_recovers_failed(tmp_path):
    idx = load_or_init_index(tmp_path, "demo")
    merge_discovered_sources(
        idx,
        [
            {"source_id": "vis1", "source_type": "youtube", "title": "Vis", "url": "https://youtu.be/vis1", "published_at": "2026-01-01", "duration_sec": 300, "view_count": 1, "mode": "visual"},
            {"source_id": "ret2", "source_type": "youtube", "title": "Ret", "url": "https://youtu.be/ret2", "published_at": "2026-01-02", "duration_sec": 300, "view_count": 1, "mode": "transcript"},
        ],
    )
    update_source_state(idx, "vis1", status="selected", mode="visual")
    update_source_state(idx, "ret2", status="failed", error="old error")
    save_index(tmp_path, idx)

    def runner(cmd):
        if "vis1" in cmd[-1]:
            raise RuntimeError("No subs")
        out_dir = tmp_path / ".cache" / "subs"
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "ret2.en.vtt").write_text("WEBVTT\n\n00:00:01.000 --> 00:00:03.000\nRecovered.\n", encoding="utf-8")
        return ""

    report = fetch_batch_transcripts(tmp_path, source_ids=["vis1", "ret2"], runner=runner)
    reloaded = load_or_init_index(tmp_path, "demo")
    by_id = {s["source_id"]: s for s in reloaded["sources"]}
    assert by_id["vis1"]["status"] == "selected"
    assert by_id["ret2"]["status"] == "selected"
    assert "ret2" in report["succeeded"]
