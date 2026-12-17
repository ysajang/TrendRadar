"""
일일 실행 로그 파일 위치와 보관 기간 (v2.11)

로그는 logs/trend-bot_YYYYMMDD.log 에 쓰고, LOG_KEEP_DAYS 일보다 오래된 로그는 지운다.
v2.10 까지는 실행 위치(cwd)에 로그를 만들고 지우지 않아 서버 폴더에 수백 개가 쌓였으므로,
프로젝트 루트에 남은 같은 이름의 옛 로그도 같은 기준으로 정리한다.
"""

import logging
import re
from datetime import datetime, timedelta
from pathlib import Path

import config

logger = logging.getLogger(__name__)

LOG_NAME = re.compile(r"^trend-bot_(\d{8})\.log$")


def log_path(now: datetime) -> Path:
    """오늘 로그 파일 경로 (logs/ 폴더는 없으면 만든다)"""
    config.LOG_DIR.mkdir(parents=True, exist_ok=True)
    return config.LOG_DIR / f"trend-bot_{now.strftime('%Y%m%d')}.log"


def cleanup_logs(now: datetime, keep_days: int | None = None) -> list[Path]:
    """
    파일 이름의 날짜가 keep_days 일보다 오래된 trend-bot_YYYYMMDD.log 삭제
    대상: logs/ 와 프로젝트 루트(옛 위치). 다른 이름의 파일은 건드리지 않는다.

    Returns:
        지운 파일 목록
    """
    keep = config.LOG_KEEP_DAYS if keep_days is None else keep_days
    cutoff = (now - timedelta(days=keep)).strftime("%Y%m%d")
    removed: list[Path] = []
    for folder in (config.LOG_DIR, config.BASE_DIR):
        if not folder.is_dir():
            continue
        for p in folder.iterdir():
            m = LOG_NAME.match(p.name)
            if not m or not p.is_file() or m.group(1) >= cutoff:
                continue
            try:
                p.unlink()
                removed.append(p)
            except OSError as e:
                logger.warning(f"로그 삭제 실패 {p.name}: {e}")
    if removed:
        logger.info(f"오래된 로그 {len(removed)}개 삭제 ({keep}일 보관)")
    return removed
