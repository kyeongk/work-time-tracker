# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 빌드 스펙. 단일 exe(onefile), 콘솔 없음(windowed).

빌드:  .venv\\Scripts\\pyinstaller.exe worktime_tracker.spec
결과:  dist\\WorkTimeTracker.exe
"""
from pathlib import Path

SRC = Path("worktime_tracker")

a = Analysis(
    [str(SRC / "main.py")],
    pathex=[str(SRC)],  # app/tracker/ui 등 top-level 모듈 인식
    binaries=[],
    datas=[(str(SRC / "assets" / "icon.png"), "assets")],  # 런타임 아이콘 번들
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="WorkTimeTracker",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    runtime_tmpdir=None,
    console=False,  # GUI 앱: 콘솔 창 숨김
    disable_windowed_traceback=False,
    icon=str(SRC / "assets" / "icon.ico"),
)
