# LogGuard AI 현재 인계

## 2026-12-14: 복구 가능한 폴더 정리

사용자 요청으로 이전 발표 버전·렌더링·테스트 복사본·설치 캐시·팀원 원본 ZIP을 `_archive/20261214/`로 옮겼다. 120개 이동 단위, 51,087개 파일, 약 8.63GB이며 영구 삭제하지 않았다. CPU/GPU 실행 환경·원본 데이터 네 개·학습 캐시·가중치·정책·원래 평가·개인 로그·실행/학습 소스는 원래 경로에 보존했다. 과거 제작·검수 기록에서 가리키는 임시 경로는 이동 목록을 따라 복구할 수 있다.

현재 사용자 PPT 42장의 바이트 동일 복사본은 `output/ppt/LogGuard_AI_최종발표_42장.pptx`다. 최신 전체 대본과 42쪽 공부 PDF를 유지하고 `폴더_사용안내.txt`와 README를 현재 폴더 기준으로 정리했다. 이전 README·HANDOFF·상태 문서는 보관함의 `project_docs/`에 보존한다. 두 모델 이름/가중치와 내부·외부 지표를 섞지 않는다.

검사 근거는 `outputs/cleanup/completion.json`, 이동 기록은 `_archive/20261214/move_journal.json`이다. 새 학습·추론·수집·GitHub 게시·배포 ZIP 갱신은 수행하지 않았다. 모델 CPU 로딩과 23개 기존 콘솔/수집/화면/저장 기능 검사를 통과했다. 실제 Windows 창과 팝업은 다시 실행하지 않았다.


## 2026-12-11: 사용자 최종 42장 PPT 기준 전체 발표 대본

사용자가 다시 제공한 `Downloads/LogGuard_AI_개요.pptx`는 42장이며 내용·순서를 유지한 전체 대본을 작성했다. `output/ppt/LogGuard_AI_전체발표대본_20분_4인.docx`, 같은 이름 PDF(13쪽)·TXT가 결과다. 원본 해시는 `output/ppt/full_presentation_script_manifest.json`에 기록했다. 1~15번 7분, 16~25번 5분, 26~33번 4분, 34~42번 4분으로 목표 시간을 배분하고 실제 시연 1분을 포함했다. 슬라이드 번호는 실제 순서이며 하단의 과거 쪽수와 구분한다. 모든 낭독문·진행 메모·발표자 연결 멘트를 포함했고, 시간은 리허설 목표로 명시했다.

원본 PPT 해시 보존, 42장 전체 낭독문·메모의 PDF 표시와 DOCX 내용 존재, PDF 13쪽 시각 검수, Word에서 검증 복사본 읽기 전용 열기를 확인했다. Word 별도 PDF 내보내기는 끝나지 않아 검증용 문서·작업만 정리했고, 제공 PDF는 ReportLab으로 생성·검수했다. 모델·정책·기존 결과·원본 PPT·GitHub는 변경하지 않았다. 제작 코드는 `tools/full_presentation_script_content.py`, `tools/build_full_presentation_script.py`다.

## 2026-12-11: 최신 PDF의 16~33쪽만 재구성

사용자 요청으로 공통 전처리→V1 특징·GRU/MLP 구조→내부 결과→외부 자료 소개·V1 한계→V2 추가 전처리·인코더·문맥·학습→내부/외부/동일 FP 상한 비교의 18장 흐름을 만들었다. 현재 최신 원본은 `Downloads/LogGuard_AI_개요 (1).pdf` 43쪽이며 해당 원본 PPTX는 경로와 연결 세션에서 찾을 수 없었다. 따라서 `output/ppt/LogGuard_AI_16-33_수정본.pptx`는 기존 16~33쪽 교체용 편집 PPT 18장이다. `LogGuard_AI_전체_16-33교체.pdf`는 원본의 나머지 25쪽을 그대로 보존한 전체 PDF다. 교체용 PDF와 발표노트도 제공한다.

