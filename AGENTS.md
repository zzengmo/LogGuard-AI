# LogGuard AI 작업 지침

## 2026-12-11: 사용자 제공 실행 결과물 19개 변경 파일 적용

`LogGuard_AI_변경파일만.zip`을 적용했다. 기본 실행은 `LogGuard AI.exe` 전용 Windows/WebView2 창, 콘솔은 `LogGuard_AI_CMD.cmd`, 창 없는 시작은 `LogGuard AI 백그라운드.exe`다. `desktop/`과 실행기·화면·서버 프런트엔드 모드·트레이·패키징 목록만 바뀌었고 학습/모델/보정 정책은 보존했다. 원본 백업은 `work/app_update_zsu36_7u/before/`, 입력 ZIP과 적용 해시·검사 근거는 `outputs/realtime/desktop_update.json`이다. 기능 16개·화면 12개·실제 네이티브 창 로드/중복 실행/백그라운드 재연결을 확인했다. 개인 로그 수집은 시작하지 않았다. 기존 배포 ZIP·GitHub는 갱신하지 않았으며 새 DEDALE 전용 모델이 앱에 자동 연결된 것으로 설명하지 않는다.

## 2026-12-11: 사용자 PPT 1~7장 보존, NLP 전용 34장 발표본

사용자가 지정한 `Downloads/LogGuard_AI_개요.pptx`(45장)의 1~7장은 그대로 보존하고 8장부터 EDA→전처리→V1→내부·외부 한계→V2 추가 전처리·모델→비교→CMD 시연→해석·개선 순서로 재구성했다. 결과는 `output/ppt/LogGuard_AI_NLP_최종발표.pptx`, 같은 이름 PDF, `LogGuard_AI_NLP_발표노트.txt`다. 기존 템플릿·Pretendard를 통일하고 글꼴을 포함했다. 무텍스트/합의 모델은 발표 내용에서만 제외했으며 코드·가중치·평가 원본은 보존한다. 따라서 발표 V1은 단일 NLP `deep_full`로 내부 TP 701/FP 5,905, 외부 TP 2,283/FP 3,407·재현율 13.80%다. 새 V2는 DEDALE 전용으로 외부 30.11%·FPR 11.99%이며 V1 단일 NLP 대비 오탐도 증가한 사실을 유지한다.

`tools/build_nlp_presentation.py`, `tools/validate_nlp_presentation.py`가 저장 감사/결과만 읽는다. 재학습·재추론·대규모 전처리는 실행하지 않았다. 첫 7장과 관련 63개 부품 바이트 및 렌더링 픽셀 동일, 34장 Pretendard Regular/Bold·글꼴 포함, 글자 넘침 0·본문 전체 렌더링·EDA 그래프 수치 대조·전체 시각 검수를 확인했다. 근거는 `output/ppt/nlp_presentation_validation.json`과 `nlp_presentation_manifest.json`이다. 시연 앱은 기존 검증 가중치를 사용하며 이번 DEDALE 전용 실험 가중치가 자동 연결되지 않았음을 슬라이드와 노트에 표시했다. 원본 PPT·이전 결과·GitHub는 변경하지 않았다.

## 2026-12-11: 사용자 학습 DEDALE 전용 v2의 외부 평가 완료

사용자가 DEDALE 전용 v2 학습을 완료하고 외부 평가를 명시적으로 요청했다. `tools/evaluate_dedale_external.py`로 고정 Cerberus Trace 원본 81,568개를 전수 추론하고 유일 정답 64,538개를 평가했다. 새 결과는 `outputs/v2_dedale_only/external/`, 예측 캐시는 `work/v2_dedale_external/`다. 보정 예산 0.01%에서 v1 기본 합의 TP 1,288/FP 7,285, 새 v2 TP 4,983/FP 5,755·재현율 30.11%·실제 FPR 11.99%다. 기존 RulePilot 포함 v2의 27.29%·4.24%와 구분한다. v1 단일 NLP는 TP 2,283/FP 3,407로 새 v2보다 탐지가 적고 오탐도 적다.

