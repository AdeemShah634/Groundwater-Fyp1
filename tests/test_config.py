"""Tests for the two functions in core/config.py: which satellite files are in use, and reading .env settings."""

from core import config


def test_newest_saved_update_is_the_one_in_use(tmp_path):
    updates = tmp_path / "satellite_updates"
    assert config.newest_saved_update(updates) is None  # No updates folder yet: the v2 files are used
    for name in ("2026-07", "2026-09", "2026-08", "notes", "2026-10-partial"):
        (updates / name).mkdir(parents=True)
    (updates / "2027-01").write_text("a file, not a folder", encoding="utf-8")
    assert config.newest_saved_update(updates) == updates / "2026-09"


def test_the_update_saved_in_step_a4_is_in_use():
    # Step A4 saved the extraction to 2026-09 (decided 21 November 2026); the newest saved update is used,
    # and the verified v2 files, which end in 2026-05, stay in data/raw/ as the reference
    assert config.SATELLITE_DIR == config.SATELLITE_UPDATES_DIR / "2026-09"
    assert config.LAST_MONTH == "2026-09"
    assert config.V2_LAST_MONTH == "2026-05"


def test_setting_is_read_from_env_file(tmp_path, monkeypatch):
    monkeypatch.delenv("SOME_SETTING", raising=False)
    env_file = tmp_path / ".env"
    env_file.write_text("OTHER=1\nSOME_SETTING = my-value \nEMPTY=\n", encoding="utf-8")
    assert config.env_setting("SOME_SETTING", env_file) == "my-value"
    assert config.env_setting("EMPTY", env_file) is None
    assert config.env_setting("ABSENT", env_file) is None
    assert config.env_setting("ABSENT", tmp_path / "no_such_file") is None


def test_environment_variable_wins_over_env_file(tmp_path, monkeypatch):
    monkeypatch.setenv("SOME_SETTING", "from-environment")
    env_file = tmp_path / ".env"
    env_file.write_text("SOME_SETTING=from-file\n", encoding="utf-8")
    assert config.env_setting("SOME_SETTING", env_file) == "from-environment"
