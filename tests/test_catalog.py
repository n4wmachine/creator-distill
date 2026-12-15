import json
from pathlib import Path
from catalog import is_single_video_url, run_catalog
from index_store import load_or_init_index, save_index, update_source_state


def test_single_video_url_detection():
    assert is_single_video_url("https://www.youtube.com/watch?v=PVAGi6UseRM")
    assert is_single_video_url("https://youtu.be/PVAGi6UseRM")
    assert not is_single_video_url("https://www.youtube.com/@somecreator/videos")


def test_single_video_resolves_channel_and_preselects_starter(tmp_path):
    def fake_runner(cmd):
        if "--flat-playlist" not in cmd:
            return json.dumps({
                "id": "PVAGi6UseRM",
                "title": "Starter Video",
                "channel_url": "https://www.youtube.com/channel/UC123",
                "channel": "Praxis Pro",
            })
        lines = [
            json.dumps({"id": "PVAGi6UseRM", "title": "Starter Video", "duration": 1200, "upload_date": "20260814", "view_count": 5000}),
            json.dumps({"id": "short001", "title": "Quick Short", "duration": 45, "upload_date": "20260901", "view_count": 9000}),
            json.dumps({"id": "deep002", "title": "Deep Dive", "duration": 1800, "upload_date": "20261001", "view_count": 12000}),
        ]
        return "\n".join(lines)

    result = run_catalog(
        url="https://www.youtube.com/watch?v=PVAGi6UseRM",
        creators_root=tmp_path,
        mode="hybrid",
        runner=fake_runner,
    )
    assert result["creator_slug"] == "praxis-pro"
    assert result["starter_video_id"] == "PVAGi6UseRM"
    idx = load_or_init_index(Path(result["creator_dir"]), "praxis-pro")
    by_id = {s["source_id"]: s for s in idx["sources"]}
    assert by_id["PVAGi6UseRM"]["status"] == "selected"
    assert by_id["deep002"]["status"] == "discovered"


def test_update_mode_returns_only_new_ids(tmp_path):
    first_lines = [json.dumps({"id": "v1", "title": "Old", "duration": 900, "upload_date": "20260101", "view_count": 100})]
    second_lines = first_lines + [json.dumps({"id": "v2", "title": "New", "duration": 950, "upload_date": "20261101", "view_count": 300})]

    r1 = run_catalog(url="https://www.youtube.com/@demo/videos", slug="demo", creators_root=tmp_path, runner=lambda c: "\n".join(first_lines))
    assert r1["new_source_ids"] == ["v1"]
    r2 = run_catalog(url="https://www.youtube.com/@demo/videos", slug="demo", creators_root=tmp_path, update=True, runner=lambda c: "\n".join(second_lines))
    assert r2["new_source_ids"] == ["v2"]


def test_single_video_with_list_param_uses_no_playlist_and_keeps_old_starter(tmp_path):
    cmds = []

    def fake_runner(cmd):
        cmds.append(cmd)
        if "--flat-playlist" not in cmd:
            return json.dumps({
                "id": "OLDSTARTER",
                "title": "Old Starter Video",
                "duration": 1400,
                "upload_date": "20220115",
                "view_count": 7777,
                "channel_url": "https://www.youtube.com/channel/UC999",
                "channel": "Archive Pro",
            })
        return json.dumps({"id": "NEW001", "title": "Newest", "duration": 900, "upload_date": "20261201", "view_count": 500})

    result = run_catalog(
        url="https://www.youtube.com/watch?v=OLDSTARTER&list=PL12345",
        creators_root=tmp_path,
        runner=fake_runner,
    )
    assert "--no-playlist" in cmds[0]
    idx = load_or_init_index(Path(result["creator_dir"]), "archive-pro")
    by_id = {s["source_id"]: s for s in idx["sources"]}
    assert by_id["OLDSTARTER"]["status"] == "selected"
    assert by_id["OLDSTARTER"]["published_at"] == "2022-01-15"


def test_update_accepts_multiple_single_video_urls(tmp_path):
    def fake_runner(cmd):
        vid = cmd[-1].split("v=")[-1]
        return json.dumps({"id": vid, "title": f"Title {vid}", "duration": 600, "upload_date": "20261210", "view_count": 50, "channel": "Demo"})

    res = run_catalog(
        urls=["https://www.youtube.com/watch?v=vidA", "https://www.youtube.com/watch?v=vidB"],
        slug="demo",
        update=True,
        creators_root=tmp_path,
        runner=fake_runner,
    )
    assert res["new_source_ids"] == ["vidA", "vidB"]


def test_catalog_upgrade_visual_flag(tmp_path):
    r1 = run_catalog(
        url="https://www.youtube.com/@demo/videos",
        slug="demo",
        mode="transcript",
        creators_root=tmp_path,
        runner=lambda c: "\n".join([
            json.dumps({"id": "a1", "title": "A1", "duration": 700, "upload_date": "20260101", "view_count": 100}),
            json.dumps({"id": "a2", "title": "A2", "duration": 700, "upload_date": "20260102", "view_count": 100}),
        ]),
    )
    cdir = Path(r1["creator_dir"])
    idx = load_or_init_index(cdir, "demo")
    update_source_state(idx, "a1", status="extracted", mode="transcript", visual_signal="high")
    update_source_state(idx, "a2", status="extracted", mode="transcript", visual_signal="low")
    save_index(cdir, idx)

    res = run_catalog(slug="demo", upgrade_visual=True, only_high_signal=True, creators_root=tmp_path)
    assert res["upgraded_source_ids"] == ["a1"]
