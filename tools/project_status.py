"""표준 라이브러리만으로 상태를 확인한다. 실험 코드·모델을 실행하지 않는다."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import sys

ROOT = Path(__file__).resolve().parents[1]


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def verify_data(restore_times=False):
    """내용이 동일한 파일에만 캐시용 원본 mtime을 복원한다."""
    ok = True
    for item in read_json(ROOT / 'handoff/data_manifest.json')['files']:
        path = ROOT / item['file']
        valid = (path.exists() and path.stat().st_size == item['bytes']
                 and sha256(path) == item['sha256'])
        print(('OK   ' if valid else 'FAIL '), item['file'], flush=True)
        ok &= valid
        if valid and restore_times:
            os.utime(path, ns=(path.stat().st_atime_ns, item['mtime_ns']))
    return ok


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify-data', action='store_true', help='Hash all four source files, including the 27GB ZIP.')
    parser.add_argument('--restore-data-times', action='store_true')
    args = parser.parse_args()
    if args.restore_data_times and not args.verify_data:
        parser.error('--restore-data-times requires --verify-data')
    out = ROOT / 'outputs/full'
    for name in ['extraction_progress.json', 'preparation_progress.json', 'feature_progress.json']:
        value = read_json(out / name)
        if name=='feature_progress.json' and value:
            features=read_json(ROOT/'work/full/features/manifest.json')
            if features and features.get('rows')==value.get('total_rows'):
                value=dict(value,snapshot_parts_done=value.get('parts_done'),
                           parts_done=value.get('parts_total'),complete=True,
                           completion_evidence='features/manifest.json; empty final hours omitted by old progress writer')
        print(name, json.dumps(value, ensure_ascii=False) if value else 'not present')
    for name in ['work/full/prepared_manifest.json', 'work/full/features/checkpoint.joblib',
                 'work/full/features/manifest.json', 'outputs/full/training_audit.json',
                 'outputs/full/evaluation_complete.json', 'outputs/full/acme_complete.json',
                 'outputs/full/validation_checks.json', 'outputs/full/completion_manifest.json']:
        print(('present ' if (ROOT / name).exists() else 'missing '), name)
    print('Git-tracked progress JSON is a snapshot; it alone is not a restorable feature checkpoint.')
    completion=read_json(out/'completion_manifest.json')
    if completion:
        print('Full-data report:',completion.get('report'),'pages=',completion.get('pdf_pages'),'notebook_errors=',completion.get('notebook_errors'))
    else:
        print('Full-data report needs completed validation; any older PDF may be a pilot artifact.')
    for name in ['research_complete.json','operational_summary.json','release_validation.json',
                 'browser_validation.json','live_collection_validation.json','release_manifest.json']:
        value=read_json(ROOT/'outputs/release'/name)
        print(('present ' if value else 'missing '),'outputs/release/'+name)
    v2=read_json(ROOT/'outputs/v2/readiness.json')
    if v2:
        print('V2:',v2.get('state'),'training_started_by_agent=',v2.get('training_started_by_agent'))
        progress=read_json(ROOT/'outputs/v2/training_progress.json')
        if progress:print('V2 training progress:',json.dumps(progress,ensure_ascii=False))
        print('User training command: powershell -NoProfile -ExecutionPolicy Bypass -File .\\train_v2.ps1 -Run')
    external=read_json(ROOT/'outputs/posttrain/external_summary.json')
    if external:
        print('POST-TRAIN: external comparison complete; default app model=',external['recommended_app_model'])
        print('External reference source:',external['source'])
        print('This evaluation used frozen models; no new model training was performed.')
        print('Current app command: powershell -NoProfile -ExecutionPolicy Bypass -File .\\start.ps1')
    if args.verify_data and not verify_data(args.restore_data_times):
        return 1
    return 0


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(main())