`tools/build_section_16_33.py`와 `tools/finalize_section_16_33.py`는 코드 정의·저장 감사·평가 결과만 읽는다. 현재 PDF의 맑은 고딕/Calibri와 템플릿 색상을 맞췄고 18장 native overflow 0, 본문 전체 렌더링, 실제 지표·차원 검산, 원본 나머지 25쪽의 글자와 픽셀 일치 및 최종 18장 시각 검수를 확인했다. PDF 병합에서는 투명 그룹을 보존해 가장자리까지 동일하게 유지했다. 검수는 `output/ppt/section_16_33_validation.json`이다. 모델·학습·정책·앱·기존 결과·원본 PDF는 보존했고 학습/추론·GitHub 업로드는 수행하지 않았다.

## 2026-12-11: 사용자 제공 실행 결과물 변경 ZIP 적용

`LogGuard_AI_변경파일만.zip`의 19개 파일을 현재 폴더에 적용했다. 기본 창은 `LogGuard AI.exe`이며 `LogGuard_AI_실시간감시.cmd`도 이 창을 연다. CMD 화면은 `LogGuard_AI_CMD.cmd`, 창 없는 감시 시작은 `LogGuard AI 백그라운드.exe`다. 기존 파일과 문서는 `work/app_update_zsu36_7u/before/`에 백업했다.

모델·전처리·학습 코드·고정 임계값은 그대로다. 기존 앱의 RulePilot 포함 v2를 사용하며 DEDALE 전용 발표 실험 모델로 교체하지 않았다. 기능 검사 16개, 공개 샘플 화면 검사 12개, 네이티브 WebView2 로드·중복 실행·백그라운드 연결을 확인했다. 네이티브 검사는 별도 일시정지 서버에서 수행했고 실제 개인 로그는 수집하지 않았다. 적용 기록은 `outputs/realtime/desktop_update.json`, 화면/네이티브 검증은 `desktop_update_browser.json`, `desktop_update_native.json`이다. 기존 배포 ZIP과 GitHub Release는 갱신하지 않았다. 아래 발표 및 과거 검증 기록은 보존한다.

## 2026-12-11: NLP 전용 최종 발표자료

최신 PPT는 `output/ppt/LogGuard_AI_NLP_최종발표.pptx`(34장), PDF와 `LogGuard_AI_NLP_발표노트.txt`를 함께 제공한다. 사용자의 첫 7장을 픽셀까지 동일하게 보존하고 8장부터 요청한 발표 흐름으로 재구성했다. Pretendard 포함, 17컬럼·전수 EDA·V1/V2 전처리·모델·실제 비교·CMD 시연·해석·개선안을 담았다. 20분·4인 권장 분담은 발표노트에 있다.

발표에서는 무텍스트 모델을 제외해 **V1 단일 NLP(외부 13.80%, FPR 7.10%) ↔ DEDALE 전용 V2(30.11%, 11.99%)**로 비교한다. 이전 합의 모델 수치와 섞지 않는다. 오탐 증가·탐지 손실·같은 FP 상한의 부정적 결과도 표시했다. 시연은 기존 검증 앱의 별도 가중치라는 점을 명시했다. 원본·가중치·정책은 보존했고 학습/추론을 추가로 실행하지 않았다. 검수는 `output/ppt/nlp_presentation_validation.json`을 따른다.

## 2026-12-11: DEDALE 전용 v2 학습 및 외부 평가 완료

사용자가 전용 모델 학습을 완료했다. 새 내부 결과는 기본 보정 예산 0.01%에서 TP 641/703·FP 280이고, 이후 요청한 고정 Cerberus 외부 평가는 **TP 4,983/16,547·FP 5,755/47,991·재현율 30.11%·실제 FPR 11.99%**다. 같은 외부 자료의 v1 기본 합의는 TP 1,288·FP 7,285로 이전 결과가 정확히 재현됐다. 추가 학습·외부 보정·현재 앱 변경은 없다.

