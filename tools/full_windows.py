"""Windows Event Log를 Winlogbeat 형태로 변환. 원본 XML을 실행하지 않는다."""
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
CHANNELS=['Microsoft-Windows-Sysmon/Operational','Security','Microsoft-Windows-PowerShell/Operational']
NS={'e':'http://schemas.microsoft.com/win/2004/08/events/event'}


def parse_event_xml(xml):
    element=ET.fromstring(xml)
    def text(path,default=''):
        node=element.find(path,NS)
        return default if node is None or node.text is None else node.text
    system=element.find('e:System',NS)
    if system is None: raise ValueError('Windows System 요소가 없습니다.')
    provider=system.find('e:Provider',NS)
    timestamp=system.find('e:TimeCreated',NS)
    if timestamp is None or not timestamp.get('SystemTime'): raise ValueError('이벤트 시각이 없습니다.')
    data={item.get('Name',f'value_{i}'):item.text or ''
          for i,item in enumerate(element.findall('e:EventData/e:Data',NS))}
    code=int(text('e:System/e:EventID','0'))
    image=data.get('Image',data.get('NewProcessName',data.get('Application','')))
    parent_image=data.get('ParentImage',data.get('ParentProcessName',''))
    command=data.get('CommandLine',data.get('ProcessCommandLine',''))
    def number(value):
        try: return int(value,0) if isinstance(value,str) and value.lower().startswith('0x') else int(value)
        except (ValueError,TypeError): return None
    process={'name':image.replace('/','\\').rsplit('\\',1)[-1], 'executable':image,
        'command_line':command,'entity_id':data.get('ProcessGuid',''),
        'parent':{'name':parent_image.replace('/','\\').rsplit('\\',1)[-1],
                  'executable':parent_image,'command_line':data.get('ParentCommandLine',''),
                  'entity_id':data.get('ParentProcessGuid','')}}
    pid=number(data.get('ProcessId',data.get('NewProcessId')))
    if pid is not None: process['pid']=pid
    levels={'0':'information','1':'critical','2':'error','3':'warning','4':'information','5':'verbose'}
    # 이벤트 필드를 영어 key:value 형식으로 보존하여 OS 표시 언어 의존성을 줄인다.
    message='\n'.join(f'{key}: {value}' for key,value in data.items())
    return {'@timestamp':timestamp.get('SystemTime'),
        'host':{'name':text('e:System/e:Computer').lower()},
        'event':{'code':code},'log':{'level':levels.get(text('e:System/e:Level'),'information')},
        'winlog':{'event_id':code,'channel':text('e:System/e:Channel'),
            'record_id':int(text('e:System/e:EventRecordID','0')),
            'provider_name':provider.get('Name','') if provider is not None else '', 'event_data':data},
        'process':process,'message':message}


class WindowsCollector:
    def __init__(self,folder,channels=None,since=None,limit=2000):
        self.folder=Path(folder); self.folder.mkdir(parents=True,exist_ok=True)
        self.path=self.folder/'collector_state.json'
        self.channels=list(channels or CHANNELS); self.limit=limit
        self.since=since or (dt.datetime.now(dt.timezone.utc)-dt.timedelta(minutes=2)).isoformat()
        self.cursors={}
        if self.path.exists():
            old=json.loads(self.path.read_text(encoding='utf-8'))
            self.cursors=old.get('cursors',{}); self.since=old.get('since',self.since)
        self.status=[]

    def poll(self):
        if os.name!='nt': raise RuntimeError('Windows 실시간 수집은 Windows에서 실행하세요.')
        until=(dt.datetime.now(dt.timezone.utc)-dt.timedelta(seconds=5)).isoformat(timespec='milliseconds').replace('+00:00','Z')
        request={'channels':self.channels,'cursors':self.cursors,'since':self.since,
                 'until':until,'limit':self.limit}
        with tempfile.TemporaryDirectory(prefix='logguard-',dir=self.folder) as tmp:
            request_path=Path(tmp)/'request.json'
            request_path.write_text(json.dumps(request),encoding='utf-8')
            completed=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
                '-File',str(ROOT/'tools/collect_windows.ps1'),'-RequestPath',str(request_path)],
                capture_output=True,timeout=45,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if completed.returncode:
            raise RuntimeError(completed.stderr.decode('utf-8',errors='replace')[:1000])
        payload=json.loads(completed.stdout.decode('utf-8-sig'))
        self.status=[]; events=[]; proposed=dict(self.cursors); frontiers=[]
        for result in payload['channels']:
            channel=result['channel']; items=result.pop('events',[])
            parsed=[parse_event_xml(xml) for xml in items]
            self.status.append(result)
            if result['reset']: proposed.pop(channel,None)
            if parsed and result['truncated']:
                frontiers.append(max(x['@timestamp'] for x in parsed))
            events.extend(parsed)
        # backlog가 남은 채널보다 앞서 달리지 않는다. 다음 poll에서 이어 읽는다.
        if frontiers:
            cutoff=min(frontiers)
            events=[x for x in events if x['@timestamp']<=cutoff]
        events.sort(key=lambda x:(x['@timestamp'],x['winlog']['channel'],x['winlog']['record_id']))
        for event in events:
            channel=event['winlog']['channel']
            proposed[channel]=max(proposed.get(channel,-1),event['winlog']['record_id'])
        return events,proposed

    def commit(self,cursors):
        temporary=self.path.with_suffix('.partial')
        temporary.write_text(json.dumps({'cursors':cursors,'since':self.since},ensure_ascii=False),encoding='utf-8')
        temporary.replace(self.path)
        self.cursors=dict(cursors)
