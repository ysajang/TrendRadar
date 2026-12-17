"""
notifier/notion.py 테스트

실제 네트워크 호출 없이 aiohttp.ClientSession 을 목킹한다.
"""

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

import config
from analyzer.report_builder import ReportData
from notifier import notion


@pytest.fixture(autouse=True)
def _notion_config(monkeypatch):
    monkeypatch.setattr(config, "NOTION_TOKEN", "secret_test")
    monkeypatch.setattr(config, "NOTION_PARENT_PAGE_ID", "4399df3c1ec8801a880ece74ae0d9f66")


def _resp(status: int = 200, body: dict | None = None):
    r = AsyncMock()
    r.status = status
    r.json = AsyncMock(return_value=body or {})
    r.__aenter__ = AsyncMock(return_value=r)
    r.__aexit__ = AsyncMock(return_value=False)
    return r


def _run(resp, report=None, raise_exc=None):
    calls = []

    def post(url, json=None, headers=None, **kwargs):
        calls.append((url, json, headers))
        if raise_exc:
            raise raise_exc
        return resp

    session = AsyncMock()
    session.post = MagicMock(side_effect=post)
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    with patch("notifier.notion.aiohttp.ClientSession", return_value=session):
        result = asyncio.run(notion.save_report(report or ReportData(), "본문 첫 줄\n둘째 줄"))
    return result, calls


def _yt(keyword, title, vid, views=None):
    return {"keyword": keyword, "query": keyword, "channels": [{
        "channel_id": "c", "channel_title": "Chan", "subscriber_count": None,
        "video_title": title, "video_id": vid, "view_count": views,
    }]}


class TestSaveReport:
    def test_no_token_skips_without_http(self, monkeypatch):
        monkeypatch.setattr(config, "NOTION_TOKEN", "")
        with patch("notifier.notion.aiohttp.ClientSession") as cls:
            assert asyncio.run(notion.save_report(ReportData(), "x")) is None
        cls.assert_not_called()

    def test_no_parent_skips_without_http(self, monkeypatch):
        monkeypatch.setattr(config, "NOTION_PARENT_PAGE_ID", "")
        with patch("notifier.notion.aiohttp.ClientSession") as cls:
            assert asyncio.run(notion.save_report(ReportData(), "x")) is None
        cls.assert_not_called()

    def test_request_shape(self):
        result, calls = _run(_resp(200, {"id": "p1", "url": "https://notion.so/p1"}))
        assert result == "https://notion.so/p1"
        url, body, headers = calls[0]
        assert url == "https://api.notion.com/v1/pages"
        assert headers["Authorization"] == "Bearer secret_test"
        assert headers["Notion-Version"] == "2026-03-11"
        assert body["parent"] == {"page_id": "4399df3c1ec8801a880ece74ae0d9f66", "type": "page_id"}
        title = body["properties"]["title"]["title"][0]["text"]["content"]
        assert title.startswith("TrendRadar 20")
        assert body["markdown_version"] == "v2"
        assert "본문 첫 줄" in body["markdown"] and "둘째 줄" in body["markdown"]

    def test_lines_kept_apart(self):
        _, calls = _run(_resp(200, {"url": "u"}))
        md = calls[0][1]["markdown"]
        assert "본문 첫 줄\n\n둘째 줄" in md

    def test_video_links_listed(self):
        report = ReportData()
        report.youtube_channels_en = [_yt("data breach", "Leak video", "abc123", 12000)]
        report.youtube_channels = [_yt("버스", "버스 영상", "kr999")]
        _, calls = _run(_resp(200, {"url": "u"}), report)
        md = calls[0][1]["markdown"]
        assert "https://youtu.be/abc123" in md
        assert "https://youtu.be/kr999" in md
        assert md.index("abc123") < md.index("kr999")

    def test_http_error_returns_none_and_hides_token(self, caplog):
        result, _ = _run(_resp(401, {"code": "unauthorized", "message": "API token is invalid."}))
        assert result is None
        assert "secret_test" not in caplog.text
        assert "401" in caplog.text

    def test_connection_error_returns_none(self):
        import aiohttp
        result, _ = _run(None, raise_exc=aiohttp.ClientError("boom"))
        assert result is None
