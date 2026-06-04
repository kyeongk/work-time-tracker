"""작업 시간 직접 입력 / 수정 다이얼로그."""
from __future__ import annotations

from datetime import date
from typing import Optional

from PySide6.QtCore import QDateTime, Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from models import parse_iso
from tracker import Tracker

# QDateTime <-> 저장 ISO 포맷 (초 단위)
_QT_FMT = "yyyy-MM-ddTHH:mm:ss"


class ManualLogDialog(QDialog):
    """프로젝트/시작/종료를 입력받아 (project_id, start_iso, end_iso) 를 돌려준다.

    log 를 주면 수정 모드, default_* 를 주면 추가 모드의 기본값으로 사용.
    """

    def __init__(
        self,
        tracker: Tracker,
        parent=None,
        log: Optional[dict] = None,
        default_project_id: Optional[str] = None,
        default_day: Optional[date] = None,
    ):
        super().__init__(parent)
        self.tracker = tracker
        self.log = log
        editing = log is not None
        self.setWindowTitle("작업 시간 수정" if editing else "작업 직접 입력")
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        # 프로젝트 선택. 활성 프로젝트 + (대상이 비활성화/삭제된 프로젝트여도
        # 수정·추가 대상이면 그 프로젝트를 포함해야 엉뚱한 곳에 저장되지 않음)
        self.project_combo = QComboBox()
        projects = list(self.tracker.active_projects())
        ids = {p["id"] for p in projects}
        target_pid = log["projectId"] if editing else default_project_id
        if target_pid and target_pid not in ids:
            p = self.tracker.get_project(target_pid)
            if p:
                projects.append(p)
        for p in projects:
            self.project_combo.addItem(p["name"], p["id"])
        form.addRow("프로젝트", self.project_combo)

        self.start_edit = self._make_datetime_edit()
        self.end_edit = self._make_datetime_edit()
        form.addRow("시작", self.start_edit)
        form.addRow("종료", self.end_edit)
        layout.addLayout(form)

        hint = QLabel("자정을 넘는 작업은 종료 날짜를 다음 날로 지정하세요.")
        hint.setStyleSheet("color: #888;")
        layout.addWidget(hint)

        # 기본값
        if editing:
            self._set_combo(self.project_combo, log["projectId"])
            self.start_edit.setDateTime(QDateTime.fromString(log["startTime"], _QT_FMT))
            self.end_edit.setDateTime(QDateTime.fromString(log["endTime"], _QT_FMT))
        else:
            if default_project_id:
                self._set_combo(self.project_combo, default_project_id)
            if default_day:
                base = QDateTime(default_day.year, default_day.month, default_day.day, 9, 0, 0)
            else:
                now = QDateTime.currentDateTime()
                base = now.addSecs(-3600)
                base.setTime(base.time())  # 그대로
            self.start_edit.setDateTime(base)
            self.end_edit.setDateTime(base.addSecs(3600))

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        ok = QPushButton("확인")
        cancel = QPushButton("취소")
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(ok)
        buttons.addWidget(cancel)
        layout.addLayout(buttons)

    @staticmethod
    def _make_datetime_edit() -> QDateTimeEdit:
        edit = QDateTimeEdit()
        edit.setCalendarPopup(True)
        edit.setDisplayFormat("yyyy-MM-dd HH:mm")
        edit.setMinimumWidth(170)
        return edit

    @staticmethod
    def _set_combo(combo: QComboBox, value) -> None:
        idx = combo.findData(value)
        if idx >= 0:
            combo.setCurrentIndex(idx)

    def start_iso(self) -> str:
        return self.start_edit.dateTime().toString(_QT_FMT)

    def end_iso(self) -> str:
        return self.end_edit.dateTime().toString(_QT_FMT)

    def get_values(self) -> tuple[str, str, str]:
        return self.project_combo.currentData(), self.start_iso(), self.end_iso()

    def accept(self) -> None:  # noqa: D102
        if self.project_combo.currentData() is None:
            QMessageBox.warning(self, "확인", "프로젝트를 먼저 추가/선택하세요.")
            return
        start, end = self.start_iso(), self.end_iso()
        if parse_iso(end) <= parse_iso(start):
            QMessageBox.warning(self, "확인", "종료 시각이 시작 시각보다 뒤여야 합니다.")
            return
        super().accept()
