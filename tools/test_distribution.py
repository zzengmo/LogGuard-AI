"""배포 ZIP을 격리 폴더에 풀어 원본/캐시 없이 CPU 추론과 UI 시작을 확인한다."""
from pathlib import Path
import hashlib
import json
import os
import queue
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile

ROOT=Path(__file__).resolve().parents[1]


def test_distribution():
    archive=ROOT/'dist/LogGuard_AI_local_release.zip'
    with tempfile.TemporaryDirectory(prefix='distribution-',dir=ROOT/'work/release') as folder:
        target=Path(folder).resolve()
        assert target.is_relative_to((ROOT/'work/release').resolve())
        with zipfile.ZipFile(archive) as zipped:
            for name in zipped.namelist():
                assert (target/name).resolve().is_relative_to(target)
                assert not name.startswith(('work/','.venv/','.gpu-packages/','transfer/'))
            inventory=json.loads(zipped.read('distribution_manifest.json'))
            for item in inventory['files']:
                assert hashlib.sha256(zipped.read(item['path'])).hexdigest()==item['sha256']
            zipped.extractall(target)
        env=dict(os.environ,LOGGUARD_FORCE_CPU='1',PYTHONUTF8='1')
        output=target/'predictions.jsonl'
        result=subprocess.run([sys.executable,str(target/'tools/full_predict.py'),
            '--input',str(target/'outputs/full/demo/harmless_sample.jsonl'),
            '--output',str(output),'--mode','consensus','--budget','0.0001'],
            cwd=target,env=env,capture_output=True,timeout=90)
        assert result.returncode==0,result.stderr.decode('utf-8',errors='replace')
        rows=[json.loads(line) for line in output.read_text(encoding='utf-8').splitlines()]
        assert len(rows)==3 and all(row['mode']=='consensus' for row in rows)
        process=subprocess.Popen([sys.executable,str(target/'tools/full_dashboard.py'),'--port','0'],
            cwd=target,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        lines=queue.Queue()
        def read_lines():
            for line in process.stdout: lines.put(line.decode('utf-8',errors='replace'))
        threading.Thread(target=read_lines,daemon=True).start()
        base=None;token=None
        try:
            until=time.monotonic()+35
            while time.monotonic()<until:
                line=lines.get(timeout=35)
                match=re.search(r'http://127\.0\.0\.1:\d+',line)
                if match:base=match.group(0);break
                assert process.poll() is None,line
            assert base,'패키지 대시보드가 시작하지 않았습니다.'
            with urllib.request.urlopen(base+'/') as response:assert b'LogGuard' in response.read()
            token=json.load(urllib.request.urlopen(base+'/api/session'))['token']
            def post(path):
                req=urllib.request.Request(base+path,data=b'{}',headers={'Content-Type':'application/json','X-LogGuard-Token':token})
                return json.load(urllib.request.urlopen(req))
            post('/api/demo')
            for _ in range(60):
                state=json.load(urllib.request.urlopen(base+'/api/status'))
                if state['processed']==3:break
                time.sleep(.5)
            assert state['processed']==3 and not state['errors'],state['errors']
            post('/api/shutdown')
            process.wait(timeout=20)
            assert process.returncode==0
        finally:
            if process.poll() is None and base and token:
                try:
                    req=urllib.request.Request(base+'/api/shutdown',data=b'{}',headers={'Content-Type':'application/json','X-LogGuard-Token':token})
                    urllib.request.urlopen(req,timeout=3).close();process.wait(timeout=20)
                except Exception:process.terminate()
        summary={'all_passed':True,'zip_sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),
            'inventory_verified':True,'path_boundaries_verified':True,'source_data_and_cache_absent':True,
            'cpu_cli_scored_rows':len(rows),'dashboard_demo_scored_rows':state['processed'],
            'dashboard_shutdown_clean':process.returncode==0}
    (ROOT/'outputs/release/distribution_validation.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2))
    return summary


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');test_distribution()
