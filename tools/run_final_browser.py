"""Run a hidden isolated Edge session against synthetic local data, then stop it."""
from pathlib import Path
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request

from full_extract import ROOT


def main():
    port, debug = 8768, 9224
    for candidate in [port, debug]:
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', candidate))
    folder = ROOT / 'work' / ('final_browser_' + str(time.time_ns()))
    folder.mkdir()
    edge = Path(os.environ.get('PROGRAMFILES(X86)', 'C:/Program Files (x86)')) / 'Microsoft/Edge/Application/msedge.exe'
    if not edge.exists():
        edge = Path(os.environ.get('PROGRAMFILES', 'C:/Program Files')) / 'Microsoft/Edge/Application/msedge.exe'
    if not edge.exists():
        raise FileNotFoundError('Microsoft Edge is needed for browser QA.')
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    server_log = (folder / 'server.log').open('w', encoding='utf-8')
    browser_log = (folder / 'edge.log').open('w', encoding='utf-8')
    environment = dict(os.environ, PYTHONUTF8='1', LOGGUARD_FORCE_CPU='1',
                       LOGGUARD_TEST_URL=f'http://127.0.0.1:{port}', LOGGUARD_DEBUG_URL=f'http://127.0.0.1:{debug}')
    server = subprocess.Popen([sys.executable, '-u', str(ROOT / 'tools/full_dashboard.py'), '--port', str(port),
                               '--data-dir', str(folder / 'live'), '--model', 'v2'], cwd=ROOT, env=environment,
                              stdout=server_log, stderr=subprocess.STDOUT, creationflags=flags)
    browser = None
    try:
        base = environment['LOGGUARD_TEST_URL']
        for _ in range(160):
            try:
                with urllib.request.urlopen(base + '/api/status', timeout=1) as response:
                    if response.status == 200:break
            except Exception:
                if server.poll() is not None:raise RuntimeError('Dashboard startup failed; inspect isolated server.log')
                time.sleep(.25)
        else:raise TimeoutError('Dashboard startup timeout')
        browser = subprocess.Popen([str(edge), '--headless=new', '--disable-gpu', '--no-first-run',
            '--no-default-browser-check', '--disable-extensions', '--remote-debugging-port=' + str(debug),
            '--user-data-dir=' + str(folder / 'edge-profile'), base], stdout=browser_log,
            stderr=subprocess.STDOUT, creationflags=flags)
        for _ in range(120):
            try:
                with urllib.request.urlopen(environment['LOGGUARD_DEBUG_URL'] + '/json', timeout=1) as response:
                    if any(p['url'].startswith(base) for p in json.load(response)):break
            except Exception:pass
            time.sleep(.25)
        result = subprocess.run(['node', 'tools/test_final_browser.mjs'], cwd=ROOT, env=environment,
                                capture_output=True, text=True, encoding='utf-8', timeout=180, creationflags=flags)
        print(result.stdout, flush=True)
        if result.returncode:raise RuntimeError(result.stderr[-4000:])
    finally:
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/session', timeout=2) as response:
                token=json.load(response)['token']
            request=urllib.request.Request(f'http://127.0.0.1:{port}/api/shutdown',data=b'{}',
                headers={'Content-Type':'application/json','X-LogGuard-Token':token})
            urllib.request.urlopen(request,timeout=3).close()
            server.wait(timeout=10)
        except Exception:
            if server.poll() is None:server.terminate()
        if browser is not None:
            import psutil
            try:
                process=psutil.Process(browser.pid)
                if str(folder / 'edge-profile').lower() in ' '.join(process.cmdline()).lower():
                    children=process.children(recursive=True)
                    for child in children:
                        try:child.terminate()
                        except psutil.Error:pass
                    process.terminate()
            except psutil.Error:pass
        server_log.close();browser_log.close()


if __name__ == '__main__':
    main()
