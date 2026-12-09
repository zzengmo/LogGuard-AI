# LogGuard AI: 다른 PC용 v2 학습 인계

v1 전체 학습·연구 보강·Windows 수집/대시보드·외부 평가를 보존하고, v2 입력 통합·바이트/CNN/attention NLP·문맥 누락 대응·학습 가중치·행위군 보정을 구현했습니다. **v2는 학습하지 않았으며 성능 개선도 아직 검증하지 않았습니다.**

시작 문서: [다른 PC에서 v2 학습하기](https://github.com/zzengmo/LogGuard-AI/blob/main/handoff/V2_OTHER_PC.md).

1. 현재 저장소를 clone/pull하고 Python 3.12에서 `setup.ps1`을 실행합니다. 호환 NVIDIA GPU는 `setup_gpu.ps1`로 준비합니다.
2. 아래 `LogGuard-AI-v2-inputs.zip`을 프로젝트의 `transfer/v2/`에 넣습니다.
3. `.\.venv\Scripts\python.exe tools\v2_handoff.py restore --directory .\transfer\v2`로 해시 검증·복원합니다.
4. `powershell -NoProfile -ExecutionPolicy Bypass -File .\train_v2.ps1`으로 상태만 확인합니다. 입력은 DEDALE 672시간 + RulePilot 13시나리오, 합계 685파트입니다.
5. 사용자가 직접 학습을 시작할 때 위 명령에 `-Run`을 붙입니다.

Assets:

- **LogGuard-AI-v2-inputs.zip**: 기존 DEDALE 원본 캐시·감사 기록·prepared manifest, RulePilot XML64 26개·공개 정답 연결. 원본 27GB ZIP 없이 v2를 학습하는 입력입니다. 새 학습 결과·개인 실시간 로그·가상 환경은 없습니다.
- **v2_transfer_manifest.json**: 입력 ZIP과 1,372개 파일의 SHA-256·크기·원래 mtime. Git에도 같은 파일을 보관합니다.
- **LogGuard-AI-v1-models.zip**와 **v1_model_manifest.json**: 기존 v1 앱·연구용 가중치 14개. v2 학습에는 필요하지 않습니다. 정책·코드와 함께 사용하세요.
- GitHub의 자동 **Source code** 파일은 코드이며 학습 입력 묶음이 아닙니다.

기존 `handoff-2026-12-09` Release와 과거 v1 로컬 앱 ZIP은 다른 시점의 스냅샷입니다. 새 PC의 v2 입력 복원에는 이 Release를 사용하세요. 입력의 출처와 정답 연결 근거는 저장소의 `handoff/data_manifest.json`과 `outputs/external/`에 있습니다.

기존 v1 외부 시험은 공격 정답 92개 중 TP 19, 배경 경보 6,826개였습니다. RulePilot은 관찰한 개발 자료로 재사용하며 새 블라인드 테스트가 아닙니다. v2를 평가한 뒤 새로운 독립 정답 자료로 일반화 성능을 확인해야 합니다. 앱은 계속 v1이며 v2를 자동 배포하지 않습니다.
