"""QApplication 초기화, 메인 윈도우 실행, 시스템 트레이 연결."""
from __future__ import annotations

import sys

from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

from storage import Storage, StorageError
from tracker import Tracker
from ui.main_window import MainWindow, make_app_icon
from ui.theme import apply_theme
from version import APP_VERSION

# 한 PC에서 중복 실행을 막기 위한 단일 인스턴스 식별자
_SINGLETON_KEY = "WorkTimeTracker-singleton"


def _is_already_running() -> bool:
    """이미 떠 있는 인스턴스가 있으면 그 인스턴스에 '창 띄우기' 신호를 보낸다."""
    socket = QLocalSocket()
    socket.connectToServer(_SINGLETON_KEY)
    if socket.waitForConnected(300):
        # 기존 인스턴스가 응답 → 깨우기 신호만 보내고 끝낸다.
        socket.write(b"show")
        socket.waitForBytesWritten(300)
        socket.disconnectFromServer()
        return True
    return False


def _start_singleton_server(window) -> QLocalServer:
    """이 인스턴스를 단일 인스턴스 서버로 등록. 신호 수신 시 창을 띄운다."""
    server = QLocalServer()
    # 비정상 종료로 남은 소켓이 있으면 정리 후 listen (주로 Unix 소켓 파일)
    QLocalServer.removeServer(_SINGLETON_KEY)
    server.listen(_SINGLETON_KEY)

    def _on_new_connection() -> None:
        conn = server.nextPendingConnection()
        if conn is not None:
            conn.disconnectFromServer()
        window.activate_from_other_instance()

    server.newConnection.connect(_on_new_connection)
    return server


def run() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("WorkTimeTracker")
    app.setApplicationVersion(APP_VERSION)
    app.setWindowIcon(make_app_icon())
    apply_theme(app)
    # 창을 닫아도 트레이로 유지되도록 마지막 창 닫힘에 종료하지 않음
    app.setQuitOnLastWindowClosed(False)

    # 이미 실행 중이면 기존 창을 깨우고 이 프로세스는 바로 종료
    if _is_already_running():
        return 0

    storage = Storage()
    try:
        tracker = Tracker(storage)
    except StorageError as e:
        QMessageBox.critical(None, "데이터 오류", str(e))
        return 1

    if not QSystemTrayIcon.isSystemTrayAvailable():
        # 트레이 미지원 환경에서도 동작은 하되 닫으면 종료되도록
        app.setQuitOnLastWindowClosed(True)

    window = MainWindow(tracker, app)
    window.show()

    # 단일 인스턴스 서버 등록 (server는 GC 방지를 위해 참조 유지)
    server = _start_singleton_server(window)
    app.aboutToQuit.connect(server.close)

    # 안전망: 어떤 경로로든 앱 종료 시 진행 중 작업 저장
    app.aboutToQuit.connect(tracker.shutdown)

    return app.exec()
