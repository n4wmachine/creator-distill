from cleanup import cleanup_creator_temp


def test_cleanup_removes_cache_preserves_permanent_and_refuses_unsafe_extra(tmp_path):
    creator_dir = tmp_path / "demo"
    (creator_dir / ".cache" / "subs").mkdir(parents=True)
    (creator_dir / ".cache" / "subs" / "v1.vtt").write_text("temp", encoding="utf-8")
    (creator_dir / "transcripts").mkdir()
    (creator_dir / "transcripts" / "v1.txt").write_text("keep transcript", encoding="utf-8")
    (creator_dir / "raw").mkdir()
    (creator_dir / "raw" / "v1.md").write_text("keep raw", encoding="utf-8")
    (creator_dir / "BRAIN.md").write_text("keep brain", encoding="utf-8")

    unsafe_dir = tmp_path / "important-user-folder"
    unsafe_dir.mkdir()

    result = cleanup_creator_temp(creator_dir, extra_temp_dirs=[unsafe_dir])
    assert not (creator_dir / ".cache").exists()
    assert (creator_dir / "transcripts" / "v1.txt").exists()
    assert (creator_dir / "raw" / "v1.md").exists()
    assert (creator_dir / "BRAIN.md").exists()
    assert unsafe_dir.exists()
    assert str(unsafe_dir.resolve()) in result["refused"]
    assert result["preserved_ok"] is True
