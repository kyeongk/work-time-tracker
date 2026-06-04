"""날짜별/월별 통계. 프로젝트별 합계, 순수/중복 시간, 자정 넘는 로그 분할 계산."""
from __future__ import annotations

import calendar
from collections import defaultdict
from datetime import date, datetime, timedelta

from models import parse_iso


def split_by_day(start: datetime, end: datetime) -> list[tuple[date, datetime, datetime]]:
    """[start, end) 구간을 자정 경계로 분할.

    예: 2026-06-02 23:30 ~ 2026-06-03 01:00
        -> (2026-06-02, 23:30, 24:00), (2026-06-03, 00:00, 01:00)
    """
    segments: list[tuple[date, datetime, datetime]] = []
    cur = start
    while cur < end:
        day = cur.date()
        next_midnight = datetime.combine(day + timedelta(days=1), datetime.min.time())
        seg_end = min(end, next_midnight)
        segments.append((day, cur, seg_end))
        cur = seg_end
    return segments


def merge_intervals(intervals: list[tuple[datetime, datetime]]) -> int:
    """겹치는 구간을 병합한 전체 길이(초). 순수 작업 시간 계산용."""
    if not intervals:
        return 0
    ordered = sorted(intervals, key=lambda x: x[0])
    total = 0.0
    cur_start, cur_end = ordered[0]
    for st, en in ordered[1:]:
        if st <= cur_end:  # 겹치거나 인접 -> 병합
            if en > cur_end:
                cur_end = en
        else:
            total += (cur_end - cur_start).total_seconds()
            cur_start, cur_end = st, en
    total += (cur_end - cur_start).total_seconds()
    return int(total)


def daily_stats(logs: list[dict], target_day: date) -> dict:
    """특정 날짜의 통계 계산.

    반환:
        perProject: {projectId: seconds}
        total: 총 측정 시간 (각 로그 길이의 단순 합)
        pure:  순수 작업 시간 (구간 병합 길이)
        overlap: 중복 측정 시간 (total - pure)
    """
    per_project: dict[str, int] = defaultdict(int)
    intervals: list[tuple[datetime, datetime]] = []
    total = 0

    for log in logs:
        try:
            start = parse_iso(log["startTime"])
            end = parse_iso(log["endTime"])
        except (ValueError, KeyError, TypeError):
            continue  # 손상된 로그는 통계에서 제외 (전체 크래시 방지)
        if end < start:
            continue
        for day, seg_start, seg_end in split_by_day(start, end):
            if day != target_day:
                continue
            secs = int((seg_end - seg_start).total_seconds())
            per_project[log["projectId"]] += secs
            intervals.append((seg_start, seg_end))
            total += secs

    pure = merge_intervals(intervals)
    overlap = total - pure
    return {
        "date": target_day,
        "perProject": dict(per_project),
        "total": total,
        "pure": pure,
        "overlap": overlap,
    }


def available_days(logs: list[dict]) -> list[date]:
    """로그가 존재하는 날짜 목록 (최신순)."""
    days: set[date] = set()
    for log in logs:
        try:
            start = parse_iso(log["startTime"])
            end = parse_iso(log["endTime"])
        except (ValueError, KeyError, TypeError):
            continue
        for day, _, _ in split_by_day(start, end):
            days.add(day)
    return sorted(days, reverse=True)


def month_days(year: int, month: int) -> list[int]:
    """해당 연/월의 날짜 번호 목록 (1..28/29/30/31)."""
    return list(range(1, calendar.monthrange(year, month)[1] + 1))


def monthly_matrix(logs: list[dict], year: int, month: int) -> dict:
    """월별 매트릭스 데이터.

    반환:
        days:          [1..N] 날짜 번호 (가로축)
        projects:      [projectId, ...] 해당 월에 기록이 있는 프로젝트 (세로축)
        cells:         {(projectId, day): seconds}
        projectTotals: {projectId: seconds}
        dayTotals:     {day: seconds}
        grandTotal:    seconds
    """
    cells: dict[tuple[str, int], int] = defaultdict(int)
    project_totals: dict[str, int] = defaultdict(int)
    day_totals: dict[int, int] = defaultdict(int)
    projects_seen: list[str] = []
    grand = 0

    for log in logs:
        try:
            start = parse_iso(log["startTime"])
            end = parse_iso(log["endTime"])
            pid = log["projectId"]
        except (ValueError, KeyError, TypeError):
            continue
        if end < start:
            continue
        for day, seg_start, seg_end in split_by_day(start, end):
            if day.year != year or day.month != month:
                continue
            secs = int((seg_end - seg_start).total_seconds())
            if pid not in projects_seen:
                projects_seen.append(pid)
            cells[(pid, day.day)] += secs
            project_totals[pid] += secs
            day_totals[day.day] += secs
            grand += secs

    return {
        "days": month_days(year, month),
        "projects": projects_seen,
        "cells": dict(cells),
        "projectTotals": dict(project_totals),
        "dayTotals": dict(day_totals),
        "grandTotal": grand,
    }


