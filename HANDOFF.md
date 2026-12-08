# 다른 컴퓨터에서 이어서 작업하기

기록일: **2026-12-09, 한국 시간**. 이번 작업은 저장·이전 준비만 수행했다. 사용자가 실험 진행을 중단했으므로 학습이나 특징 생성을 새로 실행하지 않았다.

## 지금까지 실제로 끝난 것

| 단계 | 확인된 상태 | 근거 |
| --- | --- | --- |
| DEDALE 원본 읽기 | 672/672시간, 원본 188,115,925줄 확인 | `outputs/full/archive_coverage.json` |
| 대상 Windows 이벤트 추출 | CLIENT1·CLIENT2의 14,640,624행 | 같은 파일, `dedale_extraction_audit.csv` |
| 정답 연결 | 클래스 1: 9,566개, 클래스 1+2: 10,593개 전부 연결 | `outputs/full/dedale_join_audit.json` |
| 정규화·전체 학습 구간 IDF | 672/672시간 완료, 학습 문서 9,016,736개 | `outputs/full/preprocessing_audit.json` |
| 특징·문맥 생성 | **329/672시간, 7,353,161/14,640,624행(50.2%)** | `feature_progress.json`, `features/checkpoint.joblib`의 part_number=328 |
| 전체 DEDALE 모델 학습·평가 | **아직 실행 완료되지 않음. 최종 정확도 없음** | `training_audit.json`, `evaluation_complete.json` 없음 |
| ACME 전체 실험 | 완료. 학습 541,959행, 고유 테스트 1,092,540행 | `outputs/full/acme_complete.json`, `acme_metrics.csv` |
| 메인 노트북 | 40셀 전체 파이프라인 코드 작성, 전체 실행·출력 저장은 미완료 | `LogGuard_AI.ipynb` |
| 설명 PDF | **이전 20% 파일럿 설명서**. 전체 실험 최종본은 아직 생성하지 않음 | `output/pdf/LogGuard_AI_설명서.pdf` |

ACME의 `ACME_struct_text`, 보정 오탐 예산 1%에서 테스트 정확도는 약 **86.21%**, 재현율 71.72%, 정밀도 0.56%, 실제 테스트 FPR 13.77%였다. 보정 구간의 1% 오탐 조건이 다른 분포의 테스트에서 유지되지 않았다. 이 값을 전체 DEDALE 모델 성능이나 실사용 성능이라고 소개하면 안 된다. 공식 테스트는 학습보다 과거이며 정확히 같은 입력·정답의 중복 19행만 제거했다. 자세한 실제 값은 CSV를 읽는다.

## 새 PC에서 준비할 것

