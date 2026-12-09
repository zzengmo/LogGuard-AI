"""빈 폴더·CPU 추론으로 배포 묶음을 확인한다. 데이터·GPU·재학습 없이 앱 동작을 검증한다."""
from pathlib import Path
import hashlib,json,os,subprocess,sys,time,zipfile
from full_extract import ROOT


def main():
    archive_path=ROOT/'dist/LogGuard_AI_v2_validated_app.zip'
    destination=ROOT/'work'/('posttrain_distribution_check_'+time.strftime('%Y%m%d_%H%M%S'))
    assert destination.resolve().is_relative_to((ROOT/'work').resolve())
    destination.mkdir(exist_ok=False)
    with zipfile.ZipFile(archive_path) as archive:
        manifest=json.loads(archive.read('app_bundle_manifest.json'))
        for name in archive.namelist():
            assert not name.startswith(('work/','transfer/','.venv/','.gpu-packages/'))
            target=destination/name;assert target.resolve().is_relative_to(destination.resolve())
        for item in manifest['files']:
            assert hashlib.sha256(archive.read(item['path'])).hexdigest()==item['sha256']
        archive.extractall(destination)
    program='''from pathlib import Path
import sys,json
sys.path.insert(0,str(Path.cwd()/'tools'))
from full_service import LocalService
from full_train import DEVICE
assert str(DEVICE)=='cpu'
events=[json.loads(line) for line in Path('outputs/full/demo/harmless_sample.jsonl').read_text(encoding='utf-8').splitlines()]
service=LocalService(Path('work/check_app'),model_version='auto')
try:
 assert service.model_version=='v2'
 service.ingest(events,'bundle_sample')
 state=service.snapshot();assert state['processed']==3 and state['alert_events']==2
 service.switch_model('v1');assert service.snapshot()['processed']==0
 service.ingest(events,'bundle_sample');assert service.snapshot()['processed']==3
 service.switch_model('v2');assert service.snapshot()['processed']==3
 print(json.dumps({'device':str(DEVICE),'v2_processed':3,'v2_alerts':2,'v1_v2_switch_and_record_preservation':True,'source_data_required':False}))
finally:service.close()
'''
    environment=dict(os.environ,PYTHONUTF8='1',LOGGUARD_FORCE_CPU='1')
    result=subprocess.run([sys.executable,'-c',program],cwd=destination,env=environment,capture_output=True,text=True,encoding='utf-8',timeout=120)
    if result.returncode:raise RuntimeError(result.stdout+'\n'+result.stderr)
    record={'archive':archive_path.name,'archive_sha256':hashlib.sha256(archive_path.read_bytes()).hexdigest(),
            'inventory_files_verified':len(manifest['files']),'clean_folder_cpu_inference_passed':True,
            'weights_source_code_and_results_packaged':True,'personal_logs_or_training_cache_included':False,
            'training_performed':False,'runtime':json.loads(result.stdout.strip().splitlines()[-1])}
    (ROOT/'outputs/posttrain/distribution_validation.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    print(json.dumps(record,indent=2),flush=True)


if __name__=='__main__':main()
