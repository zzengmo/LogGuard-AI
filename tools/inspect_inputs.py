"""원본을 변경하지 않고 PDF, ZIP, Parquet의 구조를 조사한다."""
from pathlib import Path
import json
import zipfile
import argparse
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'work' / 'inspection'
OUT.mkdir(parents=True, exist_ok=True)
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--pdf-dir', type=Path, default=ROOT / 'references')
pdf_root = parser.parse_args().pdf_dir
for name in ['LogGuard_AI_Dataset_Download_Guide.pdf', 'NLP.pdf', '카운트기반의단어표현_추가.pdf']:
    reader = PdfReader(pdf_root / name)
    pages = [f'\n--- PAGE {i+1} ---\n{page.extract_text() or ""}' for i, page in enumerate(reader.pages)]
    (OUT / (Path(name).stem + '.txt')).write_text(''.join(pages), encoding='utf-8')
    print(name, 'pages=', len(pages))
for path in ROOT.glob('*.zip'):
    with zipfile.ZipFile(path) as zf:
        infos = zf.infolist()
        manifest = [{'name': x.filename, 'bytes': x.file_size, 'compressed': x.compress_size} for x in infos]
        (OUT / (path.stem + '_manifest.json')).write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
        print(path.name, 'members=', len(infos), 'uncompressed_GB=', round(sum(x.file_size for x in infos)/1e9, 3))
        print(json.dumps(manifest[:12], ensure_ascii=False, indent=2))
        for info in [x for x in infos if not x.is_dir()][:3]:
            with zf.open(info) as stream:
                chunk = stream.read(10000)
                text = chunk.decode('utf-8', errors='replace')
                (OUT / (path.stem + '_' + str(infos.index(info)) + '_sample.txt')).write_text(text, encoding='utf-8')
                print('sample', info.filename, text[:1500])
