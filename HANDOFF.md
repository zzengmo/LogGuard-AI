# LogGuard AI 현재 인계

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
