# DEDALE 전용 v2 외부 평가

2026-12-11 사용자가 완료한 DEDALE 전용 v2를 고정된 Cerberus Trace 로그로 평가한다. 추가 학습·외부 임계값 보정·앱 교체·GitHub 게시는 하지 않는다. 이전 `outputs/posttrain`은 RulePilot을 포함해 학습한 과거 v2 평가이며 이번 결과와 구분한다.

## 실제 완료 결과

원본 81,568개 전수 추론과 유일 정답 64,538개 비교를 완료했다. 기본 **DEDALE 보정 예산 0.01%**에서의 결과다. 실제 외부 오탐률을 0.01%로 맞췄다는 뜻은 아니다.

| 모델 | TP / 16,547 | FN | FP / 47,991 | 탐지율 | 정밀도 | 실제 FPR |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| v1 기본 합의 | 1,288 | 15,259 | 7,285 | 7.78% | 15.02% | 15.18% |
| v1 단일 NLP | 2,283 | 14,264 | 3,407 | 13.80% | 40.12% | 7.10% |
| v1 무텍스트 문맥 | 1,393 | 15,154 | 6,968 | 8.42% | 16.66% | 14.52% |
| 새 v2 DEDALE 전용 | 4,983 | 11,564 | 5,755 | 30.11% | 46.41% | 11.99% |

사전에 정한 v1 기본 합의 대비 새 v2는 TP가 순증 3,695개이고 FP가 1,530개 적다. UID별로 보면 **추가 TP 4,160개·상실 TP 465개**이며, v1이 잡던 이벤트를 모두 유지한 것은 아니다. 제거 FP 6,597개·새 FP 5,067개도 공개했다. v1 단일 NLP와 비교하면 v2는 탐지가 많고 오탐도 많은 절충이다. 기존 RulePilot 포함 v2의 27.29%·FPR 4.24%를 이번 가중치의 수치로 쓰지 않는다.

사후 원점수 ROC의 같은 실제 FP 상한 4개(배경 47,991개에서 FPR 예산 0.01%)에서는 v1 기본 합의 TP 26/FP 3, 새 v2 TP 20/FP 4다. 같은 FP 상한 47개에서는 각각 TP 81/FP 42, TP 149/FP 46이며, 상한 479개에서는 TP 129/FP 475, TP 940/FP 479다. 동점 때문에 실제 FP는 상한보다 적을 수 있다. 기본 정책 점수(임계값 차감)의 상한 4개에서도 v1 26개, v2 20개로 동일하며 다른 상한은 CSV에 별도로 보존했다. **모든 오탐 조건에서 v2가 우수하다는 결론은 아니다.** 이 사후 계산으로 임계값을 다시 보정하지 않았다.

검산에서 4개 모델 × 3개 예산의 혼동행렬 12개를 저장 예측으로 독립 재계산했고, 호스트별 합계·추가/상실 탐지·FP 예산·고정 임계값을 대조했다. 이전 v1 결과는 세 예산 모두 TP/FP/FN/TN이 정확히 재현됐다. 모델·정책·기존 결과의 해시가 유지됐다. 합성 기능 검사 6개도 통과했고 그림을 시각 검수했다. 근거는 `completion.json`, `verification.json`, `implementation_checks.json`이다. 실제 추론 시간은 이 PC에서 v1 약 57.3초, v2 약 37.5초이며 원본 준비·실행 코드 준비·검산 시간은 별도다.

현재 결과는 한 외부 자료에서의 탐색적 비교다. 새 v2도 공격 표시 이벤트 약 69.9%를 놓치고 배경의 약 12.0%에 경보를 내므로, 보편적 일반화나 지속 사용 가능한 오탐 수준을 입증한 결과가 아니다. 현재 앱과 기존 가중치는 자동 변경하지 않았다.

## 평가 대상과 기준

