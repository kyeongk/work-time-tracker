"""통계 화면: 일별 통계 + 월별 매트릭스(셀 클릭 시 세부 측정 구간)."""
from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

import stats_calc as stats
from cleanup import make_backup
from storage import StorageError
from tracker import Tracker
from ui.log_dialog import ManualLogDialog


def _confirm_delete(parent, title: str, message: str) -> tuple[bool, bool]:
    """삭제 확인 + 백업 여부 선택 다이얼로그. 반환: (진행할지, 백업할지)."""
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Question)
    box.setWindowTitle(title)
    box.setText(message)
    box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
    box.setDefaultButton(QMessageBox.No)
    backup_cb = QCheckBox("삭제 전 백업 파일 만들기")
    backup_cb.setChecked(True)
    box.setCheckBox(backup_cb)
    confirmed = box.exec() == QMessageBox.Yes
    return confirmed, backup_cb.isChecked()


class StatsWindow(QDialog):
    def __init__(self, tracker: Tracker, parent=None):
        super().__init__(parent)
        self.tracker = tracker
        self.setWindowTitle("통계")
        self.setMinimumSize(640, 500)
        # 월별 탭 매트릭스가 날짜 수만큼 가로로 펼쳐지지 않도록 적당한 크기로 연다.
        # (테이블은 가로 스크롤로 처리)
        self.resize(760, 560)

        layout = QVBoxLayout(self)
        tabs = QTabWidget()
        tabs.addTab(self._build_daily_tab(), "일별")
        tabs.addTab(self._build_monthly_tab(), "월별")
        layout.addWidget(tabs)

        self._refresh_daily()
        self._refresh_monthly()

    # ================================================================== #
    # 일별 탭
    # ================================================================== #
    def _build_daily_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        top = QHBoxLayout()
        top.addWidget(QLabel("조회 날짜"))
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.setMinimumWidth(140)
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.dateChanged.connect(self._refresh_daily)
        top.addWidget(self.date_edit)
        refresh_btn = QPushButton("새로고침")
        refresh_btn.clicked.connect(self._refresh_daily)
        top.addWidget(refresh_btn)
        top.addStretch(1)
        self.daily_del_btn = QPushButton("이 날짜 기록 삭제")
        self.daily_del_btn.setStyleSheet("color: #d8453e;")
        self.daily_del_btn.setToolTip(
            "선택한 프로젝트의 이 날짜 측정 기록을 모두 삭제 (삭제 전 자동 백업)"
        )
        self.daily_del_btn.clicked.connect(self._delete_daily_selected)
        top.addWidget(self.daily_del_btn)
        layout.addLayout(top)

        self.daily_table = QTableWidget(0, 3)
        self.daily_table.setHorizontalHeaderLabels(["프로젝트", "측정 시간", "시간(H)"])
        self.daily_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.daily_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.daily_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.daily_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.daily_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.daily_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.daily_table.verticalHeader().setVisible(False)
        self.daily_table.cellDoubleClicked.connect(self._on_daily_double_clicked)
        layout.addWidget(self.daily_table)

        daily_hint = QLabel(
            "프로젝트를 클릭하면 선택, 더블클릭하면 그 날짜의 세부 측정 기록(시작~종료)을 "
            "볼 수 있습니다. 행을 선택한 뒤 '이 날짜 기록 삭제'로 그 날짜 기록을 한 번에 지울 수 있습니다."
        )
        daily_hint.setStyleSheet("color: #888;")
        daily_hint.setWordWrap(True)
        layout.addWidget(daily_hint)

        self.lbl_total = QLabel()
        self.lbl_pure = QLabel()
        self.lbl_overlap = QLabel()
        for lbl in (self.lbl_total, self.lbl_pure, self.lbl_overlap):
            lbl.setStyleSheet("font-size: 14px; padding: 2px;")
            layout.addWidget(lbl)
        return tab

    def _selected_day(self) -> date:
        qd = self.date_edit.date()
        return date(qd.year(), qd.month(), qd.day())

    def _refresh_daily(self) -> None:
        day = self._selected_day()
        result = stats.daily_stats(self.tracker.data["logs"], day)

        rows = sorted(result["perProject"].items(), key=lambda kv: kv[1], reverse=True)
        self.daily_table.setRowCount(len(rows))
        for i, (project_id, secs) in enumerate(rows):
            name_item = QTableWidgetItem(self.tracker.project_name(project_id))
            dur_item = QTableWidgetItem(stats.format_duration(secs))
            hour_item = QTableWidgetItem(stats.format_hours(secs))
            dur_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            hour_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            dur_item.setToolTip("클릭하여 시작~종료 기록 보기")
            # 행 클릭 식별용으로 projectId 저장
            for item in (name_item, dur_item, hour_item):
                item.setData(Qt.UserRole, project_id)
            self.daily_table.setItem(i, 0, name_item)
            self.daily_table.setItem(i, 1, dur_item)
            self.daily_table.setItem(i, 2, hour_item)

        self.lbl_total.setText(
            f"총 측정 시간:    {stats.format_duration(result['total'])}  ({stats.format_hours(result['total'])}h)"
        )
        self.lbl_pure.setText(
            f"순수 작업 시간:  {stats.format_duration(result['pure'])}  ({stats.format_hours(result['pure'])}h)"
        )
        self.lbl_overlap.setText(
            f"중복 측정 시간:  {stats.format_duration(result['overlap'])}  ({stats.format_hours(result['overlap'])}h)"
        )

    def _on_daily_double_clicked(self, row: int, col: int) -> None:
        # 단일 클릭은 행 선택만, 더블클릭 시 그 날짜·프로젝트의 세부 기록을 연다.
        item = self.daily_table.item(row, 0)
        project_id = item.data(Qt.UserRole) if item else None
        if not project_id:
            return
        dlg = SegmentDetailDialog(self.tracker, self._selected_day(), project_id, self)
        dlg.exec()
        if dlg.changed:  # 수정/삭제/추가 시 통계 갱신
            self._refresh_daily()
            self._refresh_monthly()

    def _delete_daily_selected(self) -> None:
        """선택한 프로젝트의 '조회 날짜' 측정 기록을 모두 삭제."""
        selected = self.daily_table.selectionModel().selectedRows()
        if not selected:
            QMessageBox.information(self, "안내", "삭제할 프로젝트를 선택하세요.")
            return
        item = self.daily_table.item(selected[0].row(), 0)
        project_id = item.data(Qt.UserRole) if item else None
        if not project_id:
            return

        day = self._selected_day()
        # 세부 기록과 동일하게 '원본 로그' 단위로 삭제한다.
        logs = stats.logs_for_day_project(self.tracker.data["logs"], day, project_id)
        if not logs:
            QMessageBox.information(self, "안내", "삭제할 기록이 없습니다.")
            return

        name = self.tracker.project_name(project_id)
        # 자정을 넘는 원본 로그가 있으면 인접 날짜 구간도 함께 사라짐을 경고한다.
        spanning = any(
            stats.parse_iso(l["startTime"]).date()
            != stats.parse_iso(l["endTime"]).date()
            for l in logs
        )
        extra = (
            "\n\n* 자정을 넘는 기록이 포함되어 있어 인접 날짜의 구간도 함께 삭제됩니다."
            if spanning
            else ""
        )
        confirmed, do_backup = _confirm_delete(
            self,
            "이 날짜 기록 삭제",
            f"'{name}' 프로젝트의 {day.isoformat()} 측정 기록 {len(logs)}건을 모두 삭제합니다.\n"
            f"되돌릴 수 없습니다.{extra}\n\n계속하시겠습니까?",
        )
        if not confirmed:
            return
        try:
            backup = make_backup(self.tracker.storage) if do_backup else None
            removed = self.tracker.delete_logs(l["id"] for l in logs)
        except (StorageError, OSError) as e:
            QMessageBox.critical(self, "오류", f"기록 삭제에 실패했습니다.\n\n{e}")
            return
        self._refresh_daily()
        self._refresh_monthly()
        suffix = f"\n백업: {backup.name}" if backup else "\n(백업하지 않음)"
        QMessageBox.information(
            self, "완료", f"{removed}건의 기록을 삭제했습니다.{suffix}"
        )

    # ================================================================== #
    # 월별 탭
    # ================================================================== #
    def _build_monthly_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        top = QHBoxLayout()
        top.addWidget(QLabel("조회 월"))
        self.year_combo = QComboBox()
        years = stats.available_years(self.tracker.data["logs"])
        today = date.today()
        if today.year not in years:
            years.append(today.year)
        for y in sorted(set(years)):
            self.year_combo.addItem(f"{y}년", y)
        self.month_combo = QComboBox()
        for mth in range(1, 13):
            self.month_combo.addItem(f"{mth}월", mth)
        self._set_combo_value(self.year_combo, today.year)
        self._set_combo_value(self.month_combo, today.month)
        self.year_combo.currentIndexChanged.connect(self._refresh_monthly)
        self.month_combo.currentIndexChanged.connect(self._refresh_monthly)
        top.addWidget(self.year_combo)
        top.addWidget(self.month_combo)
        self.month_del_btn = QPushButton("이 달 기록 삭제")
        self.month_del_btn.setStyleSheet("color: #d8453e;")
        self.month_del_btn.setToolTip(
            "선택한 프로젝트의 이 달 측정 기록을 모두 삭제 (삭제 전 자동 백업)"
        )
        self.month_del_btn.clicked.connect(self._delete_monthly_selected)
        top.addWidget(self.month_del_btn)
        top.addStretch(1)
        self.lbl_month_total = QLabel()
        self.lbl_month_total.setStyleSheet("font-weight: bold;")
        top.addWidget(self.lbl_month_total)
        layout.addLayout(top)

        hint = QLabel(
            "셀을 클릭하면 선택, 더블클릭하면 그 날짜·프로젝트의 세부 구간을 봅니다. "
            "세로축(프로젝트명) 더블클릭=그 프로젝트 전체 기록. "
            "프로젝트 행을 선택한 뒤 '이 달 기록 삭제'로 그 달 기록을 한 번에 지울 수 있습니다. (단위: 시간 H)"
        )
        hint.setStyleSheet("color: #888;")
        hint.setWordWrap(True)
        layout.addWidget(hint)

        self.month_table = QTableWidget(0, 0)
        self.month_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.month_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.month_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.month_table.cellDoubleClicked.connect(self._on_month_cell_double_clicked)
        self._month_projects: list[str] = []
        self.month_table.verticalHeader().setVisible(True)
        self.month_table.verticalHeader().sectionDoubleClicked.connect(
            self._on_month_project_double_clicked
        )
        layout.addWidget(self.month_table)
        return tab

    def _on_month_project_double_clicked(self, index: int) -> None:
        """월별 표의 세로축(프로젝트명) 더블클릭 → 그 프로젝트 전체 상세(삭제 가능)."""
        if not (0 <= index < len(self._month_projects)):
            return
        ProjectStatsDialog(self.tracker, self._month_projects[index], self).exec()
        self._refresh_monthly()
        self._refresh_daily()

    @staticmethod
    def _set_combo_value(combo: QComboBox, value) -> None:
        idx = combo.findData(value)
        if idx >= 0:
            combo.setCurrentIndex(idx)

    def _refresh_monthly(self) -> None:
        year = self.year_combo.currentData()
        month = self.month_combo.currentData()
        if year is None or month is None:
            return
        m = stats.monthly_matrix(self.tracker.data["logs"], year, month)
        days = m["days"]
        projects = m["projects"]
        self._month_projects = projects  # 세로축 클릭 시 프로젝트 식별용

        # 컬럼: 날짜들 + 합계
        self.month_table.clear()
        self.month_table.setColumnCount(len(days) + 1)
        self.month_table.setRowCount(len(projects))
        self.month_table.setHorizontalHeaderLabels([f"{d}" for d in days] + ["합계"])
        self.month_table.setVerticalHeaderLabels(
            [self.tracker.project_name(pid) for pid in projects]
        )
        self.month_table.horizontalHeader().setDefaultSectionSize(46)
        self.month_table.verticalHeader().setDefaultSectionSize(28)

        # 셀 채우기 (값이 있는 셀에만 표시, 클릭 식별용으로 day/pid 저장)
        for r, pid in enumerate(projects):
            for c, d in enumerate(days):
                secs = m["cells"].get((pid, d), 0)
                if secs:
                    item = QTableWidgetItem(stats.format_hours(secs))
                    item.setTextAlignment(Qt.AlignCenter)
                    item.setToolTip(
                        f"{self.tracker.project_name(pid)}  {year}-{month:02d}-{d:02d}\n"
                        f"{stats.format_duration(secs)}  (클릭하여 세부 보기)"
                    )
                    item.setData(Qt.UserRole, (pid, d))
                    self.month_table.setItem(r, c, item)
            # 합계 컬럼
            total = m["projectTotals"].get(pid, 0)
            total_item = QTableWidgetItem(stats.format_hours(total))
            total_item.setTextAlignment(Qt.AlignCenter)
            total_item.setData(Qt.UserRole, None)
            f = total_item.font()
            f.setBold(True)
            total_item.setFont(f)
            self.month_table.setItem(r, len(days), total_item)

        self.lbl_month_total.setText(
            f"월 합계: {stats.format_duration(m['grandTotal'])}  ({stats.format_hours(m['grandTotal'])}h)"
        )

        if not projects:
            self.month_table.setRowCount(1)
            self.month_table.setVerticalHeaderLabels(["(기록 없음)"])

    def _on_month_cell_double_clicked(self, row: int, col: int) -> None:
        item = self.month_table.item(row, col)
        if item is None:
            return
        payload = item.data(Qt.UserRole)
        if not payload:  # 합계 컬럼 또는 빈 셀
            return
        pid, day_num = payload
        year = self.year_combo.currentData()
        month = self.month_combo.currentData()
        target = date(year, month, day_num)
        dlg = SegmentDetailDialog(self.tracker, target, pid, self)
        dlg.exec()
        if dlg.changed:  # 수정/삭제/추가가 있었으면 통계 갱신
            self._refresh_monthly()
            self._refresh_daily()

    def _delete_monthly_selected(self) -> None:
        """선택한 프로젝트의 '조회 월' 측정 기록을 모두 삭제."""
        row = self.month_table.currentRow()
        if not (0 <= row < len(self._month_projects)):
            QMessageBox.information(self, "안내", "삭제할 프로젝트를 선택하세요.")
            return
        project_id = self._month_projects[row]
        year = self.year_combo.currentData()
        month = self.month_combo.currentData()
        if year is None or month is None:
            return

        # 세부 기록과 동일하게 '원본 로그' 단위로 삭제한다.
        logs = stats.logs_for_month_project(
            self.tracker.data["logs"], year, month, project_id
        )
        if not logs:
            QMessageBox.information(self, "안내", "삭제할 기록이 없습니다.")
            return

        name = self.tracker.project_name(project_id)
        # 월 경계를 넘는 원본 로그가 있으면 인접 달 구간도 함께 사라짐을 경고한다.
        spanning = any(
            (stats.parse_iso(l["startTime"]).year, stats.parse_iso(l["startTime"]).month)
            != (year, month)
            or (stats.parse_iso(l["endTime"]).year, stats.parse_iso(l["endTime"]).month)
            != (year, month)
            for l in logs
        )
        extra = (
            "\n\n* 월 경계를 넘는 기록이 포함되어 있어 인접 달의 구간도 함께 삭제됩니다."
            if spanning
            else ""
        )
        confirmed, do_backup = _confirm_delete(
            self,
            "이 달 기록 삭제",
            f"'{name}' 프로젝트의 {year}-{month:02d} 측정 기록 {len(logs)}건을 모두 삭제합니다.\n"
            f"되돌릴 수 없습니다.{extra}\n\n계속하시겠습니까?",
        )
        if not confirmed:
            return
        try:
            backup = make_backup(self.tracker.storage) if do_backup else None
            removed = self.tracker.delete_logs(l["id"] for l in logs)
        except (StorageError, OSError) as e:
            QMessageBox.critical(self, "오류", f"기록 삭제에 실패했습니다.\n\n{e}")
            return
        self._refresh_monthly()
        self._refresh_daily()
        suffix = f"\n백업: {backup.name}" if backup else "\n(백업하지 않음)"
        QMessageBox.information(
            self, "완료", f"{removed}건의 기록을 삭제했습니다.{suffix}"
        )


