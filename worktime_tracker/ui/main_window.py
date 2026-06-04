"""메인 화면. 미니멀 생산성 스타일: hero 타이머 + 요약 카드 + 카드형 프로젝트 리스트."""
from __future__ import annotations

from datetime import date, datetime
from functools import partial
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

import stats_calc as stats
from cleanup import cleanup_logs, cutoff_date, make_backup
from models import now_iso, parse_iso
from storage import StorageError
from tracker import Tracker
from ui.floating_window import FloatingBar, color_for
from ui.help_dialog import HelpDialog
from ui.icons import icon
from ui.log_dialog import ManualLogDialog
from ui.project_dialog import ProjectDialog
from ui.settings_dialog import SettingsDialog
from ui.stats_window import ProjectStatsDialog, StatsWindow

APP_TITLE = "WorkTimeTracker"


def make_app_icon() -> QIcon:
    """assets/icon.png 이 있으면 사용, 없으면 간단한 아이콘을 그려 저장 후 사용."""
    assets = Path(__file__).resolve().parent.parent / "assets"
    icon_path = assets / "icon.png"
    if icon_path.exists():
        return QIcon(str(icon_path))

    pix = QPixmap(64, 64)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setBrush(QColor("#4c6ef5"))
    painter.setPen(Qt.NoPen)
    painter.drawEllipse(4, 4, 56, 56)
    pen = painter.pen()
    pen.setColor(QColor("white"))
    pen.setWidth(4)
    painter.setPen(pen)
    painter.drawLine(32, 32, 32, 16)  # 시침
    painter.drawLine(32, 32, 44, 38)  # 분침
    painter.end()

    try:
        assets.mkdir(parents=True, exist_ok=True)
        pix.save(str(icon_path), "PNG")
    except OSError:
        pass
    return QIcon(pix)


