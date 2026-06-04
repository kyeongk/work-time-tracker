# WorkTimeTracker

각 사용자의 노트북에서 개별 실행되는 로컬 작업시간 측정 프로그램입니다.
프로젝트별로 버튼을 눌러 작업 시간을 측정하고, 모든 데이터는 **로컬 JSON 파일 하나**에 저장됩니다.
DB는 사용하지 않으며 Windows / macOS를 모두 지원합니다 (Python + PySide6).

---

## 주요 기능

- **프로젝트 관리**: 추가 / 이름 수정 / 삭제(비활성화)
  - 삭제는 실제 삭제가 아니라 `isActive=false` 처리 → 과거 로그 표시가 깨지지 않음
  - 로그에는 프로젝트명이 아니라 `projectId`만 저장 → 이름을 바꾸면 과거 기록도 새 이름으로 표시
- **시간 측정**: 프로젝트 버튼 클릭으로 시작, 다시 클릭으로 종료
- **측정 모드 2종**
  - **단일 측정(single)**: 한 번에 한 프로젝트. 다른 프로젝트를 누르면 기존 측정은 자동 종료
  - **동시 측정(multi)**: 여러 프로젝트 동시 측정. 각 프로젝트를 개별 종료
- **즉시 저장**: 작업 시작/종료 시마다 JSON에 바로 저장 (강제 종료 대비)
- **세션 복구**: 비정상 종료로 남은 측정 상태를 앱 시작 시 복구
- **종료 시 자동 저장**: 진행 중 작업을 현재 시각으로 자동 종료 후 저장 (설정으로 on/off)
- **날짜별 통계**: 프로젝트별 합계 / 총 측정 시간 / 순수 작업 시간 / 중복 측정 시간
  - 자정을 넘는 로그는 날짜별로 분할 계산
- **데이터 정리**: 전월 1일 이전 로그 삭제 (정리 전 자동 백업)
- **시스템 트레이**: 창을 닫으면 트레이로 최소화, 트레이 메뉴에서 완전 종료

---

## 설치 방법

Python 3 (3.9+ 권장) 필요.

```bash
pip install -r requirements.txt
```

`requirements.txt`:

```
PySide6>=6.5.0
```

---

## 실행 방법

```bash
python worktime_tracker/main.py
```

---

## 데이터 저장 위치

OS별 Documents 폴더 아래에 저장됩니다.

- **Windows**: `~/Documents/WorkTimeTracker/worktime-data.json`
- **macOS**: `~/Documents/WorkTimeTracker/worktime-data.json`

저장은 파일 손상 방지를 위해 **임시 파일(`worktime-data.tmp`)에 먼저 쓴 뒤 원본으로 원자적 교체**하는 방식입니다.

데이터 정리 시 백업 파일이 같은 폴더에 생성됩니다:

```
worktime-data.backup-20260602-153000.json
```

### JSON 구조

```json
{
  "version": 1,
  "settings": { "trackingMode": "single", "autoStopOnExit": true },
  "projects": [
    { "id": "p_...", "name": "A 프로젝트", "isActive": true,
      "createdAt": "2026-06-02T09:00:00", "updatedAt": "2026-06-02T09:00:00" }
  ],
  "activeSessions": [
    { "sessionId": "s_...", "projectId": "p_...", "startTime": "2026-06-02T09:30:00" }
  ],
  "logs": [
    { "id": "l_...", "projectId": "p_...",
      "startTime": "2026-06-02T09:30:00", "endTime": "2026-06-02T10:45:00",
      "durationSeconds": 4500, "createdAt": "2026-06-02T10:45:00" }
  ]
}
```

---

## 통계 계산 방식

동시 측정 시 시간이 겹칠 수 있으므로 세 가지로 구분합니다.

```
A: 09:00 ~ 10:00
B: 09:30 ~ 10:30

총 측정 시간   = 각 로그 durationSeconds 합            → 2시간
순수 작업 시간 = 구간들을 병합한 전체 길이             → 1시간 30분
중복 측정 시간 = 총 측정 시간 - 순수 작업 시간          → 30분
```