class ProjectStatsDialog(QDialog):
    """한 프로젝트의 통계: 날짜별 측정 합계 목록. 행을 누르면 그 날짜 세부."""

    def __init__(self, tracker: Tracker, project_id: str, parent=None):
        super().__init__(parent)
        self.tracker = tracker
        self.project_id = project_id
        self._days: list[date] = []

        name = tracker.project_name(project_id)
        self.setWindowTitle(f"프로젝트 통계 — {name}")
        self.setMinimumSize(420, 440)

        layout = QVBoxLayout(self)
        self.header = QLabel()
        self.header.setStyleSheet("font-size: 15px; font-weight: bold;")
        layout.addWidget(self.header)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["날짜", "측정 시간", "시간(H)"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.doubleClicked.connect(lambda *_: self._open_selected_day())
        layout.addWidget(self.table)

        hint = QLabel("날짜를 더블클릭하면 그 날의 세부 측정 기록을 보거나 수정할 수 있습니다.")
        hint.setStyleSheet("color: #888;")
        layout.addWidget(hint)

        buttons = QHBoxLayout()
        detail_btn = QPushButton("세부 보기")
        detail_btn.clicked.connect(self._open_selected_day)
        buttons.addWidget(detail_btn)
        del_all_btn = QPushButton("기록 전체 삭제")
        del_all_btn.setStyleSheet("color: #d8453e;")
        del_all_btn.setToolTip("이 프로젝트의 모든 측정 기록을 삭제 (삭제 전 자동 백업)")
        del_all_btn.clicked.connect(self._delete_all)
        buttons.addWidget(del_all_btn)
        buttons.addStretch(1)
        close_btn = QPushButton("닫기")
        close_btn.clicked.connect(self.accept)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)

        self._reload()

    def _reload(self) -> None:
        totals = stats.project_daily_totals(self.tracker.data["logs"], self.project_id)
        self._days = sorted(totals.keys(), reverse=True)
        grand = sum(totals.values())
        running = " · 측정 중" if self.tracker.is_running(self.project_id) else ""
        self.header.setText(
            f"{self.tracker.project_name(self.project_id)}{running}\n"
            f"전체 합계  {stats.format_duration(grand)}  ({stats.format_hours(grand)}h)"
        )
        self.table.setRowCount(len(self._days))
        for i, day in enumerate(self._days):
            secs = totals[day]
            self.table.setItem(i, 0, QTableWidgetItem(day.isoformat()))
            dur = QTableWidgetItem(stats.format_duration(secs))
            hr = QTableWidgetItem(stats.format_hours(secs))
            dur.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            hr.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(i, 1, dur)
            self.table.setItem(i, 2, hr)
        if not self._days:
            self.table.setRowCount(1)
            self.table.setItem(0, 0, QTableWidgetItem("(측정 기록 없음)"))

    def _open_selected_day(self) -> None:
        row = self.table.currentRow()
        if not (0 <= row < len(self._days)):
            return
        dlg = SegmentDetailDialog(self.tracker, self._days[row], self.project_id, self)
        dlg.exec()
        if dlg.changed:
            self._reload()

    def _delete_all(self) -> None:
        name = self.tracker.project_name(self.project_id)
        count = self.tracker.project_log_count(self.project_id)
        if count == 0:
            QMessageBox.information(self, "안내", "삭제할 기록이 없습니다.")
            return
        confirmed, do_backup = _confirm_delete(
            self,
            "프로젝트 기록 전체 삭제",
            f"'{name}' 프로젝트의 측정 기록 {count}건을 모두 삭제합니다.\n"
            "되돌릴 수 없습니다.\n\n계속하시겠습니까?",
        )
        if not confirmed:
            return
        try:
            backup = make_backup(self.tracker.storage) if do_backup else None
            removed = self.tracker.delete_logs_for_project(self.project_id)
        except (StorageError, OSError) as e:
            QMessageBox.critical(self, "오류", f"기록 삭제에 실패했습니다.\n\n{e}")
            return
        self._reload()
        suffix = f"\n백업: {backup.name}" if backup else "\n(백업하지 않음)"
        QMessageBox.information(
            self, "완료", f"{removed}건의 기록을 삭제했습니다.{suffix}"
        )


