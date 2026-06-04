"""플로팅 바: 항상 위에 떠 있는 작은 컬러점. 호버=툴팁, 클릭=측정 토글."""
from __future__ import annotations

import hashlib
from datetime import datetime
from typing import Callable

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QHBoxLayout, QLabel, QToolTip, QWidget

from models import parse_iso
from tracker import Tracker

DOT_SIZE = 22


def color_for(project_id: str) -> QColor:
    """프로젝트 ID로 안정적인 색(매 실행 동일) 생성."""
    h = int(hashlib.md5(project_id.encode("utf-8")).hexdigest(), 16)
    hue = h % 360
    return QColor.fromHsv(hue, 115, 240)  # 파스텔: 낮은 채도, 높은 명도


def _elapsed(start_iso: str) -> str:
    secs = int((datetime.now() - parse_iso(start_iso)).total_seconds())
    if secs < 0:
        secs = 0
    return f"{secs // 3600:02d}:{(secs % 3600) // 60:02d}:{secs % 60:02d}"


class FloatingDot(QWidget):
    """프로젝트 1개를 나타내는 클릭 가능한 점."""

    def __init__(self, project_id: str, color: QColor, on_click: Callable[[str], None]):
        super().__init__()
        self.project_id = project_id
        self.color = color
        self.on_click = on_click
        self.running = False
        self.tooltip_text = ""
        self.setFixedSize(DOT_SIZE, DOT_SIZE)
        self.setCursor(Qt.PointingHandCursor)

    def set_running(self, running: bool, tooltip: str) -> None:
        if running != self.running:
            self.running = running
            self.update()
        self.tooltip_text = tooltip
        self.setToolTip(tooltip)
        # 이미 툴팁이 떠 있으면(호버 중) 텍스트를 갱신해 경과 시간이 흐르게 한다.
        if self.underMouse() and QToolTip.isVisible():
            self._show_tooltip()

    def _show_tooltip(self) -> None:
        if self.tooltip_text:
            QToolTip.showText(
                self.mapToGlobal(QPoint(self.width() // 2, self.height())),
                self.tooltip_text,
                self,
            )

    def enterEvent(self, event) -> None:
        # 포커스를 받지 않는 항상-위 창에서는 기본 툴팁이 잘 안 떠서 직접 표시.
        self._show_tooltip()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        QToolTip.hideText()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        c = QColor(self.color)
        if self.running:
            # 측정 중: 꽉 찬 점 + 흰 링
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawEllipse(2, 2, 18, 18)
            pen = QPen(QColor("white"))
            pen.setWidth(2)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(5, 5, 12, 12)
        else:
            # 대기: 작고 흐린 점
            c.setAlpha(120)
            p.setPen(Qt.NoPen)
            p.setBrush(c)
            p.drawEllipse(4, 4, 14, 14)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.on_click(self.project_id)


class FloatingBar(QWidget):
    """드래그 가능한 프레임리스 항상-위 바."""

    def __init__(
        self,
        tracker: Tracker,
        on_toggle: Callable[[str], None],
        on_moved: Callable[[int, int], None],
    ):
        super().__init__()
        self.tracker = tracker
        self.on_toggle = on_toggle
        self.on_moved = on_moved
        self._dots: dict[str, FloatingDot] = {}
        self._drag_offset = None

        # Qt.Tool 은 앱이 비활성화되면(작업표시줄/다른 앱 클릭) 자동으로 숨겨지므로 사용하지 않는다.
        # 항상 위에 떠 있고 포커스를 가져가지 않는 프레임리스 창으로 구성.
        self.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.WindowStaysOnTopHint
            | Qt.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setWindowTitle("WorkTimeTracker")
        self.setToolTip("드래그하여 이동")

        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(10, 8, 10, 8)
        self._layout.setSpacing(7)
        self._empty_label = None
        self.rebuild()

    # --- 구성 ---
    def rebuild(self) -> None:
        """프로젝트 목록 변경 시 점 다시 생성."""
        while self._layout.count():
            item = self._layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self._dots.clear()
        self._empty_label = None

        projects = self.tracker.active_projects()
        if not projects:
            self._empty_label = QLabel("프로젝트 없음")
            self._empty_label.setStyleSheet("color: white;")
            self._layout.addWidget(self._empty_label)
        else:
            for proj in projects:
                pid = proj["id"]
                dot = FloatingDot(pid, color_for(pid), self.on_toggle)
                self._dots[pid] = dot
                self._layout.addWidget(dot)
        self.adjustSize()
        self.refresh_states()

    def refresh_states(self) -> None:
        """측정 상태/툴팁 갱신 (1초 주기)."""
        for pid, dot in self._dots.items():
            running = self.tracker.is_running(pid)
            name = self.tracker.project_name(pid)
            if running:
                session = self.tracker.session_for(pid)
                elapsed = _elapsed(session["startTime"]) if session else ""
                tooltip = f"● {name} — 측정 중  {elapsed}\n클릭하면 종료"
            else:
                tooltip = f"○ {name} — 대기\n클릭하면 시작"
            dot.set_running(running, tooltip)

    # --- 위치 ---
    def restore_position(self) -> None:
        pos = self.tracker.get_floating_pos()
        if pos:
            self.move(pos[0], pos[1])
        else:
            screen = QGuiApplication.primaryScreen().availableGeometry()
            self.move(screen.right() - self.width() - 40, screen.top() + 80)

    # --- 배경 그리기 ---
    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(38, 40, 46, 200))
        p.drawRoundedRect(self.rect(), 12, 12)

    # --- 드래그 이동 ---
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_offset = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, event) -> None:
        if self._drag_offset is not None:
            self.on_moved(self.x(), self.y())
            self._drag_offset = None
