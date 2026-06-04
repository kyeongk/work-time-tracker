"""프로그램 실행 진입점."""
from __future__ import annotations

import os
import sys

# worktime_tracker 디렉터리를 import 경로에 추가 (어디서 실행해도 동작하도록)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import run  # noqa: E402


if __name__ == "__main__":
    sys.exit(run())
