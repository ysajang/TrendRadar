"""storage/log_files.py 테스트 (tmp_path 안에서만 파일을 만든다)"""

from datetime import datetime

import pytest

import config
from storage import log_files


@pytest.fixture(autouse=True)
def _dirs(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "BASE_DIR", tmp_path)
    monkeypatch.setattr(config, "LOG_DIR", tmp_path / "logs")
    monkeypatch.setattr(config, "LOG_KEEP_DAYS", 30)


NOW = datetime(2026, 12, 17, 6, 0)


def _touch(p):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("x", encoding="utf-8")
    return p


def test_log_path_in_logs_dir():
    p = log_files.log_path(NOW)
    assert p == config.LOG_DIR / "trend-bot_20261217.log"
    assert config.LOG_DIR.is_dir()


def test_old_logs_removed_in_both_places():
    old_root = _touch(config.BASE_DIR / "trend-bot_20260418.log")
    old_logs = _touch(config.LOG_DIR / "trend-bot_20261116.log")
    removed = log_files.cleanup_logs(NOW)
    assert set(removed) == {old_root, old_logs}
    assert not old_root.exists() and not old_logs.exists()


def test_recent_logs_kept():
    edge = _touch(config.LOG_DIR / "trend-bot_20261117.log")      # 정확히 30일 전 = 보관
    recent = _touch(config.BASE_DIR / "trend-bot_20261216.log")
    assert log_files.cleanup_logs(NOW) == []
    assert edge.exists() and recent.exists()


def test_other_files_untouched():
    others = [
        _touch(config.BASE_DIR / "cron.log"),
        _touch(config.LOG_DIR / "something_20200101.log"),
        _touch(config.BASE_DIR / "trend-bot_2020.log"),
    ]
    log_files.cleanup_logs(NOW)
    assert all(p.exists() for p in others)


def test_missing_logs_dir_ok():
    assert log_files.cleanup_logs(NOW) == []
