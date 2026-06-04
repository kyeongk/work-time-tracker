"""데이터 모델 정의: Project, ActiveSession, WorkLog."""
from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime

# 시간은 ISO 형식 문자열로 저장 (예: 2026-06-02T09:30:00)
ISO_FMT = "%Y-%m-%dT%H:%M:%S"


def now_iso() -> str:
    """현재 시각을 ISO 문자열로 반환."""
    return datetime.now().strftime(ISO_FMT)


def parse_iso(value: str) -> datetime:
    """ISO 문자열을 datetime으로 파싱.

    표준 포맷(초 단위)을 우선 시도하고, 수기 편집 등으로 마이크로초/오프셋이
    섞인 경우에도 datetime.fromisoformat 으로 최대한 받아들인다. 타임존이
    포함되면 naive(로컬)로 떨어뜨려 다른 시각과 일관되게 비교한다.
    """
    try:
        return datetime.strptime(value, ISO_FMT)
    except ValueError:
        dt = datetime.fromisoformat(value)  # 실패하면 ValueError 그대로 전파
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        return dt


def new_id(prefix: str) -> str:
    """uuid 기반 고유 ID 생성 (예: p_3f9a..., s_..., l_...)."""
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


@dataclass
class Project:
    """프로젝트.

    - isActive=False : 삭제(영구 숨김, 로그만 보존, 복구 UI 없음)
    - isPaused=True  : 비활성화(임시 보관). 목록·플로팅·측정에서 빠지지만
                       '활성화'로 언제든 되돌릴 수 있다.
    """

    id: str
    name: str
    isActive: bool = True
    isPaused: bool = False
    createdAt: str = field(default_factory=now_iso)
    updatedAt: str = field(default_factory=now_iso)

    @classmethod
    def create(cls, name: str) -> "Project":
        ts = now_iso()
        return cls(id=new_id("p"), name=name, isActive=True, createdAt=ts, updatedAt=ts)

    @classmethod
    def from_dict(cls, d: dict) -> "Project":
        return cls(
            id=d["id"],
            name=d["name"],
            isActive=d.get("isActive", True),
            isPaused=d.get("isPaused", False),
            createdAt=d.get("createdAt", now_iso()),
            updatedAt=d.get("updatedAt", now_iso()),
        )

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ActiveSession:
    """현재 측정 중인 작업 상태."""

    sessionId: str
    projectId: str
    startTime: str

    @classmethod
    def create(cls, project_id: str) -> "ActiveSession":
        return cls(sessionId=new_id("s"), projectId=project_id, startTime=now_iso())

    @classmethod
    def from_dict(cls, d: dict) -> "ActiveSession":
        return cls(sessionId=d["sessionId"], projectId=d["projectId"], startTime=d["startTime"])

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class WorkLog:
    """완료된 작업 기록. 프로젝트명은 저장하지 않고 projectId만 참조한다."""

    id: str
    projectId: str
    startTime: str
    endTime: str
    durationSeconds: int
    createdAt: str

    @classmethod
    def create(cls, project_id: str, start: str, end: str) -> "WorkLog":
        dur = int((parse_iso(end) - parse_iso(start)).total_seconds())
        if dur < 0:
            dur = 0
        return cls(
            id=new_id("l"),
            projectId=project_id,
            startTime=start,
            endTime=end,
            durationSeconds=dur,
            createdAt=now_iso(),
        )

    @classmethod
    def from_dict(cls, d: dict) -> "WorkLog":
        return cls(
            id=d["id"],
            projectId=d["projectId"],
            startTime=d["startTime"],
            endTime=d["endTime"],
            durationSeconds=d["durationSeconds"],
            createdAt=d.get("createdAt", now_iso()),
        )

    def to_dict(self) -> dict:
        return asdict(self)
