# 다른 Windows PC에서 v2 학습하기

> **현재 사용자는 v2 학습과 후속 검증을 완료했습니다.** 이 문서의 아래 내용은 새로 학습을 준비할 때의 과거 절차입니다. 지금 앱을 실행하려면 최신 `HANDOFF.md`와 `dist/LogGuard_AI_v2_validated_app.zip`을 사용하세요. 최신 앱은 기본 v2이고 v1 선택이 가능합니다. 기존 GitHub 학습 준비 Release에는 현재 학습된 v2 가중치가 자동 추가되지 않습니다.

2026-12-09 인계. **v1 학습·추가 연구·앱·외부 평가는 완료했고, v2는 구현과 무학습 검사까지만 끝났습니다. v2 학습은 사용자가 직접 시작합니다.**

이 저장소는 비공개입니다. 새 PC에서 저장소에 접근할 수 있는 GitHub 계정으로 로그인하세요.

## 1. 코드 받기

```powershell
git clone https://github.com/zzengmo/LogGuard-AI.git
cd LogGuard-AI
```

이미 받은 폴더가 있다면 변경 내용을 보존한 뒤 `git pull --ff-only`로 갱신합니다. 다른 PC의 `.venv`나 `.gpu-packages`를 복사하지 말고 이 PC에서 다시 설치합니다.

## 2. Python 환경 설치

Windows 64비트와 Python 3.12를 기준으로 준비했습니다. `py -3.12 --version`으로 확인하세요. SSD 여유 공간은 **50GB 이상을 권장**합니다. 입력 묶음의 압축 해제 공간 외에 약 1,487만 행의 v2 특징 배열·중간 파일·체크포인트가 추가로 생성됩니다. 실제 사용량은 실행 후 확인해야 합니다.

```powershell
$projectPython312 = py -3.12 -c "import sys; print(sys.executable)"
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1 -Python $projectPython312
```

