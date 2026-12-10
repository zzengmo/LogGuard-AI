"""Isolated local UI screenshots of a saved public replay; no live collection."""
from pathlib import Path
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request

ROOT=Path(__file__).resolve().parents[1]


def available_port():
    with socket.socket() as s:
        s.bind(('127.0.0.1',0));return s.getsockname()[1]


def main():
    port,debug=available_port(),available_port()
    folder=ROOT/'work/ppt_talk'/('session-'+str(time.time_ns()));folder.mkdir(parents=True)
    edge=Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')
    if not edge.exists():edge=Path('C:/Program Files/Microsoft/Edge/Application/msedge.exe')
    environment=dict(os.environ,PYTHONUTF8='1',LOGGUARD_FORCE_CPU='1',
                     LOGGUARD_TEST_URL=f'http://127.0.0.1:{port}',LOGGUARD_DEBUG_URL=f'http://127.0.0.1:{debug}')
    flags=getattr(subprocess,'CREATE_NO_WINDOW',0);browser=None
    with (folder/'server.log').open('w',encoding='utf-8') as slog,(folder/'browser.log').open('w',encoding='utf-8') as blog:
        server=subprocess.Popen([sys.executable,'-u',str(ROOT/'tools/full_dashboard.py'),'--port',str(port),
                                 '--data-dir',str(folder/'live'),'--model','v2'],cwd=ROOT,env=environment,
                                stdout=slog,stderr=subprocess.STDOUT,creationflags=flags)
        try:
            for _ in range(120):
                try:
                    urllib.request.urlopen(environment['LOGGUARD_TEST_URL']+'/api/status',timeout=1).close();break
                except Exception:
                    if server.poll() is not None:raise RuntimeError('Isolated server failed; inspect its log')
                    time.sleep(.25)
            else:raise TimeoutError('Server startup')
            browser=subprocess.Popen([str(edge),'--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check',
                '--disable-extensions','--remote-debugging-port='+str(debug),'--user-data-dir='+str(folder/'edge'),
                environment['LOGGUARD_TEST_URL']],stdout=blog,stderr=subprocess.STDOUT,creationflags=flags)
            for _ in range(120):
                try:
                    with urllib.request.urlopen(environment['LOGGUARD_DEBUG_URL']+'/json',timeout=1) as response:
                        if any(p['url'].startswith(environment['LOGGUARD_TEST_URL']) for p in json.load(response)):break
                except Exception:pass
                time.sleep(.25)
            result=subprocess.run(['node','tools/capture_talk_demo.mjs'],cwd=ROOT,env=environment,
                                  capture_output=True,text=True,encoding='utf-8',timeout=150,creationflags=flags)
            if result.returncode:raise RuntimeError(result.stderr[-2500:])
            print(result.stdout,flush=True)
        finally:
            try:
                with urllib.request.urlopen(environment['LOGGUARD_TEST_URL']+'/api/session',timeout=2) as response:token=json.load(response)['token']
                request=urllib.request.Request(environment['LOGGUARD_TEST_URL']+'/api/shutdown',data=b'{}',headers={'Content-Type':'application/json','X-LogGuard-Token':token})
                urllib.request.urlopen(request,timeout=3).close();server.wait(timeout=10)
            except Exception:
                if server.poll() is None:server.terminate()
            if browser is not None:
                import psutil
                try:
                    process=psutil.Process(browser.pid)
                    if str(folder/'edge').lower() in ' '.join(process.cmdline()).lower():
                        for child in process.children(recursive=True):
                            try:child.terminate()
                            except psutil.Error:pass
                        process.terminate()
                except psutil.Error:pass


if __name__=='__main__':main()