새 결과는 [외부 평가 인계](handoff/V2_DEDALE_EXTERNAL.md)와 `outputs/v2_dedale_only/external/`을 따른다. 원본 81,568개 전수 추론·정답 64,538개 평가, 12개 혼동행렬 독립 검산·기존 해시 보존을 확인했다. 추가/상실 TP와 엄격한 FP 조건의 부정적 결과도 보존한다. 기존 RulePilot 포함 v2의 27.29%·FPR 4.24%는 현재 앱에 대한 별도의 과거 결과이며 새 가중치의 수치가 아니다. 아래 준비·중단 기록은 역사적 기록이다.

## 2026-12-11: DEDALE 전용 v2 재학습 준비

이후 사용자가 전처리를 시작했고 특징 진행률 파일 교체의 WinError 5로 중단됐다. 당시 특징 체크포인트 494/672·10,718,367행을 확인했다. 저장 잠금 재시도/진행률 경고 처리를 전용 저장 계층에 추가해 기존 실험 서명과 캐시를 보존했다. 같은 `train_v2_dedale.ps1 -Run`으로 사용자 재개가 가능하며 에이전트가 재시작하지 않았다. 저장 검사 8개 통과. 근거는 `outputs/v2_dedale_only/storage_recovery.json`과 가이드의 복구 절이다.

사용자가 v1과 같은 데이터로 비교하기 위해 RulePilot을 제외한 v2를 직접 학습하기로 했다. 전용 명령은 `powershell -NoProfile -ExecutionPolicy Bypass -File .\train_v2_dedale.ps1 -Run`이다. `-Run` 없이 실행하면 상태만 확인한다. 상세 절차는 [V2_DEDALE_ONLY.md](handoff/V2_DEDALE_ONLY.md).

학습·모델 선택·보정·내부 테스트 모두 DEDALE만 사용하고 원래 UTC 분할을 유지한다. 결과는 `outputs/v2_dedale_only`, 캐시는 `work/v2_dedale_only`로 분리한다. 기존 `train_v2.ps1`은 RulePilot을 포함한 과거 실험용이다. 기존 v1/v2 코드·가중치·정책·앱 결과는 보존한다. 준비 과정에서는 작은 예제 검사만 수행했으며 실제 학습·전수 전처리는 시작하지 않았다. 현재 외부 지표를 새 가중치 성능으로 인용하지 않는다. 아래 완료 기록은 기존 모델/앱의 기록이다.

## 최신 실행 결과물: 실시간 Windows 로그 감시

2026-12-10. `LogGuard_AI_실시간감시.cmd` → 자동 수집·기존 v2 추론·관측 경로/명령/프로세스 근거·화면 경보·Windows 트레이 알림. `run_monitor.ps1`이 숨김 서버를 시작하고 `http://127.0.0.1:8766`을 엽니다. 일반/관리자 실행 파일을 분리했고 감사 정책은 바꾸지 않습니다. `tools/monitor_*`, `monitor_ui/`를 추가했으며 고정 v2와 기존 서비스 소스는 보존했습니다.

새 PC 전달 파일은 **`dist/LogGuard_AI_realtime_app.zip`**, 순서는 `LogGuard_AI_설치.cmd` → `LogGuard_AI_실시간감시.cmd`입니다. 자세한 내용은 [REALTIME_APP.md](handoff/REALTIME_APP.md). 기존 ZIP·PDF·GitHub Release는 보존하며 이 새 ZIP이 게시되었다고 표현하지 않습니다. 개인 수집 기록은 `work/monitor_v2`이고 배포에서 제외합니다.

