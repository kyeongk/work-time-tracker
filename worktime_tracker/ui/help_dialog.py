"""사용법 안내 다이얼로그."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

from tracker import Tracker

HELP_HTML = """
<h2>WorkTimeTracker 사용법</h2>

<h3>1. 프로젝트</h3>
<ul>
  <li><b>프로젝트 추가</b> 버튼으로 프로젝트를 만듭니다.</li>
  <li>각 행의 <b>수정 / 비활성화 / 삭제</b> 버튼으로 관리합니다.</li>
  <li><b>비활성화</b>(보관함 아이콘): 당분간 안 쓰는 프로젝트를 목록·플로팅 바·측정 대상에서
      숨깁니다. 삭제와 달리 아래 <b>‘비활성화됨’</b> 영역에 남아 있어, <b>활성화</b> 버튼으로
      언제든 되돌릴 수 있습니다. (측정 중이면 비활성화할 때 측정이 종료되어 저장됩니다.)</li>
  <li><b>삭제</b>: 목록에서 완전히 제거합니다. (과거 작업 기록은 보존됩니다.)</li>
  <li><b>프로젝트 이름을 클릭</b>하면 그 프로젝트의 통계가 열립니다.</li>
</ul>

<h3>2. 시간 측정</h3>
<ul>
  <li>행 오른쪽의 <b>시작 / 중지</b> 버튼으로 측정을 켜고 끕니다.</li>
  <li><b>단일 측정</b> 모드: 한 번에 한 프로젝트만. 다른 걸 시작하면 이전 건 자동 종료.</li>
  <li><b>동시 측정</b> 모드: 여러 프로젝트를 동시에. 각각 따로 종료.</li>
  <li>모드는 <b>설정</b>에서 바꿉니다.</li>
</ul>

<h3>3. 직접 입력 / 수정</h3>
<ul>
  <li>집·외부에서 측정 못 한 시간은 <b>직접 입력</b> 버튼으로 추가합니다. (자정 넘김 가능)</li>
  <li>통계의 <b>측정 시간을 클릭</b>하면 그 날의 시작~종료 기록이 뜨고, 거기서 수정·삭제·추가할 수 있습니다.</li>
</ul>

<h3>4. 통계</h3>
<ul>
  <li><b>일별</b>: 날짜별 프로젝트 합계, 총/순수/중복 시간.</li>
  <li><b>월별</b>: 가로=날짜, 세로=프로젝트 표. 칸을 클릭하면 그 날 세부 기록.</li>
  <li>중복 시간 = 동시 측정으로 겹친 시간. 순수 작업 시간 = 겹침 제외 실제 시간.</li>
</ul>

<h3>5. 플로팅 바</h3>
<ul>
  <li>설정 또는 트레이 메뉴에서 <b>플로팅 표시</b>를 켜면 화면 위에 작은 컬러점이 뜹니다.</li>
  <li>점에 마우스를 올리면 프로젝트명·측정 상태가 보이고, <b>클릭하면 시작/종료</b>됩니다.</li>
  <li>바는 드래그로 옮길 수 있고 위치가 저장됩니다.</li>
</ul>

<h3>6. 창 닫기 / 종료</h3>
<ul>
  <li>창의 <b>X</b>를 누르면 종료되지 않고 <b>트레이로 최소화</b>됩니다. (측정 계속)</li>
  <li>완전히 끄려면 트레이 아이콘 우클릭 &rarr; <b>종료</b>. 진행 중 작업은 현재 시각으로 자동 저장됩니다.</li>
</ul>

<h3>7. 트레이 아이콘 항상 보이게 (Windows)</h3>
<p>Windows는 트레이 아이콘을 ‘숨김(▲ 오버플로)’에 넣어둘 수 있습니다. 항상 보이게 하려면:</p>
<ul>
  <li><b>Windows 11</b>: 설정 &rarr; 개인 설정 &rarr; 작업 표시줄 &rarr; <b>기타 시스템 트레이 아이콘</b>에서 ‘WorkTimeTracker’를 <b>켜기</b>.
      또는 작업 표시줄의 <b>▲</b>를 눌러 펼친 뒤, 아이콘을 작업 표시줄로 <b>드래그</b>해 고정.</li>
  <li><b>Windows 10</b>: 설정 &rarr; 개인 설정 &rarr; 작업 표시줄 &rarr; <b>작업 표시줄에 표시할 아이콘 선택</b>에서 켜기.</li>
  <li><b>macOS</b>: 메뉴 막대 오른쪽에 항상 표시됩니다. (Command 키를 누른 채 드래그하면 위치 이동)</li>
</ul>

<h3>8. 데이터</h3>
<ul>
  <li><b>데이터 정리</b>: 전월 1일 이전 기록 삭제 (삭제 전 자동 백업).</li>
  <li>모든 데이터는 아래 JSON 파일 하나에 저장됩니다:</li>
</ul>
<p style="color:#555;"><code>{data_path}</code></p>
"""


class HelpDialog(QDialog):
    def __init__(self, tracker: Tracker, parent=None):
        super().__init__(parent)
        self.setWindowTitle("사용법")
        self.setMinimumSize(520, 560)

        layout = QVBoxLayout(self)
        browser = QTextBrowser()
        browser.setOpenExternalLinks(True)
        browser.setHtml(HELP_HTML.replace("{data_path}", str(tracker.storage.path)))
        layout.addWidget(browser)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        close_btn = QPushButton("닫기")
        close_btn.clicked.connect(self.accept)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)
