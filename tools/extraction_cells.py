"""노트북에 그대로 삽입하는 데이터 준비 코드. 독립 실행도 가능하다."""
from pathlib import Path
import bz2, collections, hashlib, io, json, re, sys, time, zipfile
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from concurrent.futures import ThreadPoolExecutor

ROOT = Path.cwd()
CACHE = ROOT / 'work' / 'cache'
RESULT = ROOT / 'outputs'
for directory in [CACHE, RESULT, RESULT/'figures', RESULT/'models']:
    directory.mkdir(parents=True, exist_ok=True)

# 분석 범위를 시간으로 먼저 고정한다. 성능 결과를 본 뒤 시간을 고르지 않는다.
# 전체 월/전체 Windows가 아닌, 8일 x 4시간 x 라벨 제공 2대의 연구용 코호트다.
DEDALE_DAYS = list(range(6, 14))
DEDALE_HOURS = [8, 10, 11, 15]
HOSTS = {'client1.breach.local', 'client2.breach.local'}
SEED = 42
TARGET_FPR = 0.01
# 라벨에 관계없이 UID 해시의 1/5을 사용한다. 평가는 같은 비율로 뽑힌 모든 배경을 포함한다.
# 1로 바꾸면 선택한 시간대의 모든 이벤트를 모델링한다. 문맥도 보존된 이벤트를 기준으로 한다.
SAMPLE_MODULUS = 5
EXTRACTION_WORKERS = 3

def nested(obj, path, default=''):
    """점으로 구분한 경로를 안전하게 찾는다. 누락은 명시적인 기본값이다."""
    for key in path.split('.'):
        if not isinstance(obj, dict): return default
        obj = obj.get(key, default)
    return default if obj is None else obj

def event_key(event):
    """호스트+채널+공급자+레코드+시각+이벤트 ID로 공격 정답과 정확히 연결한다."""
    record = nested(event, 'winlog.record_id', None)
    values = [str(nested(event, 'host.name')).lower(), nested(event, 'winlog.channel'),
              nested(event, 'winlog.provider_name'), record, event.get('@timestamp',''),
              str(nested(event, 'winlog.event_id', nested(event,'event.code')))]
    if record is None: values.append(event.get('message',''))
    return hashlib.sha256(json.dumps(values, ensure_ascii=False).encode()).hexdigest()

