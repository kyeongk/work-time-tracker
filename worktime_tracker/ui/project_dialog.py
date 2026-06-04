"""프로젝트 추가/수정 다이얼로그."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)


class ProjectDialog(QDialog):
    """프로젝트명을 입력받는 다이얼로그. 추가/수정 공용."""

    def __init__(self, parent=None, name: str = "", title: str = "프로젝트"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(320)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("프로젝트명"))

        self.edit = QLineEdit(name)
        self.edit.setPlaceholderText("예: A 프로젝트")
        layout.addWidget(self.edit)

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

        self.edit.setFocus()

    def get_name(self) -> str:
        return self.edit.text().strip()

    def accept(self) -> None:  # noqa: D102
        if not self.get_name():
            QMessageBox.warning(self, "확인", "프로젝트명을 입력하세요.")
            return
        super().accept()
