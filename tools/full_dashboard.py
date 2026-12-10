"""외부 서버 없이 127.0.0.1에서 실행하는 LogGuard AI 대시보드."""
import argparse
import hashlib
import json
import secrets
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
from full_extract import ROOT
from full_service import LocalService

REPORTS={'operational_summary.json','operational_comparison.csv','host_holdout_metrics.csv',
         'nlp_novelty_metrics.csv','research_protocol.json','release_validation.json','release_manifest.json'}


class LocalHTTPServer(ThreadingHTTPServer):
    # Windows SO_REUSEADDR는 두 서버가 같은 포트를 공유하게 할 수 있다.
    allow_reuse_address=False


def handler_for(service,token):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,fmt,*args):
            if args and str(args[0]).startswith('POST'): super().log_message(fmt,*args)

        def respond(self,code,data,content_type='application/json; charset=utf-8'):
            if not isinstance(data,bytes): data=json.dumps(data,ensure_ascii=False).encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type',content_type)
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'")
            self.end_headers(); self.wfile.write(data)

        def valid_host(self):
            return self.headers.get('Host','') in {f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}

        def do_GET(self):
            if not self.valid_host(): return self.respond(403,{'error':'로컬 주소로 접속하세요.'})
            path=urlparse(self.path).path
            if path=='/api/status': return self.respond(200,service.snapshot())
            if path=='/api/session': return self.respond(200,{'token':token})
            if path=='/api/posttrain':
                from app_models import external_review
                return self.respond(200,external_review())
            if path=='/api/final':
                file=ROOT/'outputs/final/integration_summary.json'
                return self.respond(200,json.loads(file.read_text(encoding='utf-8')) if file.exists() else {})
            if path=='/reports/final_report.pdf':
                file=ROOT/'output/pdf/LogGuard_AI_최종통합_설명서.pdf'
                if file.is_file():return self.respond(200,file.read_bytes(),'application/pdf')
                return self.respond(404,{'error':'최종 설명서가 아직 없습니다.'})
            if path=='/api/research':
                result={}
                for name in ['operational_summary.json','research_complete.json','release_validation.json','nlp_contribution.json']:
                    file=ROOT/'outputs/release'/name
                    if file.exists(): result[name]=json.loads(file.read_text(encoding='utf-8'))
                return self.respond(200,result)
            if path.startswith('/reports/'):
                name=path.rsplit('/',1)[-1]
                file=ROOT/'outputs/release'/name
                if name in REPORTS and file.is_file():
                    return self.respond(200,file.read_bytes(),'text/csv; charset=utf-8' if name.endswith('.csv') else 'application/json; charset=utf-8')
                return self.respond(404,{'error':'결과가 아직 생성되지 않았습니다.'})
            assets={'/':'index.html','/app.js':'app.js','/style.css':'style.css'}
            if path in assets:
                file=ROOT/'dashboard'/assets[path]
                kind='text/html' if path=='/' else 'text/javascript' if path.endswith('.js') else 'text/css'
                return self.respond(200,file.read_bytes(),kind+'; charset=utf-8')
            return self.respond(404,{'error':'경로를 찾을 수 없습니다.'})

        def do_POST(self):
            if not self.valid_host() or self.headers.get('X-LogGuard-Token')!=token:
                return self.respond(403,{'error':'로컬 대시보드에서 요청하세요.'})
            origin=self.headers.get('Origin')
            if origin and origin not in {f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'}:
                return self.respond(403,{'error':'다른 사이트의 요청은 허용되지 않습니다.'})
            if self.headers.get('Content-Type','').split(';')[0]!='application/json':
                return self.respond(415,{'error':'application/json 요청이 필요합니다.'})
            try:
                length=int(self.headers.get('Content-Length','0'))
                if length<0 or length>20*1024*1024: return self.respond(413,{'error':'화면 입력 한도는 20MB입니다. 큰 파일은 CLI를 사용하세요.'})
                data=json.loads(self.rfile.read(length) or b'{}')
                path=urlparse(self.path).path
                if path=='/api/model':result=service.switch_model(str(data.get('model','')))
                elif path=='/api/event-review':result=service.review_event(str(data.get('source','')),str(data.get('uid','')))
                elif path=='/api/window-review':result=service.review_window(str(data.get('source','')),str(data.get('host','')),data.get('bucket'))
                elif path in {'/api/demo','/api/replay'}:
                    file=ROOT/('outputs/release/demo_replay.jsonl' if path=='/api/replay' else 'outputs/full/demo/harmless_sample.jsonl')
                    events=[json.loads(line) for line in file.read_text(encoding='utf-8').splitlines() if line.strip()]
                    result=service.enqueue(events,'dataset-replay' if path=='/api/replay' else 'demo')
                elif path=='/api/import':
                    text=data.get('jsonl','')
                    if not isinstance(text,str): raise ValueError('JSONL 문자열이 필요합니다.')
                    events=[json.loads(line) for line in text.splitlines() if line.strip()]
                    if len(events)>100000: raise ValueError('화면에서는 최대 100,000행까지 가져올 수 있습니다. 큰 파일은 CLI를 사용하세요.')
                    result=service.enqueue(events,'file-'+hashlib.sha256(text.encode()).hexdigest()[:12])
                elif path=='/api/watch/start': result=service.start_watch()
                elif path=='/api/watch/stop': result=service.stop_watch()
                elif path=='/api/shutdown':
                    result={'stopping':True}
                    threading.Thread(target=self.server.shutdown,daemon=True).start()
                elif path=='/api/ack':
                    service.acknowledge(str(data.get('id',''))); result={'acknowledged':True}
                else: return self.respond(404,{'error':'경로를 찾을 수 없습니다.'})
                return self.respond(200,result)
            except (ValueError,TypeError,KeyError) as exc: return self.respond(400,{'error':str(exc)[:300]})
            except Exception as exc:
                service.errors.append(str(exc)[:500])
                return self.respond(500,{'error':'처리 중 오류가 발생했습니다. 수집 상태에서 원인을 확인하세요.'})
    return Handler


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--data-dir',type=Path,default=ROOT/'work/live')
    parser.add_argument('--model',choices=['auto','v1','v2'],default='auto')
    args=parser.parse_args()
    service=LocalService(args.data_dir,model_version=args.model)
    server=LocalHTTPServer(('127.0.0.1',args.port),handler_for(service,secrets.token_urlsafe(32)))
    print(f'LogGuard AI: http://127.0.0.1:{server.server_port}',flush=True)
    print('Ctrl+C로 종료. 모델·실시간 수집은 화면에서 작업을 선택할 때 시작됩니다.',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close(); service.close()


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8'); main()
