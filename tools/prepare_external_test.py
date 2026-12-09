"""공개 시험 로그만 다운로드·읽기 변환한다. ZIP 속 코드나 명령은 실행하지 않는다."""
from pathlib import Path
import argparse
import base64
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.request
import zipfile
from full_extract import ROOT, event_key
from full_windows import parse_event_xml

WORK=ROOT/'work/external'
URL='https://drive.usercontent.google.com/download?id=1WaVY19DJTPQsvRmL0dq3cywtiZGzaG91&export=download&confirm=t'
EXPECTED_SHA256='4b1111d76e20f6bf675b107121a232e7b189195a53cd9b440d47d54d4c235e53'


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda:source.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def prepare():
    archive=WORK/'sources/rulepilot.zip';archive.parent.mkdir(parents=True,exist_ok=True)
    if not archive.exists():
        request=urllib.request.Request(URL,headers={'User-Agent':'LogGuard-AI external validation'})
        temporary=archive.with_suffix('.partial')
        with urllib.request.urlopen(request,timeout=90) as source,temporary.open('wb') as dest:
            total=0
            for block in iter(lambda:source.read(1024*1024),b''):
                total+=len(block)
                if total>256*1024*1024:raise ValueError('공개 자료가 예상 다운로드 한도를 초과했습니다.')
                dest.write(block)
        temporary.replace(archive)
    if digest(archive)!=EXPECTED_SHA256:raise ValueError('외부 자료 버전의 SHA-256이 다릅니다. 기존 평가와 섞지 마세요.')
    folder=WORK/'rulepilot';folder.mkdir(parents=True,exist_ok=True)
    selected=[]
    with zipfile.ZipFile(archive) as zipped:
        for info in zipped.infolist():
            if info.is_dir() or info.filename.startswith('__MACOSX'):continue
            if not (info.filename.endswith('.evtx') or ('Ground-Truth)/' in info.filename and info.filename.endswith('.txt'))):continue
            path=(folder/info.filename).resolve()
            if not path.is_relative_to(folder.resolve()):raise ValueError('ZIP 경로가 작업 폴더를 벗어납니다.')
            if not path.exists():
                path.parent.mkdir(parents=True,exist_ok=True)
                with zipped.open(info) as source,path.open('wb') as dest:
                    for block in iter(lambda:source.read(1024*1024),b''):dest.write(block)
            selected.append(path)
    files=[]
    for path in selected:
        if path.suffix=='.evtx' and not path.with_suffix('.xml64').exists():
            files.append({'input':str(path),'output':str(path.with_suffix('.xml64')),'name':path.name})
    request_file=WORK/'evtx_request.json'
    request_file.write_text(json.dumps({'files':files}),encoding='utf-8')
    if files:
        subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass',
            '-File',str(ROOT/'tools/read_external_evtx.ps1'),'-RequestPath',str(request_file)],check=True,
            creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    print('Verified source and EVTX conversion cache. Original data and models unchanged.',flush=True)


def export_scenario(scenario):
    if not re.fullmatch(r'T\d{4}(?:\.\d{3})?',scenario):raise ValueError('유효한 ATT&CK 기술 ID가 필요합니다.')
    source=WORK/'rulepilot/Simulated-Atomic-Test-with-Ground-Truth/ttp_logs'/scenario
    if not source.is_dir():raise ValueError('시나리오 폴더가 없습니다.')
    events={}
    for path in source.glob('*.xml64'):
        with path.open(encoding='ascii') as stream:
            for line in stream:
                event=parse_event_xml(base64.b64decode(line).decode('utf-8'))
                events[event_key(event)]=event
    if not events:raise ValueError('변환한 이벤트가 없습니다.')
    rows=sorted(events.values(),key=lambda event:(event['@timestamp'],event_key(event)))
    target=WORK/'import'/(scenario+'.jsonl');target.parent.mkdir(parents=True,exist_ok=True)
    with target.open('w',encoding='utf-8') as output:
        for event in rows:output.write(json.dumps(event,ensure_ascii=False)+'\n')
    print('Dashboard/CLI input:',target,'rows',len(rows),'bytes',target.stat().st_size,flush=True)
    return target


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export',action='append',default=[],metavar='SCENARIO',help='예: T1195 또는 T1557.001. 정답 열 없는 JSONL로 내보내기')
    args=parser.parse_args();prepare()
    for scenario in args.export:export_scenario(scenario)
