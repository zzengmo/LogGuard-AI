"""큰 실행 상태를 Git과 분리해 압축·분할·검증·복원한다. Python 표준 라이브러리 전용."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import os
import shutil
import stat
import sys
import time
import zipfile
from project_status import ROOT, read_json, sha256

BUNDLE = 'LogGuard-AI-state.zip'
PREFIXES = ('work/full/', 'work/pilot_archive/', 'work/inspection/', 'outputs/', 'output/pdf/')
SOURCES = ('system_logs_labels.zip', 'train-process_uber_summary.parquet', 'test-process_uber_summary.parquet')


def allowed(name):
    parts = PurePosixPath(name).parts
    return ('\\' not in name and ':' not in name and name and not name.startswith('/')
            and '..' not in parts and (name in SOURCES or name.startswith(PREFIXES)))


def export_state(directory, part_bytes):
    directory.mkdir(parents=True, exist_ok=True)
    manifest_path = directory / 'state_manifest.json'
    archive_path = directory / BUNDLE
    if manifest_path.exists() or archive_path.exists() or list(directory.glob(BUNDLE + '.part*')):
        raise RuntimeError('Destination already contains a bundle. Choose a new directory; nothing was overwritten.')
    candidates = []
    for prefix in PREFIXES:
        folder = ROOT / prefix
        candidates.extend(p for p in folder.rglob('*') if p.is_file() and not p.is_symlink())
    candidates.extend(ROOT / name for name in SOURCES if (ROOT / name).exists())
    files = sorted(set(candidates))
    # 강의 PDF 추출문과 원본 샘플은 재개에 불필요하므로 배포하지 않는다.
    files = [p for p in files if not p.relative_to(ROOT).as_posix().startswith('work/inspection/')
             or p.name.endswith('_manifest.json') or p.name == 'LogGuard_AI_Dataset_Download_Guide.txt']
    total = sum(p.stat().st_size for p in files)
    print(f'Packing {len(files)} files, {total / 1e9:.3f} GB. No extraction/training is started.', flush=True)
    inventory = []
    with zipfile.ZipFile(archive_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=1, allowZip64=True) as archive:
        for index, path in enumerate(files):
            before = path.stat()
            name = path.relative_to(ROOT).as_posix()
            if not allowed(name):
                raise RuntimeError(f'Invalid export path: {name}')
            digest = hashlib.sha256()
            with path.open('rb') as source, archive.open(name, 'w', force_zip64=True) as dest:
                while chunk := source.read(8 * 1024 * 1024):
                    digest.update(chunk)
                    dest.write(chunk)
            after = path.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise RuntimeError(f'File changed during packaging. Stop running experiments first: {name}')
            inventory.append({'path': name, 'bytes': before.st_size, 'mtime_ns': before.st_mtime_ns,
                              'sha256': digest.hexdigest()})
            if index % 300 == 0:
                print(f'Packed {index + 1}/{len(files)}: {name}', flush=True)
    archive_hash, archive_size = sha256(archive_path), archive_path.stat().st_size
    parts = []
    if archive_size > part_bytes:
        with archive_path.open('rb') as source:
            number = 1
            while True:
                part_path = directory / f'{BUNDLE}.part{number:03}'
                remaining, count, digest = part_bytes, 0, hashlib.sha256()
                with part_path.open('xb') as dest:
                    while remaining and (chunk := source.read(min(8 * 1024 * 1024, remaining))):
                        dest.write(chunk)
                        digest.update(chunk)
                        remaining -= len(chunk)
                        count += len(chunk)
                if not count:
                    part_path.unlink()
                    break
                parts.append({'file': part_path.name, 'bytes': count, 'sha256': digest.hexdigest()})
                number += 1
    else:
        parts = [{'file': archive_path.name, 'bytes': archive_size, 'sha256': archive_hash}]
    manifest = {'format': 1, 'created_unix': time.time(), 'archive': BUNDLE,
                'archive_bytes': archive_size, 'archive_sha256': archive_hash,
                'uncompressed_bytes': total, 'parts': parts, 'files': inventory,
                'excluded_source': 'system_logs_winlogbeat.zip',
                'restore': 'python tools/transfer_state.py restore --directory transfer'}
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Done. Archive {archive_size / 1e9:.3f} GB. Copy/upload every listed part + state_manifest.json.', flush=True)


def restore_state(directory):
    manifest = read_json(directory / 'state_manifest.json')
    if not manifest or manifest.get('format') != 1 or manifest.get('archive') != BUNDLE:
        raise RuntimeError('Missing or unsupported state_manifest.json')
    # 경로와 해시를 확인한 뒤만 조각을 합친다. 압축에 든 임의 경로로 쓰지 않는다.
    for part in manifest['parts']:
        if Path(part['file']).name != part['file'] or not part['file'].startswith(BUNDLE):
            raise RuntimeError('Invalid part name')
        path = directory / part['file']
        if not path.exists() or path.stat().st_size != part['bytes'] or sha256(path) != part['sha256']:
            raise RuntimeError(f'Missing/corrupt part: {path.name}')
    archive_path = directory / BUNDLE
    if not archive_path.exists():
        temporary = directory / (BUNDLE + '.assembling')
        with temporary.open('xb') as dest:
            for part in manifest['parts']:
                with (directory / part['file']).open('rb') as source:
                    shutil.copyfileobj(source, dest, length=8 * 1024 * 1024)
        temporary.rename(archive_path)
    if archive_path.stat().st_size != manifest['archive_bytes'] or sha256(archive_path) != manifest['archive_sha256']:
        raise RuntimeError('Archive SHA-256 mismatch')
    expected = {item['path']: item for item in manifest['files']}
    if len(expected) != len(manifest['files']) or any(not allowed(name) for name in expected):
        raise RuntimeError('Invalid manifest paths')
    with zipfile.ZipFile(archive_path) as archive:
        infos = archive.infolist()
        if len(infos) != len(expected) or {info.filename for info in infos} != set(expected):
            raise RuntimeError('Archive inventory differs from manifest')
        for info in infos:
            item = expected[info.filename]
            if info.file_size != item['bytes'] or stat.S_ISLNK(info.external_attr >> 16):
                raise RuntimeError('Invalid archive member')
            target = ROOT / info.filename
            if not target.resolve().is_relative_to(ROOT.resolve()):
                raise RuntimeError('Destination escapes project directory')
            if target.exists():
                if target.stat().st_size != item['bytes'] or sha256(target) != item['sha256']:
                    raise RuntimeError(f'Existing file differs; preserve it first: {info.filename}')
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                temporary = target.with_name(target.name + '.restoring')
                with archive.open(info) as source, temporary.open('xb') as dest:
                    shutil.copyfileobj(source, dest, length=8 * 1024 * 1024)
                if sha256(temporary) != item['sha256']:
                    raise RuntimeError(f'File verification failed: {info.filename}')
                temporary.rename(target)
            os.utime(target, ns=(target.stat().st_atime_ns, item['mtime_ns']))
    print('State restored and verified. Run setup.ps1, then resume.ps1 for status only.', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['export', 'restore'])
    parser.add_argument('--directory', type=Path, default=ROOT / 'transfer')
    parser.add_argument('--part-bytes', type=int, default=1_000_000_000)
    args = parser.parse_args()
    if args.part_bytes < 1:
        parser.error('--part-bytes must be positive')
    if args.action == 'export':
        export_state(args.directory.resolve(), args.part_bytes)
    else:
        restore_state(args.directory.resolve())


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    main()