NVIDIA GPU와 호환 드라이버가 있다면 다음을 추가로 실행합니다. 이 스크립트의 CUDA 13.0용 패키지는 기존 RTX 5060 Laptop에서 forward 검사까지 확인했습니다. 다른 GPU의 호환성은 설치 후 출력으로 확인하세요.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup_gpu.ps1
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,'tools'); import full_train; print(full_train.torch.__version__); print(full_train.DEVICE)"
```

GPU를 사용할 때 마지막 줄은 `cuda`여야 합니다. `cpu`로도 실행할 수 있지만 GPU 기준 예상 시간을 적용할 수 없습니다. 이 설치 명령들은 학습을 시작하지 않습니다.

## 3. 학습 입력 묶음 받기·복원하기

**[현재 v2 학습 인계 Release](https://github.com/zzengmo/LogGuard-AI/releases/tag/v2-training-handoff-2026-12-09)**의 Assets에서 `LogGuard-AI-v2-inputs.zip`을 받으세요. GitHub가 자동 제공하는 `Source code (zip)`은 학습 데이터가 아닙니다.

프로젝트 안에 `transfer\v2` 폴더를 만들고 받은 ZIP을 넣습니다.

```powershell
New-Item -ItemType Directory -Force .\transfer\v2 | Out-Null
# 받은 LogGuard-AI-v2-inputs.zip을 위 폴더에 넣은 뒤:
.\.venv\Scripts\python.exe tools\v2_handoff.py restore --directory .\transfer\v2
```

복원기는 Git의 `handoff/v2_transfer_manifest.json`에 기록한 ZIP·파일별 SHA-256과 크기를 검증하고 원래 mtime을 복원합니다. 기존 파일이 다른 내용이면 덮어쓰지 않고 중단합니다. 복원만 수행하며 모델을 학습하지 않습니다. ZIP을 일반 압축 해제로 풀기보다 위 명령을 사용하세요.

묶음에는 다음 입력이 들어 있습니다.

| 입력 | 복원 경로 | 수량·역할 |
| --- | --- | --- |
| DEDALE 원본 캐시와 추출 감사 기록 | `work/full/raw/` | 672시간, 14,640,624행; 기존 라벨 포함 |
| 원본 파트 목록 | `work/full/prepared_manifest.json` | 시간 분할과 전체 행 수 |
| RulePilot 관측 이벤트 XML 캐시 | `work/external/rulepilot/Simulated-Atomic-Test-with-Ground-Truth/ttp_logs/` | 13시나리오, XML64 26개 |
| 공개 정답과 이벤트의 연결 | `outputs/external/ground_truth_matches.csv` | 기존 외부 평가에서 확인한 이벤트 정답 |

**이 경로의 v2 학습에는 원본 27GB ZIP, ACME parquet 두 개, v1 특징 캐시·모델이 필요하지 않습니다.** 기존 원본 캐시를 재사용하는 경로입니다. 원본 자료의 출처·해시는 `handoff/data_manifest.json`, `outputs/external/protocol.json`에 남아 있습니다. EVTX·원본 ZIP부터 다시 재현하려는 경우에만 별도 다운로드·변환이 필요합니다.

Git clone에는 `work/`나 모델 바이너리가 없습니다. Git에 있는 진행률 JSON은 이전 PC의 기록이며 입력 복원 여부와 다릅니다. 과거 `handoff-2026-12-09` Release는 특징 생성 중단 시점 자료이므로 이번 복원에 사용하지 마세요.

현재 입력 ZIP은 **1,447,183,684바이트(약 1.45GB)**입니다. SHA-256은 `4bea7a2596f9531fb7f78f7c14c86f9add16529a5842d372129919394f5d3f54`이며 복원기가 자동으로 확인합니다.

## 4. 이 PC에서 준비 상태 확인

```powershell
.\.venv\Scripts\python.exe tools\v2_handoff.py check
powershell -NoProfile -ExecutionPolicy Bypass -File .\train_v2.ps1
```

첫 명령은 1,372개 입력의 해시를 검사합니다. 두 번째 명령은 **상태만 확인**하며 다음이 보여야 합니다.

```json
"inputs": {
  "ready": true,
  "parts": 685,
  "dedale_hours": 672,
  "rulepilot_scenarios": 13
}
```

`requires_user_training`과 실행 전 모든 `stages: false`는 정상입니다. `outputs/v2/readiness.json`의 준비 결과는 원래 PC의 기록이므로 실제 파일 확인은 위 명령을 기준으로 합니다.

`ready: false`이면 표시된 경로를 확인하세요. `prepared_manifest.json` 누락은 입력 묶음 미복원, XML64 누락은 묶음 일부 누락에 해당합니다. 새 PC에서 `resume.ps1 -Run -Rebuild`, 노트북 전체 실행, `full_extract.py`를 실행할 필요는 없습니다. 이들은 v1 전체 재현 경로입니다.

## 5. 사용자가 학습 시작

전원에 연결하고 절전·최대 절전으로 중단되지 않도록 설정한 뒤, 사용자가 다음 명령을 직접 실행합니다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\train_v2.ps1 -Run
```

공통 입력 685파트 생성 → 특징·과거 문맥 생성 → `nlp_context`, `no_text_context` 두 모델 각각 3 epoch → 보정·개발 평가 순으로 진행됩니다. 학습 표본 제한 없이 **모델당 epoch별 약 9,207,906행**을 사용합니다. 설정은 `configs/v2.json`입니다.

RTX 5060 Laptop 기준 앞서 안내한 **첫 실행 4~12시간은 실측하지 않은 거친 추정**입니다. 새 PC의 CPU·SSD·GPU, 문맥 중복 수에 따라 크게 달라집니다. 현재 코드로 학습 속도 벤치마크나 실제 v2 학습은 실행하지 않았습니다. 첫 epoch가 끝나면 그 PC의 실제 소요 시간을 기준으로 판단하세요.

