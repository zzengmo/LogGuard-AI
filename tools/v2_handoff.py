"""Package/restore existing public research inputs. Never preprocess or train a model."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import os
import shutil
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = 'LogGuard-AI-v2-inputs.zip'
MANIFEST = 'v2_transfer_manifest.json'
EXTERNAL = 'work/external/rulepilot/Simulated-Atomic-Test-with-Ground-Truth'


def sha256(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def allowed(name):
    p = PurePosixPath(name)
    if not name or '\\' in name or ':' in name or p.is_absolute() or '..' in p.parts:
        return False
    if name in {'work/full/prepared_manifest.json',
                'outputs/external/ground_truth_matches.csv'}:
        return True
    if name.startswith('work/full/raw/'):
        return len(p.parts) == 4 and p.suffix in {'.parquet', '.json'}
    if name.startswith(EXTERNAL + '/ttp_logs/'):
        return len(p.parts) == 7 and p.suffix == '.xml64'
    return False


def inputs(root):
    prepared = json.loads((root / 'work/full/prepared_manifest.json').read_text(encoding='utf-8'))
    cfg = json.loads((root / 'configs/v2.json').read_text(encoding='utf-8'))
    files = [root / 'work/full/prepared_manifest.json',
             root / 'outputs/external/ground_truth_matches.csv']
    for item in prepared['parts']:
        raw = root / 'work/full/raw' / (item['hour'] + '.parquet')
        if not raw.is_file():
            raise FileNotFoundError(raw)
        files.append(raw)
        audit = raw.with_suffix('.json')
        if audit.is_file():
            files.append(audit)
    for scenario in cfg['rulepilot_roles']:
        found = sorted((root / EXTERNAL / 'ttp_logs' / scenario).glob('*.xml64'))
        if not found:
            raise FileNotFoundError('Missing XML cache: ' + scenario)
        files.extend(found)
    return sorted(set(files))


def export(root, directory):
    files = inputs(root)
    directory.mkdir(parents=True, exist_ok=True)
    archive_path = directory / ARCHIVE
    manifest_path = directory / MANIFEST
    if archive_path.exists() or manifest_path.exists():
        raise FileExistsError('Choose an empty export directory; existing files are preserved.')
    inventory = []
    print('Packing existing inputs only:', len(files), 'files; no preprocessing/training.', flush=True)
    with zipfile.ZipFile(archive_path, 'x', compression=zipfile.ZIP_DEFLATED,
                         compresslevel=1, allowZip64=True) as archive:
        for i, path in enumerate(files):
            name = path.relative_to(root).as_posix()
            if not allowed(name) or path.is_symlink():
                raise ValueError('Invalid input path: ' + name)
            before = path.stat()
            h = hashlib.sha256()
            with path.open('rb') as source, archive.open(name, 'w', force_zip64=True) as target:
                for block in iter(lambda: source.read(8 * 1024 * 1024), b''):
                    h.update(block)
                    target.write(block)
            after = path.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise RuntimeError('Input changed during packaging: ' + name)
            inventory.append(dict(path=name, bytes=before.st_size,
                                  mtime_ns=before.st_mtime_ns, sha256=h.hexdigest()))
            if (i + 1) % 150 == 0:
                print('Packed', i + 1, '/', len(files), flush=True)
    value = dict(format='logguard-v2-inputs-1', archive=ARCHIVE,
                 archive_bytes=archive_path.stat().st_size, archive_sha256=sha256(archive_path),
                 uncompressed_bytes=sum(x['bytes'] for x in inventory), files=inventory,
                 scope='Existing DEDALE raw cache + RulePilot XML + label matches; no v2 training.',
                 original_27gb_zip_required_for_v2=False, trained_models_included=False,
                 dedale_hours=len([x for x in inventory if x['path'].endswith('.parquet')]),
                 rulepilot_xml_files=len([x for x in inventory if x['path'].endswith('.xml64')]),
                 rulepilot_is_previously_observed_development_data=True)
    manifest_path.write_text(json.dumps(value, indent=2), encoding='utf-8')
    print('Archive bytes:', value['archive_bytes'], 'SHA256:', value['archive_sha256'], flush=True)
    return value


def load_manifest(path):
    value = json.loads(path.read_text(encoding='utf-8'))
    if value.get('format') != 'logguard-v2-inputs-1' or value.get('archive') != ARCHIVE:
        raise ValueError('Unsupported input manifest')
    items = value['files']
    if len({x['path'] for x in items}) != len(items) or any(not allowed(x['path']) for x in items):
        raise ValueError('Invalid or duplicate manifest paths')
    if any(not isinstance(x['bytes'], int) or x['bytes'] < 0 for x in items):
        raise ValueError('Invalid file sizes')
    return value


def restore(root, directory, manifest_path):
    value = load_manifest(manifest_path)
    archive_path = directory / ARCHIVE
    if (archive_path.stat().st_size != value['archive_bytes']
            or sha256(archive_path) != value['archive_sha256']):
        raise ValueError('Archive size/SHA256 mismatch; download it again.')
    expected = {x['path']: x for x in value['files']}
    with zipfile.ZipFile(archive_path) as archive:
        infos = archive.infolist()
        if len(infos) != len(expected) or {x.filename for x in infos} != set(expected):
            raise ValueError('Archive inventory differs from manifest')
        # Check all targets before writing anything; preserve different existing files.
        for info in infos:
            item = expected[info.filename]
            target = root / info.filename
            if (info.file_size != item['bytes'] or stat.S_ISLNK(info.external_attr >> 16)
                    or not target.resolve().is_relative_to(root.resolve())):
                raise ValueError('Unsafe archive member: ' + info.filename)
            if target.exists() and (target.stat().st_size != item['bytes'] or sha256(target) != item['sha256']):
                raise FileExistsError('Existing file differs; preserve it first: ' + info.filename)
        for i, info in enumerate(infos):
            item = expected[info.filename]
            target = root / info.filename
            if not target.exists():
                target.parent.mkdir(parents=True, exist_ok=True)
                temporary = target.with_name(target.name + '.restoring')
                with archive.open(info) as source, temporary.open('xb') as dest:
                    shutil.copyfileobj(source, dest, length=8 * 1024 * 1024)
                if sha256(temporary) != item['sha256']:
                    raise ValueError('Restored file SHA256 mismatch: ' + info.filename)
                temporary.rename(target)
            os.utime(target, ns=(target.stat().st_atime_ns, item['mtime_ns']))
            if (i + 1) % 150 == 0:
                print('Restored', i + 1, '/', len(infos), flush=True)
    print('Inputs restored and SHA256 verified. No training was started.', flush=True)


def check(root, manifest_path):
    value = load_manifest(manifest_path)
    problems = []
    for item in value['files']:
        path = root / item['path']
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError('Path escapes destination')
        if not path.is_file() or path.stat().st_size != item['bytes'] or sha256(path) != item['sha256']:
            problems.append(item['path'])
    print(json.dumps(dict(ok=not problems, checked=len(value['files']),
                          dedale_hours=value['dedale_hours'],
                          rulepilot_xml_files=value['rulepilot_xml_files'],
                          missing_or_changed=problems), indent=2))
    return not problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['export', 'restore', 'check'])
    parser.add_argument('--directory', type=Path, default=ROOT / 'transfer/v2')
    parser.add_argument('--manifest', type=Path, default=ROOT / 'handoff' / MANIFEST)
    parser.add_argument('--root', type=Path, default=ROOT, help='Restore/check destination (default: this checkout)')
    args = parser.parse_args()
    root = args.root.resolve()
    if args.action == 'export':
        if root != ROOT:
            parser.error('Export uses this project only.')
        export(root, args.directory.resolve())
    elif args.action == 'restore':
        restore(root, args.directory.resolve(), args.manifest.resolve())
    else:
        return 0 if check(root, args.manifest.resolve()) else 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
