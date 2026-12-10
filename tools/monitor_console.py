"""Actual Windows console interface for the frozen local monitoring service.

Uses only Python stdlib. Log text is always data, never a shell command or ANSI.
"""
import argparse
import ctypes
import datetime as dt
import json
import os
import shutil
import sys
import time
import unicodedata
import urllib.request

TITLE='LogGuard AI - CMD Monitor'
COLORS={'cyan':'\x1b[96m','white':'\x1b[97m','dim':'\x1b[90m','green':'\x1b[92m','amber':'\x1b[93m','red':'\x1b[91m','selected':'\x1b[30;106m'}
STATES={'starting':'모델·채널 준비 중','monitoring':'실시간 감시 중','partial':'일부 채널 감시 중','blocked':'읽을 수 있는 채널 없음','paused':'감시 일시정지','error':'수집 오류'}
BIDI={'LRE','RLE','LRO','RLO','PDF','LRI','RLI','FSI','PDI'}


def safe(value):
    text=str(value if value is not None else '')
    return ''.join(' ' if c=='\t' else c if (c=='\n' or not unicodedata.category(c).startswith('C')) and unicodedata.bidirectional(c) not in BIDI else '' for c in text)


def cells(value):
    return sum(0 if unicodedata.combining(c) else 2 if unicodedata.east_asian_width(c) in {'W','F'} else 1 for c in value)


def clip(value,width):
    value=safe(value).replace('\n',' ')
    if cells(value)<=width:return value
    out=''
    for c in value:
        if cells(out+c)>max(0,width-1):break
        out+=c
    return out+'~' if width else ''


def pad(value,width):
    text=clip(value,width);return text+' '*max(0,width-cells(text))


def wrapped(value,width):
    width=max(1,width);lines=[]
    for raw in safe(value).split('\n'):
        current=''
        for c in raw:
            if current and cells(current+c)>width:lines.append(current);current=''
            current+=c
        lines.append(current)
    return lines


def local_time(value):
    if not value:return '--:--:--'
    try:
        instant=dt.datetime.fromtimestamp(value,dt.timezone.utc) if isinstance(value,(int,float)) else dt.datetime.fromisoformat(str(value).replace('Z','+00:00'))
        return instant.astimezone().strftime('%H:%M:%S')
    except (ValueError,TypeError,OverflowError):return safe(value)


class Client:
    def __init__(self,port=8766):
        self.base=f'http://127.0.0.1:{int(port)}';self.token=self.get('/api/session')['token']
    def get(self,path):
        with urllib.request.urlopen(self.base+path,timeout=4) as response:return json.load(response)
    def post(self,path,data=None,timeout=8):
        request=urllib.request.Request(self.base+path,data=json.dumps(data or {}).encode('utf-8'),headers={'Content-Type':'application/json','X-LogGuard-Token':self.token})
        with urllib.request.urlopen(request,timeout=timeout) as response:return json.load(response)
    def snapshot(self,view):return self.get('/api/monitor?view='+view)


