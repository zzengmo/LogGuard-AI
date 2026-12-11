# LogGuard AI

## 최신 로컬 실행 창 변경 (2026-12-11)

사용자 제공 변경 ZIP 19개 파일을 적용했습니다. **`LogGuard AI.exe`**로 전용 Windows 창을 열고, **`LogGuard_AI_CMD.cmd`**로 CMD 화면을 사용합니다. `LogGuard_AI_실시간감시.cmd`도 전용 창을 엽니다. 실제 수집·추론에는 기존 Python 환경과 모델이 필요합니다. 모델·학습 코드·경보 기준은 유지했으며 기존 배포 ZIP·GitHub는 갱신하지 않았습니다. [실행 안내](handoff/REALTIME_APP.md) · [적용 검사](outputs/realtime/desktop_update.json).

## DEDALE 전용 v2 외부 평가 완료 (2026-12-11)

사용자가 새 DEDALE 전용 모델의 학습을 완료했고 고정 Cerberus Trace 외부 평가도 마쳤다. 원본 81,568개 전수 추론·유일 정답 64,538개 비교. 같은 보정 예산 0.01%에서 **v1 기본 합의: 재현율 7.78%·실제 FPR 15.18%, 새 v2: 재현율 30.11%·실제 FPR 11.99%**다. 실제 FP를 같게 맞춘 결과는 아니며, 엄격한 오탐 조건에서는 v1이 더 높은 경우도 있다. 현재 앱·가중치·임계값·기존 결과는 보존했다.

[외부 비교 전체 설명](handoff/V2_DEDALE_EXTERNAL.md) · [실제 성능 CSV](outputs/v2_dedale_only/external/external_metrics.csv) · [추가/상실 탐지](outputs/v2_dedale_only/external/paired_changes.csv). 이전 RulePilot 포함 v2의 27.29%·FPR 4.24%는 별도의 과거 결과다. 아래 준비 문구는 역사적 기록이다.

## DEDALE 전용 v2 비교 실험 준비 (2026-12-11)

v1과 같은 DEDALE 데이터 분할로 v2를 직접 학습하려면 [DEDALE 전용 실행 가이드](handoff/V2_DEDALE_ONLY.md)를 따른다. RulePilot은 학습·선택·보정·내부 평가에서 제외한다. **상태 확인은 `train_v2_dedale.ps1`, 실제 시작은 `train_v2_dedale.ps1 -Run`**이다. 기존 `train_v2.ps1`과 다르다.

새 결과는 `outputs/v2_dedale_only`, 캐시는 `work/v2_dedale_only`에 저장한다. 기존 앱과 모델은 보존한다. 실제 학습은 사용자가 수행하며 아직 새 성능 결과가 없다. 아래에 기록된 기존 v2의 외부 지표는 새 실험 결과가 아니다.

## 실시간 감시 결과물

**`LogGuard_AI_실시간감시.cmd`를 더블클릭**하면 Windows 로그를 자동 감시하는 새 화면이 열립니다. 새 PC는 모델 포함 `dist/LogGuard_AI_realtime_app.zip`을 풀고 `LogGuard_AI_설치.cmd`부터 실행하세요. [실시간 프로그램 사용법](handoff/REALTIME_APP.md).

관측된 프로그램·경로·명령·과거 프로세스 기록, 채널별 권한/설치 상태, 화면 경보와 Windows 알림 도우미를 제공합니다. `work/monitor_v2`에 개인 기록을 분리하며, 로그 명령 실행·차단·설정 변경은 하지 않습니다. 창을 닫아도 감시하며 **프로그램 종료**로 중단합니다. 기존 모델·입력·임계값·외부 지표(27.29% / FPR 4.24%)를 보존했습니다. Windows 팝업은 OS 설정에 따라 생략될 수 있고 화면 경보는 남습니다. 실제 검사 근거는 `outputs/realtime/`입니다.

아래는 기존 팀 통합 설명서와 이전 검토 앱의 사용 기록입니다.

## 최종 팀 통합본 — 추가 학습 없음

