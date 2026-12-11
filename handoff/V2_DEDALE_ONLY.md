# v1과 같은 DEDALE로 v2 다시 학습하기

**현재 완료 상태:** 사용자가 3 epoch 학습·내부 평가를 완료했다. 기본 보정 예산 0.01%에서 내부 TP 641/703·FP 280, 후속 외부 TP 4,983/16,547·FP 5,755/47,991이다. 외부 재현·비교·한계는 [V2_DEDALE_EXTERNAL.md](V2_DEDALE_EXTERNAL.md)를 따른다. 아래 준비·중단 복구 설명은 재현을 위한 역사적 기록이다.

2026-12-11. 사용자가 직접 실행하는 별도 실험이다. 준비 과정에서 실제 학습, optimizer/backward, 전수 전처리를 실행하지 않았다. 기존 앱의 모델과 v1·기존 v2 결과는 그대로 사용한다.

## 지금 이 PC에서 시작

프로젝트 폴더 `C:\Users\kdt66\Desktop\LOG Trapic`에서 PowerShell을 연다.

```powershell
# 상태만 확인. 학습/전처리를 시작하지 않는다.
powershell -NoProfile -ExecutionPolicy Bypass -File .\train_v2_dedale.ps1

# 사용자가 실제 학습 시작
powershell -NoProfile -ExecutionPolicy Bypass -File .\train_v2_dedale.ps1 -Run
```

**이번 실험에는 `train_v2_dedale.ps1`을 쓴다.** 기존 `train_v2.ps1`은 DEDALE+RulePilot 실험용이다.

새 다운로드 없이 기존 `work/full/raw/*.parquet` 672개와 `work/full/prepared_manifest.json`을 읽는다. 다른 PC에서는 이 원본 캐시와 manifest를 함께 복사하고 기존 `setup.ps1`로 환경을 준비한다. 모델 가중치·개인 로그·환경 전체를 공개 Git에 올리지 않는다.

## 실행 순서와 진행 확인

| 단계 | 화면 표시 | 실제 작업 |
| --- | --- | --- |
| 1 | `1/5 canonical preparation`, `DEDALE canonical ... / 672` | 원본 캐시에서 관측 필드 추출·마스킹·512바이트 입력 변환 |
| 2 | `2/5 causal features`, `v2 features ... / 672` | 엄격한 과거·같은 호스트의 최근 5개 이벤트와 부모 문맥 연결 |
| 3 | `3/5 NLP training: 3 epochs`, `epoch ... rows ...` | NLP 모델 하나를 모든 이진 학습 행으로 3 epoch 학습 |
| 4 | `4/5 calibration and internal evaluation` | 보정 배경으로 임계값 고정 후 tune/calibration/test 추론 |
| 5 | `5/5 v1 comparison and frozen file verification` | 저장 v1 결과와 비교표 작성·기존 파일 해시 재확인 |

전처리 672/672는 **해당 단계** 완료다. 마지막 `DEDALE-ONLY COMPLETE`와 `outputs/v2_dedale_only/training_complete.json`이 전체 완료 근거다. 모델 파일만 생긴 상태는 보정·평가까지 끝났다는 뜻이 아니다.

