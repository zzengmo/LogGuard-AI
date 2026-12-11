"""One local real-time application, using frozen v2 inference and a native tray."""
import argparse
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import webbrowser
from urllib.parse import parse_qs,urlparse

from full_extract import ROOT
from full_dashboard import LocalHTTPServer,handler_for
from monitor_service import MonitorService


def monitor_handler(service,token):
    Base=handler_for(service,token)
    class Handler(Base):
        def do_GET(self):
            if not self.valid_host():return self.respond(403,{'error':'로컬 주소로 접속하세요.'})
            parsed=urlparse(self.path);path=parsed.path
            if path=='/api/app':return self.respond(200,{'app':'LogGuard AI Realtime','version':2,'pid':os.getpid(),'ui_mode':getattr(service,'ui_mode','web')})
            if path=='/api/monitor':
                view=parse_qs(parsed.query).get('view',['live'])[0]
                if view not in {'live','replay'}:return self.respond(400,{'error':'보기 선택이 잘못됐습니다.'})
                return self.respond(200,service.monitor_snapshot(view))
            assets={'/':('index.html','text/html'),'/monitor.js':('monitor.js','text/javascript'),'/monitor.css':('monitor.css','text/css'),
                    '/fonts/Pretendard-Regular.ttf':('fonts/Pretendard-Regular.ttf','font/ttf'),'/fonts/Pretendard-Bold.ttf':('fonts/Pretendard-Bold.ttf','font/ttf')}
            if path in assets:
                name,kind=assets[path];file=ROOT/'monitor_ui'/name
                if not file.is_file():return self.respond(404,{'error':'화면 파일이 없습니다.'})
                return self.respond(200,file.read_bytes(),kind+('; charset=utf-8' if kind.startswith('text/') else ''))
            return super().do_GET()

        def do_POST(self):
            path=urlparse(self.path).path
            if path=='/api/model':return self.respond(400,{'error':'실시간 앱은 검증한 v2 모델을 사용합니다.'})
            if not path.startswith(('/api/monitor/','/api/native/','/api/notifications/')):return super().do_POST()
            if not self.valid_host() or self.headers.get('X-LogGuard-Token')!=token:return self.respond(403,{'error':'앱에서 요청하세요.'})
            origin=self.headers.get('Origin')
            if origin and origin not in {f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'}:return self.respond(403,{'error':'다른 사이트 요청은 허용하지 않습니다.'})
            if self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.respond(415,{'error':'JSON 요청이 필요합니다.'})
            try:
                size=int(self.headers.get('Content-Length','0'))
                if size<0 or size>65536:return self.respond(413,{'error':'요청 크기가 큽니다.'})
                data=json.loads(self.rfile.read(size) or b'{}')
                if not isinstance(data,dict):raise ValueError('JSON 객체가 필요합니다.')
                if path=='/api/monitor/event':result=service.event_detail(str(data.get('id','')))
                elif path=='/api/monitor/seen':result=service.mark_seen(str(data.get('id','')))
                elif path=='/api/monitor/notifications':result=service.set_notifications(data.get('enabled'))
                elif path=='/api/monitor/test-notification':result=service.test_notification()
                elif path=='/api/native/ping':result=service.native_ping(data)
                elif path=='/api/notifications/claim':result=service.claim_notification()
                elif path=='/api/notifications/receipt':result=service.notification_receipt(data)
                else:return self.respond(404,{'error':'요청 경로가 없습니다.'})
                return self.respond(200,result)
            except (ValueError,TypeError,KeyError) as exc:return self.respond(400,{'error':str(exc)[:250]})
            except Exception:
                service.errors.append('화면 요청 처리 중 오류가 발생했습니다.')
                return self.respond(500,{'error':'요청 처리 중 오류가 발생했습니다. 감시 상태를 확인하세요.'})
    return Handler


def open_app(url):
    if os.name=='nt':
        for base in [os.environ.get('PROGRAMFILES(X86)',''),os.environ.get('PROGRAMFILES','')]:
            edge=Path(base)/'Microsoft/Edge/Application/msedge.exe'
            if edge.is_file():
                subprocess.Popen([str(edge),'--app='+url,'--no-first-run']);return
    webbrowser.open(url)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8766)
    parser.add_argument('--data-dir',type=Path,default=ROOT/'work/monitor')
    parser.add_argument('--no-watch',action='store_true');parser.add_argument('--no-native',action='store_true');parser.add_argument('--no-browser',action='store_true')
    frontend=parser.add_mutually_exclusive_group()
    frontend.add_argument('--console',action='store_true',help='Console frontend; never open a browser')
    frontend.add_argument('--desktop',action='store_true',help='Serve the native desktop window without opening a browser')
    args=parser.parse_args();os.environ.setdefault('LOGGUARD_FORCE_CPU','1')
    service=MonitorService(args.data_dir,model_version='v2')
    service.ui_mode='desktop' if args.desktop else 'console' if args.console else 'web'
    token=secrets.token_urlsafe(32)
    try:server=LocalHTTPServer(('127.0.0.1',args.port),monitor_handler(service,token))
    except OSError:
        service.close();raise RuntimeError('실행 포트가 사용 중입니다. 기존 LogGuard AI 창을 확인하세요.')
    url=f'http://127.0.0.1:{server.server_port}';tray=None;tray_log=None;config=None;stop_file=None
    try:
        if not args.no_watch:service.start_watch()
        if os.name=='nt' and not args.no_native:
            config=service.folder/f'desktop_session_{os.getpid()}.json';stop_file=service.folder/f'desktop_{os.getpid()}.stop'
            config.write_text(json.dumps({'url':url,'token':token,'parent_pid':os.getpid(),'stop_file':str(stop_file.resolve()),
                'ui_mode':service.ui_mode,'launcher':str(ROOT/'run_monitor.ps1'),'port':server.server_port},ensure_ascii=False),encoding='utf-8')
            tray_log=(service.folder/'desktop.log').open('a',encoding='utf-8')
            tray=subprocess.Popen(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-STA','-File',str(ROOT/'tools/monitor_tray.ps1'),'-ConfigPath',str(config)],
                creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),stdout=tray_log,stderr=subprocess.STDOUT)
        if not args.no_browser and service.ui_mode=='web':threading.Timer(.5,open_app,args=[url]).start()
        print('LogGuard AI Realtime: '+url,flush=True)
        print('실시간 감시와 원본 보존은 이 프로세스가 실행 중일 때 동작합니다.',flush=True)
        server.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        server.server_close();service.close()
        if tray and tray.poll() is None:
            if stop_file:stop_file.write_text('stop',encoding='utf-8')
            try:tray.wait(timeout=5)
            except subprocess.TimeoutExpired:
                tray.terminate()
                try:tray.wait(timeout=3)
                except subprocess.TimeoutExpired:tray.kill()
        if tray_log:tray_log.close()
        if config and config.exists():config.unlink()
        if stop_file and stop_file.exists():stop_file.unlink()


if __name__=='__main__':
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    main()
