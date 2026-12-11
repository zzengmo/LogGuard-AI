"""Allowlist runtime ZIP; validate a copied app/launcher on CPU, without training."""
import ast
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from full_extract import ROOT
from validate_monitor_runtime import free_port

OUT=ROOT/'outputs/realtime'
DEST=ROOT/'dist/LogGuard_AI_realtime_app.zip'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_check():
    values=json.loads((ROOT/'outputs/final/frozen_artifacts.json').read_text(encoding='utf-8'))['sha256']
    for relative,expected in values.items():assert sha(ROOT/relative)==expected,relative
    return values


def runtime_sources():
    names={'monitor_server','monitor_preflight'};pending=list(names)
    while pending:
        source=(ROOT/'tools'/(pending.pop()+'.py')).read_text(encoding='utf-8')
        for node in ast.walk(ast.parse(source)):
            possible=([node.module.split('.')[0]] if isinstance(node,ast.ImportFrom) and node.module
                else [n.name.split('.')[0] for n in node.names] if isinstance(node,ast.Import) else [])
            for name in possible:
                if name not in names and (ROOT/'tools'/(name+'.py')).is_file():names.add(name);pending.append(name)
    return ['tools/'+name+'.py' for name in sorted(names)]


def selected_files():
    mapping={name:ROOT/name for name in runtime_sources()}
    mapping.update({name:ROOT/name for name in [
        'tools/monitor_tray.ps1','run_monitor.ps1','run_monitor_web.ps1','run_monitor_admin.ps1','setup_monitor.ps1','requirements-monitor.txt',
        'LogGuard AI.exe','LogGuard AI 백그라운드.exe','desktop/Microsoft.Web.WebView2.Core.dll','desktop/Microsoft.Web.WebView2.WinForms.dll',
        'desktop/WebView2Loader.dll','desktop/WebView2-LICENSE.txt','desktop/WebView2-NOTICE.txt',
        'LogGuard_AI_실시간감시.cmd','LogGuard_AI_관리자감시.cmd','LogGuard_AI_설치.cmd',
        'handoff/REALTIME_APP.md','configs/v2.json','outputs/v2/deployment.json','outputs/v2/training_protocol.json',
        'outputs/v2/models/nlp_context.pt','outputs/posttrain/app_deployment.json','outputs/posttrain/external_summary.json',
        'outputs/release/demo_replay.jsonl','outputs/release/demo_replay_provenance.json','outputs/full/demo/harmless_sample.jsonl']})
    mapping['README.md']=ROOT/'handoff/REALTIME_APP.md'
    for folder in ['monitor_ui','outputs/realtime']:
        for p in (ROOT/folder).rglob('*'):
            if not p.is_file() or '__pycache__' in p.parts:continue
            if folder=='outputs/realtime' and (p.name=='distribution_manifest.json' or p.suffix not in {'.json','.png'}):continue
            mapping[p.relative_to(ROOT).as_posix()]=p
    return mapping


