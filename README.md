# LogGuard AI — 전체 데이터 프로젝트

> **2026-12-09 인계 상태:** 추출·정규화 완료, 특징 생성 **329/672시간(50.2%)**에서 중단. 전체 DEDALE 학습·최종 평가는 미완료입니다. 아래 실행·산출물 설명에는 완료 후 생성될 파일도 포함됩니다. 현재 PDF는 이전 20% 파일럿 설명서입니다. **다른 PC에서는 [HANDOFF.md](HANDOFF.md)를 먼저 읽으세요.**

체크포인트는 [GitHub Release](https://github.com/zzengmo/LogGuard-AI/releases/tag/handoff-2026-12-09)의 분할 파일로 별도 제공합니다. 다음 AI에게 전달할 요청문은 [NEXT_AGENT_PROMPT.txt](handoff/NEXT_AGENT_PROMPT.txt)에 있습니다.

```powershell
git clone https://github.com/zzengmo/LogGuard-AI.git
cd LogGuard-AI
# 체크포인트 Release와 원본 데이터 복원: HANDOFF.md 참고
./setup.ps1
./resume.ps1  # 상태 확인만 수행
```

Windows 이벤트의 명령줄·텍스트와 시간·프로세스 문맥을 결합하는 연구용 보완 탐지 프로젝트입니다.

- **메인:** [LogGuard_AI.ipynb](LogGuard_AI.ipynb). 핵심 데이터 처리·학습·평가·추론 코드가 셀 안에 직접 들어 있습니다.
- **파일럿 설명서(전체 실험 최종본 아님):** [프로젝트 설명 PDF](output/pdf/LogGuard_AI_설명서.pdf). 데이터 소개, 선택 근거, 파일럿 결과, 오류·한계와 실행 방법을 설명합니다. 전수 실행을 마치면 갱신됩니다.
- **최신 결과:** `outputs/full/`. 예전 표본 결과와 구분합니다.
- **이전 20% 파일럿:** `work/pilot_archive/`에 보존했습니다.

## 이번 전체 범위

`system_logs_winlogbeat.zip`의 **672개 시간별 bz2 모두**를 처리합니다. Windows 정답이 제공되는 **CLIENT1·CLIENT2의 전 기간·전 시간대 이벤트**를 사용합니다. 다른 장치에는 임의의 정상 라벨을 부여하지 않습니다.

**이벤트 20% 표집과 학습 5만 행 제한을 제거했습니다.** 클래스 2는 정답이 모호한 연관 이벤트여서 이진 학습·평가에서 제외하고 관측 문맥에는 사용합니다. 매 epoch 모든 원본 학습 행을 방문하고 양성 16개를 배치에 추가 재노출합니다. 평가에는 재노출/표집을 하지 않습니다.

ACME4도 학습 구간 전체를 사용합니다. 공식 테스트 1,092,559행을 전부 읽고, 동일 입력·정답의 반복 프로세스 19행을 정리한 1,092,540개 고유 프로세스를 평가합니다. 공식 테스트가 학습보다 과거라는 조건을 공개합니다.

## 실행

1. 데이터 4개를 메인 노트북과 같은 폴더에 둡니다.
2. `./setup.ps1`로 Python 3.12 공통 환경을 준비합니다. 이 작업 폴더의 `.venv`는 이미 준비되어 있습니다.
3. 지원 NVIDIA GPU는 `./setup_gpu.ps1`로 별도 CUDA용 PyTorch를 준비합니다. 이 PC의 RTX 5060용 패키지는 `.gpu-packages`에 설치되어 있습니다. CPU 환경은 유지됩니다.
4. **새 .venv 커널**에서 메인 노트북을 위에서 아래로 실행합니다. 같은 설정의 완료 캐시/모델은 재사용합니다. 모델을 다시 학습하려면 첫 설정의 `FORCE_RETRAIN=True`를 사용합니다.

편집기 없이 실행:

```powershell
.venv/Scripts/python.exe tools/execute_notebook.py
```

PDF만 재생성:

```powershell
.venv/Scripts/python.exe tools/build_full_report.py
```

전체 로그 해독은 오래 걸립니다. `work/full/`의 시간대별 체크포인트로 재시작할 수 있습니다. 원본·전처리·특징 설정을 바꾸면 버전/캐시를 구분하고 하위 학습·보정·평가를 다시 수행하세요. 원본은 변경하지 않습니다.

## 새 로그의 보완 경보

시간순 Winlogbeat JSONL을 입력합니다. 모든 입력 이벤트를 점수화합니다.

```powershell
.venv/Scripts/python.exe tools/full_predict.py --input logs.jsonl --output outputs/alerts.jsonl --budget 0.001
```

`--alerts-only`는 모든 이벤트를 계산한 후 경보 행만 저장합니다. 예산은 `0.01`, `0.001`, `0.0001` 중 하나입니다. 노트북에서는 `FullLogGuardDetector`를 직접 사용할 수 있습니다. 기본 `complement_union`, 개별 `deep_full`, `structured_baseline` 모드를 제공합니다.

입력은 시각 순서여야 합니다. 호출 사이 최근 문맥을 유지하며 시간 역전은 중단합니다. 로그의 명령을 실행하거나 파일을 삭제·차단하지 않습니다. 위험 원점수는 감염 확정 또는 감염 확률이 아닙니다.

## 결과와 확인

- `outputs/full/archive_coverage.json`: 처리한 672개 시간대, 원본/대상 행 수, 표집 없음
- `outputs/full/archive_sha256.json`: 27GB 원본 전체 SHA-256
- `outputs/full/training_audit.json`: 모델별 원본 학습 행/epoch, 실제 epoch·장치·행 제한 없음
- `outputs/full/dedale_metrics.csv`: 모든 모델·분할·오탐 예산의 정확도/재현율/정밀도/FPR/AP
- `outputs/full/dedale_complement_analysis.json`: 추가·상실 TP, 순변화, 불확실성, 기존 파일럿 노출
- `outputs/full/new_test_rows_metrics.csv`: 이전 파일럿 밖에 새로 추가된 행의 진단
- `outputs/full/acme_metrics.csv`: ACME 전수 결과
- `outputs/full/acme_process_error_analysis.csv`: 프로그램별 오탐 분석
- `outputs/full/validation_checks.json`: 범위·학습 행 수·전체 문맥·저장 추론의 최종 검증
- `outputs/full/models/`: 모델·전처리·예산별 임계값
- `outputs/full/demo/`: 실제 테스트 리플레이와 무해한 JSONL 기능 예제

진행 중에는 `outputs/full/*_progress.json`과 `work/full_*.log`에서 단계를 확인할 수 있습니다.

## 결과 해석

주 비교는 calibration 배경의 FPR 1%를 공통 예산으로 사용하고 0.1%·0.01%도 계산합니다. 실제 테스트 FPR은 분포 변화로 달라질 수 있습니다. 테스트 ROC의 동일 FPR 성능은 사후 비교이며 운영 임계값이 아닙니다.

정상 비중이 높아 정확도만으로 성능을 판단하지 않습니다. 공격 이벤트 탐지율·경보 정밀도·실제 FP 건수·텍스트 제거 결과를 함께 봅니다. 같은 공격 실행의 수천 이벤트를 수천 독립 공격으로 해석하지 않습니다.

상용 백신/EDR의 실제 미탐 정답, 제로데이 정답이나 실시간 OS 수집 서비스는 제공되지 않았습니다. 이 프로젝트는 재현 가능한 연구·전수 평가·보완 경보 추론의 완성 범위입니다. NLP 또는 전수 학습이 모든 분포의 성능을 개선했다고 주장하지 않습니다.

## 출처

- DEDALE: https://dedale.inria.fr/download.html · https://doi.org/10.57745/Y5JLDG
- LLNL ACME: https://gdo-wintap.llnl.gov/ · https://gdo168.llnl.gov/data/ACME4/gold/
- 라벨 정의: https://github.com/llnl/Wintap-PyUtil/blob/main/README-Labels.md
- 수업 참고: 사용자가 제공한 `NLP.pdf`, `카운트기반의단어표현_추가.pdf`

데이터 사용·재배포에는 제공처 조건과 출처 표시를 따릅니다.