학습 창을 유지한 상태에서 다른 PowerShell 창으로 상태만 확인할 수 있다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\train_v2_dedale.ps1
```

상태 출력의 `progress`에 현재 단계, 완료 시간대 수 또는 epoch·원본 행 진행률이 나온다. 오래 걸리는 추론 구간에는 행 진행률 대신 단계가 표시된다. 상태 확인 창을 반복 실행해도 학습을 시작하지 않는다.

중단하면 **같은 `-Run` 명령**으로 재개한다. 원본 캐시/설정/실행기를 바꾸면 다른 실험으로 판단해 덮어쓰기를 거부한다. 실행 창 두 개가 같은 실험을 동시에 쓰지 못하게 잠근다. 특징은 시간대별, 학습은 200 batch마다와 epoch 종료 시 체크포인트가 저장되어 마지막 미저장 구간은 반복할 수 있다. 완료된 실험은 검증 후 재사용한다.

## 학습 데이터와 공정 비교 범위

RulePilot과 Cerberus는 **학습·모델 선택·보정·내부 테스트에서 모두 제외**한다. 기존 혼합 데이터 v2의 가중치나 특징 캐시를 가져오지 않고 새 모델을 초기화한다. 원본 DEDALE의 UTC 시간 분할을 v1과 동일하게 사용한다.

| 분할 | 범위 UTC | 배경 0 | 공격 표시 1 | 문맥 전용 2 | 이진 학습/평가 행 |
| --- | --- | ---: | ---: | ---: | ---: |
| train | 2025-01-09 이전 | 9,008,681 | 8,055 | 640 | 9,016,736 |
| tune | 2025-01-09 | 647,139 | 195 | 0 | 647,334 |
| calibration | 2025-01-10 | 645,176 | 613 | 224 | 645,789 |
| test | 2025-01-11 이후 | 4,329,035 | 703 | 163 | 4,329,738 |

모든 관측 행 14,640,624개를 유지한다. 라벨 제공 두 호스트만 사용하고 클래스 2는 문맥에는 남기되 손실/이진 성능 계산에서 제외한다. `tune` AP로 epoch를 선택하고 `calibration` 배경만으로 행위군별 임계값을 정한다. 테스트 점수 계산 전에 보정 파일을 저장한다.

v2의 기존 UTF-8 바이트 임베딩·CNN·Transformer, 과거 GRU·부모 문맥·잔차 결합과 학습 하이퍼파라미터를 그대로 재사용한다. 손실 가중치도 동결한 루틴으로 **새 DEDALE train만 사용해** 다시 계산한다. 기존 코드의 두 출처 가중치 분모를 유지하고 실제 출처 1의 행은 0개다. 설정의 `background_confidence.rulepilot`은 동결 루틴 호환용 상수이며 RulePilot 파일/행을 불러오는 설정이 아니다.

이번에는 `nlp_context` 하나만 학습한다. 추가 무텍스트 모델 학습은 포함하지 않는다. 새 데이터 추가 효과를 제외한 **전체 방식 비교**이며, 전처리·입력·학습 방식이 다른 상태라 Transformer만의 효과나 NLP 단독 기여를 분리한 실험은 아니다. 기존 테스트를 이미 관찰했으므로 탐색적 비교다.

## 결과가 저장되는 곳

| 파일/폴더 | 의미 |
| --- | --- |
| `configs/v2_dedale_only.json` | 전용 실험 설정 |
| `tools/v2_dedale_only.py` | 기존 동결 코드를 별도 경로에 연결하는 실행기 |
| `work/v2_dedale_only/` | 새 입력·특징·문맥 캐시 |
| `outputs/v2_dedale_only/models/nlp_context.pt` | 새 DEDALE 전용 가중치 |
| `outputs/v2_dedale_only/models/nlp_context_audit.json` | epoch별 실제 시간·학습 행·선택 근거 |
| `outputs/v2_dedale_only/metrics.csv` | 새 모델 내부 평가 결과 |
| `outputs/v2_dedale_only/v1_comparison.csv` | 저장 v1과 새 v2의 동일 모집단·보정 예산 비교 |
| `outputs/v2_dedale_only/dataset_audit.json` | 분할별 라벨 수·외부 출처 0개 검증 |
| `outputs/v2_dedale_only/training_protocol.json` | 입력/코드/설정 지문·출처 제외·선택/보정 규칙 |
| `outputs/v2_dedale_only/frozen_before.json`, `frozen_after.json` | 기존 코드·모델·정책 보존 근거 |
| `outputs/v2_dedale_only/training_complete.json` | 실제 학습·보정·내부 평가 완료 표시 |

비교표는 원래 운영 기준인 v1 `consensus`를 주 기준으로, `deep_full`과 `deep_struct_context`도 함께 보여 준다. v1의 합의 모델과 v2 단일 모델은 구성 자체가 다르다. 기준은 결과를 보기 전에 정했고 새 결과가 좋게 나오는 모델만 골라 보고하지 않는다.

각 예산(1%·0.1%·0.01%)에서 **탐지율과 FP·실제 FPR·정밀도를 함께** 읽는다. 동일 보정 예산은 실제 테스트 오탐 수가 같다는 뜻이 아니다. `retrospective_recall_at_budget`은 테스트 라벨을 사용한 사후 순위 지표이며 배포 임계값이 아니다. v2 순위 지표는 원래 평가와 동일하게 행위군 임계값을 뺀 점수를 사용한다. 새 모델이 더 좋아진다는 보장은 없다.

이 명령의 성능 결과는 **DEDALE 내부 결과까지**다. 기존 v2의 외부 27.29%/FPR 4.24%를 새 가중치의 결과로 옮겨 쓰면 안 된다. 외부 성능은 학습 완료 후 새 가중치와 고정 정책으로 별도 추론 평가해야 한다. RulePilot/Cerberus는 이미 관찰한 자료여서 새 블라인드 테스트라고 부르지 않는다. 현재 앱에는 자동 적용하지 않는다.

## 시간·환경

이 PC에서 원본 캐시 672개, RTX 5060 Laptop GPU, 약 504 GiB 여유 공간을 확인했다. 새 v2 특징 캐시는 없어 1·2단계부터 실행한다. 최초 실행에는 약 50 GiB의 여유 공간을 보수적으로 요구한다.

이전 저장 감사에서 NLP 모델 3 epoch는 GPU에서 약 46분이었다. **이 수치는 이번 실행의 완료 예상 시간이 아니다.** 전처리와 전수 보정/평가 시간이 추가되고 장치·발열·디스크 상태에 따라 달라진다. 새 실험의 정확한 시간은 실제 진행 기록으로 판단한다. 기본은 CUDA를 확인하고, GPU를 못 쓰면 학습을 중단한다. 의도적으로 CPU에서 실행할 경우에만 아래 명령을 쓴다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\train_v2_dedale.ps1 -Run -CPU
```