def pack(path):
    mapping=selected_files();items=[]
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for name,p in sorted(mapping.items()):
            assert p.is_file(),name
            assert not name.startswith(('work/','.venv/','.gpu-packages/','transfer/'))
            assert p.suffix not in {'.sqlite3','.evtx','.parquet','.npy','.npz','.log'}
            items.append({'path':name,'sha256':sha(p),'bytes':p.stat().st_size})
            archive.write(p,name)
        manifest={'format':'logguard-realtime-1','model':'v2','files':items,'private_live_logs_included':False,
            'training_performed':False,'contains_weights':True,'distribution':'local ZIP; not publicly uploaded'}
        archive.writestr('app_bundle_manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None
        assert len(archive.namelist())==len(items)+1
        for item in items:assert hashlib.sha256(archive.read(item['path'])).hexdigest()==item['sha256']
    return manifest


def clean_copy_check(path):
    folder=ROOT/'work'/('monitor_distribution_'+str(time.time_ns()))/'app with spaces'
    folder.mkdir(parents=True)
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():assert (folder/name).resolve().is_relative_to(folder.resolve())
        archive.extractall(folder)
    # Reuse installed packages, but no original code, .gpu-packages, source data or caches.
    subprocess.run([sys.executable,'-m','venv','--without-pip',str(folder/'.venv')],check=True,capture_output=True,timeout=30)
    site=folder/'.venv/Lib/site-packages'
    (site/'validation_runtime.pth').write_text(str(ROOT/'.venv/Lib/site-packages')+'\n',encoding='utf-8')
    python=folder/'.venv/Scripts/python.exe';env=dict(os.environ,PYTHONUTF8='1',LOGGUARD_FORCE_CPU='1')
    result=subprocess.run([str(python),'tools/monitor_preflight.py'],cwd=folder,env=env,capture_output=True,text=True,encoding='utf-8',timeout=45)
    if result.returncode:raise RuntimeError(result.stderr[-2500:])
    preflight=json.loads(result.stdout.strip());assert preflight['device']=='cpu'
    port=free_port();base=f'http://127.0.0.1:{port}';token=None
    def get(path):
        with urllib.request.urlopen(base+path,timeout=5) as response:return json.load(response)
    def post(path,data=None):
        request=urllib.request.Request(base+path,data=json.dumps(data or {}).encode(),headers={'Content-Type':'application/json','X-LogGuard-Token':token})
        with urllib.request.urlopen(request,timeout=15) as response:return json.load(response)
    def launch():
        # A Windows background child can retain an inherited pipe after its launcher exits.
        # File redirection verifies the actual launcher without waiting for the server's stdout EOF.
        with (folder/'launcher-check.log').open('a',encoding='utf-8') as log:
            result=subprocess.run(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(folder/'run_monitor.ps1'),'-Port',str(port),'-NoWatch','-NoNative','-NoBrowser'],
                cwd=folder,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode:raise RuntimeError('Copied launcher failed; inspect isolated launcher-check.log')
    try:
        launch();first=get('/api/app');token=get('/api/session')['token'];launch();second=get('/api/app')
        assert first['pid']==second['pid'],'Second launch created a duplicate server'
        assert get('/api/monitor')['state']=='paused'
        post('/api/replay')
        for _ in range(150):
            replay=get('/api/monitor?view=replay')
            if replay['processed']==160 and not replay['busy']:break
            time.sleep(.2)
        assert replay['processed']==160 and replay['alerts']==24
        assert not replay['errors'] and get('/api/monitor')['processed']==0
        item=post('/api/monitor/event',{'id':replay['alert_rows'][0]['id']})
        assert item['detail']['paths'] and not item['changes_prediction']
        with urllib.request.urlopen(base+'/fonts/Pretendard-Regular.ttf') as response:assert len(response.read())>1000
        post('/api/monitor/notifications',{'enabled':False})
        post('/api/shutdown');time.sleep(2)
        import psutil
        try:
            process=psutil.Process(first['pid'])
            process.wait(timeout=20)
        except psutil.NoSuchProcess:pass
        launch();token=get('/api/session')['token'];restarted=get('/api/monitor?view=replay')
        assert restarted['processed']==160 and restarted['alerts']==24 and not restarted['native']['enabled']
        return {'all_passed':True,'clean_code_copy':True,'installed_packages_reused_for_check':True,'source_data_or_original_cache_used':False,
            'runtime':preflight['runtime'],'device':preflight['device'],'launcher_path_with_spaces':True,'duplicate_launcher_reuses_server':True,
            'public_replay_rows':160,'public_replay_alarms':24,'observed_path_details':True,'restart_preserves_records_and_settings':True,
            'training_performed':False,'personal_logs_used':False,'live_collection_started':False}
    finally:
        if token is None:
            try:token=get('/api/session')['token']
            except OSError:pass
        if token:
            try:
                pid=get('/api/app')['pid'];post('/api/shutdown')
                import psutil
                try:psutil.Process(pid).wait(timeout=20)
                except psutil.NoSuchProcess:pass
            except OSError:pass


def main():
    before=frozen_check()
    for name in ['implementation_checks.json','browser_validation.json','live_validation.json']:
        assert json.loads((OUT/name).read_text(encoding='utf-8'))['all_passed']
    assert json.loads((OUT/'notebook_validation.json').read_text(encoding='utf-8'))['execution_errors']==0
    DEST.parent.mkdir(exist_ok=True);candidate=DEST.with_suffix('.candidate.zip')
    pack(candidate);validation=clean_copy_check(candidate)
    (OUT/'distribution_validation.json').write_text(json.dumps(validation,indent=2),encoding='utf-8')
    assert before==frozen_check()
    completion={'state':'realtime_app_validated','date_kst':'2026-12-10','model':'v2','python_tests':16,'browser_checks':12,
        'models_and_thresholds_preserved':True,'training_performed':False,'live_collection_verified':True,
        'native_helper_and_submission_verified':True,'native_popup_display_confirmed':False,
        'all_private_logs_stay_under_work':True,'read_only_collection':True,
        'notebook_old_cells_preserved':76,'new_definition_cells_executed':6,
        'archive':DEST.relative_to(ROOT).as_posix(),'distribution_validation':'outputs/realtime/distribution_validation.json',
        'frozen_hashes_checked':len(before),'external_recall_unchanged':.27291956245845167,'external_fpr_unchanged':.042382946802525474,
        'publication':'local only; existing GitHub releases preserved'}
    (OUT/'completion.json').write_text(json.dumps(completion,indent=2),encoding='utf-8')
    manifest=pack(DEST);candidate.unlink()
    receipt={'archive':DEST.relative_to(ROOT).as_posix(),'bytes':DEST.stat().st_size,'sha256':sha(DEST),
        'file_count':len(manifest['files']),'all_member_hashes_verified':True,'clean_copy_cpu_verified':True,
        'contains_model_weights':True,'personal_logs_included':False,'external_upload':False}
    (OUT/'distribution_manifest.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    status_path=ROOT/'handoff/status.json';status=json.loads(status_path.read_text(encoding='utf-8'))
    status.update(state='realtime_app_validated',latest_user_request='Build an actual real-time Windows log monitoring application.',
        realtime_app='LogGuard_AI_실시간감시.cmd',realtime_usage='handoff/REALTIME_APP.md',realtime_validation='outputs/realtime/completion.json',
        realtime_archive=receipt['archive'],realtime_published_to_github=False,next_stage='Use real-time monitor; no new training authorized.')
    status_path.write_text(json.dumps(status,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(receipt,indent=2),flush=True)


if __name__=='__main__':main()