class MainWindow(QMainWindow):
    def __init__(self, tracker: Tracker, app):
        super().__init__()
        self.tracker = tracker
        self.app = app
        self._force_quit = False
        self.floating: FloatingBar | None = None

        # 구조 변경 감지용 시그니처
        self._proj_sig = None
        self._running_sig = None
        self._proj_rows: dict[str, dict] = {}
        self._hero_time_labels: dict[str, QLabel] = {}

        self.setWindowTitle(APP_TITLE)
        self.setWindowIcon(make_app_icon())
        self.resize(530, 720)
        self.setMinimumWidth(490)

        self._build_ui()
        self._build_tray()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(1000)

        self.refresh(force=True)
        self._sync_floating()

        if self.tracker.had_recovered_sessions():
            QMessageBox.information(
                self,
                "측정 상태 복구",
                "이전에 정상 종료되지 않은 측정이 있어 복구했습니다.\n"
                "현재 측정 중 목록에서 이어서 종료할 수 있습니다.",
            )

    # ------------------------------------------------------------------ #
    # UI 구성
    # ------------------------------------------------------------------ #
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 18, 18, 16)
        root.setSpacing(14)

        # 헤더: 제목 + 사용법
        header = QHBoxLayout()
        title = QLabel(APP_TITLE)
        title.setObjectName("title")
        header.addWidget(title)
        header.addStretch(1)
        help_btn = QPushButton("사용법")
        help_btn.setObjectName("helpBtn")
        help_btn.setIcon(icon("help", "#5b616b"))
        help_btn.setIconSize(QSize(15, 15))
        help_btn.setCursor(Qt.PointingHandCursor)
        help_btn.clicked.connect(self._on_show_help)
        header.addWidget(help_btn)
        root.addLayout(header)

        # 모드 표시
        self.lbl_mode = QLabel()
        self.lbl_mode.setObjectName("muted")
        root.addWidget(self.lbl_mode)

        # Hero 카드 (현재 측정 중)
        self.hero = QFrame()
        self.hero.setObjectName("hero")
        self.hero_layout = QVBoxLayout(self.hero)
        self.hero_layout.setContentsMargins(20, 18, 20, 18)
        self.hero_layout.setSpacing(8)
        root.addWidget(self.hero)

        # 요약 카드 (오늘)
        root.addLayout(self._build_summary_row())

        # 프로젝트 섹션 라벨
        sec = QLabel("프로젝트")
        sec.setObjectName("sectionLabel")
        root.addWidget(sec)

        # 프로젝트 목록 (스크롤)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self.projects_container = QWidget()
        self.projects_layout = QVBoxLayout(self.projects_container)
        self.projects_layout.setContentsMargins(0, 0, 0, 0)
        self.projects_layout.setSpacing(8)
        self.projects_layout.addStretch(1)
        scroll.setWidget(self.projects_container)
        root.addWidget(scroll, stretch=1)

        # 하단 액션
        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        add_btn = QPushButton("프로젝트 추가")
        add_btn.setObjectName("primary")
        add_btn.setIcon(icon("plus", "#ffffff"))
        add_btn.setIconSize(QSize(16, 16))
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.clicked.connect(self._on_add_project)
        bottom.addWidget(add_btn)
        for text, icon_name, slot in (
            ("직접 입력", "clock", self._on_manual_input),
            ("통계", "bar-chart", self._on_show_stats),
            ("설정", "settings", self._on_show_settings),
            ("정리", "archive", self._on_cleanup),
        ):
            btn = QPushButton(text)
            btn.setIcon(icon(icon_name, "#5b616b"))
            btn.setIconSize(QSize(15, 15))
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(slot)
            bottom.addWidget(btn)
        root.addLayout(bottom)

    def _build_summary_row(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(10)
        self.sum_total = self._make_summary_card("오늘 총 작업")
        self.sum_pure = self._make_summary_card("순수 작업")
        self.sum_overlap = self._make_summary_card("중복")
        for card in (self.sum_total[0], self.sum_pure[0], self.sum_overlap[0]):
            row.addWidget(card)
        return row

    def _make_summary_card(self, caption: str) -> tuple[QFrame, QLabel]:
        card = QFrame()
        card.setObjectName("summaryCard")
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(2)
        value = QLabel("0분")
        value.setObjectName("summaryValue")
        value.setAlignment(Qt.AlignCenter)
        cap = QLabel(caption)
        cap.setObjectName("summaryLabel")
        cap.setAlignment(Qt.AlignCenter)
        lay.addWidget(value)
        lay.addWidget(cap)
        return card, value

    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(make_app_icon(), self)
        self.tray.setToolTip(APP_TITLE)
        menu = QMenu()

        self.act_open = QAction("WorkTimeTracker 열기", self)
        self.act_open.triggered.connect(self._show_window)
        menu.addAction(self.act_open)

        self.act_status = QAction("측정 중 없음", self)
        self.act_status.setEnabled(False)
        menu.addAction(self.act_status)

        menu.addSeparator()
        self.act_floating = QAction("플로팅 표시", self, checkable=True)
        self.act_floating.setChecked(self.tracker.floating_enabled)
        self.act_floating.triggered.connect(self._on_toggle_floating)
        menu.addAction(self.act_floating)

        act_stop_all = QAction("모든 측정 종료", self)
        act_stop_all.triggered.connect(self._on_stop_all)
        menu.addAction(act_stop_all)

        act_quit = QAction("종료", self)
        act_quit.triggered.connect(self._on_quit)
        menu.addAction(act_quit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    # ------------------------------------------------------------------ #
    # 갱신 루프
    # ------------------------------------------------------------------ #
    def refresh(self, force: bool = False) -> None:
        self.lbl_mode.setText(
            f"측정 모드 · {'동시 측정' if self.tracker.tracking_mode == 'multi' else '단일 측정'}"
        )

        proj_sig = self._current_proj_sig()
        if force or proj_sig != self._proj_sig:
            self._rebuild_project_rows()
            if self.floating is not None:
                self.floating.rebuild()
            self._proj_sig = proj_sig

        running_sig = self._current_running_sig()
        if force or running_sig != self._running_sig:
            self._rebuild_hero()
            self._running_sig = running_sig

        self._update_times()
        self._update_summary()
        self._update_tray_status()
        if self.floating is not None and self.floating.isVisible():
            self.floating.refresh_states()

    def _current_proj_sig(self):
        return (
            self.tracker.tracking_mode,
            tuple((p["id"], p["name"]) for p in self.tracker.active_projects()),
            tuple((p["id"], p["name"]) for p in self.tracker.paused_projects()),
        )

    def _current_running_sig(self):
        return frozenset(self.tracker.running_project_ids())

    # ---- Hero (현재 측정 중) ---- #
    @staticmethod
    def _clear_layout(layout) -> None:
        """레이아웃을 위젯/중첩 레이아웃까지 재귀적으로 비운다.

        addLayout 으로 넣은 행(이름·중지 버튼 등)은 item.widget()이 None 이라
        단순 루프로는 안 지워져 이전 측정 항목이 남아 겹쳐 보인다.
        """
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
            elif item.layout():
                MainWindow._clear_layout(item.layout())

    def _rebuild_hero(self) -> None:
        self._clear_layout(self.hero_layout)
        self._hero_time_labels.clear()

        running = self.tracker.running_project_ids()
        if not running:
            empty = QLabel("측정 중인 작업이 없습니다")
            empty.setObjectName("heroEmpty")
            empty.setAlignment(Qt.AlignCenter)
            sub = QLabel("아래 프로젝트의 ‘시작’을 눌러 측정을 시작하세요.")
            sub.setObjectName("muted")
            sub.setAlignment(Qt.AlignCenter)
            self.hero_layout.addWidget(empty, alignment=Qt.AlignCenter)
            self.hero_layout.addWidget(sub, alignment=Qt.AlignCenter)
            return

        # 첫 번째 측정 = 크게 강조
        primary = running[0]
        caption = QLabel("현재 측정 중")
        caption.setObjectName("heroCaption")
        self.hero_layout.addWidget(caption)

        timer = QLabel("00:00:00")
        timer.setObjectName("heroTimer")
        self._hero_time_labels[primary] = timer
        self.hero_layout.addWidget(timer)

        name_row = QHBoxLayout()
        name_row.addWidget(self._dot(primary))
        name = QLabel(self.tracker.project_name(primary))
        name.setObjectName("heroProject")
        name_row.addWidget(name)
        name_row.addStretch(1)
        stop = QPushButton(" 중지")
        stop.setObjectName("stopBig")
        stop.setIcon(icon("stop", "#ffffff"))
        stop.setIconSize(QSize(15, 15))
        stop.setCursor(Qt.PointingHandCursor)
        stop.clicked.connect(partial(self._stop, primary))
        name_row.addWidget(stop)
        self.hero_layout.addLayout(name_row)

        # 동시 측정의 나머지는 컴팩트 행
        for pid in running[1:]:
            extra = QHBoxLayout()
            extra.addWidget(self._dot(pid))
            nm = QLabel(self.tracker.project_name(pid))
            nm.setObjectName("heroProject")
            extra.addWidget(nm)
            extra.addStretch(1)
            tl = QLabel("00:00:00")
            tl.setObjectName("rowTimer")
            self._hero_time_labels[pid] = tl
            extra.addWidget(tl)
            sbtn = QPushButton(" 중지")
            sbtn.setObjectName("statusBtn")
            sbtn.setIcon(icon("stop", "#ffffff"))
            sbtn.setIconSize(QSize(14, 14))
            sbtn.setProperty("running", True)
            sbtn.setCursor(Qt.PointingHandCursor)
            sbtn.clicked.connect(partial(self._stop, pid))
            extra.addWidget(sbtn)
            self.hero_layout.addLayout(extra)

    def _dot(self, project_id: str) -> QLabel:
        dot = QLabel()
        dot.setFixedSize(10, 10)
        dot.setStyleSheet(
            f"background: {color_for(project_id).name()}; border-radius: 5px;"
        )
        return dot

    # ---- 프로젝트 카드 리스트 ---- #
    def _rebuild_project_rows(self) -> None:
        while self.projects_layout.count() > 1:
            item = self.projects_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()
        self._proj_rows.clear()

        projects = self.tracker.active_projects()
        paused = self.tracker.paused_projects()

        row = 0  # 스트레치 앞에 순서대로 끼워넣기 위한 인덱스
        if not projects:
            empty = QLabel("프로젝트가 없습니다. ‘프로젝트 추가’로 시작하세요.")
            empty.setObjectName("muted")
            empty.setContentsMargins(4, 8, 4, 8)
            self.projects_layout.insertWidget(row, empty)
            row += 1
        else:
            for proj in projects:
                self.projects_layout.insertWidget(row, self._make_project_row(proj))
                row += 1

        # 비활성화(임시 보관)된 프로젝트 섹션
        if paused:
            header = QLabel("비활성화됨")
            header.setObjectName("sectionLabel")
            header.setContentsMargins(2, 10, 0, 0)
            self.projects_layout.insertWidget(row, header)
            row += 1
            for proj in paused:
                self.projects_layout.insertWidget(row, self._make_paused_row(proj))
                row += 1

    def _make_paused_row(self, proj: dict) -> QWidget:
        pid = proj["id"]
        card = QFrame()
        card.setObjectName("projectCard")
        card.setProperty("paused", True)
        layout = QHBoxLayout(card)
        layout.setContentsMargins(14, 10, 12, 10)
        layout.setSpacing(8)

        layout.addWidget(self._dot(pid))

        name_btn = QPushButton(proj["name"])
        name_btn.setObjectName("nameBtn")
        name_btn.setToolTip("클릭: 이 프로젝트 통계 보기")
        name_btn.setCursor(Qt.PointingHandCursor)
        name_btn.clicked.connect(partial(self._on_show_project_stats, pid))
        layout.addWidget(name_btn, stretch=1)

        resume_btn = QPushButton(" 활성화")
        resume_btn.setObjectName("resumeBtn")
        resume_btn.setIcon(icon("play", "#ffffff"))
        resume_btn.setIconSize(QSize(14, 14))
        resume_btn.setCursor(Qt.PointingHandCursor)
        resume_btn.setToolTip("다시 활성화 (목록·플로팅에 표시)")
        resume_btn.clicked.connect(partial(self._on_resume_project, pid))
        layout.addWidget(resume_btn)

        del_btn = QPushButton()
        del_btn.setObjectName("iconBtn")
        del_btn.setIcon(icon("trash", "#9aa0ab"))
        del_btn.setIconSize(QSize(16, 16))
        del_btn.setToolTip("프로젝트 삭제")
        del_btn.setCursor(Qt.PointingHandCursor)
        del_btn.clicked.connect(partial(self._on_delete_project, pid))
        layout.addWidget(del_btn)
        return card

    def _make_project_row(self, proj: dict) -> QWidget:
        pid = proj["id"]
        card = QFrame()
        card.setObjectName("projectCard")
        layout = QHBoxLayout(card)
        layout.setContentsMargins(14, 10, 12, 10)
        layout.setSpacing(8)

        layout.addWidget(self._dot(pid))

        name_btn = QPushButton(proj["name"])
        name_btn.setObjectName("nameBtn")
        name_btn.setToolTip("클릭: 이 프로젝트 통계 보기")
        name_btn.setCursor(Qt.PointingHandCursor)
        name_btn.clicked.connect(partial(self._on_show_project_stats, pid))
        layout.addWidget(name_btn, stretch=1)

        timer = QLabel("")
        timer.setObjectName("rowTimer")
        layout.addWidget(timer)

        status_btn = QPushButton()
        status_btn.setObjectName("statusBtn")
        status_btn.setFixedWidth(82)
        status_btn.setIconSize(QSize(14, 14))
        status_btn.setCursor(Qt.PointingHandCursor)
        status_btn.setToolTip("클릭: 측정 시작/종료")
        status_btn.clicked.connect(partial(self._toggle, pid))
        layout.addWidget(status_btn)

        edit_btn = QPushButton()
        edit_btn.setObjectName("iconBtn")
        edit_btn.setIcon(icon("edit", "#9aa0ab"))
        edit_btn.setIconSize(QSize(16, 16))
        edit_btn.setToolTip("프로젝트 이름 수정")
        edit_btn.setCursor(Qt.PointingHandCursor)
        edit_btn.clicked.connect(partial(self._on_edit_project, pid))
        layout.addWidget(edit_btn)

        pause_btn = QPushButton()
        pause_btn.setObjectName("iconBtn")
        pause_btn.setIcon(icon("archive", "#9aa0ab"))
        pause_btn.setIconSize(QSize(16, 16))
        pause_btn.setToolTip("비활성화 (목록·플로팅에서 숨김, 나중에 다시 활성화 가능)")
        pause_btn.setCursor(Qt.PointingHandCursor)
        pause_btn.clicked.connect(partial(self._on_pause_project, pid))
        layout.addWidget(pause_btn)

        del_btn = QPushButton()
        del_btn.setObjectName("iconBtn")
        del_btn.setIcon(icon("trash", "#9aa0ab"))
        del_btn.setIconSize(QSize(16, 16))
        del_btn.setToolTip("프로젝트 삭제")
        del_btn.setCursor(Qt.PointingHandCursor)
        del_btn.clicked.connect(partial(self._on_delete_project, pid))
        layout.addWidget(del_btn)

        self._proj_rows[pid] = {"status_btn": status_btn, "timer": timer}
        self._apply_status_button(pid)
        return card

    @staticmethod
    def _repolish(w: QWidget) -> None:
        w.style().unpolish(w)
        w.style().polish(w)

    def _apply_status_button(self, pid: str) -> None:
        refs = self._proj_rows.get(pid)
        if not refs:
            return
        running = self.tracker.is_running(pid)
        btn = refs["status_btn"]
        btn.setText(" 중지" if running else " 시작")
        btn.setIcon(icon("stop" if running else "play", "#ffffff"))
        btn.setProperty("running", running)
        self._repolish(btn)
        if not running:
            refs["timer"].setText("")

    def _update_times(self) -> None:
        # hero 타이머
        for pid, lbl in self._hero_time_labels.items():
            session = self.tracker.session_for(pid)
            if session:
                lbl.setText(self._elapsed(session["startTime"]))
        # 목록 행 상태/타이머
        for pid, refs in self._proj_rows.items():
            running = self.tracker.is_running(pid)
            self._apply_status_button(pid)
            if running:
                session = self.tracker.session_for(pid)
                if session:
                    refs["timer"].setText(self._elapsed(session["startTime"]))

    def _update_summary(self) -> None:
        """오늘 총/순수/중복. 진행 중 세션은 현재 시각까지 포함해 실시간 반영."""
        today = date.today()
        end = now_iso()
        pseudo = [
            {
                "projectId": s["projectId"],
                "startTime": s["startTime"],
                "endTime": end,
                "durationSeconds": 0,
            }
            for s in self.tracker.data["activeSessions"]
        ]
        result = stats.daily_stats(self.tracker.data["logs"] + pseudo, today)
        self.sum_total[1].setText(stats.format_duration(result["total"]))
        self.sum_pure[1].setText(stats.format_duration(result["pure"]))
        self.sum_overlap[1].setText(stats.format_duration(result["overlap"]))

    @staticmethod
    def _elapsed(start_iso: str) -> str:
        secs = int((datetime.now() - parse_iso(start_iso)).total_seconds())
        if secs < 0:
            secs = 0
        return f"{secs // 3600:02d}:{(secs % 3600) // 60:02d}:{secs % 60:02d}"

    def _update_tray_status(self) -> None:
        running = self.tracker.running_project_ids()
        if not running:
            self.act_status.setText("측정 중 없음")
            self.setWindowTitle(APP_TITLE)
            self.tray.setToolTip(f"{APP_TITLE} (측정 없음)")
            return

        names = [self.tracker.project_name(pid) for pid in running]
        self.act_status.setText(f"측정 중: {', '.join(names)}")
        if len(names) == 1:
            self.setWindowTitle(f"● {names[0]} 측정 중 — {APP_TITLE}")
        else:
            self.setWindowTitle(f"● {names[0]} 외 {len(names) - 1}개 측정 중 — {APP_TITLE}")

        lines = [APP_TITLE, "측정 중:"]
        for pid in running:
            session = self.tracker.session_for(pid)
            elapsed = self._elapsed(session["startTime"]) if session else ""
            lines.append(f"  • {self.tracker.project_name(pid)}  {elapsed}")
        self.tray.setToolTip("\n".join(lines))

    # ------------------------------------------------------------------ #
    # 액션
    # ------------------------------------------------------------------ #
    def _toggle(self, pid: str) -> None:
        self._guard(lambda: self.tracker.toggle_project(pid))

    def _stop(self, pid: str) -> None:
        self._guard(lambda: self.tracker.stop_project(pid))

    def _on_stop_all(self) -> None:
        self._guard(self.tracker.stop_all)

    def _on_add_project(self) -> None:
        dlg = ProjectDialog(self, title="프로젝트 추가")
        if dlg.exec():
            self._guard(lambda: self.tracker.add_project(dlg.get_name()))

    def _on_edit_project(self, pid: str) -> None:
        proj = self.tracker.get_project(pid)
        if not proj:
            return
        dlg = ProjectDialog(self, name=proj["name"], title="프로젝트 수정")
        if dlg.exec():
            self._guard(lambda: self.tracker.rename_project(pid, dlg.get_name()))

    def _on_delete_project(self, pid: str) -> None:
        proj = self.tracker.get_project(pid)
        if not proj:
            return
        reply = QMessageBox.question(
            self,
            "프로젝트 삭제",
            f"'{proj['name']}' 프로젝트를 목록에서 제거합니다.\n"
            "과거 작업 기록은 보존됩니다. 계속하시겠습니까?",
        )
        if reply == QMessageBox.Yes:
            self._guard(lambda: self.tracker.deactivate_project(pid))

    def _on_pause_project(self, pid: str) -> None:
        proj = self.tracker.get_project(pid)
        if not proj:
            return
        # 측정 중이면 비활성화 시 측정이 종료됨을 먼저 확인
        if self.tracker.is_running(pid):
            reply = QMessageBox.question(
                self,
                "프로젝트 비활성화",
                f"'{proj['name']}' 은 측정 중입니다.\n"
                "비활성화하면 현재 측정이 종료되어 기록에 저장됩니다.\n계속하시겠습니까?",
            )
            if reply != QMessageBox.Yes:
                return
        self._guard(lambda: self.tracker.pause_project(pid))

    def _on_resume_project(self, pid: str) -> None:
        self._guard(lambda: self.tracker.resume_project(pid))

    def _on_manual_input(self) -> None:
        if not self.tracker.active_projects():
            QMessageBox.information(self, "안내", "먼저 프로젝트를 추가하세요.")
            return
        dlg = ManualLogDialog(self.tracker, self)
        if dlg.exec():
            pid, start, end = dlg.get_values()
            self._guard(lambda: self.tracker.add_manual_log(pid, start, end))

    def _on_show_project_stats(self, pid: str) -> None:
        ProjectStatsDialog(self.tracker, pid, self).exec()
        self.refresh()

    def _on_show_help(self) -> None:
        HelpDialog(self.tracker, self).exec()

    def _on_show_stats(self) -> None:
        StatsWindow(self.tracker, self).exec()

    def _on_show_settings(self) -> None:
        if SettingsDialog(self.tracker, self).exec():
            self.refresh(force=True)
            self._sync_floating()

    def _on_cleanup(self) -> None:
        cutoff = cutoff_date(date.today())
        reply = QMessageBox.question(
            self,
            "데이터 정리",
            f"{cutoff.isoformat()} 이전 작업 기록이 삭제됩니다.\n"
            "삭제 전 백업 파일을 생성한 뒤 진행합니다.\n계속하시겠습니까?",
        )
        if reply != QMessageBox.Yes:
            return
        try:
            backup = make_backup(self.tracker.storage)
            removed = cleanup_logs(self.tracker.data, date.today())
            self.tracker.save()
        except (StorageError, OSError) as e:
            QMessageBox.critical(self, "오류", f"데이터 정리에 실패했습니다.\n\n{e}")
            return
        self.refresh(force=True)
        QMessageBox.information(
            self, "완료", f"{removed}건의 기록을 삭제했습니다.\n백업: {backup.name}"
        )

    def _guard(self, fn) -> None:
        try:
            fn()
        except StorageError as e:
            QMessageBox.critical(self, "저장 오류", str(e))
        self.refresh()

    # ------------------------------------------------------------------ #
    # 플로팅 바
    # ------------------------------------------------------------------ #
    def _sync_floating(self) -> None:
        if self.tracker.floating_enabled:
            self._show_floating()
        else:
            self._hide_floating()
        self.act_floating.setChecked(self.tracker.floating_enabled)

    def _show_floating(self) -> None:
        if self.floating is None:
            self.floating = FloatingBar(
                self.tracker, self._floating_toggle, self._floating_moved
            )
            self.floating.restore_position()
        self.floating.show()
        self.floating.raise_()

    def _hide_floating(self) -> None:
        if self.floating is not None:
            self.floating.close()
            self.floating = None

    def _floating_toggle(self, pid: str) -> None:
        self._toggle(pid)
        if self.floating is not None:
            self.floating.refresh_states()

    def _floating_moved(self, x: int, y: int) -> None:
        self.tracker.set_floating_pos(x, y)

    def _on_toggle_floating(self, checked: bool) -> None:
        self.tracker.set_floating_enabled(checked)
        self._sync_floating()

    # ------------------------------------------------------------------ #
    # 트레이 / 종료 처리
    # ------------------------------------------------------------------ #
    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.Trigger:
            self._show_window()

    def _show_window(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def activate_from_other_instance(self) -> None:
        """중복 실행된 두 번째 인스턴스가 보낸 신호 → 기존 창을 앞으로 가져온다."""
        # 트레이로 숨겨져 있거나 최소화돼 있어도 정상 표시되도록 _show_window 재사용
        self._show_window()

    def closeEvent(self, event) -> None:
        if self._force_quit or not self.tray.isVisible():
            self.tracker.shutdown()
            event.accept()
            return
        event.ignore()
        self.hide()

    def _on_quit(self) -> None:
        self._force_quit = True
        self.tracker.shutdown()
        self._hide_floating()
        self.tray.hide()
        self.app.quit()