def read_label_sets():
    """Linux internal_server 정답은 Windows 로그와 결합하지 않는다."""
    sets, summary = {}, []
    with zipfile.ZipFile(ROOT/'system_logs_labels.zip') as archive:
        for tag, filename in [('class1','malicious_events_class_1.jsonl'),
                              ('class12','malicious_events_class_1_and_2.jsonl')]:
            name = 'system_labels/clients_1_and_2/' + filename
            rows = [json.loads(line) for line in archive.open(name)]
            sets[tag] = {event_key(e) for e in rows}
            selected = {event_key(e) for e in rows
                        if e['@timestamp'][:10] in {f'2025-01-{d:02}' for d in DEDALE_DAYS}
                        and int(e['@timestamp'][11:13]) in DEDALE_HOURS}
            sets[tag+'_expected'] = selected
            summary.append({'label':tag,'rows':len(rows),'unique_keys':len(sets[tag]),
                            'expected_in_cohort':len(selected)})
    assert sets['class1'].issubset(sets['class12']), '클래스 포함 관계가 예상과 다릅니다.'
    (RESULT/'label_inventory.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    return sets

def flatten_event(event, label_sets=None):
    """학습과 새 로그 추론이 공유하는 변환. 원본 명령은 문자열로만 취급한다."""
    get = lambda p, default='': nested(event, p, default)
    uid = event_key(event)
    command = get('process.command_line')
    if not command:
        args = get('process.args', [])
        command = ' '.join(map(str,args)) if isinstance(args,list) else str(args)
    parent = get('process.parent', {})
    edata = get('winlog.event_data', {})
    entity = str(get('process.entity_id')).lower().strip('{}')
    parent_entity = str(parent.get('entity_id', edata.get('ParentProcessGuid',''))).lower().strip('{}')
    return {
        'uid':uid, 'timestamp':event.get('@timestamp',''),
        'host':str(get('host.name')).lower(), 'channel':str(get('winlog.channel')),
        'provider':str(get('winlog.provider_name',get('event.provider'))),
        'event_code':str(get('winlog.event_id',get('event.code'))),
        'level':str(get('log.level')), 'process_name':str(get('process.name',get('process.executable'))).split('\\')[-1].lower(),
        'parent_name':str(parent.get('name',parent.get('executable',edata.get('ParentImage','')))).split('\\')[-1].lower(),
        'command':str(command)[:6000], 'message':str(event.get('message',''))[:6000],
        'parent_command':str(parent.get('command_line', edata.get('ParentCommandLine','')))[:6000],
        'entity':entity, 'parent_entity':parent_entity,
        'pid_present':int(bool(get('process.pid'))),
        'args_count':float(get('process.args_count', len(command.split()) if command else 0)),
        'label': (1 if uid in label_sets['class1'] else
                  2 if uid in label_sets['class12'] else 0) if label_sets is not None else -1,
    }

def extract_dedale():
    """ZIP 속 bz2를 스트리밍한다. 원본 전체 압축 해제나 양성 정답의 추가 삽입은 없다."""
    label_sets=read_label_sets()
    inventory=[]
    with zipfile.ZipFile(ROOT/'system_logs_winlogbeat.zip') as archive:
        members=[]
        for info in archive.infolist():
            match=re.search(r'(2025-01-(\d{2}))T(\d{2})_',info.filename)
            if match and int(match[2]) in DEDALE_DAYS and int(match[3]) in DEDALE_HOURS:
                members.append((match[1]+'T'+match[3], info))
        assert len(members)==len(DEDALE_DAYS)*len(DEDALE_HOURS)
        member_plan=[(hour,info.filename,info.file_size) for hour,info in sorted(members)]
    def extract_one(plan):
            hour,member_name,member_bytes=plan
            cache=CACHE/(hour.replace(':','-')+'.parquet')
            audit=CACHE/(hour+'.json')
            if cache.exists() and audit.exists():
                return json.loads(audit.read_text(encoding='utf-8'))
            started=time.monotonic(); rows=[]; raw_count=0; invalid=0
            with zipfile.ZipFile(ROOT/'system_logs_winlogbeat.zip') as archive, archive.open(member_name) as member, bz2.open(member,'rb') as stream:
                for line in stream:
                    raw_count+=1
                    # 문자열로 빠르게 거른 뒤 실제 host 필드를 반드시 다시 검사한다.
                    if b'CLIENT1.breach.local' not in line and b'CLIENT2.breach.local' not in line:
                        continue
                    try: event=json.loads(line)
                    except (json.JSONDecodeError,UnicodeDecodeError):
                        invalid+=1; continue
                    if str(nested(event,'host.name')).lower() not in HOSTS: continue
                    rows.append(flatten_event(event,label_sets))
            frame=pd.DataFrame(rows)
            if frame.empty: raise ValueError(f'호스트 코호트가 비었습니다: {hour}')
            duplicates=int(frame.uid.duplicated().sum())
            frame=frame.drop_duplicates('uid')
            frame.to_parquet(cache,index=False)
            entry={'hour':hour,'member':member_name,'compressed_bz2_bytes':member_bytes,
                   'scanned_lines':raw_count,'kept_rows':len(frame),'duplicates':duplicates,
                   'invalid_candidate_lines':invalid,
                   'class1':int((frame.label==1).sum()),'class2':int((frame.label==2).sum()),
                   'seconds':round(time.monotonic()-started,2)}
            audit.write_text(json.dumps(entry,ensure_ascii=False,indent=2),encoding='utf-8')
            print(f'{hour}: scanned={raw_count:,}, kept={len(frame):,}, class1={entry["class1"]:,}, {entry["seconds"]}s',flush=True)
            return entry
    # 에이전트 위임이 아닌 독립 파일의 I/O/압축 해제를 처리하는 3개 스레드다.
    with ThreadPoolExecutor(max_workers=EXTRACTION_WORKERS) as pool:
        inventory=list(pool.map(extract_one,member_plan))
    audit_frame=pd.DataFrame(inventory)
    audit_frame.to_csv(RESULT/'dedale_extraction_audit.csv',index=False,encoding='utf-8-sig')
    return audit_frame

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    print(extract_dedale().to_string(index=False))