자정을 넘는 로그(`2026-06-02 23:30 ~ 2026-06-03 01:00`)는 날짜별로 분할:

```
2026-06-02: 30분
2026-06-03: 1시간
```

---

## 파일 구조

```
worktime_tracker/
 ├─ main.py            # 실행 진입점 (import 경로 설정 후 app.run)
 ├─ app.py             # QApplication 초기화, 메인 윈도우/트레이 연결
 ├─ models.py          # Project / ActiveSession / WorkLog 모델
 ├─ storage.py         # JSON 로드/저장, 안전 저장, 기본 데이터
 ├─ tracker.py         # 프로젝트/세션/로그 관리, 단일·동시 모드
 ├─ statistics.py      # 날짜별 통계, 구간 병합, 자정 분할
 ├─ cleanup.py         # 전월 1일 이전 로그 정리, 백업
 └─ ui/
     ├─ main_window.py     # 메인 화면, 트레이, 갱신 루프
     ├─ project_dialog.py  # 프로젝트 추가/수정
     ├─ stats_window.py    # 날짜별 통계
     └─ settings_dialog.py # 설정
 └─ assets/icon.png    # 트레이/창 아이콘 (없으면 실행 시 자동 생성)
```

UI 코드와 비즈니스 로직을 분리했습니다. 측정/통계/정리 로직은 PySide6에 의존하지 않습니다.

---

## Windows 패키징 (.exe)

[PyInstaller](https://pyinstaller.org/) 사용. 빌드 설정은 `worktime_tracker.spec`에 들어 있습니다.

```bash
pip install pyinstaller
pyinstaller worktime_tracker.spec --noconfirm
```

- 결과물: **`dist/WorkTimeTracker.exe`** (단일 파일, 콘솔 없음) — 이 파일 하나만 전달하면 됩니다.
- 받는 사람은 Python 설치 없이 더블클릭으로 실행. 데이터는 본인 `~/Documents/WorkTimeTracker/`에 저장됩니다.
- 아이콘은 `assets/icon.ico`(다중 해상도)를 사용합니다. `icon.png`에서 다시 만들려면 멀티 사이즈로 변환하세요.
- 처음 실행 시 Windows SmartScreen 경고가 뜰 수 있습니다(서명 안 된 exe). "추가 정보 → 실행"으로 진행하거나 배포용은 코드 서명하세요.

> 체크박스/라디오/드롭다운 아이콘은 실행 시 임시 폴더(`%TEMP%/worktime_tracker_assets`)에 생성됩니다. 번들 폴더가 읽기 전용이어도 안전합니다.

---

## macOS 패키징 (.app)

PyInstaller 사용 (경로 구분자는 `:`):

```bash
pip install pyinstaller
pyinstaller --noconfirm --windowed --name "WorkTimeTracker" \
  --add-data "worktime_tracker/assets:assets" \
  --icon worktime_tracker/assets/icon.icns \
  worktime_tracker/main.py
```

- 결과물: `dist/WorkTimeTracker.app`
- macOS 아이콘은 `.icns` 형식 권장 (`iconutil` 또는 온라인 변환기로 png → icns)
- 서명/공증(notarization) 없이 배포하면 첫 실행 시 Gatekeeper 경고가 뜰 수 있습니다.
  우클릭 → 열기로 실행하거나, 배포용은 `codesign` / `notarytool`로 서명하세요.

---

## 사용 팁

- **창 닫기(X)**: 종료되지 않고 트레이로 최소화됩니다. 측정은 계속됩니다.
- **완전 종료**: 트레이 아이콘 우클릭 → "종료". 진행 중 작업은 현재 시각으로 자동 저장됩니다.
- **측정 모드 변경**: 설정 화면에서 단일/동시 선택.
- **데이터 정리**: 메인 화면 하단 "데이터 정리" 버튼. 실행 전 확인창 + 자동 백업.

---

## 작성자

- **kyeongk** — [github.com/kyeongk](https://github.com/kyeongk)