- 원본: `bazz-066/cerberus-trace`, 고정 커밋 `69933c61491fa966068c44c11172889898fbe789`. CSV·EVTX ZIP의 SHA-256을 이전 프로토콜과 대조한다.
- 관측 이벤트: 81,568개 전체를 양쪽 모델에 같은 시간순으로 입력한다. 행 제한·표집은 없다.
- 평가 정답: 유일하게 연결된 64,538개. 공격 표시 16,547개, 배경 47,991개다. 모호한 CSV 연결 6,479개를 성능 계산에서 제외하고, 정답 미연결 관측 이벤트도 이전 문맥으로 보존한다.
- 정답은 제공자가 붙인 프로세스 관련 라벨이다. 독립 공격 횟수 또는 모든 실제 악성 행동의 완전한 정답으로 해석하지 않는다.
- 비교 기준: 사전에 정한 v1 운영 합의 모델과 새 `v2_dedale_only`. v1 단일 NLP·무텍스트 문맥 모델의 점수도 같은 v1 추론에서 함께 계산해 참고 결과로 공개한다.
- 모델 가중치와 DEDALE calibration에서 정한 임계값을 평가 전에 동결한다. 보정 예산 1%·0.1%·0.01%를 모두 보고하고 기본 기준은 0.01%다. 같은 보정 예산과 같은 실제 외부 FPR은 다르다.
- Cerberus는 이전에 관찰한 벤치마크다. 이번 v2의 학습에는 쓰지 않았지만 새로운 블라인드 테스트라고 부르지 않는다. 입력·전처리·학습 방식도 다른 전체 방식 비교다.

## 파일 위치

| 경로 | 내용 |
| --- | --- |
| `outputs/v2_dedale_only/external/external_metrics.csv` | 모든 모델·보정 예산의 실제 TP/FP/FN/TN, 탐지율, 정밀도, FPR |
| `outputs/v2_dedale_only/external/paired_changes.csv` | v1 대비 추가/상실 TP와 제거/추가 FP |
| `outputs/v2_dedale_only/external/retrospective_roc.csv` | 동일한 실제 오탐 예산 상한의 사후 순위 비교 |
| `outputs/v2_dedale_only/external/external_by_host.csv` | 호스트별 결과; 공격 정답이 없으면 탐지율 미정 |
| `outputs/v2_dedale_only/external/external_comparison.png` | 기본 기준의 탐지율·실제 FPR·정밀도 그림 |
| `outputs/v2_dedale_only/external/external_protocol.json` | 추론 전에 동결한 모델·정책·입력·코드 해시 |
| `outputs/v2_dedale_only/external/external_summary.json` | 기본 기준 결과와 기존 v1 재현 여부 |
| `outputs/v2_dedale_only/external/completion.json` | 실제 평가 완료와 산출물 해시 |
| `work/posttrain_sources/` | 공개 원본·변환 관측·정답 연결 캐시 |
| `work/v2_dedale_external/` | 모델별 전수 점수 캐시; 재학습용 특징이 아님 |

순위 비교는 원점수와 기본 정책의 임계값을 뺀 점수를 구분한다. 테스트 정답으로 ROC를 계산한 **사후 진단**이며, 여기서 얻은 순위나 임계값을 운영 정책에 적용하지 않는다. 동점 점수 때문에 정확히 같은 FP 수를 만들 수 없는 경우, 같은 FP 상한 안에서 얻을 수 있는 탐지 수를 보고한다.

## 재현

기존 모델·원본 캐시가 모두 있을 때 저장 모델 추론만 다시 실행한다.

```powershell
.\.venv\Scripts\python.exe tools\evaluate_dedale_external.py --evaluate
```

외부 원본이 없다면 먼저 고정 공개 로그를 받는다.

```powershell
.\.venv\Scripts\python.exe tools\fetch_posttrain_external.py
.\.venv\Scripts\python.exe tools\evaluate_dedale_external.py --prepare
.\.venv\Scripts\python.exe tools\evaluate_dedale_external.py --evaluate
```

모델·정책·입력·평가 코드 해시가 다르면 이전 예측 캐시를 자동 재사용하지 않는다. 로그에 기록된 명령은 실행하지 않는다. 입력 데이터·가중치·개인 기록을 공개 Git에 올리지 않는다. 현재 앱은 기존 검증 모델을 계속 사용하며 이번 평가가 모델 교체 권한을 뜻하지 않는다.