class SegmentDetailDialog(QDialog):
    """특정 날짜·프로젝트의 세부 측정 기록. 직접 입력/수정/삭제 가능."""

    def __init__(self, tracker: Tracker, day: date, project_id: str, parent=None):
        super().__init__(parent)
        self.tracker = tracker
        self.day = day
        self.project_id = project_id
        self.changed = False  # 호출자가 통계 갱신 여부 판단
        self._logs: list[dict] = []

        name = tracker.project_name(project_id)
        self.setWindowTitle(f"{name} — {day.isoformat()}")
        self.setMinimumSize(480, 360)

        layout = QVBoxLayout(self)
        header = QLabel(f"{name}  ·  {day.isoformat()}")
        header.setStyleSheet("font-size: 15px; font-weight: bold;")
        layout.addWidget(header)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["시작", "종료", "측정 시간"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.doubleClicked.connect(lambda *_: self._edit_selected())
        layout.addWidget(self.table)

        self.summary = QLabel()
        self.summary.setStyleSheet("font-weight: bold; padding-top: 4px;")
        layout.addWidget(self.summary)

        note = QLabel("* 자정을 넘는 작업은 전체 구간(원본 로그)으로 표시됩니다. 행을 더블클릭하면 수정.")
        note.setStyleSheet("color: #888;")
        note.setWordWrap(True)
        layout.addWidget(note)

        buttons = QHBoxLayout()
        add_btn = QPushButton("이 날짜에 추가")
        edit_btn = QPushButton("수정")
        del_btn = QPushButton("삭제")
        add_btn.clicked.connect(self._add)
        edit_btn.clicked.connect(self._edit_selected)
        del_btn.clicked.connect(self._delete_selected)
        buttons.addWidget(add_btn)
        buttons.addWidget(edit_btn)
        buttons.addWidget(del_btn)
        buttons.addStretch(1)
        close_btn = QPushButton("닫기")
        close_btn.clicked.connect(self.accept)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)

        self._reload()

    def _reload(self) -> None:
        """현재 날짜·프로젝트의 로그를 다시 읽어 테이블 갱신."""
        self._logs = stats.logs_for_day_project(
            self.tracker.data["logs"], self.day, self.project_id
        )
        self.table.setRowCount(len(self._logs))
        total = 0
        for i, log in enumerate(self._logs):
            start = stats.parse_iso(log["startTime"])
            end = stats.parse_iso(log["endTime"])
            total += log.get("durationSeconds", 0)
            self.table.setItem(i, 0, QTableWidgetItem(self._fmt(start)))
            self.table.setItem(i, 1, QTableWidgetItem(self._fmt(end)))
            dur_item = QTableWidgetItem(stats.format_duration(log.get("durationSeconds", 0)))
            dur_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(i, 2, dur_item)
        self.summary.setText(
            f"총 {len(self._logs)}건  ·  합계 {stats.format_duration(total)}  ({stats.format_hours(total)}h)"
        )
        # 갱신 직후엔 아무 행도 선택되지 않은 상태로 시작
        self.table.clearSelection()
        self.table.setCurrentCell(-1, -1)

    def _fmt(self, dt) -> str:
        """대상 날짜와 같은 날이면 시:분:초, 다른 날이면 날짜도 표시."""
        if dt.date() == self.day:
            return dt.strftime("%H:%M:%S")
        return dt.strftime("%m-%d %H:%M:%S")

    def _selected_log(self) -> dict | None:
        # currentRow()는 사용자가 고르지 않아도 포커스 시 0행이 잡혀
        # 임의 기록이 삭제될 수 있다. 실제 '선택된' 행만 인정한다.
        selected = self.table.selectionModel().selectedRows()
        if not selected:
            return None
        row = selected[0].row()
        if 0 <= row < len(self._logs):
            return self._logs[row]
        return None

    def _add(self) -> None:
        dlg = ManualLogDialog(
            self.tracker, self, default_project_id=self.project_id, default_day=self.day
        )
        if dlg.exec():
            pid, s, e = dlg.get_values()
            self.tracker.add_manual_log(pid, s, e)
            self.changed = True
            self._reload()

    def _edit_selected(self) -> None:
        log = self._selected_log()
        if not log:
            QMessageBox.information(self, "안내", "수정할 기록을 선택하세요.")
            return
        dlg = ManualLogDialog(self.tracker, self, log=log)
        if dlg.exec():
            pid, s, e = dlg.get_values()
            self.tracker.update_log(log["id"], pid, s, e)
            self.changed = True
            self._reload()

    def _delete_selected(self) -> None:
        log = self._selected_log()
        if not log:
            QMessageBox.information(self, "안내", "삭제할 기록을 선택하세요.")
            return
        confirmed, do_backup = _confirm_delete(
            self, "기록 삭제", "선택한 측정 기록을 삭제합니다. 계속하시겠습니까?"
        )
        if not confirmed:
            return
        try:
            if do_backup:
                make_backup(self.tracker.storage)
        except (StorageError, OSError) as e:
            QMessageBox.critical(self, "오류", f"백업에 실패했습니다.\n\n{e}")
            return
        self.tracker.delete_log(log["id"])
        self.changed = True
        self._reload()
