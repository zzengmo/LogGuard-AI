# LogGuard AI

Windows 로그의 텍스트와 실행 문맥을 학습해 침해 의심 이벤트를 표시하는 연구·실시간 검토 프로젝트입니다.

## 실행

- **전용 Windows 창:** `LogGuard AI.exe`
- **CMD 화면:** `LogGuard_AI_CMD.cmd`
- **백그라운드 감시:** `LogGuard AI 백그라운드.exe`
- **다른 PC 설치:** `LogGuard_AI_설치.cmd` → 실행 파일. [실시간 사용 안내](handoff/REALTIME_APP.md).

수집 가능한 채널과 권한 상태를 확인하세요. 경보는 검토 대상이며 악성·감염의 확정이 아닙니다. 원본·점수·경보는 로컬에 보존하며 자동 삭제·차단은 하지 않습니다.

## 현재 발표·공부 자료

- [최종 발표 PPT · 42장](output/ppt/LogGuard_AI_최종발표_42장.pptx)
- [전체 발표 대본 · 20분·4인](output/ppt/LogGuard_AI_전체발표대본_20분_4인.pdf) · [편집용 DOCX](output/ppt/LogGuard_AI_전체발표대본_20분_4인.docx)
- [PPT 맞춤 팀원 학습 가이드 · 42쪽](output/pdf/LogGuard_AI_PPT맞춤_팀원학습가이드.pdf)
- [과거 팀 통합 상세 설명서 · 43쪽](output/pdf/LogGuard_AI_최종통합_설명서.pdf)

PPT는 사용자가 제공한 42장 원본과 바이트가 같습니다. 슬라이드의 하단 과거 쪽수와 실제 순서를 구분하세요.

## 모델·결과 구분

발표의 비교 대상은 **V1 단일 NLP `deep_full`과 DEDALE 전용 V2 `nlp_context`**입니다.

| 모델 | Cerberus 외부 탐지율 | 실제 외부 FPR |
| --- | ---: | ---: |
| V1 단일 NLP | 13.80% | 7.10% |
| DEDALE 전용 V2 | 30.11% | 11.99% |

같은 calibration 예산 0.01%의 비교이며 실제 FPR을 같게 맞춘 결과는 아닙니다. V2의 탐지 증가와 오탐 증가를 함께 해석합니다. 전처리·표현·학습 전략이 함께 달라져 모델 구조 하나의 효과를 입증한 비교도 아닙니다. [외부 평가 설명](handoff/V2_DEDALE_EXTERNAL.md) · [실제 수치](outputs/v2_dedale_only/external/external_metrics.csv).

현재 앱은 이전 검증 V2 가중치를 유지합니다. 해당 모델의 별도 외부 탐지율 27.29%·FPR 4.24%를 발표용 DEDALE 전용 모델 수치와 섞지 않습니다. 새 가중치가 앱에 자동 배포된 것은 아닙니다.

## 중요한 폴더

| 위치 | 용도 |
| --- | --- |
| `LogGuard_AI.ipynb`, `tools/`, `configs/` | 메인 노트북·수집/추론/학습/검증 소스·설정 |
| `desktop/`, `monitor_ui/`, `dashboard/` | 현재 전용 창과 기존 검토 화면 |
| `outputs/` | 모델·정책·원래/현재 평가·전수 EDA·완료 근거 |
| `output/ppt/`, `output/pdf/` | 최종 발표·대본·공부 자료·설명서 |
| `work/` | 학습 재현 캐시·개인 로그·최신 문서 제작 근거 |
| `.venv/`, `.gpu-packages/` | 설치된 실행 환경 |
| `handoff/` | 다른 PC 실행·학습·평가 인계 |
| `dist/` | 기존 배포 ZIP 두 개의 보존 스냅샷 |
| `_archive/20261214/` | 이전 버전·설치 캐시·테스트 복사본·팀원 원본 ZIP |

루트의 원본 ZIP·Parquet 네 개는 코드가 해당 경로를 사용하므로 유지했습니다. 실행 환경·학습 캐시·가중치·정책·평가 결과도 보존했습니다.

## 2026-12-14 폴더 정리

120개 파일/폴더 단위, 51,087개 파일, 약 8.63GB를 보관함으로 이동했습니다. 영구 삭제하지 않았으며 같은 디스크 내 이동이므로 디스크 사용량을 그만큼 줄인 작업은 아닙니다.

[정리 후 사용 안내](폴더_사용안내.txt) · [이동 계획·원래 경로](outputs/cleanup/plan_20261214.json) · [검사 결과](outputs/cleanup/completion.json).

복구:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\organize_workspace.ps1 -Restore
```

복구 대상 경로에 새 파일이 있으면 덮어쓰지 않고 멈춥니다. 과거 작업을 재현할 때 필요한 자료만 이동 목록을 참고해 복구할 수도 있습니다. 이전 README·HANDOFF는 보관함의 `project_docs/`에 있습니다. 과거 제작·검수 기록의 경로는 정리 전 위치일 수 있습니다.

이번 정리는 모델·입력·학습 코드·경보 정책·성능을 변경하지 않았습니다. 새 학습·대규모 전처리·개인 로그 수집·GitHub 게시를 수행하지 않았고 기존 ZIP·Release도 다시 만들지 않았습니다.
