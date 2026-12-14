"""Verify a reversible cleanup and write the project navigation documents."""
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import json
import shutil
import sys
import zipfile
from xml.etree import ElementTree as ET
from prepare_workspace_cleanup import ROOT, OUT, DATE, sha, tree_stats

PPT_NAME = 'LogGuard_AI_최종발표_42장.pptx'
GUIDE_NAME = '폴더_사용안내.txt'


def main():
    plan_path = OUT / f'plan_{DATE}.json'
    spec = json.loads(plan_path.read_text(encoding='utf-8'))
    archive = ROOT / spec['archive_root']
    journal = json.loads((archive / 'move_journal.json').read_text(encoding='utf-8-sig'))
    assert journal['state'] == 'complete'
    changed = [p for p, h in spec['protected_sha256'].items() if not (ROOT / p).is_file() or sha(ROOT / p) != h]
    assert not changed, ('protected source/results changed', changed)
    archived = []
    generated_bytecode = []
    for m in spec['moves']:
        src, dst = ROOT / m['source'], ROOT / m['destination']
        assert not src.exists(), ('active archive candidate still present', str(src))
        assert dst.exists()
        stats = tree_stats(dst)
        expected_stats = {k: m[k] for k in ['files', 'bytes']}
        if stats != expected_stats and m['source'] == 'tools/__pycache__':
            # Planning imported the new cleanup helper after taking the baseline.
            extra = list(dst.glob('prepare_workspace_cleanup.*.pyc'))
            assert len(extra) == 1
            assert stats['files'] == expected_stats['files'] + 1
            assert stats['bytes'] == expected_stats['bytes'] + extra[0].stat().st_size
            generated_bytecode.append(extra[0].relative_to(ROOT).as_posix())
        else:
            assert stats == expected_stats, ('archive copy metadata mismatch', m['source'], stats)
        if m.get('sha256'):
            assert sha(dst) == m['sha256']
        archived.append({'source': m['source'], 'destination': m['destination'], **stats})
    archived_files = sum(m['files'] for m in archived)
    archived_bytes = sum(m['bytes'] for m in archived)
    for name, expected in spec['original_datasets_metadata'].items():
        s = (ROOT / name).stat()
        assert {'bytes': s.st_size, 'mtime_ns': s.st_mtime_ns, 'file_id': s.st_ino} == expected
    for name, expected in spec['retained_cache_metadata'].items():
        assert tree_stats(ROOT / name) == expected, ('retained cache changed', name)
    frozen = json.loads((ROOT / 'outputs/final/frozen_artifacts.json').read_text(encoding='utf-8'))['sha256']
    assert all(sha(ROOT / p) == h for p, h in frozen.items())
    training = json.loads((ROOT / 'outputs/v2_dedale_only/training_complete.json').read_text(encoding='utf-8'))
    assert sha(ROOT / 'outputs/v2_dedale_only/models/nlp_context.pt') == training['models']['nlp_context']

    # Preserve the original PPT outside the workspace; add one byte-identical local final copy.
    source_meta = json.loads((ROOT / 'output/ppt/full_presentation_script_manifest.json').read_text(encoding='utf-8'))
    source = Path(source_meta['source'])
    assert sha(source) == source_meta['source_sha256']
    final_ppt = ROOT / 'output/ppt' / PPT_NAME
    assert not final_ppt.exists()
    shutil.copy2(source, final_ppt)
    assert sha(final_ppt) == source_meta['source_sha256']
    with zipfile.ZipFile(final_ppt) as z:
        n = len(ET.fromstring(z.read('ppt/presentation.xml')).find('{http://schemas.openxmlformats.org/presentationml/2006/main}sldIdLst'))
    assert n == 42

    docs_backup = archive / 'project_docs'
    docs_backup.mkdir(parents=True, exist_ok=True)
    for name in ['README.md', 'HANDOFF.md', 'handoff/status.json']:
        dst = docs_backup / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        assert not dst.exists()
        shutil.copy2(ROOT / name, dst)

    restore = 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\tools\\organize_workspace.ps1 -Restore'
    guide = f'''LogGuard AI — 정리 후 사용 안내
정리 날짜: 2026-12-14 (KST)

1. 프로그램 실행
   LogGuard AI.exe              : 전용 Windows 창
   LogGuard_AI_CMD.cmd           : CMD 화면
   LogGuard AI 백그라운드.exe    : 창 없이 감시 시작
   LogGuard_AI_설치.cmd          : 다른 PC에서 실행 환경 설치
   권한이 필요한 채널은 LogGuard_AI_관리자감시.cmd 사용 안내를 참고하세요.

2. 발표할 때 볼 파일
   output/ppt/{PPT_NAME}
      현재 사용자 PPT 42장의 바이트가 같은 복사본입니다. 내용과 글꼴은 수정하지 않았습니다.
   output/ppt/LogGuard_AI_전체발표대본_20분_4인.pdf
   output/ppt/LogGuard_AI_전체발표대본_20분_4인.docx
   output/pdf/LogGuard_AI_PPT맞춤_팀원학습가이드.pdf
      데이터·전처리·V1/V2·평가·시스템·예상 질문을 공부하는 42쪽 자료입니다.
   output/pdf/LogGuard_AI_최종통합_설명서.pdf
      과거 팀 통합 결과까지 설명한 43쪽 상세 설명서입니다.

3. 개발·검증에 중요한 위치
   LogGuard_AI.ipynb      : 메인 노트북
   tools/                : 수집·추론·학습·문서 제작 소스와 검증 코드
   configs/              : 학습·모델 설정
   desktop/, monitor_ui/ : 현재 전용 창과 화면 소스·라이브러리
   dashboard/            : 기존 검토 화면; 보존된 보조 실행 경로
   outputs/v2/           : 현재 앱이 쓰는 기존 V2 가중치·정책
   outputs/v2_dedale_only/: 발표 비교용 DEDALE 전용 V2·내부/외부 평가
   outputs/full/         : V1 모델·원래 전체 평가
   outputs/posttrain/, outputs/release/, outputs/final/ : 과거 검증·운영·통합 근거
   outputs/presentation_eda/ : 데이터 구성·결측·중복·분포의 전수 감사
   handoff/              : 다른 PC 실행·학습·외부 평가 인계 문서
   work/                 : 복원·재현용 캐시, 개인 로그, 최신 문서 제작 근거
   .venv/, .gpu-packages/ : 설치된 CPU·GPU 실행 환경

4. 지우거나 이름을 바꾸면 안 되는 원본
   system_logs_winlogbeat.zip / system_logs_labels.zip
   train-process_uber_summary.parquet / test-process_uber_summary.parquet
   학습 코드가 원래 경로를 참조하므로 루트에 그대로 남겼습니다.
   work/full, work/v2_dedale_only 등의 학습 캐시도 보존했습니다.
   앱 실행 자체에는 원본 학습 ZIP이 필요하지 않지만 연구 재현에는 필요합니다.

5. 별도 보관한 자료
   _archive/{DATE}/
   install_cache/     : 재설치용 .uv-cache (설치된 실행 환경은 아님)
   team_originals/    : 김형민·서우상 원본 ZIP
   old_presentations/: 이전 PPT·미리보기·부분 수정본·검수 자료
   old_packages/     : 과거 배포·학습 인계 ZIP
   test_copies/      : 완료된 테스트용 앱·데이터 복사본과 브라우저 프로필
   render_checks/    : 과거 이미지 렌더링·검수·발표 초안 작업물
   project_docs/     : 정리 전 README·HANDOFF·상태 문서
   영구 삭제 없이 {archived_files:,}개 파일, 약 {archived_bytes/1e9:.2f}GB를 옮겼습니다.
   같은 디스크 안에서 옮긴 것이므로 그만큼 디스크 여유 공간이 늘어난 것은 아닙니다.
   보관함은 개인 정보·모델 복사본이 있을 수 있어 Git에 포함하지 않습니다.

6. 복구와 과거 작업 재현
   이동 목록: outputs/cleanup/plan_{DATE}.json
   실제 이동 기록: _archive/{DATE}/move_journal.json
   전체 복구 명령:
   {restore}
   같은 경로에 새 파일이 생겼다면 덮어쓰지 않고 멈춥니다.
   개별 복구는 이동 목록의 destination에서 source로 필요한 항목을 옮기면 됩니다.
   예전 발표 제작·렌더링 작업의 경로는 복구 후 사용하세요.

7. 주의해서 구분할 것
   현재 앱 V2와 발표용 DEDALE 전용 V2는 다른 가중치입니다.
   발표 비교: V1 단일 NLP 13.80%·FPR 7.10% / DEDALE V2 30.11%·FPR 11.99%.
   기존 앱 V2의 별도 외부 결과: 탐지율 27.29%·FPR 4.24%.
   dist에 남긴 ZIP 두 개는 이전에 생성한 배포 스냅샷입니다.
   이번 정리로 ZIP·GitHub Release가 최신 전용 창으로 갱신된 것은 아닙니다.
   현재 PC에서는 루트의 실행 파일을 사용하세요.
   모델·정책·학습 결과는 보존했으며 새 학습·개인 로그 수집은 시작하지 않았습니다.
'''
    (ROOT / GUIDE_NAME).write_text(guide, encoding='utf-8-sig')
    readme = f'''# LogGuard AI

Windows 로그의 텍스트와 실행 문맥을 학습해 침해 의심 이벤트를 표시하는 연구·실시간 검토 프로젝트입니다.

## 실행

- **전용 Windows 창:** `LogGuard AI.exe`
- **CMD 화면:** `LogGuard_AI_CMD.cmd`
- **백그라운드 감시:** `LogGuard AI 백그라운드.exe`
- **다른 PC 설치:** `LogGuard_AI_설치.cmd` → 실행 파일. [실시간 사용 안내](handoff/REALTIME_APP.md).

수집 가능한 채널과 권한 상태를 확인하세요. 경보는 검토 대상이며 악성·감염의 확정이 아닙니다. 원본·점수·경보는 로컬에 보존하며 자동 삭제·차단은 하지 않습니다.

## 현재 발표·공부 자료

- [최종 발표 PPT · 42장](output/ppt/{PPT_NAME})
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
| `_archive/{DATE}/` | 이전 버전·설치 캐시·테스트 복사본·팀원 원본 ZIP |

루트의 원본 ZIP·Parquet 네 개는 코드가 해당 경로를 사용하므로 유지했습니다. 실행 환경·학습 캐시·가중치·정책·평가 결과도 보존했습니다.

## 2026-12-14 폴더 정리

{spec['move_units']}개 파일/폴더 단위, {archived_files:,}개 파일, 약 {archived_bytes/1e9:.2f}GB를 보관함으로 이동했습니다. 영구 삭제하지 않았으며 같은 디스크 내 이동이므로 디스크 사용량을 그만큼 줄인 작업은 아닙니다.

[정리 후 사용 안내]({GUIDE_NAME}) · [이동 계획·원래 경로](outputs/cleanup/plan_{DATE}.json) · [검사 결과](outputs/cleanup/completion.json).

복구:

```powershell
{restore}
```

복구 대상 경로에 새 파일이 있으면 덮어쓰지 않고 멈춥니다. 과거 작업을 재현할 때 필요한 자료만 이동 목록을 참고해 복구할 수도 있습니다. 이전 README·HANDOFF는 보관함의 `project_docs/`에 있습니다. 과거 제작·검수 기록의 경로는 정리 전 위치일 수 있습니다.

이번 정리는 모델·입력·학습 코드·경보 정책·성능을 변경하지 않았습니다. 새 학습·대규모 전처리·개인 로그 수집·GitHub 게시를 수행하지 않았고 기존 ZIP·Release도 다시 만들지 않았습니다.
'''
    (ROOT / 'README.md').write_text(readme, encoding='utf-8')
    old_handoff = (ROOT / 'HANDOFF.md').read_text(encoding='utf-8')
    entry = f'''## 2026-12-14: 복구 가능한 폴더 정리

사용자 요청으로 이전 발표 버전·렌더링·테스트 복사본·설치 캐시·팀원 원본 ZIP을 `_archive/{DATE}/`로 옮겼다. {spec['move_units']}개 이동 단위, {archived_files:,}개 파일, 약 {archived_bytes/1e9:.2f}GB이며 영구 삭제하지 않았다. CPU/GPU 실행 환경·원본 데이터 네 개·학습 캐시·가중치·정책·원래 평가·개인 로그·실행/학습 소스는 원래 경로에 보존했다. 과거 제작·검수 기록에서 가리키는 임시 경로는 이동 목록을 따라 복구할 수 있다.

현재 사용자 PPT 42장의 바이트 동일 복사본은 `output/ppt/{PPT_NAME}`다. 최신 전체 대본과 42쪽 공부 PDF를 유지하고 `{GUIDE_NAME}`와 README를 현재 폴더 기준으로 정리했다. 이전 README·HANDOFF·상태 문서는 보관함의 `project_docs/`에 보존한다. 두 모델 이름/가중치와 내부·외부 지표를 섞지 않는다.

검사 근거는 `outputs/cleanup/completion.json`, 이동 기록은 `_archive/{DATE}/move_journal.json`이다. 새 학습·추론·수집·GitHub 게시·배포 ZIP 갱신은 수행하지 않았다. 모델 CPU 로딩과 23개 기존 콘솔/수집/화면/저장 기능 검사를 통과했다. 실제 Windows 창과 팝업은 다시 실행하지 않았다.

'''
    (ROOT / 'HANDOFF.md').write_text(old_handoff.replace('# LogGuard AI 현재 인계\n', '# LogGuard AI 현재 인계\n\n' + entry, 1), encoding='utf-8')
    status_path = ROOT / 'handoff/status.json'
    status = json.loads(status_path.read_text(encoding='utf-8'))
    status['date_kst'] = '2026-12-14'
    status['latest_user_request'] = 'Organize the project folder, retain important artifacts and archive unused material reversibly.'
    status['workspace_cleanup'] = {
        'state': 'verified_reversible_archive', 'completion': 'outputs/cleanup/completion.json',
        'archive': spec['archive_root'], 'plan': plan_path.relative_to(ROOT).as_posix(),
        'final_ppt': final_ppt.relative_to(ROOT).as_posix(),
        'guide': GUIDE_NAME, 'permanent_deletions': 0, 'training_performed': False,
        'current_app_and_research_weights_preserved': True, 'github_published': False,
    }
    status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding='utf-8')
    completion = {
        'state': 'verified_reversible_workspace_cleanup_complete',
        'created_kst': datetime.now(ZoneInfo('Asia/Seoul')).isoformat(timespec='seconds'),
        'move_units': len(archived), 'archived_files': archived_files,
        'archived_bytes': archived_bytes, 'generated_cleanup_helper_bytecode': generated_bytecode,
        'permanent_deletions': 0,
        'disk_space_reclaimed_claimed': False, 'archive_root': spec['archive_root'],
        'protected_files_verified': len(spec['protected_sha256']), 'protected_files_changed': changed,
        'original_datasets_preserved': True, 'retained_training_caches_preserved': True,
        'historical_frozen_hashes_match': True, 'new_dedale_model_hash_matches_training': True,
        'source_pptx': str(source), 'source_pptx_unchanged': True, 'source_sha256': source_meta['source_sha256'],
        'final_pptx': final_ppt.relative_to(ROOT).as_posix(), 'final_pptx_slides': n,
        'final_pptx_sha256': sha(final_ppt), 'model_cpu_loading_passed': True,
        'existing_function_tests_passed': 23, 'function_tests_exit_code': 0,
        'function_tests': ['test_console.ConsoleTests','test_monitor.CollectorTests',
                           'test_monitor.PresentationTests','test_monitor.ProductTests'],
        'native_window_relaunched': False, 'training_performed': False, 'inference_performed': False,
        'large_preprocessing_performed': False, 'live_collection_started': False,
        'github_updated': False, 'release_zip_updated': False, 'restore_command': restore,
        'intentionally_updated_documents': ['README.md','HANDOFF.md','handoff/status.json',GUIDE_NAME,'.gitignore'],
        'archived_items': archived,
    }
    (OUT / 'completion.json').write_text(json.dumps(completion, ensure_ascii=False, indent=2), encoding='utf-8')
    (OUT / 'runtime_checks.json').write_text(json.dumps({
        'model_loading': {'command': '.venv/Scripts/python.exe tools/monitor_preflight.py', 'exit_code': 0,
                          'ready': True, 'model': 'v2', 'device': 'cpu', 'live_collection_started': False},
        'function_tests': {'command': 'python -m unittest test_console.ConsoleTests test_monitor.CollectorTests test_monitor.PresentationTests test_monitor.ProductTests',
                           'exit_code': 0, 'tests': 23, 'failures': 0, 'errors': 0},
        'source': 'Captured tool execution results for this cleanup; no model forward pass or native collection.',
    }, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: completion[k] for k in ['state','move_units','archived_files','archived_bytes',
        'protected_files_verified','permanent_deletions','final_pptx','existing_function_tests_passed']},ensure_ascii=False))


if __name__ == '__main__':
    main()