**최신 설명서:** [프로젝트 종합 상세 PDF](output/pdf/LogGuard_AI_최종통합_설명서.pdf) — 43쪽, 17장·63절. **최신 로컬 실행 묶음:** `dist/LogGuard_AI_final_team_app.zip`.

데이터·라벨·전처리, v1/v2 NLP 구조와 문맥, 사용자 학습·보정, 내부/외부 결과, 오탐·미탐 분석, 세 팀원 코드의 채택 근거, 수집·저장·사용법, 발표 질의응답과 용어를 설명합니다. 기존 18쪽 문서는 [통합 요약본](output/pdf/LogGuard_AI_최종통합_요약본.pdf)으로 보존했습니다. 상세판 생성은 `tools/build_project_report.py`, 근거 목록은 `outputs/final/detailed_report_manifest.json`입니다. 문서 보강으로 모델과 탐지 지표가 바뀌지는 않았습니다.

사용자 v2를 탐지 기반으로 유지하고, 서우상 코드의 프로세스별 과거 문맥 설계를 **검토용 근거 연결**에, 김형민 코드의 호스트별 구간 설계를 **UTC 5분 요약**에 반영했습니다. 세 가중치를 합치거나 새 모델을 학습하지 않았습니다. 기존 v1/v2 점수·임계값·경보는 보존했습니다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
# http://127.0.0.1:8765
```

- **전체 이벤트 / 사건 상세:** 같은 출처·호스트에서 이전 10분의 동일·부모·자식 프로세스 기록을 확인합니다. 식별자가 없으면 프로그램 이름만으로 연결하지 않습니다.
- **5분 구간:** 모든 정상·경보 이벤트를 출처·호스트별 UTC 구간으로 모아 봅니다. 구간 수 감소를 오탐률 감소로 해석하지 않습니다.
- **연구 결과:** 고정 외부 성능과 최종 PDF를 확인합니다. v2 외부 탐지율 **27.29%**, 실제 FPR **4.24%**는 기존 값 그대로입니다.

Python 검사 22개·실제 브라우저 검사 9개 통과. 메인 노트북의 마지막 **최종 팀 통합** 섹션만 별도 실행했고 기존 66셀의 코드·출력을 보존했습니다. 새 PC에서는 [실행 안내](handoff/RUN_APP_OTHER_PC.md)를 따릅니다. 이전 GitHub Release는 이번 로컬 최종 묶음과 다른 버전입니다.

근거: [통합 범위](outputs/final/integration_summary.json), [모델 동결](outputs/final/frozen_artifacts.json), [팀 코드 감사](outputs/final/team_audit.json). 아래는 기존 v2 학습·외부 검증의 보존 기록입니다.

**다른 PC에서 바로 사용:** [검증 완료 실행 ZIP 받기](https://github.com/zzengmo/LogGuard-AI-Releases/releases/tag/v2-validated-app-2026-12-09) → 새 폴더에 압축 해제 → `setup.ps1` → `start.ps1`. [자세한 실행 순서](handoff/RUN_APP_OTHER_PC.md)를 따르세요. 학습된 모델이 포함되어 원본 데이터나 재학습 없이 CPU로 실행할 수 있습니다. **실행 ZIP은 별도 비공개 배포 저장소에 있으므로 접근 권한이 있는 GitHub 계정으로 로그인하세요.**

> **최신: v2 학습 후 오탐 분석·미학습 외부 평가·앱 연결을 완료했습니다.** 사용자가 학습한 가중치를 그대로 사용했습니다. 앱은 기본 v2이며 화면에서 v1으로 전환할 수 있습니다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
# http://127.0.0.1:8765
```

같은 새 외부 자료(Cerberus Trace), 같은 고정 보정 예산 0.01%에서의 결과:

| 모델 | 탐지 / 악성 표시 이벤트 | 오탐 | 탐지율 | 실제 FPR |
| --- | ---: | ---: | ---: | ---: |
| 기존 v1 | 1,288 / 16,547 | 7,285 | 7.78% | 15.18% |
| v2 텍스트·문맥 | 4,516 / 16,547 | 2,034 | 27.29% | 4.24% |

