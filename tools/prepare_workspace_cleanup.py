"""Plan reversible housekeeping without importing the training or runtime code."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DATE = '20261214'
ARCHIVE = Path('_archive') / DATE
OUT = ROOT / 'outputs/cleanup'


def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def tree_stats(p, exclude=()):
    if p.is_file():
        return {'files': 1, 'bytes': p.stat().st_size}
    count = size = 0
    for directory, children, files in os.walk(p, followlinks=False):
        children[:] = [name for name in children if Path(directory) / name not in exclude]
        for name in children:
            assert not (Path(directory) / name).is_symlink(), ('symlink in archive candidate', directory, name)
        for name in files:
            if Path(directory) / name in exclude:
                continue
            s = (Path(directory) / name).stat()
            count += 1
            size += s.st_size
    return {'files': count, 'bytes': size}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    plan_path = OUT / f'plan_{DATE}.json'
    assert not plan_path.exists(), 'A plan already exists; reuse it instead of replacing its baseline.'
    moves = []

    def add(relative, category, reason):
        source = ROOT / relative
        if not source.exists():
            return
        assert source.resolve().is_relative_to(ROOT.resolve())
        assert not source.is_symlink()
        dest = ARCHIVE / category / Path(relative)
        assert not (ROOT / dest).exists()
        assert not any(source.is_relative_to(ROOT / m['source']) or
                       (ROOT / m['source']).is_relative_to(source) for m in moves)
        moves.append({'source': Path(relative).as_posix(), 'destination': dest.as_posix(),
                      'reason': reason, **tree_stats(source)})

    add('.uv-cache', 'install_cache', 'Installed environments are retained; this is the reusable installer cache.')
    for p in sorted(ROOT.glob('*.zip')):
        if p.name not in {'system_logs_winlogbeat.zip', 'system_logs_labels.zip'}:
            add(p.name, 'team_originals', 'Preserve original team ZIP; not a runtime dependency.')

    keep_ppt = {
        'LogGuard_AI_전체발표대본_20분_4인.pdf',
        'LogGuard_AI_전체발표대본_20분_4인.docx',
        'LogGuard_AI_전체발표대본_20분_4인.txt',
        'full_presentation_script_manifest.json',
        'nlp_presentation_manifest.json',
    }
    for p in sorted((ROOT / 'output/ppt').iterdir()):
        if p.name not in keep_ppt:
            add(p.relative_to(ROOT), 'old_presentations', 'Older slide versions, individual slide edits or their validation artifacts.')

    # Keep report files whose paths are consumed by the app and notebook.
    keep_dist = {'LogGuard_AI_realtime_app.zip', 'LogGuard_AI_final_team_app.zip'}
    for p in sorted((ROOT / 'dist').iterdir()):
        if p.name not in keep_dist:
            add(p.relative_to(ROOT), 'old_packages', 'Historical package or earlier transfer bundle; latest runtime snapshots retained.')

    explicit_work = {
        'v2-handoff-verify', 'v2-test-ntkuzyt1', 'ppt_eda', 'ppt_talk',
        'ppt_nlp_revision', 'ppt_visual', 'ppt_polish_20261211', 'ppt_model',
        'detailed_pdf_review', 'ppt_user_overview', 'ppt_pdf_review', 'ppt_contents',
        'pdf_review', 'ppt_section_16_33', 'ppt_dataset_source', 'presentation_scenario',
        'final_pdf_review', 'realtime_browser', 'final_browser', 'final_tests',
        'team_project_review', '__pycache__',
    }
    prefixes = ('monitor_browser_', 'final_browser_', 'monitor_distribution_',
                'monitor_runtime_', 'app_update_validation_')
    for p in sorted((ROOT / 'work').iterdir()):
        if p.is_dir() and (p.name in explicit_work or p.name.startswith(prefixes)):
            category = 'test_copies' if 'browser' in p.name or 'distribution' in p.name or 'verify' in p.name else 'render_checks'
            add(p.relative_to(ROOT), category, 'Completed validation copy or presentation scratch material; source/result evidence retained.')
        elif p.is_file() and p.suffix == '.py':
            add(p.relative_to(ROOT), 'one_time_helpers', 'One-time helper stored in scratch work; reusable source remains in tools.')
    # Current presentation builders import this vendor directory, so retain it.
    for p in sorted((ROOT / 'work/ppt_overview').iterdir()):
        if p.name not in {'vendor', 'image.png'}:
            add(p.relative_to(ROOT), 'render_checks', 'Earlier overview draft or render; vendor dependencies and source background retained.')
    for p in sorted((ROOT / 'work/release').iterdir()):
        if p.is_dir() and (p.name.startswith('browser') or p.name.startswith('collector_')):
            add(p.relative_to(ROOT), 'test_copies', 'Completed dashboard/collector check, not a trained feature cache or live store.')
    # Leave existing training caches and private/live stores in their original locations.
    add('tools/__pycache__', 'bytecode_cache', 'Regenerable Python bytecode; all source code retained.')

    protected = {}
    for folder in ['tools', 'configs', 'desktop', 'monitor_ui', 'dashboard', 'outputs', 'output/pdf']:
        for p in (ROOT / folder).rglob('*'):
            if not p.is_file() or '__pycache__' in p.parts or 'cleanup' in p.relative_to(ROOT).parts:
                continue
            protected[p.relative_to(ROOT).as_posix()] = sha(p)
    for p in ROOT.iterdir():
        if p.is_file() and p.suffix.lower() in {'.ps1', '.cmd', '.exe', '.ipynb', '.txt'}:
            protected[p.name] = sha(p)
    for name in keep_ppt:
        p = ROOT / 'output/ppt' / name
        protected[p.relative_to(ROOT).as_posix()] = sha(p)
    for p in (ROOT / 'work/full_talk_script').glob('*.json'):
        protected[p.relative_to(ROOT).as_posix()] = sha(p)
    dataset_metadata = {}
    for name in ['system_logs_winlogbeat.zip', 'system_logs_labels.zip',
                 'train-process_uber_summary.parquet', 'test-process_uber_summary.parquet']:
        s = (ROOT / name).stat()
        dataset_metadata[name] = {'bytes': s.st_size, 'mtime_ns': s.st_mtime_ns, 'file_id': s.st_ino}
    cache_metadata = {}
    for name in ['work/full', 'work/v2_dedale_only', 'work/release', 'work/external',
                 'work/posttrain_sources', 'work/v2_dedale_external', 'work/v2']:
        cache_metadata[name] = tree_stats(ROOT / name, {ROOT / x['source'] for x in moves})
    git_state = subprocess.run(['git', 'status', '--short'], cwd=ROOT, text=True, capture_output=True, check=True).stdout
    (OUT / f'git_status_before_{DATE}.txt').write_text(git_state, encoding='utf-8')
    snapshot = {
        'workspace_root': str(ROOT), 'archive_root': ARCHIVE.as_posix(),
        'created_kst': datetime.now(ZoneInfo('Asia/Seoul')).isoformat(timespec='seconds'),
        'policy': 'Reversible moves only. No permanent deletion, model change, training, inference, collection, or publication.',
        'moves': moves, 'move_units': len(moves),
        'archived_files_planned': sum(m['files'] for m in moves),
        'archived_bytes_planned': sum(m['bytes'] for m in moves),
        'protected_sha256': protected,
        'original_datasets_metadata': dataset_metadata, 'retained_cache_metadata': cache_metadata,
        'retained_runtime': ['.venv', '.gpu-packages', 'configs', 'tools', 'desktop', 'monitor_ui', 'dashboard',
                             'work/live', 'work/live_v2', 'work/monitor_v2', 'work/monitor_boot'],
    }
    plan_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'plan': str(plan_path), 'move_units': len(moves),
                      'archive_files': snapshot['archived_files_planned'],
                      'archive_GB': round(snapshot['archived_bytes_planned'] / 1e9, 3),
                      'protected_files': len(protected)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
