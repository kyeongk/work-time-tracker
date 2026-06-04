"""앱 공통 QSS 테마 (Notion/Linear/Toggl 풍 미니멀 생산성 스타일)."""
from __future__ import annotations

# 색상 팔레트 (코드에서도 참조)
BG = "#f6f7fb"
CARD = "#ffffff"
BORDER = "#e8eaf0"
TEXT = "#3a3f4b"
MUTED = "#9aa0ab"
PRIMARY = "#7b8ff0"
GREEN = "#4fb593"
RED = "#ef7e7e"

QSS = """
/* 전역: 배경은 건드리지 않고 폰트/글자색만 (카드 흰색 유지 위해) */
QWidget { font-family: 'Segoe UI', 'Malgun Gothic', sans-serif; font-size: 13px; color: #1f2329; }
QMainWindow, QDialog { background: #f6f7fb; }
QLabel { background: transparent; }
QCheckBox, QRadioButton { background: transparent; spacing: 8px; }

/* 라디오/체크 인디케이터 (QSS 적용 시 기본 표시가 사라지므로 명시) */
QRadioButton::indicator, QCheckBox::indicator { width: 18px; height: 18px; }

/* 라디오: 링 + 가운데 점 */
QRadioButton::indicator {
    border: 2px solid #c4c9d4; border-radius: 10px; background: #ffffff;
}
QRadioButton::indicator:hover { border-color: #7b8ff0; }
QRadioButton::indicator:checked {
    border: 2px solid #7b8ff0; background: #ffffff;
    image: url("__DOT__");
}
QRadioButton::indicator:disabled { border-color: #e0e3e9; background: #f2f3f6; }

/* 체크박스: 채워진 박스 + 흰 체크 아이콘 */
QCheckBox::indicator {
    border: 2px solid #c4c9d4; border-radius: 6px; background: #ffffff;
}
QCheckBox::indicator:hover { border-color: #7b8ff0; }
QCheckBox::indicator:checked {
    border: 2px solid #7b8ff0; background: #7b8ff0;
    image: url("__CHECK__");
}
QCheckBox::indicator:disabled { border-color: #e0e3e9; background: #f2f3f6; }

/* 카드 */
QFrame#card, QFrame#hero, QFrame#projectCard, QFrame#summaryCard {
    background: #ffffff;
    border: 1px solid #e8eaf0;
    border-radius: 12px;
}

/* 텍스트 스타일 */
QLabel#title { font-size: 20px; font-weight: 700; }
QLabel#sectionLabel { color: #8b919a; font-size: 11px; font-weight: 700; letter-spacing: 1px; }
QLabel#heroCaption { color: #8b919a; font-size: 12px; font-weight: 600; }
QLabel#heroTimer { font-size: 46px; font-weight: 700; color: #1f2329; }
QLabel#heroProject { font-size: 16px; font-weight: 600; }
QLabel#heroEmpty { font-size: 16px; font-weight: 600; color: #8b919a; }
QLabel#muted { color: #8b919a; }
QLabel#summaryValue { font-size: 22px; font-weight: 700; }
QLabel#summaryLabel { color: #8b919a; font-size: 12px; }
QLabel#rowTimer { color: #7b8ff0; font-weight: 600; }

/* 기본(보조) 버튼 */
QPushButton {
    background: #ffffff; border: 1px solid #e8eaf0; border-radius: 8px;
    padding: 7px 14px; color: #1f2329;
}
QPushButton:hover { background: #f0f1f4; }
QPushButton:pressed { background: #e8eaf0; }

/* 강조(primary) 버튼 */
QPushButton#primary { background: #7b8ff0; border: none; color: #ffffff; font-weight: 600; }
QPushButton#primary:hover { background: #6b80ec; }
QPushButton#primary:pressed { background: #5f74e0; }

/* 시작/중지 토글 버튼 (목록 행) */
QPushButton#statusBtn {
    border: none; color: #ffffff; font-weight: 700; border-radius: 8px; padding: 7px 18px;
    background: #4fb593;
}
QPushButton#statusBtn:hover { background: #45a886; }
QPushButton#statusBtn[running="true"] { background: #ef7e7e; }
QPushButton#statusBtn[running="true"]:hover { background: #e96d6d; }

/* hero 큰 중지 버튼 */
QPushButton#stopBig {
    border: none; color: #ffffff; font-weight: 700; border-radius: 10px;
    padding: 10px 24px; font-size: 14px; background: #ef7e7e;
}
QPushButton#stopBig:hover { background: #e96d6d; }

/* 프로젝트 이름(평면) 버튼 */
QPushButton#nameBtn {
    background: transparent; border: none; text-align: left; padding: 2px 2px;
    font-size: 14px; font-weight: 600; color: #1f2329;
}
QPushButton#nameBtn:hover { color: #7b8ff0; background: transparent; }

/* 보조 아이콘성 버튼 (수정/삭제) */
QPushButton#iconBtn { background: transparent; border: none; color: #8b919a; padding: 4px 8px; }
QPushButton#iconBtn:hover { color: #1f2329; background: #f0f1f4; border-radius: 6px; }

/* 비활성화 프로젝트 '활성화' 버튼 */
QPushButton#resumeBtn {
    border: none; color: #ffffff; font-weight: 700; border-radius: 8px;
    padding: 6px 14px; background: #7b8ff0;
}
QPushButton#resumeBtn:hover { background: #6b80ec; }

/* 비활성화된 프로젝트 카드: 흐리게 */
QFrame#projectCard[paused="true"] { background: #f4f5f8; border: 1px solid #e8eaf0; }
QFrame#projectCard[paused="true"] QPushButton#nameBtn { color: #8b919a; }

/* 사용법 버튼 */
QPushButton#helpBtn { background: transparent; border: 1px solid #e8eaf0; border-radius: 8px; padding: 5px 12px; color: #5b616b; }
QPushButton#helpBtn:hover { background: #f0f1f4; }

/* 입력 위젯 */
QLineEdit, QComboBox, QDateEdit, QDateTimeEdit, QTimeEdit {
    background: #ffffff; border: 1px solid #e8eaf0; border-radius: 8px; padding: 6px 10px;
}
QLineEdit:focus, QComboBox:focus, QDateEdit:focus, QDateTimeEdit:focus, QTimeEdit:focus {
    border: 1px solid #7b8ff0;
}
/* 드롭다운/날짜선택 화살표: 버튼 배경 없이 선(stroke) 화살표만 */
QComboBox::drop-down,
QDateEdit::drop-down, QDateTimeEdit::drop-down, QTimeEdit::drop-down {
    background: transparent; border: none; width: 22px;
    subcontrol-origin: padding; subcontrol-position: center right;
}
QComboBox::down-arrow,
QDateEdit::down-arrow, QDateTimeEdit::down-arrow, QTimeEdit::down-arrow {
    image: url("__CHEVRON__"); width: 14px; height: 14px;
}

/* 표 */
QTableWidget {
    background: #ffffff; border: 1px solid #e8eaf0; border-radius: 10px; gridline-color: #eef0f3;
}
QHeaderView::section {
    background: #f7f8fa; border: none; border-bottom: 1px solid #e8eaf0;
    padding: 6px; color: #8b919a; font-weight: 600;
}
QTableWidget::item { padding: 4px; }
QTableWidget::item:selected { background: #eef1fd; color: #1f2329; }

/* 스크롤 */
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar::handle:vertical { background: #d3d7de; border-radius: 5px; min-height: 24px; }
QScrollBar::handle:vertical:hover { background: #c2c7d0; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

/* 탭 */
QTabWidget::pane { border: none; }
QTabBar::tab { background: transparent; padding: 8px 16px; color: #8b919a; border: none; font-weight: 600; }
QTabBar::tab:selected { color: #1f2329; border-bottom: 2px solid #7b8ff0; }

/* 그룹박스 */
QGroupBox { border: 1px solid #e8eaf0; border-radius: 10px; margin-top: 10px; padding: 10px; background: #ffffff; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; color: #8b919a; }

/* 툴팁 */
QToolTip { background: #1f2329; color: #ffffff; border: none; padding: 6px 8px; border-radius: 6px; }
"""


def apply_theme(app) -> None:
    from ui.icons import dot_png, icon_png

    qss = QSS
    chevron = icon_png("chevron-down", MUTED, 14)
    if chevron:
        qss = qss.replace("__CHEVRON__", chevron)
    check = icon_png("check", "#ffffff", 12)
    if check:
        qss = qss.replace("__CHECK__", check)
    dot = dot_png(PRIMARY, 8)
    if dot:
        qss = qss.replace("__DOT__", dot)
    app.setStyleSheet(qss)