원본 81,568개 전체를 점수화하고 정답과 유일하게 연결된 64,538개를 평가했습니다. 제공 라벨을 다시 주석하지 않았고 모호한 CSV 연결 6,479개를 제외했습니다. 외부 정답으로 가중치·앱 임계값을 조정하지 않았습니다. **과거 RulePilot의 20.7%와 직접 비교하면 안 됩니다.** 같은 실제 FPR 0.01%의 사후 ROC에서는 v2가 v1보다 낮은 경우도 있습니다.

설명: [v2 검증·앱 연결 PDF](output/pdf/LogGuard_AI_v2_검증_앱연결.pdf). 근거: [외부 성능표](outputs/posttrain/external_metrics.csv), [오탐 분석](outputs/posttrain/false_positive_summary.json), [현재 인계](HANDOFF.md). 실행 묶음: `LogGuard_AI_v2_validated_app.zip`. **최신 앱 배포 Release와 과거 학습 준비 Release는 서로 다른 버전입니다.**

이하 v2 학습 준비 명령은 재현·향후 작업용입니다. 현재 학습을 다시 실행할 필요는 없습니다.

**다른 PC에서 이어서 학습할 때는 [새 PC v2 실행 가이드](handoff/V2_OTHER_PC.md)부터 읽으세요.** 현재 코드와 결과는 이 저장소에, 대용량 입력 캐시·별도 v1 모델은 [v2 학습 인계 Release](https://github.com/zzengmo/LogGuard-AI/releases/tag/v2-training-handoff-2026-12-09)에 있습니다. Git clone만으로 입력 캐시가 복원되지는 않습니다.

> **최신 상태: v2 개선 코드와 검증을 준비했으며 새 학습은 시작하지 않았습니다.** 사용자가 직접 학습하기로 했으므로 아래 명령의 `-Run`을 실행할 때만 전처리·학습·개발 평가가 시작됩니다. 기존 v1 모델·결과·앱은 보존했습니다.
>
> 외부 RulePilot 시험에서 기존 기본 모델은 공격 정답 92개 중 19개를 탐지했고 배경 경보는 6,826개였습니다. 기존 DEDALE 결과를 새 환경의 성능으로 해석하지 않습니다. 외부 보고서는 `output/pdf/LogGuard_AI_external_test.pdf`입니다.

## v2 개선판을 직접 학습하기

상태 확인만 하기:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\train_v2.ps1
```

사용자가 새 학습을 시작하기로 했을 때:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\train_v2.ps1 -Run
```

실행 순서는 **공통 입력 생성 → v2 특징·과거 문맥 생성 → NLP 모델과 텍스트 제외 비교 모델 학습 → 보정·개발 평가**입니다. DEDALE 672시간의 기존 원본 캐시를 재사용하므로 27GB ZIP을 처음부터 다시 해독하지 않습니다. 모든 학습 행을 사용하며 모델별 3 epoch입니다. 체크포인트가 저장되며 중단 후 같은 명령으로 재개합니다.

v2에서 바뀐 부분:

- Winlogbeat·원본 캐시·XML을 같은 관측 필드로 변환합니다. `SourceImage`·`SourceProcessGUID`와 PowerShell `ScriptBlockText`를 지원합니다.
- 단어 사전과 프로세스명 one-hot에 의존하는 대신 **학습 가능한 UTF-8 바이트 임베딩·CNN·Transformer attention**으로 명령 텍스트를 표현합니다. 명령과 스크립트의 앞·뒤를 함께 보존합니다.
- 부모·과거 문맥 누락을 표시하고 학습 중 일부 문맥과 프로세스 이름을 가려 특정 환경에 대한 의존을 줄이도록 구현했습니다.
- 모든 행을 유지하면서 학습 출처·행위군별 손실 가중치를 계산합니다. RulePilot의 과거 관찰 자료 일부를 개발용 학습에 추가합니다.
- 두 모델의 강제 합의 대신 현재 이벤트 점수에 사용 가능한 문맥의 잔차를 더합니다. 행위군별·출처별 보정 배경으로 임계값을 정합니다.

설정: `configs/v2.json`. 캐시: `work/v2/`. 진행 상태·새 모델·결과: `outputs/v2/`. 기존 `work/full/`, `outputs/full/`, `outputs/release/`는 덮어쓰지 않습니다. 새 모델을 기존 앱에 자동 적용하지 않습니다.

**주의:** 구현을 준비한 상태이며 성능 개선을 입증한 상태는 아닙니다. RulePilot은 이미 결과를 관찰했으므로 v2에서 개발 자료로 취급합니다. 최종 일반화 성능을 주장하려면 학습·보정에 사용하지 않은 새로운 외부 정답 자료가 필요합니다. 기존 DEDALE 캐시는 메시지를 6000자로 제한했으므로 이미 잘린 원문은 v2에서 복구할 수 없습니다.

학습 완료 후 `outputs/v2/metrics.csv`를 확인하고, 저장 모델로 JSONL을 분석할 수 있습니다.

```powershell
.\.venv\Scripts\python.exe tools\v2_predict.py --input work\external\import\T1195.jsonl --output work\v2_predictions.jsonl
```

현재 `start.ps1`과 아래 공유 ZIP 설명은 **기존 v1 앱**에 대한 내용입니다. 메인 노트북의 기존 전체 실행도 v1 연구 결과를 재현합니다. v2 학습은 위의 전용 명령으로 시작하세요.

Windows 로그의 텍스트와 과거 시간·프로세스 문맥을 결합하는 연구용 보완 탐지 시스템입니다. 전체 학습·평가에 더해 호스트 제외 검증, 합의 경보, Windows 수집과 로컬 대시보드를 제공합니다.

## 바로 실행

이미 환경과 모델이 있는 이 PC에서는 프로젝트 폴더에서 실행합니다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

브라우저에서 **http://127.0.0.1:8765**를 엽니다.

1. **샘플 분석**: 무해한 로그로 저장 모델 실행을 확인합니다.
2. **연구 결과 → 공개 공격 기록 재생**: 공개 로그 메타데이터를 재구성한 160개 기록을 분석합니다. 기록에 적힌 명령은 실행하지 않으며 시연을 성능 지표에 넣지 않습니다.
3. **실시간 수집 시작**: 현재 PC의 Sysmon·Security·PowerShell 채널을 확인하고 읽습니다.
4. **확인할 사건**: 명령 텍스트와 과거·부모 문맥을 검토하고 확인 완료를 표시합니다. JSONL 가져오기도 지원합니다.

`Ctrl+C`로 종료합니다. 기존 실행이 포트를 쓰면 해당 창을 이용하거나 `start.ps1 -Port 8766`으로 다른 포트를 지정합니다.

## 기존 v1의 DEDALE 결과

DEDALE ZIP의 672개 시간대를 읽고 라벨 제공 두 호스트의 14,640,624개 이벤트를 보존했습니다. 원본 학습 9,016,736행/epoch, 전수 테스트 4,329,738행, 공격 표시 이벤트 703개입니다. 이벤트 수와 독립 공격 횟수는 구분합니다.

| 테스트 설정 | TP / 공격 표시 이벤트 | 배경 FP | 정밀도 |
| --- | ---: | ---: | ---: |
| 기존 텍스트·문맥 모델, 보정 예산 1% | 703 / 703 | 60,154 | 1.16% |
| 합의 경보, 보정 예산 1% | 703 / 703 | 40,858 | 1.69% |
| 합의 경보, 보정 예산 0.1% | 703 / 703 | 4,682 | 13.05% |
| **기본 합의 경보, 보정 예산 0.01%** | **703 / 703** | **648** | **52.04%** |

기본 합의 경보의 실제 테스트 FPR은 약 **0.01497%**입니다. 기존 1% 설정 대비 FP가 약 **98.92%** 줄었고 이 테스트의 추가 누락은 0개였습니다. **서로 다른 보정 예산의 운영 절충**이며 동일 FPR에서 NLP가 98.92% 개선됐다는 뜻이 아닙니다. 같은 예산의 모델 비교는 `outputs/release/operational_comparison.csv`에 있습니다.

합의 점수는 고정된 `deep_full`과 `deep_struct_context`의 표준화 점수 중 최소값입니다. 표준화·임계값은 calibration 배경에서만 계산하고 기본 예산 0.01%를 고정했습니다. 테스트 라벨로 임계값을 맞추지 않았습니다. 합의 모델이 모든 설정에서 가장 우수하다고 주장하지 않습니다.

## NLP 기여와 일반화

- 기존 전수 실험에서는 텍스트 없는 문맥 모델도 703개를 모두 탐지했고 AP는 더 높았습니다. 모든 환경에서 NLP가 낫다는 결론은 지지되지 않습니다.
- 추가 실험은 한 호스트를 IDF·범주·스케일 계산, 학습과 보정에서 통째로 제외합니다. 같은 GRU 문맥의 텍스트 유무 모델을 전체 학습 행으로 3 epoch씩 학습합니다.
- CLIENT2 학습 → CLIENT1 테스트의 AP는 텍스트 제외 **0.832**, 사용 **0.883**입니다. 보정 예산 0.01%에서 TP는 **561 → 701**, FP는 **325 → 1,207**입니다. 실제 FPR이 달라 TP 차이만으로 동일 오탐에서의 개선을 주장하지 않습니다.
- 테스트 ROC의 동일 실제 FPR 0.01%에서 사후 재현율은 **79.52% → 90.47%**였습니다. 테스트 라벨로 계산한 순위 비교이며 운영 임계값이 아닙니다.
- 반대 방향 CLIENT2 테스트에는 공격 라벨이 없어 재현율은 **미정**입니다. 미학습 실행 파일명 구간 920행도 공격 라벨이 0개여서 새 악성 도구 탐지를 입증하지 못합니다.
- 미학습 정규화 텍스트는 1,451,195행, 공격 표시 이벤트 427개입니다. 새 문자열과 새 공격 계열은 구분합니다.

기존 테스트 관찰 뒤 보강한 **탐색적 평가**입니다. 두 호스트·한 자료를 다른 조직의 성능 보장이나 상용 EDR의 실제 미탐·제로데이 탐지 성공으로 소개하지 않습니다. ACME4는 별도 모델의 추가 실험이며 DEDALE 모델의 무학습 전이가 아닙니다. 높은 ACME 오탐도 보존합니다.

## 수집 범위와 보관

수집기는 Windows Event XML의 이벤트·명령줄·GUID·부모 정보를 Winlogbeat 형태로 변환합니다. Sysmon의 프로세스 생성 기록으로 명령줄과 프로세스 관계를 얻을 수 있습니다. 현재 PC에서는 PowerShell 채널을 읽었고, Sysmon은 없으며 Security는 현재 권한으로 읽을 수 없었습니다. 감사 정책이나 Sysmon 설치 상태를 자동으로 변경하지 않습니다.

- 실제 로그 24건 조회와 cursor 재시작 후 중복 0건을 확인했습니다.
- 원본·예측·사건·확인 상태: `work/live/logguard.sqlite3`.
- 채널별 재시작 위치: `work/live/collector/collector_state.json`.
- 5초 watermark와 backlog 이어 읽기. 늦은 원본도 저장하고 별도 문맥 분석이라고 표시합니다.
- 재시작 시 기록은 유지되고 최근 모델 문맥은 다시 누적됩니다. 읽을 수 있는 채널이 있어도 충분한 프로세스 정보가 확보된다는 보장은 없습니다.
- 같은 호스트·프로세스·정규화 텍스트의 5분 이내 반복 경보를 사건으로 묶습니다. 사건 수와 이벤트 FPR은 구분합니다.
- HTTP는 loopback에만 bind하며 Host·Origin·token을 검사합니다. 화면 입력 한도는 19MB·100,000행, 대용량은 CLI를 사용합니다.

## 새 PC와 팀원에게 전달

`dist/LogGuard_AI_local_release.zip`은 현재 코드·학습 모델·정책·결과·PDF·시연 입력을 포함한 로컬 실행 묶음입니다. 이 묶음의 **추론과 시연에는 원본 27GB 데이터가 필요하지 않습니다.**

```powershell
# ZIP을 푼 프로젝트 폴더, Python 3.12에서
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
```

Git clone만 했다면 모델 바이너리는 없으므로 현재 묶음의 `outputs/full/models/`와 `outputs/release/operational_policy.json`을 함께 복사합니다. 모델·정책 SHA-256이 일치해야 합의 추론이 시작됩니다. 원본 데이터·개인 실시간 로그·가상 환경·재시작 캐시는 묶음에 넣지 않습니다. [HANDOFF.md](HANDOFF.md)를 확인하세요. 과거 GitHub 인계 Release에는 새 결과가 자동 반영되지 않습니다.

## CLI와 연구 재현

```powershell
.\.venv\Scripts\python.exe tools\full_predict.py --input outputs\full\demo\harmless_sample.jsonl --output work\sample_predictions.jsonl --mode consensus --budget 0.0001
```

모드: `consensus`, `context_only`, `deep_full`, `structured_baseline`, 기존 `complement_union`. `--alerts-only`도 전체 입력을 계산하고 경보 행만 출력합니다. 원점수는 감염 확률이 아닙니다.

메인 [LogGuard_AI.ipynb](LogGuard_AI.ipynb)에 전수 처리·학습·평가·추론·추가 호스트 평가의 핵심 코드를 넣었습니다. 연구 재현에는 원본 4개와 전체 캐시 또는 재생성이 필요합니다. 같은 버전의 완료 결과는 재사용합니다.

```powershell
.\.venv\Scripts\python.exe tools\project_status.py
.\.venv\Scripts\python.exe tools\full_research_extension.py
.\.venv\Scripts\python.exe tools\full_operational.py
.\.venv\Scripts\python.exe tools\test_release.py
```

새 학습·원본 재처리가 필요할 때만 `resume.ps1 -Run` 또는 메인 노트북을 실행합니다. 기존 전체 결과는 `outputs/full/`, 추가 결과는 `outputs/release/`, 예전 표본은 `work/pilot_archive/`입니다. 원본·전처리를 바꾸면 캐시와 정책 버전을 구분합니다.

## 주요 파일

| 위치 | 내용 |
| --- | --- |
| `output/pdf/LogGuard_AI_설명서.pdf` | 방법·실제 결과·한계·사용 설명 |
| `outputs/full/completion_manifest.json` | 원래 전수 실험·노트북·PDF 검증 |
| `outputs/release/research_protocol.json` | 호스트 제외 평가 조건 |
| `outputs/release/host_holdout_metrics.csv` | 텍스트 유무·호스트·예산별 결과 |
| `outputs/release/nlp_novelty_metrics.csv` | 미학습 실행 파일명·텍스트 진단 |
| `outputs/release/operational_policy.json` | 보정 통계·임계값·모델 해시 |
| `outputs/release/operational_comparison.csv` | 같은 예산의 모델 비교 |
| `outputs/release/release_validation.json` | 추론·서비스·HTTP 검증 |
| `outputs/release/browser_validation.json` | 브라우저·모바일 검증 |
| `outputs/release/live_collection_validation.json` | 실제 Windows 조회·cursor 검증 |
| `outputs/release/release_manifest.json` | 최종 완료 범위와 근거 |

## 출처

- DEDALE: https://dedale.inria.fr/download.html · https://doi.org/10.57745/Y5JLDG
- LLNL ACME4: https://gdo-wintap.llnl.gov/ · https://gdo168.llnl.gov/data/ACME4/gold/
- ACME 라벨: https://github.com/llnl/Wintap-PyUtil/blob/main/README-Labels.md
- Microsoft Sysmon: https://learn.microsoft.com/en-us/sysinternals/downloads/sysmon
- Microsoft Get-WinEvent: https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.diagnostics/get-winevent

제공처의 이용·재배포 조건과 출처 표시를 따릅니다. 시연 입력 재구성·선택 방식은 `outputs/release/demo_replay_provenance.json`에 기록했습니다.
