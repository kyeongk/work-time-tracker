"""Windows 시작 시 자동 실행 (HKCU Run 레지스트리 키 사용).

레지스트리가 단일 진실 소스. 설정 데이터에 별도 저장하지 않고, 매번 키 존재
여부로 상태를 판단한다. Windows 외 플랫폼에서는 모두 무동작/False.
"""
from __future__ import annotations

import sys
from pathlib import Path

APP_KEY = "WorktimeTracker"
RUN_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"


def is_supported() -> bool:
    return sys.platform == "win32"


def _launch_command() -> str:
    """시작 시 실행할 명령. 따옴표로 공백 경로 보호."""
    if getattr(sys, "frozen", False):
        # PyInstaller 등으로 패키징된 exe
        return f'"{sys.executable}"'
    # 소스 실행: 콘솔 창 안 뜨도록 pythonw 사용
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    runner = str(pythonw if pythonw.exists() else exe)
    main_py = Path(__file__).resolve().parent / "main.py"
    return f'"{runner}" "{main_py}"'


def is_enabled() -> bool:
    if not is_supported():
        return False
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_PATH) as key:
            winreg.QueryValueEx(key, APP_KEY)
            return True
    except FileNotFoundError:
        return False
    except OSError:
        return False


def set_enabled(value: bool) -> None:
    """자동 실행 켜기/끄기. Windows 외에서는 무동작."""
    if not is_supported():
        return
    import winreg

    if value:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_PATH) as key:
            winreg.SetValueEx(key, APP_KEY, 0, winreg.REG_SZ, _launch_command())
    else:
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, RUN_PATH, 0, winreg.KEY_SET_VALUE
            ) as key:
                winreg.DeleteValue(key, APP_KEY)
        except FileNotFoundError:
            pass