## 2026-12-11 진행률 JSON 저장 중단 복구

사용자 실행 중 특징 진행률 `feature_progress.json.partial`을 `feature_progress.json`으로 교체할 때 `PermissionError: [WinError 5]`로 중단됐다. 진행률은 493/672였지만 그보다 먼저 저장된 **특징 체크포인트는 494/672, 10,718,367행**으로 확인했다. 입력 전처리 672/672는 완료됐고 실제 모델 학습은 아직 시작되지 않았다. 이 값은 당시 확인한 상태이며 재개 후 최신 진행률과 구분한다.

Windows에서 읽기 핸들 잠금이 생기는 상황을 재현하고, 고유 임시 파일·권한/공유 위반 재시도·진행률 표시만 저장 실패 시 경고 후 계속하기를 추가했다. 중요한 체크포인트·정답·보정·완료 파일의 지속적인 저장 실패는 중단시킨다. 디스크 부족 등 다른 오류를 숨기지 않는다. 실제 잠금을 일으킨 프로그램은 특정하지 않았다.

`train_v2_dedale.ps1`은 이제 저장 보강 진입점 `tools/run_v2_dedale.py`와 `tools/dedale_io.py`를 통해 기존 실행기를 호출한다. **서명된 `v2_dedale_only.py`, v2 원본 코드·설정·학습 프로토콜·체크포인트는 수정하지 않았다.** 따라서 기존 실험 서명으로 위의 같은 `-Run` 명령을 사용해 이어갈 수 있다. 에이전트는 재시작하지 않았다.

보강 코드 검사는 `tools/test_dedale_io.py`, 결과는 `outputs/v2_dedale_only/storage_checks.json`이다. 사용자가 재개하면 별도의 `storage_runtime.json`에 저장 보강 버전과 해시를 기록한다. 기존 `readiness.json`의 파일 해시는 최초 준비 당시 스냅샷이며, 저장 보강 후의 진입점 해시는 복구 기록 `storage_recovery.json`에 분리한다.

## 준비 코드 검증

```powershell
.\.venv\Scripts\python.exe tools\test_v2_dedale_only.py
```

검사는 22행 합성 데이터 등 작은 예제만 사용한다. 학습 함수는 모의 함수로 대체하고 optimizer/backward를 금지한다. 검사 결과를 실제 공격 탐지 성능으로 사용하지 않는다. 현재 준비 근거는 `outputs/v2_dedale_only/implementation_checks.json`과 `readiness.json`이다.