추가 TP 4,160·상실 TP 465개를 공개했고, 같은 실제 FP 예산 4개의 사후 ROC에서는 v1 TP 26/FP 3, 새 v2 TP 20/FP 4다. 모든 오탐 조건의 우위를 주장하지 않는다. 알려진 벤치마크의 탐색적 재평가이며 새 블라인드 테스트가 아니다. 외부 정답으로 가중치나 임계값을 다시 맞추지 않았다. `completion.json`, `verification.json`이 실제 완료 근거다. 기능 검사 6개, 실제 12개 혼동행렬 독립 검산·이전 v1 완전 재현·기존 해시 보존·그림 시각 검수를 확인했다. 앱·원래 v1/v2·현재 DEDALE 전용 모델/정책·기존 결과·GitHub는 변경하지 않았다. 상세는 `handoff/V2_DEDALE_EXTERNAL.md`다.

## 2026-12-11: 사용자 직접 실행용 DEDALE 전용 v2 실험

사용자 실행이 특징 진행률 JSON 교체의 WinError 5로 중단됐다. 저장 보강은 `tools/run_v2_dedale.py`, `tools/dedale_io.py`에 격리했고 PS 진입점만 연결을 바꿨다. 서명된 `tools/v2_dedale_only.py`와 원래 코드·프로토콜·특징 체크포인트는 수정하지 않아 기존 서명으로 재개할 수 있다. 당시 체크포인트 494/672·10,718,367행, 전처리 672/672였다. 실제 Windows 잠금 포함 저장 검사 8개를 통과했고 에이전트는 실제 재개하지 않았다. 최신 상세는 `handoff/V2_DEDALE_ONLY.md`, `outputs/v2_dedale_only/storage_recovery.json`을 따른다.

사용자는 v1과 같은 DEDALE 데이터 분할로 v2를 학습하도록 준비하되 실제 학습은 직접 수행한다고 명시했다. `train_v2_dedale.ps1 -Run`이 전용 진입점이고 `-Run` 없는 호출은 상태만 확인한다. `tools/v2_dedale_only.py`, `configs/v2_dedale_only.json`을 사용하고 `outputs/v2_dedale_only`, `work/v2_dedale_only`에 격리한다. RulePilot/Cerberus는 학습·모델 선택·보정·내부 테스트에서 모두 제외한다. 기존 `v2_input.py`, `v2_model.py`, `v2_pipeline.py`, `configs/v2.json`과 가중치·정책은 동결 상태로 재사용하며 원본을 수정하지 않는다. 에이전트는 실제 학습·optimizer/backward·대규모 전처리를 실행하지 않는다. 준비 검사에 사용한 22행 합성 자료를 실제 공격 성능으로 표현하지 않는다. 상세 인계는 `handoff/V2_DEDALE_ONLY.md`다.

새 모델 결과가 생기기 전까지 기존 외부 수치를 새 실험의 성능으로 옮기지 않는다. 동일 보정 예산과 동일 실제 테스트 FPR을 구분하고 입력·학습 방식이 다른 전체 방식 비교를 모델 구조만의 효과로 설명하지 않는다. 기존 앱 자동 변경과 GitHub 게시를 이 준비 요청에 포함시키지 않는다. 아래 최종 통합·학습 완료 기록은 보존한 기존 모델의 기록이다.

## 상세 설명서 보강

2026-12-10 사용자는 18쪽 PDF의 설명이 부족하다고 지적했다. `tools/project_report_content.py`와 `tools/build_project_report.py`는 저장 결과만 읽는 종합 상세판을 생성한다. 현재 최종통합 설명서는 43쪽·17장·63절이고, 기존 18쪽은 `LogGuard_AI_최종통합_요약본.pdf`로 보존한다. 모델·점수·정책은 변경하지 않았다. 제작 근거는 `outputs/final/detailed_report_manifest.json`, 페이지별 시각 검수는 `pdf_validation.json`이다. `build_final_report.py`는 요약본을 생성하므로 상세판을 만드는 명령과 구분한다. 새 문서를 로컬 실행 ZIP에도 반영하며, 기존 GitHub Release가 자동 갱신된 것으로 표현하지 않는다.

