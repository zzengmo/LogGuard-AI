"""Package frozen models and final app; verify an isolated CPU copy without training."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from full_extract import ROOT
from final_team_evidence import frozen_hashes

OUT = ROOT / 'outputs/final'
DESTINATION = ROOT / 'dist/LogGuard_AI_final_team_app.zip'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def files():
    result = []
    for folder in ['tools', 'configs', 'dashboard', 'handoff', 'output/pdf', 'outputs']:
        for path in (ROOT / folder).rglob('*'):
            if not path.is_file() or path.is_symlink() or '__pycache__' in path.parts:continue
            relative = path.relative_to(ROOT).as_posix()
            if relative.startswith('outputs/'):
                if not relative.startswith(tuple('outputs/' + name + '/' for name in ['full','release','external','v2','posttrain','final'])):continue
                if path.suffix not in {'.json','.csv','.png','.pt','.joblib','.jsonl','.txt'}:continue
                if path.suffix == '.jsonl' and relative not in {
                    'outputs/full/demo/harmless_sample.jsonl','outputs/full/demo/harmless_predictions.jsonl','outputs/release/demo_replay.jsonl'}:continue
                if path.suffix in {'.pt','.joblib'} and not relative.startswith(('outputs/full/models/','outputs/v2/models/')):continue
            if 'checkpoint' in path.name or '.partial.' in path.name or path.suffix in {'.parquet','.npy','.npz','.pyc'}:continue
            if relative == 'outputs/final/distribution_manifest.json':continue
            result.append(path)
    for name in ['README.md','HANDOFF.md','AGENTS.md','.gitignore','.gitattributes','LogGuard_AI.ipynb',
                 'requirements.txt','requirements-gpu.txt','setup.ps1','setup_gpu.ps1','start.ps1','train_v2.ps1','verify_v2.ps1']:
        result.append(ROOT / name)
    return sorted(set(result))


def inventory(paths):
    return [{'path': path.relative_to(ROOT).as_posix(), 'bytes': path.stat().st_size, 'sha256': sha(path)} for path in paths]


def core_signature(items):
    core = {item['path']: item['sha256'] for item in items if item['path'].startswith(
        ('tools/','configs/','dashboard/','outputs/full/models/','outputs/v2/models/'))
        or item['path'] in {'outputs/v2/deployment.json','outputs/v2/training_protocol.json','outputs/release/operational_policy.json'}}
    return hashlib.sha256(json.dumps(core,sort_keys=True).encode()).hexdigest()


def pack(path, items):
    manifest = {'format':'logguard-final-team-app-1','default_model':'v2',
        'training_performed':False,'prediction_scores_or_thresholds_changed':False,
        'runtime_core_sha256':core_signature(items),
        'excludes':['personal live logs','source data archives','training caches','virtual environments','optimizer checkpoints','teammate ZIPs'],
        'files':items}
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for item in items:archive.write(ROOT/item['path'],item['path'])
        archive.writestr('app_bundle_manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    verify(path)
    return manifest


def verify(path):
    with zipfile.ZipFile(path) as archive:
        manifest=json.loads(archive.read('app_bundle_manifest.json'))
        assert len(archive.namelist())==len(manifest['files'])+1
        for item in manifest['files']:
            assert not item['path'].startswith(('work/','transfer/','.venv/','.gpu-packages/'))
            value=archive.read(item['path'])
            assert len(value)==item['bytes'] and hashlib.sha256(value).hexdigest()==item['sha256']
    return manifest


def cpu_check(path):
    base=ROOT/'work/final_distribution'
    base.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=base) as temporary:
        destination=Path(temporary)
        with zipfile.ZipFile(path) as archive:
            for name in archive.namelist():
                assert (destination/name).resolve().is_relative_to(destination.resolve())
            archive.extractall(destination)
        program=r'''
import json,sys,threading,urllib.request
from pathlib import Path
sys.path.insert(0,str(Path.cwd()/'tools'))
from full_service import LocalService
from full_dashboard import LocalHTTPServer,handler_for
from full_train import DEVICE
assert str(DEVICE)=='cpu'
events=[json.loads(line) for line in Path('outputs/full/demo/harmless_sample.jsonl').read_text(encoding='utf-8').splitlines()]
service=LocalService(Path('work/check'),model_version='v2')
server=None
try:
 service.ingest(events,'bundle')
 state=service.snapshot()
 assert state['processed']==3 and state['alert_events']==2
 assert state['five_minute_windows']['alert_windows']==1
 assert state['five_minute_windows']['preserved_alert_events']==2
 evidence=service.review_event('bundle',state['events'][0]['uid'])
 assert evidence['review_only'] and not evidence['changes_model_predictions']
 service.switch_model('v1');assert service.snapshot()['processed']==0
 service.ingest(events,'bundle');assert service.snapshot()['processed']==3
 service.switch_model('v2');assert service.snapshot()['processed']==3
 server=LocalHTTPServer(('127.0.0.1',0),handler_for(service,'bundle-token'))
 thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
 base=f'http://127.0.0.1:{server.server_port}'
 with urllib.request.urlopen(base+'/reports/final_report.pdf') as response:
  assert response.headers['Content-Type']=='application/pdf' and response.read(5)==b'%PDF-'
 print(json.dumps({'device':str(DEVICE),'v2_sample_rows':3,'v2_sample_alerts':2,'window_preserves_all_alerts':True,'process_review_available':True,'v1_v2_records_preserved':True,'final_pdf_downloaded_over_local_http':True,'training_performed':False,'personal_logs_used':False}))
finally:
 if server is not None:server.shutdown();server.server_close();thread.join()
 service.close()
'''
        result=subprocess.run([sys.executable,'-c',program],cwd=destination,
            env=dict(os.environ,PYTHONUTF8='1',LOGGUARD_FORCE_CPU='1'),capture_output=True,
            text=True,encoding='utf-8',timeout=120)
        if result.returncode:raise RuntimeError(result.stdout+'\n'+result.stderr)
        return json.loads(result.stdout.strip().splitlines()[-1])


def main():
    before=frozen_hashes()
    for name in ['implementation_checks.json','browser_validation.json','regression_validation.json']:
        assert json.loads((OUT/name).read_text(encoding='utf-8'))['all_passed']
    pdf_validation=json.loads((OUT/'pdf_validation.json').read_text(encoding='utf-8'))
    assert pdf_validation['visually_reviewed']
    detailed=json.loads((OUT/'detailed_report_manifest.json').read_text(encoding='utf-8'))
    assert detailed['pdf_sha256']==pdf_validation['pdf_sha256']==sha(ROOT/detailed['report'])
    assert detailed['pages']==pdf_validation['pages']
    assert json.loads((OUT/'notebook_validation.json').read_text(encoding='utf-8'))['execution_errors']==0
    DESTINATION.parent.mkdir(exist_ok=True)
    candidate=DESTINATION.with_name('LogGuard_AI_final_team_app.candidate.zip')
    initial=pack(candidate,inventory(files()))
    runtime=cpu_check(candidate)
    validation={'clean_copy_cpu_verified':True,'runtime_core_sha256':initial['runtime_core_sha256'],
        'runtime':runtime,'training_performed':False,'source_data_required_for_inference':False}
    (OUT/'distribution_validation.json').write_text(json.dumps(validation,indent=2),encoding='utf-8')
    completion={'state':'final_no_retraining_team_integration_complete','date_kst':'2026-12-10',
        'training_performed':False,'optimizer_steps':0,'models_and_thresholds_preserved':True,
        'process_evidence_integrated':True,'utc_five_minute_summary_integrated':True,
        'python_checks_passed':22,'browser_checks_passed':9,'pdf_pages':pdf_validation['pages'],
        'pdf_report_scope':'comprehensive_project_explanation',
        'report_chapters':detailed['chapters'],'report_sections':detailed['sections'],
        'summary_pdf_preserved':detailed['summary_preserved'],
        'pdf_visually_reviewed':True,'new_notebook_cells_executed':5,'clean_copy_cpu_verified':True,
        'predictive_performance_improvement_claimed':False,'three_person_frozen_model_ranking_completed':False,
        'external_recall_unchanged':.27291956245845167,'external_fpr_unchanged':.042382946802525474,
        'pdf':'output/pdf/LogGuard_AI_최종통합_설명서.pdf','archive':DESTINATION.relative_to(ROOT).as_posix(),
        'publication':'local artifacts; historical GitHub release not replaced'}
    (OUT/'completion.json').write_text(json.dumps(completion,ensure_ascii=False,indent=2),encoding='utf-8')
    final=pack(DESTINATION,inventory(files()))
    assert final['runtime_core_sha256']==initial['runtime_core_sha256']
    assert before==frozen_hashes()
    receipt={'archive':DESTINATION.relative_to(ROOT).as_posix(),'bytes':DESTINATION.stat().st_size,
        'sha256':sha(DESTINATION),'file_count':len(final['files']),
        'runtime_core_sha256':final['runtime_core_sha256'],'all_member_hashes_verified':True,
        'isolated_cpu_core_verified':True,'contains_model_weights':True,'external_upload':False}
    (OUT/'distribution_manifest.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    candidate.unlink()
    print(json.dumps(receipt,indent=2),flush=True)


if __name__=='__main__':
    main()