class Console:
    def __init__(self,plain=False):
        self.ansi=False;self.handle=None;self.old_mode=None;self.close_handler=None;self.mutex=None;self.interactive=sys.stdout.isatty() and not plain
        if os.name=='nt':
            self.kernel=ctypes.WinDLL('kernel32',use_last_error=True)
            self.kernel.GetStdHandle.argtypes=[ctypes.c_uint32];self.kernel.GetStdHandle.restype=ctypes.c_void_p
            self.kernel.GetConsoleMode.argtypes=[ctypes.c_void_p,ctypes.POINTER(ctypes.c_uint32)]
            self.kernel.SetConsoleMode.argtypes=[ctypes.c_void_p,ctypes.c_uint32]
            self.kernel.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_wchar_p];self.kernel.CreateMutexW.restype=ctypes.c_void_p
            self.kernel.CloseHandle.argtypes=[ctypes.c_void_p]
            self.kernel.SetConsoleTitleW.argtypes=[ctypes.c_wchar_p]
            self.kernel.SetConsoleTitleW(TITLE)
            self.handle=self.kernel.GetStdHandle(-11);mode=ctypes.c_uint32()
            if self.interactive and self.kernel.GetConsoleMode(self.handle,ctypes.byref(mode)):
                self.old_mode=mode.value;self.ansi=bool(self.kernel.SetConsoleMode(self.handle,mode.value|4))
    def singleton(self,port):
        if os.name!='nt':return True
        self.mutex=self.kernel.CreateMutexW(None,False,f'Local\\LogGuardAIConsole-{port}')
        if not self.mutex:raise OSError('콘솔 실행 잠금을 만들지 못했습니다.')
        return ctypes.get_last_error()!=183
    def install_close_handler(self,callback):
        if os.name!='nt' or not self.interactive:return
        callback_type=ctypes.WINFUNCTYPE(ctypes.c_int,ctypes.c_uint32)
        self.kernel.SetConsoleCtrlHandler.argtypes=[callback_type,ctypes.c_int]
        def handle(kind):
            if kind not in {2,5,6}:return False
            try:callback()
            except Exception:pass
            return True
        self.close_handler=callback_type(handle);self.kernel.SetConsoleCtrlHandler(self.close_handler,True)
    def draw(self,lines,width,height):
        if self.ansi:
            visible=lines[:max(1,height-1)];parts=['\x1b[?25l\x1b[40m\x1b[H']
            for index,(text,color) in enumerate(visible):
                parts.extend([f'\x1b[{index+1};1H\x1b[0;40m\x1b[2K',COLORS.get(color,COLORS['white']),clip(text,width-1)])
            parts.append('\x1b[0;40m\x1b[J');sys.stdout.write(''.join(parts));sys.stdout.flush()
        else:
            print('\n'.join(clip(text,width-1) for text,_ in lines[:max(1,height-1)]),flush=True)
    def key(self):
        if os.name!='nt' or not self.interactive:return None
        import msvcrt
        if not msvcrt.kbhit():return None
        key=msvcrt.getwch()
        if key in {'\x00','\xe0'}:return {'H':'up','P':'down','I':'pageup','Q':'pagedown','G':'home','O':'end'}.get(msvcrt.getwch())
        return {'\r':'enter','\x1b':'escape',' ':'space','\x03':'q'}.get(key,key.lower())
    def close(self):
        if self.ansi:sys.stdout.write('\x1b[0m\x1b[?25h\n');sys.stdout.flush()
        if self.close_handler:self.kernel.SetConsoleCtrlHandler(self.close_handler,False)
        if self.old_mode is not None:self.kernel.SetConsoleMode(self.handle,self.old_mode)
        if self.mutex:self.kernel.CloseHandle(self.mutex);self.mutex=None


