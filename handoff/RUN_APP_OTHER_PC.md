# 다른 Windows PC에서 바로 사용하기

## 최신 로컬 최종 통합본

`dist/LogGuard_AI_final_team_app.zip`이 재학습 없는 팀 통합본입니다. 이 ZIP을 새 폴더에 풀고 아래 Python 3.12 설치·`start.ps1` 명령을 사용하세요. 기존 GitHub의 `v2-validated-app-2026-12-09`는 직전 버전이며 새 기능이 자동 반영되지 않습니다.

추가 기능은 **전체 이벤트 / 사건 상세의 프로세스 과거 근거**와 **5분 구간 탭**입니다. 연구 결과 화면에서 최종통합 PDF를 받을 수 있습니다. 현재 PDF는 43쪽 종합 상세판이며 18쪽 요약본도 별도로 보존했습니다. 모델·경보는 보존했고 새 학습은 없습니다. 노트북 전체 실행이나 `train_v2.ps1 -Run`은 앱 사용에 필요하지 않습니다.

ZIP의 `app_bundle_manifest.json`으로 파일을 검증합니다. 모델 포함 묶음은 개인 로그·데이터·환경·학습 캐시·optimizer 체크포인트를 포함하지 않습니다. 상세한 통합 범위는 `HANDOFF.md`와 최종 PDF를 확인하세요.

이하 Release 주소와 설명은 직전 배포본의 기록입니다. 최신 ZIP을 받았다면 아래 **2. Python 환경 준비**부터 진행하세요.

현재 배포는 **사용자가 학습한 v2 + 오탐 분석 + 새 외부 평가 + 앱 연결을 완료한 실행본**입니다. 모델은 이미 학습되어 있어 추론·앱 실행에 원본 27GB 데이터나 학습 캐시가 필요하지 않습니다.

## 1. 실행 ZIP 받기

[최신 실행 Release](https://github.com/zzengmo/LogGuard-AI-Releases/releases/tag/v2-validated-app-2026-12-09)를 엽니다. **실행 ZIP은 비공개 배포 저장소**에 있으므로 `zzengmo` 계정 또는 이 저장소에 접근 권한이 있는 GitHub 계정으로 로그인해야 합니다. 공개 소스 저장소와 실행 ZIP의 저장소가 다릅니다.

Assets의 **`LogGuard_AI_v2_validated_app.zip`**을 내려받아 **새 폴더**에 압축을 풉니다. GitHub가 자동 제공하는 `Source code (zip)`에는 모델 바이너리가 없으므로 실행 ZIP을 선택하세요. 이 ZIP에는 코드, v1/v2 추론 가중치, 보정 정책, 평가 결과, 메인 노트북, 설명 PDF와 파일별 SHA-256 목록이 들어 있습니다.

과거 `handoff-2026-12-09`와 `v2-training-handoff-2026-12-09`는 이전 체크포인트·학습 준비 자료입니다. 지금 바로 앱을 사용할 때는 **`v2-validated-app-2026-12-09`**를 사용합니다.

## 2. Python 환경 준비

Windows 64비트와 **Python 3.12**를 준비합니다. PowerShell에서 ZIP을 푼 프로젝트 폴더로 이동한 뒤 실행합니다. 첫 설치에는 패키지 다운로드를 위한 인터넷이 필요합니다.

```powershell
py -3.12 --version
$projectPython312 = py -3.12 -c "import sys; print(sys.executable)"
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1 -Python $projectPython312
```

Python Launcher의 `py`가 없는 경우 `setup.ps1 -Python`에 설치한 Python 3.12 실행 파일의 전체 경로를 지정합니다. 다른 PC의 `.venv`·`.gpu-packages`를 복사하지 않고 이 PC에서 환경을 새로 만듭니다. 기본 CPU 환경으로 실행할 수 있으며 GPU 설치는 선택입니다.

## 3. 앱 실행

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

브라우저에서 **http://127.0.0.1:8765**를 엽니다. 기본 모델은 검증한 v2이며 화면의 **분석 모델**에서 v1으로 전환할 수 있습니다. 포트가 사용 중이면 `start.ps1 -Port 8766`을 사용합니다.

- **샘플 분석**은 무해한 메모장 시연 로그를 사용합니다. 경보가 나오는 경우도 그대로 보존하며 실제 감염이나 성능 지표를 의미하지 않습니다.
- **연구 결과**에서 같은 새 외부 자료의 v1/v2 탐지·오탐을 확인합니다. v2 탐지율은 27.29%, 실제 외부 오탐률은 4.24%였습니다. 새 PC에서 같은 성능을 보장하지 않습니다.
- **실시간 수집 시작**은 사용자가 필요할 때 누릅니다. Sysmon 미설치·Security 읽기 권한 부족 등은 수집 상태에 표시합니다. 이 앱은 감사 정책 변경·설치·명령 실행·차단을 수행하지 않습니다.

학습 명령인 `train_v2.ps1 -Run`은 실행할 필요가 없습니다. 모델과 정책의 해시가 다르면 원본 배포 ZIP과 코드 버전을 다시 확인하세요.

## 파일과 기록 위치

| 경로 | 내용 |
| --- | --- |
| `LogGuard_AI.ipynb` | 기존 실행 결과와 최신 v2 코드·후속 검증 |
| `output/pdf/LogGuard_AI_v2_검증_앱연결.pdf` | 데이터 소개·분석 근거·실제 결과·한계·사용법 |
| `outputs/posttrain/` | 외부 평가와 오탐 분석 근거 |
| `app_bundle_manifest.json` | ZIP에 든 파일별 SHA-256 |
| `work/live/`, `work/live_v2/` | 실행 후 이 PC에서 생성되는 모델별 개인 기록 |

개인 로그와 새 PC의 실행 기록은 배포 ZIP이나 GitHub에 포함하지 않습니다. 이번 배포본에도 원본 데이터·개인 로그·가상 환경·학습 캐시·optimizer 체크포인트를 넣지 않았습니다.

개발용으로는 최신 Git 저장소를 새 폴더에 clone하고, 같은 배포 ZIP의 `outputs/full/models/`와 `outputs/v2/models/`를 함께 준비하면 됩니다. Git clone만으로는 모델 바이너리가 복원되지 않습니다. 가장 간단한 사용 방법은 위 실행 ZIP을 새 폴더에 푸는 것입니다.
