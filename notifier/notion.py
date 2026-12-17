"""
노션 리포트 저장 (v2.10)

텔레그램과 같은 본문을 노션 페이지 1개로 남긴다 (Claude가 노션 커넥터로 읽는 용도).
지정한 부모 페이지 아래에 "TrendRadar YYYY-MM-DD HH:MM" 하위 페이지를 만들고,
YouTube 영상 링크를 본문 끝에 붙인다.

- 공식 API: POST https://api.notion.com/v1/pages (Notion-Version 2026-03-11, markdown 필드)
  https://developers.notion.com/reference/post-page
- 토큰은 .env 의 NOTION_TOKEN (Internal connection). 로그에 찍지 않는다
- 실패해도 예외를 던지지 않음 (텔레그램 발송과 무관)
"""

import asyncio
import json
import logging
from datetime import datetime, timezone, timedelta

import aiohttp

import config
from analyzer.report_builder import ReportData

logger = logging.getLogger(__name__)

KST = timezone(timedelta(hours=9))
PAGES_URL = "https://api.notion.com/v1/pages"
NOTION_VERSION = "2026-03-11"
REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=30)


def _video_lines(entries: list[dict], label: str) -> list[str]:
    lines: list[str] = []
    for entry in entries or []:
        for ch in entry.get("channels") or []:
            vid = ch.get("video_id")
            if not vid:
                continue
            views = ch.get("view_count")
            views_str = f" (조회 {views})" if views is not None else ""
            lines.append(
                f"- [{entry.get('keyword', '')}] {ch.get('channel_title', '')} · "
                f"{ch.get('video_title', '')}{views_str} https://youtu.be/{vid}"
            )
    return [f"## {label} 영상 링크", *lines] if lines else []


def _build_markdown(report: ReportData, text: str) -> str:
    """텔레그램 본문은 줄마다 문단으로 (한 줄 바꿈은 노션에서 붙어 버림) + 영상 링크"""
    parts = [ln for ln in text.splitlines() if ln.strip()]
    parts += _video_lines(report.youtube_channels_en, "YouTube 영어")
    parts += _video_lines(report.youtube_channels, "YouTube 한국어")
    return "\n\n".join(parts)


async def save_report(report: ReportData, text: str) -> str | None:
    """
    노션에 리포트 페이지 생성

    Returns:
        새 페이지 URL / 설정 없음·실패 시 None
    """
    if not config.NOTION_TOKEN or not config.NOTION_PARENT_PAGE_ID:
        logger.info("NOTION_TOKEN 또는 NOTION_PARENT_PAGE_ID 없음 → 노션 저장 생략")
        return None

    title = f"TrendRadar {datetime.now(KST).strftime('%Y-%m-%d %H:%M')}"
    body = {
        "parent": {"page_id": config.NOTION_PARENT_PAGE_ID, "type": "page_id"},
        "properties": {"title": {"title": [{"type": "text", "text": {"content": title}}]}},
        "markdown": _build_markdown(report, text),
        "markdown_version": "v2",
    }
    headers = {
        "Authorization": f"Bearer {config.NOTION_TOKEN}",
        "Notion-Version": NOTION_VERSION,
        "Content-Type": "application/json",
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(PAGES_URL, json=body, headers=headers, timeout=REQUEST_TIMEOUT) as resp:
                try:
                    data = await resp.json()
                except (aiohttp.ContentTypeError, json.JSONDecodeError):
                    data = {}
                if resp.status != 200:
                    logger.warning(
                        f"노션 저장 실패 HTTP {resp.status} "
                        f"{(data or {}).get('code', '')}: {(data or {}).get('message', '')}"
                    )
                    return None
                url = (data or {}).get("url")
                logger.info(f"노션 저장 완료: {url}")
                return url
    except (aiohttp.ClientError, asyncio.TimeoutError) as e:
        logger.warning(f"노션 저장 연결 실패: {type(e).__name__}")
        return None