Python 검사 16개, 실제 Edge 검사 12개와 실제 Windows 수집·고정 모델 추론·일시정지/재시작을 확인했습니다. Windows 알림 도우미 연결과 API 전송은 확인했으나 실제 표시 콜백은 확인하지 못했습니다. 모든 경보는 화면에 남습니다. 이 PC는 PowerShell만 읽을 수 있고 Sysmon 미설치/Security 권한 부족을 명시합니다. 근거는 `outputs/realtime/`에 보관합니다. 새 학습·보정 기준 변경·새 탐지 성능 향상 주장은 없습니다. 외부 탐지율 27.29%, FPR 4.24%를 유지합니다.

이하 내용은 이전 최종 문서·팀 통합 단계의 인계입니다.

## 최신: 추가 학습 없는 최종 팀 통합

2026-12-10. 사용자는 세 구현의 장점을 활용해 **추가 학습 없이** 프로젝트와 PDF를 마무리하기로 했습니다. v2 입력·모델·학습 실행기·가중치·임계값은 보존했습니다. 서우상 모델 파일은 추가 요청하지 않습니다. 제공된 코드의 설계만 참고했고 세 모델의 공통 추론 순위를 확정하지 않았습니다.

- 최신 PDF: `output/pdf/LogGuard_AI_최종통합_설명서.pdf` (43쪽 종합 상세판, 17장·63절). 기존 18쪽은 `LogGuard_AI_최종통합_요약본.pdf`로 보존했습니다.
- 상세판은 데이터·라벨·입력·NLP·문맥·학습·보정·내부/외부 평가·오류 분석·팀원 코드·앱·재현·발표 질의응답·용어를 연결합니다. `tools/build_project_report.py`가 저장 결과만 읽어 생성하며 학습·모델 추론을 실행하지 않습니다. 제작·페이지 근거는 `outputs/final/detailed_report_manifest.json`, `pdf_validation.json`입니다.
- 최신 로컬 묶음: `dist/LogGuard_AI_final_team_app.zip`. 기존 v2 GitHub Release와 다른 버전입니다.
- 새 코드: `tools/full_review.py`. 엄격한 과거·같은 출처/호스트·프로세스 식별자로 검토 근거 연결, 고정 UTC 5분 요약.
- `full_service.py`, `full_dashboard.py`, 화면에 연결했습니다. 검토 근거를 예측 입력으로 다시 넣지 않으며 원래 경보와 확인 상태를 보존합니다.
- Python 검사 22개, 실제 Edge 검사 9개 통과. 기능 예시 163행은 독립 공격 성능 평가가 아닙니다.
- 메인 노트북의 기존 66셀을 보존하고 새 10셀 중 코드 5셀만 학습 없이 실행했습니다.

`outputs/final/`의 검사·동결 해시·통합 범위를 확인하세요. 외부 탐지율 27.29%, 실제 FPR 4.24%를 이번 기능 통합으로 개선했다고 표현하지 않습니다. 모델 구조·입력 변경과 재학습은 별도 사용자 요청이 필요합니다.

이하 내용은 직전 v2 검증·배포 기록입니다.

