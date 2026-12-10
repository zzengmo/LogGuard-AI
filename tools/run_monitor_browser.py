"""Own isolated hidden browser + public replay QA; always clean up own processes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import urllib.request
from full_extract import ROOT
from validate_monitor_runtime import free_port


def main():
    port,debug=free_port(),free_port();folder=ROOT/'work'/('monitor_browser_'+str(time.time_ns()));folder.mkdir()
    edge=next((Path(os.environ.get(n,''))/'Microsoft/Edge/Application/msedge.exe' for n in ['PROGRAMFILES(X86)','PROGRAMFILES'] if (Path(os.environ.get(n,''))/'Microsoft/Edge/Application/msedge.exe').exists()),None)
    if not edge:raise FileNotFoundError('Edge required for real browser QA')
    flags=getattr(subprocess,'CREATE_NO_WINDOW',0);base=f'http://127.0.0.1:{port}'
    env=dict(os.environ,PYTHONUTF8='1',LOGGUARD_FORCE_CPU='1',LOGGUARD_TEST_URL=base,LOGGUARD_DEBUG_URL=f'http://127.0.0.1:{debug}')
    log=(folder/'server.log').open('w',encoding='utf-8');blog=(folder/'browser.log').open('w',encoding='utf-8')
    server=subprocess.Popen([sys.executable,'-u',str(ROOT/'tools/monitor_server.py'),'--port',str(port),'--data-dir',str(folder/'live'),'--no-watch','--no-native','--no-browser'],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=flags)
    browser=None
    def get(url):
        with urllib.request.urlopen(url,timeout=2) as response:return json.load(response)
    try:
        for _ in range(160):
            try:get(base+'/api/app');break
            except OSError:
                if server.poll() is not None:raise RuntimeError('Isolated server failed')
                time.sleep(.25)
        else:raise TimeoutError('Isolated server not ready')
        browser=subprocess.Popen([str(edge),'--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check','--disable-extensions',f'--remote-debugging-port={debug}','--user-data-dir='+str(folder/'edge-profile'),base],stdout=blog,stderr=subprocess.STDOUT,creationflags=flags)
        for _ in range(120):
            if browser.poll() is not None:raise RuntimeError('Isolated Edge exited; inspect its private browser.log')
            try:
                if any(p['url'].startswith(base) for p in get(env['LOGGUARD_DEBUG_URL']+'/json')):break
            except OSError:pass
            time.sleep(.25)
        else:raise TimeoutError('Isolated Edge CDP not ready')
        result=subprocess.run(['node','tools/test_monitor_browser.mjs'],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',timeout=180,creationflags=flags)
        print(result.stdout,flush=True)
        if result.returncode:raise RuntimeError(result.stderr[-4000:])
    finally:
        try:
            token=get(base+'/api/session')['token'];request=urllib.request.Request(base+'/api/shutdown',data=b'{}',headers={'Content-Type':'application/json','X-LogGuard-Token':token})
            urllib.request.urlopen(request,timeout=3).close();server.wait(timeout=15)
        except Exception:
            if server.poll() is None:server.terminate();server.wait(timeout=5)
        if browser is not None:
            import psutil
            try:
                process=psutil.Process(browser.pid)
                if str(folder/'edge-profile').lower() in ' '.join(process.cmdline()).lower():
                    for child in process.children(recursive=True):
                        try:child.terminate()
                        except psutil.Error:pass
                    process.terminate()
            except psutil.Error:pass
        log.close();blog.close()


if __name__=='__main__':main()
