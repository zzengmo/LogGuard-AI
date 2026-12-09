"""학습 원본과 개인 로그 없이 코드·운영 모델·결과를 로컬 ZIP으로 묶는다."""
from pathlib import Path
import hashlib
import json
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]


def package():
    release=ROOT/'outputs/release'
    ready=json.loads((release/'release_manifest.json').read_text(encoding='utf-8'))
    assert ready['all_checks_passed']
    files=[]
    for name in ['README.md','HANDOFF.md','AGENTS.md','LogGuard_AI.ipynb','.gitignore','.gitattributes',
                 'setup.ps1','setup_gpu.ps1','start.ps1','resume.ps1','requirements.txt','requirements-gpu.txt']:
        files.append(ROOT/name)
    files.extend((ROOT/'tools').glob('*.py'))
    files.extend((ROOT/'tools').glob('*.ps1'))
    files.extend((ROOT/'tools').glob('*.mjs'))
    files.extend((ROOT/'dashboard').glob('*'))
    files.extend((ROOT/'handoff').glob('*.json'))
    files.append(ROOT/'handoff/NEXT_AGENT_PROMPT.txt')
    files.extend((ROOT/'output/pdf').glob('LogGuard_AI_설명서.pdf'))
    for folder in [ROOT/'outputs/full',release]:
        for extension in ['*.json','*.csv']:
            files.extend(p for p in folder.glob(extension) if p.name not in {'distribution_manifest.json','distribution_validation.json'})
    files.extend((ROOT/'outputs/full/demo').glob('*.jsonl'))
    files.extend(release.glob('demo_replay.jsonl'))
    files.extend((ROOT/'outputs/full/figures').glob('*.png'))
    for folder in [ROOT/'outputs/full/models',release/'models']:
        files.extend(p for p in folder.glob('*.pt') if '.partial.' not in p.name)
        files.extend(folder.glob('*.joblib'))
        files.extend(folder.glob('*.json'))
    files=sorted(set(p for p in files if p.is_file()),key=lambda p:str(p.relative_to(ROOT)))
    inventory=[{'path':p.relative_to(ROOT).as_posix(),'bytes':p.stat().st_size,
                'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]
    manifest={'version':'local-release-v1','contains':'source, saved models, calibration policy, results, report, public replay sample',
              'excludes':['original training data','personal live logs','virtual environments','work caches','credentials'],
              'files':inventory}
    manifest_bytes=json.dumps(manifest,ensure_ascii=False,indent=2).encode('utf-8')
    dest=ROOT/'dist/LogGuard_AI_local_release.zip';dest.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(dest.with_suffix('.partial.zip'),'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for path in files: archive.write(path,path.relative_to(ROOT).as_posix())
        archive.writestr('distribution_manifest.json',manifest_bytes)
    dest.with_suffix('.partial.zip').replace(dest)
    summary={'archive':dest.relative_to(ROOT).as_posix(),'bytes':dest.stat().st_size,
             'sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),'file_count':len(files),
             'files':inventory,'external_upload':False}
    (release/'distribution_manifest.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in summary.items() if k!='files'},indent=2))
    return dest


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');package()
