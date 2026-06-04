"""JSON 파일 로드/저장. 안전 저장(임시 파일 후 교체)과 기본 데이터 생성 담당."""
from __future__ import annotations

import json
import os
from pathlib import Path

APP_DIR_NAME = "WorkTimeTracker"
DATA_FILENAME = "worktime-data.json"
TMP_FILENAME = "worktime-data.tmp"


class StorageError(Exception):
    """저장소 관련 오류 (파일 손상, 저장 실패 등)."""


def get_data_dir() -> Path:
    """OS별 Documents 폴더 아래 데이터 디렉터리. Windows/macOS 모두 ~/Documents 사용."""
    return Path.home() / "Documents" / APP_DIR_NAME


def get_data_path() -> Path:
    return get_data_dir() / DATA_FILENAME


def default_data() -> dict:
    """초기 기본 데이터 구조."""
    return {
        "version": 1,
        "settings": {
            "trackingMode": "single",
            "autoStopOnExit": True,
            "floatingEnabled": False,
            "floatingPos": None,
        },
        "projects": [],
        "activeSessions": [],
        "logs": [],
    }


class Storage:
    """JSON 파일 단위 저장소."""

    def __init__(self, path: Path | None = None):
        self.path = path or get_data_path()

    def ensure_dir(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def load(self) -> dict:
        """파일 로드. 없으면 기본 데이터 생성, 깨졌으면 StorageError."""
        self.ensure_dir()
        if not self.path.exists():
            data = default_data()
            self.save(data)
            return data
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            raise StorageError(
                f"데이터 파일을 읽을 수 없습니다.\n파일이 손상되었을 수 있습니다.\n\n경로: {self.path}\n원인: {e}"
            ) from e
        if not isinstance(data, dict):
            raise StorageError(f"데이터 형식이 올바르지 않습니다.\n경로: {self.path}")
        return self._migrate(data)

    def _migrate(self, data: dict) -> dict:
        """누락된 키를 기본값으로 채워 하위 호환 보장."""
        base = default_data()
        for key, value in base.items():
            data.setdefault(key, value)
        for key, value in base["settings"].items():
            data["settings"].setdefault(key, value)
        return data

    def save(self, data: dict) -> None:
        """안전 저장: 임시 파일에 먼저 쓰고 fsync 후 원본으로 교체."""
        self.ensure_dir()
        tmp = self.path.parent / TMP_FILENAME
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)  # 원자적 교체
        except OSError as e:
            # 실패 시 임시 파일 정리
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
            raise StorageError(
                f"데이터 저장에 실패했습니다.\n\n경로: {self.path}\n원인: {e}"
            ) from e