## 최신 제약: 추가 학습 없이 팀 통합 완료

2026-12-10 사용자는 세 구현의 장점을 활용해 추가 학습 없이 최종 PDF와 프로젝트를 마무리하도록 요청했다. `outputs/final/`, 최종통합 PDF, `dist/LogGuard_AI_final_team_app.zip`이 현재 결과다. 기존 v2의 입력·모델·학습 코드·가중치·보정 임계값은 보존한다. 서우상 저장 모델은 필요 없다고 했으므로 다시 요청하지 않는다.

`tools/full_review.py`는 검토용 프로세스 관계와 UTC 5분 요약을 제공한다. 예측 점수에 반영하는 새 문맥이 아니다. 구간 수 감소를 오탐 감소로, 문서·앱 통합을 새 탐지 성능 향상으로 표현하지 않는다. 현재 외부 탐지율 27.29%와 실제 FPR 4.24%는 유지된다. 새 학습·대규모 전처리·optimizer/backward는 계속 실행하지 않는다.

최신 완료 근거는 `outputs/final/completion.json`, `integration_summary.json`, `frozen_artifacts.json`이다. 기존 v1/v2 결과와 팀 원본을 보존한다. 아래는 이전 단계의 기록이다.

## 현재 작업 상태: v2 사용자 학습 및 후속 검증 완료

최신 사용자 요청은 **오탐 분석 → 미학습 외부 로그에서 v1/v2 비교 → 결과에 따른 앱 연결**을 전부 진행하되 모델 학습은 사용자가 직접 실행하는 것이다. v2 학습은 사용자가 완료했다. 이후 에이전트는 저장 가중치 추론과 문서·앱 작업만 수행했다. optimizer/backward·추가 모델 학습은 계속 실행하지 않는다.

`outputs/posttrain/`이 최신 검증 근거다. Cerberus Trace의 원본 81,568개를 전부 점수화하고 정답이 유일하게 연결된 64,538개로 비교했다. 고정 보정 예산 0.01%에서 v1 TP 1,288 / FP 7,285, v2 TP 4,516 / FP 2,034였다. v2 실제 외부 FPR 4.24%, 탐지율 27.29%이며 과거 RulePilot 20.7%와 직접 비교하지 않는다. 같은 실제 FPR 0.01%의 사후 ROC에서는 v2가 v1보다 낮은 경우도 보존했다. 새로운 모든 환경의 성능 개선을 주장하지 않는다.

앱 기본 연결은 사전에 정한 TP/FP 규칙에 따라 v2다. v1/v2를 화면에서 전환할 수 있고 `work/live`, `work/live_v2`에 기록을 분리한다. 원래 v1 가중치·v2 가중치·임계값·학습 코드의 해시는 보존한다. `tools/v2_input.py`, `v2_model.py`, `v2_pipeline.py`를 수정하면 현재 학습 프로토콜과 달라지므로 새 학습 없이 고치지 않는다.

현재 인계: `HANDOFF.md`, `handoff/RUN_APP_OTHER_PC.md`, `output/pdf/LogGuard_AI_v2_검증_앱연결.pdf`, `outputs/posttrain/external_summary.json`. 사용자는 이번 현재 작업의 GitHub 업데이트와 다른 PC 실행 배포를 명시적으로 요청했다. 이 범위의 커밋·push·앱 Release 게시가 허용되며 학습 실행 권한으로 해석하지 않는다. 아래 v2 준비 단계 기록은 역사적 제약과 설계를 보존한 것이다.

이번 공개 가중치 Release 게시는 자동 승인 검토에서 거부되었다. 안전한 대안으로 **비공개 `zzengmo/LogGuard-AI-Releases`**에 모델 포함 실행 ZIP을 배포한다. 기존 공개 소스 저장소에는 코드·설명·평가 결과·배포 안내를 두고 모델 바이너리는 넣지 않는다. 가중치를 공개로 배포하려면 명시적인 사용자 공개 승인을 받아야 한다. 두 저장소의 공개 설정을 임의로 바꾸지 않는다.

## 최신 사용자 제약

