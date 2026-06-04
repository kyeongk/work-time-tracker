"""작업 시간 측정 핵심 로직. 프로젝트 관리, 시작/종료, 단일/동시 모드, 세션·로그 관리."""
from __future__ import annotations

from typing import Optional

from models import ActiveSession, Project, WorkLog, now_iso, parse_iso
from storage import Storage


class Tracker:
    """비즈니스 로직 핵심. UI와 분리되어 데이터 dict를 직접 다룬다."""

    def __init__(self, storage: Storage):
        self.storage = storage
        self.data = storage.load()
        self._shutdown_done = False

    # ------------------------------------------------------------------ #
    # 영속화
    # ------------------------------------------------------------------ #
    def save(self) -> None:
        """현재 상태를 파일에 즉시 저장 (강제 종료 대비)."""
        self.storage.save(self.data)

    def had_recovered_sessions(self) -> bool:
        """앱 시작 시 비정상 종료로 남은 activeSessions가 있었는지."""
        return len(self.data.get("activeSessions", [])) > 0

    # ------------------------------------------------------------------ #
    # 설정
    # ------------------------------------------------------------------ #
    @property
    def tracking_mode(self) -> str:
        return self.data["settings"].get("trackingMode", "single")

    def set_tracking_mode(self, mode: str) -> list[str]:
        """측정 모드 변경. 동시→단일로 '진입'할 때 돌던 세션을 모두 종료한다.

        반환: 이번 전환으로 종료된 프로젝트명 목록 (없으면 빈 리스트).
        """
        assert mode in ("single", "multi")
        prev = self.tracking_mode
        stopped: list[str] = []
        if mode == "single" and prev != "single" and self.data["activeSessions"]:
            stopped = [self.project_name(pid) for pid in self.running_project_ids()]
            self._stop_all(save=False)  # 현재 시각으로 logs에 저장
        self.data["settings"]["trackingMode"] = mode
        self.save()
        return stopped

    @property
    def auto_stop_on_exit(self) -> bool:
        return self.data["settings"].get("autoStopOnExit", True)

    def set_auto_stop_on_exit(self, value: bool) -> None:
        self.data["settings"]["autoStopOnExit"] = bool(value)
        self.save()

    @property
    def floating_enabled(self) -> bool:
        return self.data["settings"].get("floatingEnabled", False)

    def set_floating_enabled(self, value: bool) -> None:
        self.data["settings"]["floatingEnabled"] = bool(value)
        self.save()

    def get_floating_pos(self) -> Optional[tuple[int, int]]:
        pos = self.data["settings"].get("floatingPos")
        if isinstance(pos, (list, tuple)) and len(pos) == 2:
            return int(pos[0]), int(pos[1])
        return None

    def set_floating_pos(self, x: int, y: int) -> None:
        self.data["settings"]["floatingPos"] = [int(x), int(y)]
        self.save()

    # ------------------------------------------------------------------ #
    # 프로젝트 관리
    # ------------------------------------------------------------------ #
    def active_projects(self) -> list[dict]:
        """측정 가능한 프로젝트(삭제·비활성화 제외)만 반환. 목록/플로팅에 노출."""
        return [
            p
            for p in self.data["projects"]
            if p.get("isActive", True) and not p.get("isPaused", False)
        ]

    def paused_projects(self) -> list[dict]:
        """비활성화(임시 보관)된 프로젝트. 삭제된 것은 제외."""
        return [
            p
            for p in self.data["projects"]
            if p.get("isActive", True) and p.get("isPaused", False)
        ]

    def pause_project(self, project_id: str) -> None:
        """프로젝트를 비활성화(임시 보관). 측정 중이면 먼저 종료해 기록을 남긴다."""
        p = self.get_project(project_id)
        if not p:
            return
        if self.is_running(project_id):
            self.stop_project(project_id, save=False)
        p["isPaused"] = True
        p["updatedAt"] = now_iso()
        self.save()

    def resume_project(self, project_id: str) -> None:
        """비활성화된 프로젝트를 다시 활성화."""
        p = self.get_project(project_id)
        if not p:
            return
        p["isPaused"] = False
        p["updatedAt"] = now_iso()
        self.save()

    def get_project(self, project_id: str) -> Optional[dict]:
        for p in self.data["projects"]:
            if p["id"] == project_id:
                return p
        return None

    def project_name(self, project_id: str) -> str:
        """과거 로그도 항상 현재 프로젝트명으로 보이도록 ID로 이름 조회."""
        p = self.get_project(project_id)
        return p["name"] if p else "(삭제된 프로젝트)"

    def add_project(self, name: str) -> dict:
        proj = Project.create(name).to_dict()
        self.data["projects"].append(proj)
        self.save()
        return proj

    def rename_project(self, project_id: str, name: str) -> None:
        p = self.get_project(project_id)
        if p:
            p["name"] = name
            p["updatedAt"] = now_iso()
            self.save()

    def deactivate_project(self, project_id: str) -> None:
        """실제 삭제 대신 isActive=False. 측정 중이면 먼저 종료."""
        p = self.get_project(project_id)
        if not p:
            return
        if self.is_running(project_id):
            self.stop_project(project_id, save=False)
        p["isActive"] = False
        p["updatedAt"] = now_iso()
        self.save()

    # ------------------------------------------------------------------ #
    # 세션 (현재 측정 상태)
    # ------------------------------------------------------------------ #
    def is_running(self, project_id: str) -> bool:
        return any(s["projectId"] == project_id for s in self.data["activeSessions"])

    def session_for(self, project_id: str) -> Optional[dict]:
        for s in self.data["activeSessions"]:
            if s["projectId"] == project_id:
                return s
        return None

    def running_project_ids(self) -> list[str]:
        return [s["projectId"] for s in self.data["activeSessions"]]

    def start_project(self, project_id: str) -> None:
        """측정 시작. 단일 모드면 기존 측정을 모두 종료 후 시작."""
        if self.is_running(project_id):
            return
        if self.tracking_mode == "single":
            self._stop_all(save=False)
        session = ActiveSession.create(project_id).to_dict()
        self.data["activeSessions"].append(session)
        self.save()  # 시작 즉시 저장

    def stop_project(self, project_id: str, save: bool = True) -> None:
        """해당 프로젝트 측정 종료. activeSessions에서 제거하고 logs에 기록."""
        session = self.session_for(project_id)
        if not session:
            return
        self._close_session(session, now_iso())
        self.data["activeSessions"] = [
            s for s in self.data["activeSessions"] if s["sessionId"] != session["sessionId"]
        ]
        if save:
            self.save()

    def toggle_project(self, project_id: str) -> None:
        """버튼 클릭 동작: 측정 중이면 종료, 아니면 시작."""
        if self.is_running(project_id):
            self.stop_project(project_id)
        else:
            self.start_project(project_id)

    def stop_all(self) -> None:
        self._stop_all(save=True)

    def _stop_all(self, save: bool = True) -> None:
        end = now_iso()
        for session in list(self.data["activeSessions"]):
            self._close_session(session, end)
        self.data["activeSessions"] = []
        if save:
            self.save()

    def _close_session(self, session: dict, end_iso: str) -> None:
        """세션을 종료 시각으로 닫아 WorkLog 생성."""
        log = WorkLog.create(session["projectId"], session["startTime"], end_iso).to_dict()
        self.data["logs"].append(log)

    # ------------------------------------------------------------------ #
    # 수동 로그 (직접 입력 / 수정 / 삭제)
    # ------------------------------------------------------------------ #
    @staticmethod
    def _duration(start_iso: str, end_iso: str) -> int:
        return max(0, int((parse_iso(end_iso) - parse_iso(start_iso)).total_seconds()))

    def add_manual_log(self, project_id: str, start_iso: str, end_iso: str) -> dict:
        """집/외부 작업 등 측정하지 못한 시간을 직접 입력해 로그로 추가."""
        log = WorkLog.create(project_id, start_iso, end_iso).to_dict()
        self.data["logs"].append(log)
        self.save()
        return log

    def update_log(self, log_id: str, project_id: str, start_iso: str, end_iso: str) -> None:
        """기존 로그의 프로젝트/시작/종료를 수정하고 durationSeconds 재계산."""
        for log in self.data["logs"]:
            if log["id"] == log_id:
                log["projectId"] = project_id
                log["startTime"] = start_iso
                log["endTime"] = end_iso
                log["durationSeconds"] = self._duration(start_iso, end_iso)
                self.save()
                return

    def delete_log(self, log_id: str) -> None:
        before = len(self.data["logs"])
        self.data["logs"] = [l for l in self.data["logs"] if l["id"] != log_id]
        if len(self.data["logs"]) != before:
            self.save()

    def delete_logs(self, log_ids) -> int:
        """주어진 ID들의 로그를 한 번에 삭제. 삭제된 건수 반환."""
        ids = set(log_ids)
        if not ids:
            return 0
        before = len(self.data["logs"])
        self.data["logs"] = [l for l in self.data["logs"] if l.get("id") not in ids]
        removed = before - len(self.data["logs"])
        if removed:
            self.save()
        return removed

    def project_log_count(self, project_id: str) -> int:
        """해당 프로젝트의 완료 로그 개수."""
        return sum(1 for l in self.data["logs"] if l.get("projectId") == project_id)

    def delete_logs_for_project(self, project_id: str) -> int:
        """해당 프로젝트의 모든 작업 기록(완료 로그)을 삭제. 삭제된 건수 반환.

        진행 중 세션(activeSessions)은 건드리지 않는다.
        """
        before = len(self.data["logs"])
        self.data["logs"] = [
            l for l in self.data["logs"] if l.get("projectId") != project_id
        ]
        removed = before - len(self.data["logs"])
        if removed:
            self.save()
        return removed

    # ------------------------------------------------------------------ #
    # 종료 처리
    # ------------------------------------------------------------------ #
    def shutdown(self) -> None:
        """프로그램 종료 시 호출. 설정에 따라 진행 중 작업을 현재 시각으로 자동 종료.

        여러 종료 경로(트레이 종료 / closeEvent / aboutToQuit)에서 중복 호출될 수
        있으므로 한 번만 실제 동작하도록 guard 한다.
        """
        if self._shutdown_done:
            return
        self._shutdown_done = True
        try:
            if self.auto_stop_on_exit:
                self._stop_all(save=True)
            else:
                self.save()
        except Exception:
            # 종료 시 예외가 새어나가지 않도록 안전 처리
            pass
