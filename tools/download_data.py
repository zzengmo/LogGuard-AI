"""인계 시 기록한 원제공처에서 원본을 받고 해시·크기·캐시용 시각을 확인한다."""
from pathlib import Path
import argparse
import os
import sys
import urllib.request
from project_status import ROOT, read_json, sha256


def download(item):
    path = ROOT / item['file']
    if path.exists():
        if path.stat().st_size != item['bytes'] or sha256(path) != item['sha256']:
            raise RuntimeError(f'Existing file differs; preserve or relocate it first: {path.name}')
        print('Already verified:', path.name, flush=True)
    else:
        temporary = path.with_suffix(path.suffix + '.download')
        offset = temporary.stat().st_size if temporary.exists() else 0
        request = urllib.request.Request(item['url'], headers={'User-Agent': 'LogGuard-AI-handoff/1'})
        if offset:
            request.add_header('Range', f'bytes={offset}-')
        with urllib.request.urlopen(request, timeout=120) as response:
            if offset and response.status == 206:
                if not response.headers.get('Content-Range', '').startswith(f'bytes {offset}-'):
                    raise RuntimeError('Unexpected Content-Range; partial download was preserved.')
                mode = 'ab'
            else:
                offset, mode = 0, 'wb'
            with temporary.open(mode) as stream:
                while chunk := response.read(8 * 1024 * 1024):
                    stream.write(chunk)
                    offset += len(chunk)
                    if offset % (256 * 1024 * 1024) < len(chunk):
                        print(path.name, f'{offset / 1e9:.2f}/{item["bytes"] / 1e9:.2f} GB', flush=True)
        if temporary.stat().st_size != item['bytes'] or sha256(temporary) != item['sha256']:
            raise RuntimeError(f'Download verification failed; preserved {temporary.name}')
        temporary.rename(path)
    os.utime(path, ns=(path.stat().st_atime_ns, item['mtime_ns']))
    print('Ready:', path.name, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', nargs='+', help='Exact filenames; otherwise download all four.')
    args = parser.parse_args()
    files = read_json(ROOT / 'handoff/data_manifest.json')['files']
    unknown = set(args.only or []) - {item['file'] for item in files}
    if unknown:
        parser.error(f'Unknown filenames: {sorted(unknown)}')
    for item in files:
        if not args.only or item['file'] in args.only:
            download(item)


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    main()
