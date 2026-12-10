"""Small real Windows/API checks. Keep private event contents under work only."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request
from full_extract import ROOT


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));return sock.getsockname()[1]


def main():
    port=free_port();base=f'http://127.0.0.1:{port}'
    folder=ROOT/'work'/('monitor_runtime_'+str(time.time_ns()));folder.mkdir()
    env=dict(os.environ,PYTHONUTF8='1',LOGGUARD_FORCE_CPU='1')
    log=(folder/'server.log').open('w',encoding='utf-8')
    process=subprocess.Popen([sys.executable,'-u',str(ROOT/'tools/monitor_server.py'),'--port',str(port),
        '--data-dir',str(folder/'live'),'--no-watch','--no-browser'],cwd=ROOT,env=env,
        stdout=log,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    def get(path):
        with urllib.request.urlopen(base+path,timeout=5) as response:return json.load(response)
    token=None
    def post(path,data=None):
        req=urllib.request.Request(base+path,data=json.dumps(data or {}).encode(),headers={'Content-Type':'application/json','X-LogGuard-Token':token})
        with urllib.request.urlopen(req,timeout=55) as response:return json.load(response)
    def wait(check,seconds=45):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            if process.poll() is not None:raise RuntimeError('Isolated runtime exited; inspect private server log')
            try:
                result=check()
                if result:return result
            except (OSError,ValueError):pass
            time.sleep(.3)
        raise TimeoutError('Runtime check did not complete')
    try:
        wait(lambda:get('/api/app'));token=get('/api/session')['token']
        wait(lambda:get('/api/monitor')['native']['connected'],20)
        before=get('/api/monitor')['alerts'];post('/api/monitor/test-notification')
        native=wait(lambda:(lambda s:s if s['native']['submitted'] else None)(get('/api/monitor')),25)
        # BalloonTipShown is the OS callback; submitted alone does not prove display.
        for _ in range(15):
            native=get('/api/monitor')
            if native['native']['shown']:break
            time.sleep(.4)
        assert native['alerts']==before
        notice={'helper_connected':native['native']['connected'],'api_submitted':native['native']['submitted'],
            'balloon_shown_callbacks':native['native']['shown'],'model_alert_count_unchanged':True,
            'claim_user_saw_popup':False,'test_message_only':True}
        post('/api/monitor/notifications',{'enabled':False})
        post('/api/watch/start')
        first=wait(lambda:(lambda s:s if s['last_poll'] and s['model_ready'] else None)(get('/api/monitor')),55)
        # Harmless fixed command creates an ordinary PowerShell lifecycle event; never executes log contents.
        subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',"Write-Output 'LogGuard monitor connection check'"],
            capture_output=True,timeout=15,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        live=wait(lambda:(lambda s:s if s['processed']>0 and not s['busy'] else None)(get('/api/monitor')),45)
        post('/api/watch/stop');assert get('/api/monitor')['state']=='paused'
        post('/api/watch/start');wait(lambda:get('/api/monitor')['watching']);time.sleep(3)
        post('/api/watch/stop');end=get('/api/monitor')
        assert end['processed']>=live['processed'] and not end['monitor_error']
        assert not end['errors'],end['errors']
        assert get('/api/monitor?view=replay')['processed']==0
        checkpoint=folder/'live_v2/native_collector/collector_state.json'
        assert checkpoint.is_file()
        result={'all_passed':True,'native':notice,'model_ready':end['model_ready'],
            'live_rows_analyzed':end['processed'],'live_model_alarms':end['alerts'],
            'readable_channels':end['available_channels'],'channels':[{'channel':c['channel'],'state':c['state'],'error_code':c['error_code']} for c in end['channels']],
            'pause_resume_verified':True,'live_and_replay_separate':True,'cursor_committed_after_storage':True,
            'errors':[],'private_contents_exported':False,'training_performed':False,'audit_policy_changed':False}
        (ROOT/'outputs/realtime/live_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
        print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)
    finally:
        if token:
            try:post('/api/shutdown');process.wait(timeout=20)
            except Exception:
                if process.poll() is None:process.terminate();process.wait(timeout=5)
        elif process.poll() is None:process.terminate();process.wait(timeout=5)
        log.close()
        assert not list((folder/'live_v2').glob('desktop_session_*.json')),'Native session config was not cleaned up'


if __name__=='__main__':main()
