"""설정 화면: 측정 모드, 종료 시 자동 저장, 저장 위치 표시/열기."""
from __future__ import annotations

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
)

import autostart
from tracker import Tracker
from version import APP_VERSION


class SettingsDialog(QDialog):
    def __init__(self, tracker: Tracker, parent=None):
        super().__init__(parent)
        self.tracker = tracker
        self.setWindowTitle("설정")
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)

        # --- 측정 모드 ---
        mode_box = QGroupBox("측정 모드")
        mode_layout = QVBoxLayout(mode_box)
        self.radio_single = QRadioButton("단일 측정 (한 번에 한 프로젝트)")
        self.radio_multi = QRadioButton("동시 측정 (여러 프로젝트 동시)")
        group = QButtonGroup(self)
        group.addButton(self.radio_single)
        group.addButton(self.radio_multi)
        if tracker.tracking_mode == "multi":
            self.radio_multi.setChecked(True)
        else:
            self.radio_single.setChecked(True)
        mode_layout.addWidget(self.radio_single)
        mode_layout.addWidget(self.radio_multi)
        layout.addWidget(mode_box)

        # --- 기타 옵션 ---
        opt_box = QGroupBox("기타 옵션")
        opt_layout = QVBoxLayout(opt_box)

        self.chk_auto_stop = QCheckBox("종료 시 진행 중인 작업을 현재 시각으로 자동 저장")
        self.chk_auto_stop.setChecked(tracker.auto_stop_on_exit)
        opt_layout.addWidget(self.chk_auto_stop)

        self.chk_floating = QCheckBox("플로팅 바 표시 (항상 위에 뜨는 컬러점, 클릭으로 측정 토글)")
        self.chk_floating.setChecked(tracker.floating_enabled)
        opt_layout.addWidget(self.chk_floating)

        self.chk_autostart = QCheckBox("Windows 시작 시 자동 실행")
        if autostart.is_supported():
            self.chk_autostart.setChecked(autostart.is_enabled())
        else:
            self.chk_autostart.setEnabled(False)
            self.chk_autostart.setToolTip("Windows에서만 지원됩니다.")
        opt_layout.addWidget(self.chk_autostart)

        layout.addWidget(opt_box)

        # --- 저장 위치 ---
        path_box = QGroupBox("데이터 저장 위치")
        path_layout = QVBoxLayout(path_box)
        path_field = QLineEdit(str(tracker.storage.path))
        path_field.setReadOnly(True)
        path_layout.addWidget(path_field)
        open_btn = QPushButton("저장 폴더 열기")
        open_btn.clicked.connect(self._open_folder)
        path_layout.addWidget(open_btn)
        layout.addWidget(path_box)

        # --- 확인/취소 ---
        buttons = QHBoxLayout()
        version_label = QLabel(f"버전 {APP_VERSION}")
        version_label.setStyleSheet("color: gray;")
        buttons.addWidget(version_label)
        buttons.addStretch(1)
        ok = QPushButton("저장")
        cancel = QPushButton("취소")
        ok.setDefault(True)
        ok.clicked.connect(self._save_and_close)
        cancel.clicked.connect(self.reject)
        buttons.addWidget(ok)
        buttons.addWidget(cancel)
        layout.addLayout(buttons)

    def _open_folder(self) -> None:
        self.tracker.storage.ensure_dir()
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.tracker.storage.path.parent)))

    def _save_and_close(self) -> None:
        mode = "multi" if self.radio_multi.isChecked() else "single"
        running = self.tracker.running_project_ids()

        # 동시 -> 단일 전환이면서 측정 중인 작업이 있으면 종료 예고 후 확인
        if mode == "single" and self.tracker.tracking_mode != "single" and running:
            names = ", ".join(self.tracker.project_name(pid) for pid in running)
            reply = QMessageBox.question(
                self,
                "단일 측정 전환",
                "단일 측정 모드로 전환하면 현재 측정 중인 다음 작업이 모두 종료됩니다.\n\n"
                f"{names}\n\n계속하시겠습니까?",
            )
            if reply != QMessageBox.Yes:
                return  # 취소: 설정 저장하지 않음

        stopped = self.tracker.set_tracking_mode(mode)
        self.tracker.set_auto_stop_on_exit(self.chk_auto_stop.isChecked())
        self.tracker.set_floating_enabled(self.chk_floating.isChecked())

        if autostart.is_supported():
            try:
                autostart.set_enabled(self.chk_autostart.isChecked())
            except OSError as e:
                QMessageBox.warning(
                    self, "자동 실행 설정 실패", f"레지스트리 변경에 실패했습니다.\n\n{e}"
                )

        if stopped:
            QMessageBox.information(
                self,
                "측정 종료",
                "모드 전환으로 다음 작업이 종료되어 기록에 저장되었습니다:\n\n"
                + "\n".join(f"• {n}" for n in stopped),
            )
        self.accept()