GitHub에는 코드, 노트북, 작은 결과표, 파일럿 PDF, 이 문서를 보관한다. **Git clone만으로 원본 데이터와 실행 중 체크포인트가 생기지는 않는다.** [체크포인트 Release](https://github.com/zzengmo/LogGuard-AI/releases/tag/handoff-2026-12-09)에서 같은 계정으로 로그인해 모든 조각과 `state_manifest.json`을 내려받는다. 로컬 묶음 위치는 `transfer/`다.

```powershell
git clone https://github.com/zzengmo/LogGuard-AI.git
cd LogGuard-AI
# Python 3.12 설치 후, 다운로드한 모든 조각을 transfer 폴더에 모은다.
python tools/transfer_state.py restore --directory transfer
./setup.ps1 -Python python
./setup_gpu.ps1                 # 지원되는 NVIDIA GPU가 있을 때
./resume.ps1                   # 상태 확인만 한다. 실험을 시작하지 않는다.
```

Windows에서 스크립트 실행 정책으로 막히면 `powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1`처럼 **해당 PowerShell 프로세스에만** 실행 옵션을 지정한다. 상태 확인도 `powershell -NoProfile -ExecutionPolicy Bypass -File .\resume.ps1`로 실행할 수 있다. 컴퓨터 전체의 실행 정책을 바꿀 필요는 없다.

이전 묶음에는 `work/full/` 전체(현재 약 6.2GB), 과거 파일럿 보존본, 현재 결과·모델, 라벨 ZIP과 ACME Parquet 2개를 넣는다. **27.1GB `system_logs_winlogbeat.zip`은 포함하지 않는다.** 원래 PC에서 같은 이름으로 프로젝트 루트에 복사하거나 다음 명령으로 원제공처에서 받는다. 디스크에는 원본·캐시·가상 환경을 함께 저장할 여유가 필요하다.

```powershell
python tools/download_data.py --only system_logs_winlogbeat.zip
python tools/project_status.py --verify-data
```

다운로드·복원 도구는 데이터의 SHA-256을 검사하고 원래 수정 시각을 복구한다. ACME 캐시 키가 원본 수정 시각을 포함하므로 이 처리가 필요하다. 탐색기로 파일을 복사했다면 `project_status.py --verify-data --restore-data-times`를 실행한다. 동일한 내용의 데이터임을 먼저 확인한 뒤 시각을 복구한다.

이전 묶음을 받지 못했을 때도 원본 4개를 다운로드하면 재생성할 수 있다. 그 경우 이미 완료한 추출·정규화·특징 계산을 다시 해야 한다. 다른 PC로 `.venv/`, `.gpu-packages/`, `.uv-cache/`를 복사하지 말고 설치 스크립트로 만든다.

## 실험을 다시 진행하기로 했을 때

사용자 또는 다음 작업자가 재개를 결정한 뒤에만 실행한다.

```powershell
./resume.ps1 -Run               # 복원한 329번째 구간 뒤에서 재개
# 캐시가 전혀 없는 경우:
./resume.ps1 -Run -Rebuild
```

`-Run`은 특징 생성 → 전체 학습 → 전체 평가 → ACME 캐시 확인 → 검증 → 그림·노트북 전체 실행·PDF 생성 순으로 진행한다. 실패하면 다음 단계로 넘어가지 않는다. 기본 `FORCE_RETRAIN=False`를 유지한다. 기존 단계의 대기용 워커를 여러 개 동시에 띄우지 않는다. 노트북을 메인으로 직접 실행해도 되지만 현재까지 모든 셀이 실행 완료된 노트북이라고 오해하지 않는다.

27GB ZIP을 받는 동안에도 이전 묶음과 실행 환경이 준비되어 있으면 `.venv/Scripts/python.exe tools/full_features.py`로 **현재 특징 생성 단계만** 재개할 수 있다. 이 단계는 복원한 정규화 파일을 사용한다. 전체 재생성과 최종 노트북 실행에는 원본 4개를 모두 준비한다.

남은 완료 조건은 전체 DEDALE 결과와 동일 보정 FPR 예산의 기준 모델/결합 모델 비교, 실제 테스트 FPR·추가/상실 TP·미학습 구간 진단, 저장 모델 추론 검증, 오류 없는 메인 노트북 전체 실행, 실제 결과를 반영한 한국어 PDF 생성 및 페이지 시각 검수다. `outputs/full/completion_manifest.json`만으로 PDF 시각 검수를 생략하지 않는다.

## 설계와 재현 조건

- 원본은 DEDALE Windows 로그+별도 정답, ACME4 Wintap 프로세스 요약이다. `handoff/data_manifest.json`에 출처·크기·해시·수정 시각을 저장했다. 수업 PDF는 참고 자료이며 다음 PC 실행에 필요하지 않다.
- DEDALE은 전 기간의 라벨 제공 호스트 2대만 사용한다. 다른 장치를 임의로 정상 처리하지 않는다. 클래스 1은 양성, 클래스 2는 이진 학습·평가에서 제외하고 관측 문맥에만 허용한다.
- UTC 절대 날짜로 train < 2025-01-09, tune=01-09, calibration=01-10, test >= 01-11로 분리한다. 정답·계정·GUID·시각 식별자의 누출을 제한한다.
- NLP: 65,536차원 해싱 1–2그램, 전체 학습 문서 IDF, 64차원 고정 희소 투영. 과거 5개/600초, 같은 호스트·분할의 엄격히 이전 이벤트와 부모 프로세스 문맥을 결합한다.
- SGD 기준 모델, 구조/텍스트/시간/부모 분기 제거 비교, GRU 모델과 다중 시드가 구현되어 있다. 매 epoch 모든 원본 학습 행을 사용한다. 추가 양성 replay는 학습에서만 사용하고 평가를 표집하지 않는다.
- 특징 버전과 `prepared_manifest.json` 바이트가 체크포인트 서명을 결정한다. 재개 전에 정규화·특징 설정을 바꾸지 않는다. 바꿀 때는 기존 캐시를 보존하고 별도 버전으로 재생성한다.
- 이전 PC: Windows, Python 3.12, RAM 16GB, RTX 5060 8GB. CPU 환경은 `requirements.txt`, 별도 GPU 환경은 `requirements-gpu.txt`. GPU 실행은 torch 2.14.1+cu130으로 기능 검증했다. 실제 DEDALE 전체 학습 성능은 아직 검증하지 못했다.
- `tools/test_full_pipeline.py`의 작은 실제 입력 기능 검사는 통과했다. 이 검사는 전체 데이터 학습·평가 또는 모델 성능 검증을 대신하지 않는다.

## 파일 찾아보기

| 파일 | 용도 |
| --- | --- |
| `AGENTS.md` | 다음 코딩 에이전트가 먼저 읽을 작업 지침 |
| `handoff/NEXT_AGENT_PROMPT.txt` | 다음 AI에게 붙여 넣을 실험 재개 요청문 |
| `handoff/status.json` | 이번 중단 시점의 기계 판독 상태 |
| `tools/project_status.py` | 실행 없이 파일·단계·데이터 확인 |
| `tools/transfer_state.py` | 체크포인트 묶음 생성·무결성 검사·복원 |
| `tools/download_data.py` | 원본 4개의 출처 다운로드·해시 검사 |
| `tools/full_features.py` | 현재 이어갈 단계, 시간대별 체크포인트 |
| `tools/full_train.py`, `full_evaluate.py` | 전체 학습 및 보정·테스트 평가 |
| `tools/full_validate.py`, `finalize_full_project.py` | 최종 검증·산출물 생성 |

`outputs/` 바로 아래 결과와 완료 표시는 **이전 파일럿**이다. 현재 전체 실험은 반드시 `outputs/full/`을 기준으로 판단한다. 오래된 프로세스 ID·실행 세션은 재개할 수 없다. 디스크 체크포인트로 새 프로세스를 시작해야 한다.