def day_project_segments(
    logs: list[dict], target_day: date, project_id: str
) -> list[tuple[datetime, datetime, int]]:
    """특정 날짜·프로젝트의 세부 측정 구간 목록.

    자정을 넘는 로그는 해당 날짜 안의 구간으로 잘라 표시한다.
    반환: [(seg_start, seg_end, seconds), ...] 시작시각 오름차순.
    """
    segments: list[tuple[datetime, datetime, int]] = []
    for log in logs:
        if log.get("projectId") != project_id:
            continue
        try:
            start = parse_iso(log["startTime"])
            end = parse_iso(log["endTime"])
        except (ValueError, KeyError, TypeError):
            continue
        if end < start:
            continue
        for day, seg_start, seg_end in split_by_day(start, end):
            if day == target_day:
                segments.append((seg_start, seg_end, int((seg_end - seg_start).total_seconds())))
    return sorted(segments, key=lambda s: s[0])


def logs_for_day_project(logs: list[dict], target_day: date, project_id: str) -> list[dict]:
    """해당 날짜에 걸치는 해당 프로젝트의 '원본 로그' 목록 (수정/삭제 대상).

    day_project_segments 와 달리 구간을 자르지 않고 로그 레코드 자체를 돌려준다.
    자정을 넘는 로그도 그 날짜에 걸치면 통째로 포함된다.
    """
    out: list[dict] = []
    for log in logs:
        if log.get("projectId") != project_id:
            continue
        try:
            start = parse_iso(log["startTime"])
            end = parse_iso(log["endTime"])
        except (ValueError, KeyError, TypeError):
            continue
        if end < start:
            continue
        for day, _, _ in split_by_day(start, end):
            if day == target_day:
                out.append(log)
                break
    return sorted(out, key=lambda l: l["startTime"])


def logs_for_month_project(
    logs: list[dict], year: int, month: int, project_id: str
) -> list[dict]:
    """해당 연/월에 걸치는 해당 프로젝트의 '원본 로그' 목록 (삭제 대상).

    구간을 자르지 않고 로그 레코드 자체를 돌려준다. 월 경계를 넘는 로그도
    그 달에 한 구간이라도 걸치면 통째로 포함된다.
    """
    out: list[dict] = []
    for log in logs:
        if log.get("projectId") != project_id:
            continue
        try:
            start = parse_iso(log["startTime"])
            end = parse_iso(log["endTime"])
        except (ValueError, KeyError, TypeError):
            continue
        if end < start:
            continue
        for day, _, _ in split_by_day(start, end):
            if day.year == year and day.month == month:
                out.append(log)
                break
    return sorted(out, key=lambda l: l["startTime"])


def project_daily_totals(logs: list[dict], project_id: str) -> dict[date, int]:
    """특정 프로젝트의 날짜별 측정 합계(초). 자정 넘는 로그는 날짜별로 분할."""
    totals: dict[date, int] = defaultdict(int)
    for log in logs:
        if log.get("projectId") != project_id:
            continue
        try:
            start = parse_iso(log["startTime"])
            end = parse_iso(log["endTime"])
        except (ValueError, KeyError, TypeError):
            continue
        if end < start:
            continue
        for day, seg_start, seg_end in split_by_day(start, end):
            totals[day] += int((seg_end - seg_start).total_seconds())
    return dict(totals)


def available_years(logs: list[dict]) -> list[int]:
    """로그가 존재하는 연도 목록 (오름차순)."""
    years = {d.year for d in available_days(logs)}
    return sorted(years)


def format_duration(seconds: int) -> str:
    """초를 'N시간 M분' 형태로 표시."""
    if seconds <= 0:
        return "0분"
    h = seconds // 3600
    m = (seconds % 3600) // 60
    parts = []
    if h:
        parts.append(f"{h}시간")
    if m:
        parts.append(f"{m}분")
    if not parts:  # 1분 미만
        return f"{seconds}초"
    return " ".join(parts)


def total_minutes(seconds: int) -> int:
    """초를 분 단위 정수로 변환 (반올림)."""
    return round(seconds / 60)


def format_minutes(seconds: int) -> str:
    """분 단위 수치 표시 (예: '200분')."""
    return f"{total_minutes(seconds)}분"


def decimal_hours(seconds: int) -> float:
    """초를 소수 시간으로 변환. 예: 8시간 30분 -> 8.5 (소수 둘째 자리 반올림)."""
    return round(seconds / 3600, 2)


def format_hours(seconds: int) -> str:
    """소수 시간 표시. 불필요한 0 제거. 예: 8.5, 3.33, 1."""
    value = decimal_hours(seconds)
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return text or "0"