다른 PowerShell 창에서 진행 파일을 볼 수 있습니다.

```powershell
$v2ProgressFiles = @('preparation_progress.json','feature_progress.json','training_progress.json','training_complete.json')
foreach ($name in $v2ProgressFiles) {
    $v2ProgressPath = Join-Path '.\outputs\v2' $name
    if (Test-Path -LiteralPath $v2ProgressPath) {
        Write-Output $name
        Get-Content -LiteralPath $v2ProgressPath -Raw -Encoding UTF8
    }
}
```

전처리·특징 생성의 `parts_done/parts_total`이 해당 단계의 진행률입니다. `training_progress.json`은 모델·epoch·배치 체크포인트 기록입니다. 한 단계의 685/685가 전체 학습 완료를 뜻하지 않습니다. 최종 완료 기준은 **`outputs/v2/training_complete.json`과 `outputs/v2/metrics.csv` 생성**, 종료 메시지입니다.

중단되면 **동일한 코드·설정·입력에서 같은 `train_v2.ps1 -Run` 명령**으로 재개합니다. 특징은 파트별, 모델은 200배치 및 epoch 끝의 체크포인트를 사용하므로 마지막 저장 이후 작업은 반복될 수 있습니다. 학습 중 `git pull`, 설정 수정, 캐시 삭제를 하지 마세요. 버전 불일치 오류가 나면 기존 `work/v2`, `outputs/v2`를 먼저 보존하고 원인을 확인합니다.

## 6. 완료 후 전달할 결과

다음 파일과 폴더를 이 PC에 보존합니다. 모델 바이너리·대용량 캐시는 Git으로 올리지 않습니다.

- `outputs/v2/metrics.csv`: 모델·출처·분할·오탐 예산별 TP/FP/FN·AP 등.
- `outputs/v2/deployment.json`, `training_complete.json`, `training_protocol.json`: 입력·모델 해시, 정책, 완료 근거.
- `outputs/v2/models/`: 두 모델과 보정 파일·재시작 체크포인트.
- `work/v2/`: 전처리·특징 캐시. 재개하려면 보존합니다.

`nlp_context`와 `no_text_context`를 같은 calibration 예산에서 비교하되 **실제 test FP/FPR도 함께 확인**하세요. 예산만 같고 실제 오탐이 다르면 동일 오탐에서의 NLP 개선으로 단정하지 않습니다. RulePilot은 과거 결과를 관찰한 개발 자료이고 DEDALE test도 과거 평가 자료입니다. 새 외부 일반화 성능을 주장하려면 새로운 독립 정답 자료가 필요합니다.

현재 `start.ps1`은 v1 앱을 실행하며 v2 학습 완료 후에도 자동으로 새 모델을 사용하지 않습니다. v2 추론은 `tools/v2_predict.py`로 수행합니다. v1 앱까지 새 PC에서 쓰려면 Release의 **별도 `LogGuard-AI-v1-models.zip`**을 프로젝트 루트에 풀고 `handoff/v1_model_manifest.json`의 해시를 확인하세요. v1 가중치는 v2 학습의 필수 입력이 아닙니다.

## 다음 작업자·Codex에게 전달할 문장

> 이 저장소의 AGENTS.md, handoff/V2_OTHER_PC.md, HANDOFF.md, handoff/status.json을 먼저 읽어. v1 결과와 외부 평가가 있고 v2는 구현·무학습 검증만 끝났어. 사용자 요청에 따라 다른 PC에서 학습할 예정이므로 자동으로 -Run, optimizer/backward, 대규모 v2 전처리를 실행하지 마. 입력 Release 복원과 해시·상태 확인까지만 도와줘. 학습 시작은 사용자가 직접 결정해. v2 성능 개선이나 새로운 블라인드 테스트 완료를 주장하지 마.
