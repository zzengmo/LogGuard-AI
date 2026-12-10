"""Read Windows events through wevtapi; never change channels or audit policy.

API reference: https://learn.microsoft.com/windows/win32/wes/windows-event-log-functions
"""
import ctypes
import datetime as dt
import json
import os
from pathlib import Path
import time

from full_windows import CHANNELS, parse_event_xml


def stamp(value):return dt.datetime.fromisoformat(str(value).replace('Z','+00:00'))
def utc(value):return value.astimezone(dt.timezone.utc).isoformat(timespec='milliseconds').replace('+00:00','Z')


class EventLogAPI:
    def __init__(self):
        if os.name!='nt':raise OSError('Windows Event Log API는 Windows에서 사용할 수 있습니다.')
        self.dll=ctypes.WinDLL('wevtapi',use_last_error=True)
        handle=ctypes.c_void_p;dword=ctypes.c_uint32;ptr=ctypes.POINTER(dword)
        signatures={
            'EvtQuery':([handle,ctypes.c_wchar_p,ctypes.c_wchar_p,dword],handle),
            'EvtNext':([handle,dword,ctypes.POINTER(handle),dword,dword,ptr],ctypes.c_int),
            'EvtRender':([handle,handle,dword,dword,handle,ptr,ptr],ctypes.c_int),
            'EvtClose':([handle],ctypes.c_int),
            'EvtOpenChannelConfig':([handle,ctypes.c_wchar_p,dword],handle),
            'EvtGetChannelConfigProperty':([handle,dword,dword,dword,handle,ptr],ctypes.c_int)}
        for name,(args,result) in signatures.items():
            fn=getattr(self.dll,name);fn.argtypes=args;fn.restype=result

    def error(self):return ctypes.WinError(ctypes.get_last_error())

    def enabled(self,channel):
        h=self.dll.EvtOpenChannelConfig(None,channel,0)
        if not h:raise self.error()
        try:
            used=ctypes.c_uint32();buffer=ctypes.create_string_buffer(64)
            if not self.dll.EvtGetChannelConfigProperty(h,0,0,64,buffer,ctypes.byref(used)):raise self.error()
            # EVT_VARIANT: 8-byte union + Count DWORD + Type DWORD; Boolean is type 13.
            kind=ctypes.c_uint32.from_buffer(buffer,12).value
            return bool(ctypes.c_int32.from_buffer(buffer).value) if kind==13 else None
        finally:self.dll.EvtClose(h)

    def render(self,event):
        needed=ctypes.c_uint32();properties=ctypes.c_uint32()
        self.dll.EvtRender(None,event,1,0,None,ctypes.byref(needed),ctypes.byref(properties))
        if ctypes.get_last_error()!=122:raise self.error()
        buffer=ctypes.create_unicode_buffer((needed.value+ctypes.sizeof(ctypes.c_wchar)-1)//ctypes.sizeof(ctypes.c_wchar))
        if not self.dll.EvtRender(None,event,1,ctypes.sizeof(buffer),buffer,ctypes.byref(needed),ctypes.byref(properties)):raise self.error()
        return buffer.value

    def query(self,channel,xpath,limit,reverse=False):
        h=self.dll.EvtQuery(None,channel,xpath,1|(0x200 if reverse else 0x100))
        if not h:raise self.error()
        items=[]
        try:
            while len(items)<limit:
                size=min(64,limit-len(items));handles=(ctypes.c_void_p*size)();count=ctypes.c_uint32()
                if not self.dll.EvtNext(h,size,handles,0,0,ctypes.byref(count)):
                    if ctypes.get_last_error() in {259,1460}:break
                    raise self.error()
                try:
                    for i in range(count.value):items.append(self.render(handles[i]))
                finally:
                    for i in range(count.value):self.dll.EvtClose(handles[i])
            return items
        finally:self.dll.EvtClose(h)


class NativeCollector:
    def __init__(self,folder,api=None,channels=None,limit=512,clock=None):
        self.folder=Path(folder);self.folder.mkdir(parents=True,exist_ok=True)
        self.path=self.folder/'collector_state.json';self.api=api or EventLogAPI()
        self.channels=list(channels or CHANNELS);self.limit=int(limit)
        self.clock=clock or (lambda:dt.datetime.now(dt.timezone.utc))
        self.since=utc(self.clock()-dt.timedelta(minutes=2));self.cursors={};self.status=[]
        if self.path.exists():
            data=json.loads(self.path.read_text(encoding='utf-8'))
            stamp(data['since']);self.since=data['since']
            self.cursors={ch:int(v) for ch,v in data.get('cursors',{}).items() if ch in self.channels and int(v)>=0}

    def poll(self):
        until=utc(self.clock()-dt.timedelta(seconds=2));proposed=dict(self.cursors);events=[];frontiers=[];statuses=[]
        for channel in self.channels:
            t=time.monotonic();status={'channel':channel,'available':False,'enabled':None,'error':None,'error_code':None,'reset':False,'truncated':False,'latest_record':0,'read_rows':0}
            try:
                status['enabled']=self.api.enabled(channel)
                if status['enabled'] is False:
                    status['state']='disabled';status['error']='로그 채널이 꺼져 있습니다.';continue
                latest=self.api.query(channel,'*',1,reverse=True)
                newest=parse_event_xml(latest[0])['winlog']['record_id'] if latest else 0
                status['latest_record']=newest;cursor=self.cursors.get(channel)
                if cursor is not None and cursor>newest:
                    proposed.pop(channel,None);cursor=None;status['reset']=True
                condition=f'(EventRecordID > {int(cursor)}) and ' if cursor is not None else f"TimeCreated[@SystemTime >= '{self.since}'] and "
                xpath=f"*[System[{condition}TimeCreated[@SystemTime <= '{until}']]]"
                xmls=self.api.query(channel,xpath,self.limit)
                parsed=[parse_event_xml(xml) for xml in xmls]
                status.update(available=True,state='ready',read_rows=len(parsed),truncated=len(parsed)>=self.limit)
                if parsed and status['truncated']:frontiers.append(max(stamp(e['@timestamp']) for e in parsed))
                events.extend(parsed)
            except OSError as exc:
                code=getattr(exc,'winerror',None) or getattr(exc,'errno',None)
                status['error_code']=code
                status['state']='denied' if code==5 else 'missing' if code in {15007,2,3} else 'error'
                status['error']={'denied':'읽기 권한이 부족합니다. 관리자 권한 실행을 확인하세요.','missing':'채널이 설치되어 있지 않습니다.'}.get(status['state'],f'Windows 로그 읽기 오류 ({code})')
            except (ValueError,KeyError) as exc:
                status.update(state='parse_error',error='로그 XML 또는 수집 상태를 읽을 수 없습니다.')
                raise RuntimeError(status['error']) from exc
            finally:
                status['poll_ms']=round((time.monotonic()-t)*1000,1);statuses.append(status)
        if frontiers:
            cutoff=min(frontiers);events=[e for e in events if stamp(e['@timestamp'])<=cutoff]
        events.sort(key=lambda e:(stamp(e['@timestamp']),e['winlog']['channel'],e['winlog']['record_id']))
        for event in events:
            ch=event['winlog']['channel'];proposed[ch]=max(proposed.get(ch,-1),int(event['winlog']['record_id']))
        self.status=statuses
        return events,proposed

    def commit(self,cursors):
        data={'since':self.since,'cursors':cursors,'updated_at':utc(self.clock())}
        tmp=self.path.with_suffix('.partial');tmp.write_text(json.dumps(data,ensure_ascii=False),encoding='utf-8');tmp.replace(self.path)
        self.cursors=dict(cursors)
