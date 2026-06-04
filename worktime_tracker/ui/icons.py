"""선(stroke) 아이콘. Feather 스타일 인라인 SVG를 QIcon으로 렌더.

QtSvg 가 없으면 빈 QIcon 을 돌려줘 버튼은 텍스트만 표시(안전 폴백).
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap

try:
    from PySide6.QtSvg import QSvgRenderer

    _HAS_SVG = True
except Exception:  # QtSvg 미설치 등
    _HAS_SVG = False

_TEMPLATE = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
    'stroke="{color}" stroke-width="2" stroke-linecap="round" '
    'stroke-linejoin="round">{body}</svg>'
)

# 24x24 viewBox 기준 path/도형 (Feather Icons)
_PATHS = {
    "plus": '<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>',
    "edit": (
        '<path d="M12 20h9"/>'
        '<path d="M16.5 3.5a2.121 2.121 0 0 1 3 3L7 19l-4 1 1-4 12.5-12.5z"/>'
    ),
    "trash": (
        '<polyline points="3 6 5 6 21 6"/>'
        '<path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>'
        '<line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/>'
    ),
    "play": '<polygon points="5 3 19 12 5 21 5 3"/>',
    "stop": '<rect x="5" y="5" width="14" height="14" rx="2"/>',
    "bar-chart": (
        '<line x1="18" y1="20" x2="18" y2="10"/>'
        '<line x1="12" y1="20" x2="12" y2="4"/>'
        '<line x1="6" y1="20" x2="6" y2="14"/>'
    ),
    "settings": (
        '<line x1="4" y1="21" x2="4" y2="14"/><line x1="4" y1="10" x2="4" y2="3"/>'
        '<line x1="12" y1="21" x2="12" y2="12"/><line x1="12" y1="8" x2="12" y2="3"/>'
        '<line x1="20" y1="21" x2="20" y2="16"/><line x1="20" y1="12" x2="20" y2="3"/>'
        '<line x1="1" y1="14" x2="7" y2="14"/><line x1="9" y1="8" x2="15" y2="8"/>'
        '<line x1="17" y1="16" x2="23" y2="16"/>'
    ),
    "archive": (
        '<polyline points="21 8 21 21 3 21 3 8"/>'
        '<rect x="1" y="3" width="22" height="5"/>'
        '<line x1="10" y1="12" x2="14" y2="12"/>'
    ),
    "clock": (
        '<circle cx="12" cy="12" r="10"/>'
        '<polyline points="12 6 12 12 16 14"/>'
    ),
    "help": (
        '<circle cx="12" cy="12" r="10"/>'
        '<path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/>'
        '<line x1="12" y1="17" x2="12.01" y2="17"/>'
    ),
    "chevron-down": '<polyline points="6 9 12 15 18 9"/>',
    "check": '<polyline points="20 6 9 17 4 12"/>',
}


def _render(name: str, color: str, size: int, scale: int) -> QPixmap | None:
    if not _HAS_SVG or name not in _PATHS:
        return None
    svg = _TEMPLATE.format(color=color, body=_PATHS[name])
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pix = QPixmap(size * scale, size * scale)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    renderer.render(painter)
    painter.end()
    return pix


def icon(name: str, color: str = "#5b616b", size: int = 18) -> QIcon:
    pix = _render(name, color, size, scale=2)
    if pix is None:
        return QIcon()
    pix.setDevicePixelRatio(2)  # 고해상도 대비 2배 렌더 후 dpr 지정
    return QIcon(pix)


# QSS image: url 용 PNG 캐시. 쓰기 가능한 임시 폴더 사용
# (exe 패키징 시 번들 디렉터리는 읽기 전용일 수 있으므로 그 안에 쓰지 않는다)
_CACHE = Path(tempfile.gettempdir()) / "worktime_tracker_assets"


def icon_png(name: str, color: str = "#5b616b", size: int = 16) -> str:
    """아이콘을 PNG로 저장하고 슬래시 경로를 반환 (QSS image: url 용).

    QSS는 인라인 SVG를 못 받으므로 파일로 떨궈 참조한다. 렌더 실패 시 빈 문자열.
    """
    pix = _render(name, color, size, scale=2)
    if pix is None:
        return ""
    try:
        _CACHE.mkdir(parents=True, exist_ok=True)
        out = _CACHE / f"_{name}_{color.lstrip('#')}_{size}.png"
        if not out.exists():
            pix.save(str(out), "PNG")
        return out.as_posix()
    except OSError:
        return ""


def dot_png(color: str = "#7b8ff0", size: int = 8) -> str:
    """채워진 원(점) PNG 경로 반환. 라디오 체크 표시용 (가운데 정렬 보장)."""
    if not _HAS_SVG:
        return ""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        f'<circle cx="12" cy="12" r="11" fill="{color}"/></svg>'
    )
    scale = 2
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pix = QPixmap(size * scale, size * scale)
    pix.fill(Qt.transparent)
    painter = QPainter(pix)
    renderer.render(painter)
    painter.end()
    try:
        _CACHE.mkdir(parents=True, exist_ok=True)
        out = _CACHE / f"_dot_{color.lstrip('#')}_{size}.png"
        if not out.exists():
            pix.save(str(out), "PNG")
        return out.as_posix()
    except OSError:
        return ""