최신 요청: 다른 PC에서 사용자가 직접 학습할 수 있도록 현재 코드·결과·인계 문서를 GitHub에 업데이트한다. 이 요청은 해당 저장소의 커밋·push와 인계 Release 업로드를 허용한다. 학습 실행 권한으로 해석하지 않는다. 새 PC 준비는 `handoff/V2_OTHER_PC.md`, 입력 목록은 `handoff/v2_transfer_manifest.json`을 따른다.

사용자는 네 가지 일반화 문제를 개선하되 **새 학습은 사용자가 직접 실행하므로 학습이 필요한 지점에서 멈추라**고 요청했다. 현재 v2 코드를 준비하고 무학습 기능 검사까지만 수행한다. `train_v2.ps1 -Run`, `v2_pipeline.py --run-training`, optimizer/backward 호출, 대규모 v2 전처리를 에이전트가 실행하지 않는다. 새 사용자 요청으로 이 제약이 명시적으로 변경되기 전까지 유지한다. 상태 확인용 `train_v2.ps1`은 학습을 시작하지 않는다.

v2 결과 폴더는 `outputs/v2`, 캐시는 `work/v2`다. v1 가중치·기존 결과·외부 평가를 보존한다. 검증한 자료를 넘어 일반화 성능 개선을 주장하지 않는다. 이미 관찰한 RulePilot과 이번에 평가한 Cerberus Trace는 향후 모델 개발에서 새로운 블라인드 테스트가 아니다.

HANDOFF.md, handoff/status.json, README.md를 먼저 읽고 실제 완료 manifest와 비교한다. 과거 특징 329/672 중단 기록과 이전 GitHub 인계 Release는 역사적 스냅샷이다.

사용자는 전체 학습 뒤 NLP 기여 검증, 오탐 감소, Windows 수집·화면·최신 문서를 요청했다. 원래 결과는 outputs/full, 추가 연구·운영 결과는 outputs/release에 분리한다. 학습 완료 뒤에는 요청 없이 전체 재학습·대규모 재추출을 시작하지 않는다.

- 단일 메인 LogGuard_AI.ipynb, 한국어 설명과 실제 결과·근거·한계를 담은 PDF를 유지한다. tools/full_*.py 변경을 builder로 내장하고 실제 실행한다.
- 원래 전수 원본·결과·사용자 파일을 보존한다. 표집·학습 행 제한을 다시 넣지 않는다.
- 라벨 제공 두 호스트만 이진 평가한다. 클래스 2는 이진 학습·평가에서 제외하고 관측 문맥에는 허용한다. 타 장치 정상 라벨을 만들지 않는다.
- 호스트 제외 평가의 IDF·범주·스케일·모델·보정은 학습 호스트만 사용한다. 엄격한 과거·같은 호스트·같은 분할을 유지한다. 양성이 없으면 재현율은 미정이다.
- 동일 calibration 예산의 실제 test FPR·정밀도·FP·추가/상실 TP를 공개한다. 다른 예산의 감소를 동일 FPR에서의 NLP 효과로 표현하지 않는다.
- 기존 테스트를 관찰한 탐색적 평가라는 사실을 유지한다. 새 문자열·실행 파일·호스트·공격 계열을 구분하고 NLP가 항상 우수하다고 가정하지 않는다.
- 수집은 읽기 전용이다. 명령 실행·삭제·차단·감사 정책 변경을 하지 않는다. 원본·예측·지연 기록을 보존하고 수집 불가·권한 부족을 표시한다.
- 개인 실시간 로그·데이터·환경·캐시·모델 바이너리는 Git에 넣지 않는다. 모델/정책/코드는 로컬 ZIP으로 전달한다. 예전 Release에 새 결과가 자동 반영되지 않는다.
- 인증 정보·개인 로그를 출력/커밋하지 않는다. 외부 메시지·게시·Git push는 별도 요청이 있어야 한다.
- 완료 표시는 실제 검사 근거를 확인한다. PDF 렌더링 이미지를 시각 검수하고 manifest로 대체하지 않는다. 부정적 연구 결과와 수집 한계를 숨기지 않는다.
- 위임은 사용자 또는 상위 지침이 명시적으로 요청한 경우에만 한다.
