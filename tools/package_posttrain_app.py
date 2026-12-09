"""검증한 앱·고정 가중치·설명서만 묶는다. 데이터·개인 로그·환경은 제외한다."""
from pathlib import Path
import hashlib,json,zipfile,sys
from full_extract import ROOT


def main():
    paths=[]
    for folder in ['tools','configs','dashboard','handoff','output/pdf','outputs']:
        for path in (ROOT/folder).rglob('*'):
            if not path.is_file() or path.is_symlink():continue
            rel=path.relative_to(ROOT).as_posix()
            if rel in {'outputs/posttrain/app_bundle_manifest.json','outputs/posttrain/distribution_validation.json',
                       'outputs/posttrain/completion.json','handoff/app_release.json'}:continue
            if rel.startswith('outputs/') and not rel.startswith(('outputs/full/','outputs/release/','outputs/external/','outputs/v2/','outputs/posttrain/')):continue
            if path.suffix=='.jsonl' and rel not in {'outputs/full/demo/harmless_sample.jsonl','outputs/full/demo/harmless_predictions.jsonl','outputs/release/demo_replay.jsonl'}:continue
            if '__pycache__' in path.parts or path.suffix in {'.parquet','.npy','.npz'}:continue
            if path.suffix=='.pt' and (not rel.startswith('outputs/v2/models/') and not rel.startswith('outputs/full/models/')):continue
            if 'checkpoint' in path.name:continue
            if rel.startswith('outputs/') and path.suffix not in {'.json','.csv','.png','.pt','.joblib','.jsonl','.txt'}:continue
            paths.append(path)
    for name in ['README.md','HANDOFF.md','AGENTS.md','LogGuard_AI.ipynb','requirements.txt','requirements-gpu.txt','setup.ps1','setup_gpu.ps1','start.ps1','train_v2.ps1','verify_v2.ps1']:
        paths.append(ROOT/name)
    paths=sorted(set(paths));inventory=[]
    for path in paths:
        if path.suffix=='.joblib' and not path.relative_to(ROOT).as_posix().startswith('outputs/full/models/'):continue
        data=path.read_bytes();inventory.append({'path':path.relative_to(ROOT).as_posix(),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
    manifest={'format':'logguard-v2-validated-app-1','default_model':'v2','training_performed_by_agent':False,
              'scope':'Code, frozen inference weights, evaluation results and documentation. No personal logs or training caches.',
              'external_evaluation':'outputs/posttrain/external_summary.json','files':inventory}
    folder=ROOT/'dist';folder.mkdir(exist_ok=True);archive_path=folder/'LogGuard_AI_v2_validated_app.zip'
    with zipfile.ZipFile(archive_path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for item in inventory:archive.write(ROOT/item['path'],item['path'])
        archive.writestr('app_bundle_manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    (ROOT/'outputs/posttrain/app_bundle_manifest.json').write_text(json.dumps({'archive':archive_path.name,'bytes':archive_path.stat().st_size,
        'archive_sha256':hashlib.sha256(archive_path.read_bytes()).hexdigest(),'files':len(inventory),'excluded':['work/','transfer/','.venv/','.gpu-packages/','data archives','optimizer checkpoints']},indent=2),encoding='utf-8')
    with zipfile.ZipFile(archive_path) as archive:
        for item in inventory:assert hashlib.sha256(archive.read(item['path'])).hexdigest()==item['sha256']
    print('VERIFIED APP BUNDLE:',archive_path,'files',len(inventory),'bytes',archive_path.stat().st_size,flush=True)


if __name__=='__main__':main()
