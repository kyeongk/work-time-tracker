"""데이터 정리. 전월 1일 이전 logs 삭제, 정리 전 백업 생성."""
from __future__ import annotations

import shutil
from datetime import date, datetime
from pathlib import Path

from models import parse_iso
from storage import Storage


def cutoff_date(today: date) -> date:
    """기준 날짜 = 전월 1일.

    예: 2026-06 -> 2026-05-01,  2026-01 -> 2025-12-01
    """
    year, month = today.year, today.month - 1
    if month < 1:
        month = 12
        year -= 1
    return date(year, month, 1)


def backup_filename(now: datetime) -> str:
    """예: worktime-data.backup-20260602-153000.json"""
    return f"worktime-data.backup-{now.strftime('%Y%m%d-%H%M%S')}.json"


def make_backup(storage: Storage, now: datetime | None = None) -> Path:
    """현재 데이터 파일을 백업 파일로 복사하고 경로 반환."""
    now = now or datetime.now()
    backup_path = storage.path.parent / backup_filename(now)
    storage.ensure_dir()
    shutil.copy2(storage.path, backup_path)
    return backup_path


def cleanup_logs(data: dict, today: date | None = None) -> int:
    """전월 1일 이전 logs 삭제. projects/settings/activeSessions는 유지.

    반환: 삭제된 로그 개수.
    """
    today = today or date.today()
    cutoff = cutoff_date(today)
    cutoff_dt = datetime.combine(cutoff, datetime.min.time())

    kept: list[dict] = []
    removed = 0
    for log in data["logs"]:
        try:
            start = parse_iso(log["startTime"])
        except (ValueError, KeyError, TypeError):
            kept.append(log)  # 평가 불가한 로그는 보존 (안전)
            continue
        if start >= cutoff_dt:
            kept.append(log)
        else:
            removed += 1
    data["logs"] = kept
    return removed