**다른 PC 실행본:** [v2 검증 완료 앱 Release](https://github.com/zzengmo/LogGuard-AI-Releases/releases/tag/v2-validated-app-2026-12-09)의 `LogGuard_AI_v2_validated_app.zip`을 사용한다. 설치·실행은 [RUN_APP_OTHER_PC.md](handoff/RUN_APP_OTHER_PC.md)를 따른다. 소스 저장소는 공개이고 모델이 포함된 실행 ZIP은 별도 비공개 저장소에 게시한다. 이번 사용자 요청은 현재 작업의 GitHub 커밋·push와 다른 PC 실행 배포를 명시적으로 허용했다.

공개 저장소에 학습 산출물을 게시하는 동작은 자동 승인 검토에서 거부되었다. 공개 게시 권한을 추정하지 않고 비공개 `zzengmo/LogGuard-AI-Releases`를 만들었다. 이 저장소에 권한이 있는 계정으로 로그인해야 실행 ZIP을 받을 수 있다. 기존 소스 저장소의 공개 설정은 변경하지 않았다.

## 최신: 사용자 v2 학습 완료, 오탐 분석·외부 평가·앱 연결 완료

사용자가 `train_v2.ps1 -Run`으로 두 모델의 학습·개발 평가를 완료했다. 이후 요청한 비학습 작업을 완료했으며 에이전트의 새 학습·optimizer/backward 호출은 없다. 현재 근거는 `outputs/posttrain/`이고, 설명서는 [v2 검증·앱 연결 PDF](output/pdf/LogGuard_AI_v2_검증_앱연결.pdf)다.

- 기존 DEDALE 테스트 전수 재추론: TP 601, FP 295, FN 102. 문맥 제거 시 FP 219개가 내려가지만 잡던 악성 12개도 잃고 3개를 회복하므로 무조건 문맥을 끄지 않았다.
- 미학습 Cerberus Trace: EVTX 81,568개 전체 점수화, 제공 CSV 정답과 유일하게 연결된 64,538개 평가. 모호한 6,479개 CSV 연결을 제외했다.
- 같은 고정 보정 예산 0.01%: v1 TP 1,288 / FP 7,285 / 재현율 7.78%, v2 TP 4,516 / FP 2,034 / 재현율 27.29%. 실제 외부 FPR은 v1 15.18%, v2 4.24%다. 외부 정답으로 앱 임계값을 다시 맞추지 않았다.
- 기본 v2 앱 연결, v1 선택 가능. 모델별 원본·경보·확인 상태 분리. 검증한 가중치와 다르면 앱 연결을 거부한다. 서비스·HTTP·저장 추론 13개와 실제 브라우저 7개 검사 통과.
- 아주 엄격한 실제 FPR 0.01%의 사후 ROC에서는 v2 재현율 0.09%, v1 0.16%로 순위가 다르다. 모든 조건에서 v2가 우수하다는 결론은 아니다.

지금 사용할 명령은 `powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1`이며 주소는 `http://127.0.0.1:8765`다. 모델 선택은 화면의 **분석 모델**에서 한다. 기존 개인 기록을 삭제하거나 원본 명령을 실행·차단하지 않는다. 실시간 수집은 사용자가 화면에서 시작한다.

실행 묶음은 `dist/LogGuard_AI_v2_validated_app.zip`이며 새 앱 배포 Release에도 제공한다. 새 PC에서 풀고 `setup.ps1`, `start.ps1` 순으로 실행한다. 원본 데이터·캐시·개인 로그·환경은 포함하지 않는다. 과거 체크포인트·학습 준비 Release는 그대로 보존하며 최신 앱은 새 Release로 구분한다.

재현: `verify_v2.ps1`은 고정 커밋의 공개 외부 로그를 받아 저장 모델로 평가한다. `-DedaleAudit`는 이 PC처럼 전체 v2 특징 캐시가 있을 때 추가한다. 학습을 시작하지 않는다. 메인 노트북의 마지막 v2 후속 섹션에는 입력·모델·학습 실행기·추론 정의와 실제 결과를 넣었으며, 기존 v1 셀을 다시 실행하지 않고 새 섹션만 실행했다.

향후에는 이번 Cerberus 결과도 이미 관찰한 개발 근거다. 다음 모델 개선 후에는 또 다른 독립 정답 자료로 검증한다. 27.29%는 과거 RulePilot 20.7%의 직접적인 개선 수치가 아니고, 같은 새 자료의 v1 7.78%와 비교한 값이다. 새 가중치 학습은 사용자가 직접 수행한다.

## 아래는 v2 준비 당시의 역사적 인계 기록

**최신 요청은 다른 PC에서 직접 학습하도록 지금까지 작업을 GitHub에 올리고 인계하는 것입니다.** 새 PC에서는 [handoff/V2_OTHER_PC.md](handoff/V2_OTHER_PC.md)의 코드 받기 → 환경 설치 → 현재 Release 입력 복원 → 해시·상태 확인 순서로 진행합니다. `train_v2.ps1 -Run`은 사용자가 직접 실행합니다.

## 최신 상태: v2 준비, 사용자 학습 대기

사용자는 외부 일반화 문제 네 가지를 개선하되 **새 학습은 직접 돌리므로 학습 단계에서 멈추라**고 요청했습니다. 따라서 공통 입력·새 NLP 인코더·문맥 누락 처리·가중 학습·보정 코드와 무학습 검증만 준비했습니다. `train_v2.ps1 -Run`이나 optimizer/backward는 에이전트가 실행하지 않습니다.

`powershell -NoProfile -ExecutionPolicy Bypass -File .\train_v2.ps1`은 상태만 확인합니다. 사용자가 `-Run`을 붙이면 기존 DEDALE 원본 캐시와 RulePilot 개발 자료로 v2 입력·특징·모델 두 개·보정·평가를 순서대로 생성합니다. 설정은 `configs/v2.json`, 코드는 `tools/v2_*.py`, 결과는 `outputs/v2/`, 캐시는 `work/v2/`입니다. 현재 `start.ps1`은 보존한 v1 앱을 실행합니다.

v1 외부 성능은 공격 정답 TP 19/92, 배경 경보 6,826개입니다. v2의 성능 향상은 아직 확인하지 않았습니다. 이미 관찰한 RulePilot을 개발 자료로 사용하므로 다음 최종 검증에는 새로운 독립 정답 자료가 필요합니다. 기존 DEDALE 6000자 원문 제한은 남습니다. 기존 결과를 덮어쓰거나 새 성능으로 오인하지 마세요.

이하의 완료 범위와 ZIP은 **기존 v1**에 대한 인계입니다.

2026-12-09 KST. 과거 특징 329/672 중단 이후 사용자가 전체 학습을 완료하고 NLP 기여 검증·오탐 개선·수집 및 화면 구현을 요청했습니다. 과거 중단 기록은 현재 진행률이 아닙니다.

## 현재 범위

- DEDALE 672/672시간, 14,640,624행, 원본 학습 9,016,736행/epoch. 원래 학습·평가·저장 모델은 `outputs/full/`에 보존.
- 추가 호스트 제외 평가: 호스트별 전처리를 다시 fit하고 텍스트 유무 GRU를 3 epoch씩 전체 학습. `outputs/release/host_holdout_metrics.csv`.
- calibration 배경에서만 보정한 합의 경보. 기본 0.01% 보정 예산의 테스트 TP 703, FP 648, FN 0.
- 로컬 대시보드, Windows XML 수집, JSONL 입력, 공개 기록 재생, 사건 묶기·확인 저장.
- 추론·서비스·수집 변환·HTTP 검증 8개, 실제 브라우저 흐름 7개. 최종 근거는 `outputs/release/release_manifest.json` 확인.
- 핵심 코드는 `LogGuard_AI.ipynb`에 내장하고 실제 실행·PDF 시각 검수로 마무리.

NLP가 모든 설정에서 우수하지 않습니다. 원래 무텍스트 문맥 AP가 더 높았고 추가 호스트 평가의 일부 순위·엄격한 조건 지표는 텍스트가 개선했습니다. 실제 FP 증가도 공개합니다. 역방향 평가와 미학습 실행 파일 구간은 양성이 없어 재현율이 미정입니다.

## 사용과 공유

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\start.ps1
# http://127.0.0.1:8765
```

다른 PC는 `dist/LogGuard_AI_local_release.zip`을 풀고 Python 3.12에서 `setup.ps1`, `start.ps1`을 실행합니다. 코드·모델·정책·결과·PDF·시연 입력을 포함하고 원본 데이터·개인 로그·환경·work 캐시는 제외합니다. ZIP 안 manifest와 `outputs/release/distribution_manifest.json`으로 파일 해시를 확인합니다.

Git clone만 했다면 모델을 별도 복사합니다. 운영에 필요한 파일은 `outputs/full/models/deployment_bundle.joblib`, `deep_full_seed42.pt`, `deep_struct_context_seed42.pt`, `deep_struct_current_seed42.pt`와 `outputs/release/operational_policy.json`입니다. 저장 추론·시연에는 학습 원본이 필요 없습니다. CPU로 실행할 수 있고 GPU는 선택입니다.

기존 GitHub Release `handoff-2026-12-09`는 특징 생성 중단 시점 묶음입니다. 새 PC 학습에는 **`v2-training-handoff-2026-12-09` Release**의 입력 묶음과 현재 Git 코드를 사용합니다. 별도 v1 모델 ZIP도 이 Release에 제공합니다. 기존 `dist/LogGuard_AI_local_release.zip`은 과거 v1 앱 스냅샷이며 v2 학습 묶음이 아닙니다.

## 수집과 보관

일반 권한으로 PowerShell Operational만 읽을 수 있었습니다. 실제 24건 조회 및 cursor 재시작을 검증했습니다. Sysmon은 없고 Security는 권한 부족입니다. 이 상태를 전체 프로세스 보안 수집으로 설명하지 않습니다. 감사 정책·Sysmon 설치를 변경하지 않았습니다.

원본·점수·사건·확인 상태는 `work/live/logguard.sqlite3`, cursor는 `work/live/collector/collector_state.json`입니다. 개인 로그는 Git/공유 ZIP에 넣지 않습니다. 재시작 기록은 유지하지만 최근 모델 문맥은 새로 누적합니다. 점수는 감염 확률이 아니며 명령 실행·차단은 없습니다.

모델·IDF·정책 버전을 함께 유지합니다. 합의 모델 SHA-256이 정책과 다르면 추론을 거부합니다. 기본 0.01%는 calibration 예산이며 새 PC의 실제 FPR 보장이 아닙니다. 화면은 19MB·최대 100,000행, 대용량은 CLI를 사용합니다.

## 연구 재현과 변경

메인은 `LogGuard_AI.ipynb` 하나, 유지보수 원본은 `tools/full_*.py`입니다. 완료 모델·결과를 재사용하며 자동 재학습하지 않습니다. 전체 재현에는 원본 4개와 전체 캐시 또는 재생성이 필요합니다. `tools/project_status.py --verify-data`로 원본을 확인합니다.

호스트 평가 캐시는 `work/release/held_host_0`, `held_host_1`, 추가 모델은 `outputs/release/models/`입니다. IDF·범주·스케일은 학습 호스트만 fit하며 문맥은 엄격한 과거·같은 호스트·같은 분할입니다. 표집·학습 행 제한을 넣지 않습니다.

추가 평가는 기존 테스트 관찰 뒤의 탐색적 연구입니다. 두 호스트를 다른 조직·새 공격 계열로 소개하지 않습니다. ACME는 별도 학습 실험입니다. 보정 예산/실제 FPR, 이벤트 TP/독립 공격 수, 경보 이벤트/묶인 사건 수를 구분합니다.

v1 연구 재현 시에는 builder·노트북 실행·PDF 검수·`tools/finalize_release.py`를 사용합니다. **지금은 v2 사용자 학습 대기 상태이므로 이 v1 완료 스크립트로 현재 인계 상태를 덮어쓰지 않습니다.** 기존 `outputs/release/release_manifest.json`과 `distribution_manifest.json`은 당시 v1 스냅샷의 근거이며 이후 추가한 v2 문서·코드의 최신 해시 목록이 아닙니다. 기존 전체 결과나 사용자 수정은 되돌리지 않습니다. 이번 요청으로 GitHub 업데이트는 허용됐고 새 학습 금지는 유지합니다.