class Terminal:
    def __init__(self,client):
        self.client=client;self.state=None;self.view='live';self.list_mode='events';self.selected_id=None;self.detail=None;self.scroll=0
        self.message='새 로그가 들어오면 자동으로 갱신합니다.';self.connection_error=None;self.running=True
    def refresh(self):
        try:self.state=self.client.snapshot(self.view);self.connection_error=None
        except (OSError,ValueError):self.connection_error='연결 끊김: 현재 감시 상태를 확인할 수 없습니다. Q로 닫고 다시 실행하세요.'
    def rows(self):
        return (self.state.get('alert_rows',[]) if self.list_mode=='alerts' else self.state.get('events',[])) if self.state else []
    def current(self):
        rows=self.rows()
        return next((r for r in rows if r['id']==self.selected_id),rows[0] if rows else None)
    def act(self,key):
        if not key:return
        try:
            if key=='q':self.running=False;return
            if key in {'escape','backspace'}:self.detail=None;self.scroll=0;return
            if key in {'up','down','pageup','pagedown','home','end'}:
                if self.detail:
                    self.scroll=max(0,self.scroll+({'up':-1,'down':1,'pageup':-12,'pagedown':12,'home':-100000,'end':100000}[key]))
                else:
                    rows=self.rows()
                    if rows:
                        current=self.current();index=next(i for i,r in enumerate(rows) if r['id']==current['id'])
                        self.selected_id=rows[max(0,min(len(rows)-1,index+(-1 if key=='up' else 1 if key=='down' else -10 if key=='pageup' else 10 if key=='pagedown' else -len(rows) if key=='home' else len(rows))))]['id']
                return
            if key=='enter':
                row=self.current()
                if row:self.detail=self.client.post('/api/monitor/event',{'id':row['id']});self.scroll=0
                else:self.message='선택할 이벤트가 아직 없습니다.'
            elif key=='space':
                if not self.state:return
                self.message='감시 상태를 변경하고 있습니다.'
                self.client.post('/api/watch/stop' if self.state['watching'] else '/api/watch/start',timeout=55)
            elif key=='l':self.view='live';self.detail=None;self.selected_id=None;self.message='이 PC의 실시간 수집 기록입니다.'
            elif key=='r':
                self.view='replay';self.detail=None;self.selected_id=None
                result=self.client.post('/api/replay');self.message=f"공개 기록 {result['accepted']}건 재생 요청. 실제 공격 명령을 실행하지 않습니다."
            elif key=='a':self.list_mode='alerts';self.detail=None;self.selected_id=None
            elif key=='e':self.list_mode='events';self.detail=None;self.selected_id=None
            elif key=='k' and self.detail and self.detail['alert']:
                self.client.post('/api/monitor/seen',{'id':self.detail['id']});self.message='확인 상태 저장. 원래 경보와 원본은 보존됩니다.'
            elif key=='m' and self.state:
                result=self.client.post('/api/monitor/notifications',{'enabled':not self.state['native']['enabled']});self.message='Windows 알림 '+('켜짐' if result['enabled'] else '꺼짐')
            elif key=='t':self.client.post('/api/monitor/test-notification');self.message='Windows 알림 연결 테스트입니다. 실제 위협 경보가 아닙니다.'
            elif key=='h':self.message='방향키로 선택 > Enter 상세 > K 확인 완료 > Esc 복귀. Q는 감시도 종료합니다.'
            self.refresh()
        except (OSError,ValueError,KeyError) as exc:self.message='요청 실패: '+safe(str(exc))[:160]
    def detail_lines(self,width):
        r=self.detail;d=r['detail'];lines=[]
        def add(text='',color='white'):
            lines.extend((s,color) for s in wrapped(text,max(10,width-4)))
        add(('! 추가 확인 / ' if r['alert'] else '이벤트 / ')+d['process'],'amber' if r['alert'] else 'cyan')
        add(d['description']);add()
        add('관측 시각: '+safe(r['timestamp'])+'  |  출처: '+('실시간' if r['source']=='live' else '공개 기록 재생'))
        add(d['channel']+' / ID '+d['event_code'],'dim')
        add(f"모델 점수 {r['score']:.4f} / 고정 경보 기준 {r['threshold']:.4f}")
        add(f"과거 이력 {r['past_event_count']}개 / 부모 문맥: "+('있음' if r['parent_context_available'] else '없음'),'dim')
        add();add('로그에 기록된 경로','cyan')
        for p in d['paths']:add('  '+p['role'],'dim');add('  '+p['path'])
        if not d['paths']:add('  전체 경로가 로그에 기록되지 않았습니다.','dim')
        add('관측 경로는 파일의 악성을 확정하는 표시가 아닙니다.','dim')
        for field,title in [('command','관측 명령'),('script','관측 스크립트')]:
            if d.get(field):add();add(title,'cyan');add(d[field])
        for evidence in d.get('evidence',[]):add(evidence['label']+': '+evidence['value'],'dim')
        add();add('관련 과거 프로세스 (검토용)','cyan')
        for related in r.get('related',[]):add('  '+local_time(related['timestamp'])+' '+str(related['relationship'])+' '+related['process'])
        if not r.get('related'):add('  연결할 관측 기록이 없습니다.','dim')
        add();add('마스킹한 원문','cyan');add(r.get('raw_text') or '원문 메시지 없음','dim')
        add();add('경보는 추가 검토 대상이며 침해 확정이나 감염 확률이 아닙니다.','amber')
        return lines
    def frame(self,width=120,height=40):
        if width<70 or height<24:
            return [('LOGGUARD AI / CMD MONITOR','cyan'),('창을 가로 70칸, 세로 24줄 이상으로 늘려주세요.','amber'),
                ('[Q] 종료  [SPACE] 감시/정지  [R] 공개 재생','white'),(self.connection_error or self.message,'dim')]
        width=max(35,width);height=max(12,height);s=self.state
        lines=[('  LOGGUARD AI  /  CMD MONITOR','cyan'),('  Windows 실시간 로그 감시  |  v2 텍스트·문맥  |  LOCAL ONLY','dim'),('  '+'-'*max(1,width-5),'dim')]
        if not s:
            lines.extend([('  '+(self.connection_error or '저장 모델과 로그 채널에 연결 중...'),'red' if self.connection_error else 'white')]);return lines
        color='green' if s['state']=='monitoring' else 'red' if s['state'] in {'error','blocked'} else 'amber'
        lines.append(('  '+('연결 끊김' if self.connection_error else STATES.get(s['state'],s['state']))+'  |  마지막 확인 '+local_time(s['last_poll']), 'red' if self.connection_error else color))
        if self.detail:
            content=self.detail_lines(width);available=max(2,height-10);self.scroll=min(self.scroll,max(0,len(content)-available))
            lines.extend(('  '+text,col) for text,col in content[self.scroll:self.scroll+available])
            lines.extend([('  '+'-'*max(1,width-5),'dim'),(f'  상세 {self.scroll+1}-{min(self.scroll+available,len(content))}/{len(content)}  [UP/DOWN] 스크롤  [K] 확인 완료  [Esc] 복귀','cyan'),('  '+(self.connection_error or self.message),'red' if self.connection_error else 'dim'),('  [Q] 감시 종료','dim')]);return lines
        lines.append((f"  분석 {s['processed']:,}건   경보 {s['alerts']:,}건   미확인 {s['unread']:,}건   채널 {s['available_channels']}/3",'white'))
        names={'Microsoft-Windows-Sysmon/Operational':'Sysmon','Security':'Security','Microsoft-Windows-PowerShell/Operational':'PowerShell'}
        labels={'ready':'읽기 정상','denied':'권한 부족','missing':'미설치','disabled':'꺼짐','error':'읽기 오류','parse_error':'변환 오류'}
        for channel,name in names.items():
            ch=next((x for x in s['channels'] if x['channel']==channel),None)
            lines.append(('  '+pad(name,12)+' '+(labels.get(ch['state'],ch['state']) if ch else '확인 대기'), 'green' if ch and ch['available'] else 'amber'))
        scope='PUBLIC REPLAY / 공개 데이터 재생: 이 PC의 실제 공격이 아닙니다.' if self.view=='replay' else 'LIVE / 이 PC의 실시간 수집 기록'
        lines.extend([('  '+scope,'amber' if self.view=='replay' else 'cyan'),('  '+'-'*max(1,width-5),'dim')])
        rows=self.rows();current=self.current();capacity=max(1,(height-21)//(2 if self.list_mode=='alerts' else 1));index=next((i for i,r in enumerate(rows) if current and r['id']==current['id']),0)
        start=max(0,index-capacity+1);shown=rows[start:start+capacity]
        lines.append(('  '+('경보 기록  /  방향키 선택 > Enter 상세' if self.list_mode=='alerts' else '최근 이벤트  /  방향키 선택 > Enter 상세'),'white'))
        for row in shown:
            selected=bool(current and row['id']==current['id']);prefix='> ' if selected else '  '
            if self.list_mode=='alerts':
                detail=row['detail'];text=prefix+local_time(row['timestamp'])+'  [경보] '+detail['process']+'  /  '+detail['category']
                lines.append(('  '+text,'selected' if selected else 'amber'));lines.append(('      '+(detail['primary_path'] or '전체 경로 미기록'),'dim'))
            else:
                flag='경보' if row['alert'] else '관측';text=prefix+local_time(row['timestamp'])+'  ['+flag+'] '+pad(row['process'] or '정보 없음',30)+'  ID '+str(row['event_code'])
                lines.append(('  '+text,'selected' if selected else 'amber' if row['alert'] else 'white'))
        if not shown:lines.append(('  새 기록을 기다립니다. R로 공개 기록의 경보 표시를 확인할 수 있습니다.','dim'))
        while len(lines)<max(11,height-8):lines.append(('','dim'))
        native=s['native'];notice=('켜짐 / '+('도우미 연결' if native['connected'] else '연결 대기')) if native['enabled'] else '꺼짐'
        lines.extend([('  '+'-'*max(1,width-5),'dim'),('  Windows 알림: '+notice+'  |  OS 설정에 따라 팝업이 생략될 수 있습니다.','dim'),
            ('  [SPACE] 감시/정지  [A] 경보  [E] 이벤트  [Enter] 상세  [R] 공개 재생  [L] 실시간','cyan'),
            ('  [M] Windows 알림  [T] 알림 테스트  [H] 도움말  [Q] 감시 종료','cyan'),
            ('  '+(self.connection_error or s.get('monitor_error') or self.message),'red' if self.connection_error or s.get('monitor_error') else 'dim'),
            ('  읽기 전용 · 기록은 이 PC에 저장 · 모델 경보는 추가 확인 대상입니다.','dim')]);return lines


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--port',type=int,default=8766)
    parser.add_argument('--once',action='store_true',help='Print one read-only snapshot without stopping the service')
    parser.add_argument('--plain',action='store_true');parser.add_argument('--replay',action='store_true')
    parser.add_argument('--duration',type=float,default=0,help='Optional bounded console session, in seconds')
    parser.add_argument('--keep-running',action='store_true',help='Detach from the service on exit')
    args=parser.parse_args();console=Console(args.plain);client=None;started=time.monotonic();owns=False
    try:
        if not args.once and not console.singleton(args.port):
            print('LogGuard AI 감시 콘솔이 이미 실행 중입니다. 기존 콘솔 창을 확인하세요.');return
        client=Client(args.port);terminal=Terminal(client);terminal.refresh();owns=not args.once and not args.keep_running
        if owns:console.install_close_handler(lambda:client.post('/api/shutdown',timeout=1.5))
        if args.replay:terminal.act('r')
        last=0
        while terminal.running:
            if time.monotonic()-last>=1:
                terminal.refresh();last=time.monotonic()
                size=shutil.get_terminal_size((120,40));console.draw(terminal.frame(size.columns,size.lines),size.columns,size.lines)
            if args.once:break
            terminal.act(console.key())
            if args.duration and time.monotonic()-started>=args.duration:break
            time.sleep(.08)
    except KeyboardInterrupt:pass
    except (OSError,ValueError) as exc:
        print('LogGuard AI 연결 실패: '+safe(str(exc)));raise SystemExit(1)
    finally:
        if owns and client:
            try:client.post('/api/shutdown',timeout=3)
            except (OSError,ValueError):pass
        console.close()


if __name__=='__main__':
    if hasattr(sys.stdout,'reconfigure'):sys.stdout.reconfigure(encoding='utf-8')
    main()
