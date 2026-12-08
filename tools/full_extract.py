"""DEDALE 27 GB ZIP의 모든 시간대를 읽는 재시작 가능한 저메모리 추출기."""
from pathlib import Path
import bz2, hashlib, json, os, re, shutil, sys, time, zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

ROOT=Path(__file__).resolve().parents[1]
FULL=ROOT/'work'/'full'; RAW=FULL/'raw'; OUT=ROOT/'outputs'/'full'
for p in [RAW,OUT]: p.mkdir(parents=True,exist_ok=True)
HOSTS={'client1.breach.local','client2.breach.local'}
VERSION='full-raw-v1'
EXTRACTION_WORKERS=6

# 이전 표본 실험을 별도로 보존한다. 원본 데이터는 복사하거나 변경하지 않는다.
def preserve_pilot():
    dest=ROOT/'work'/'pilot_archive'
    if (dest/'snapshot_complete.json').exists(): return
    dest.mkdir(parents=True,exist_ok=True)
    if not (ROOT/'outputs'/'dedale_metrics.csv').exists():
        (dest/'snapshot_complete.json').write_text(json.dumps({'purpose':'기존 표본 실험 없음'}),encoding='utf-8')
        return
    shutil.copy2(ROOT/'LogGuard_AI.ipynb',dest/'LogGuard_AI.ipynb')
    shutil.copytree(ROOT/'outputs',dest/'outputs',dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns('full'))
    pdf=ROOT/'output'/'pdf'/'LogGuard_AI_설명서.pdf'
    if pdf.exists(): shutil.copy2(pdf,dest/pdf.name)
    (dest/'snapshot_complete.json').write_text(json.dumps({'created':time.time(),'purpose':'기존 20% 파일럿 결과 보존'}),encoding='utf-8')

def nested(obj,path,default=''):
    for k in path.split('.'):
        if not isinstance(obj,dict): return default
        obj=obj.get(k,default)
    return default if obj is None else obj

def event_key(event):
    record=nested(event,'winlog.record_id',None)
    values=[str(nested(event,'host.name')).lower(),nested(event,'winlog.channel'),
            nested(event,'winlog.provider_name'),record,event.get('@timestamp',''),
            str(nested(event,'winlog.event_id',nested(event,'event.code')))]
    if record is None: values.append(event.get('message',''))
    return hashlib.sha256(json.dumps(values,ensure_ascii=False).encode()).hexdigest()

def label_sets():
    answer={}
    with zipfile.ZipFile(ROOT/'system_logs_labels.zip') as archive:
        for tag,name in [('class1','malicious_events_class_1.jsonl'),('class12','malicious_events_class_1_and_2.jsonl')]:
            answer[tag]={event_key(json.loads(line)) for line in archive.open('system_labels/clients_1_and_2/'+name)}
    assert answer['class1']<=answer['class12']
    return answer

def flatten(event,labels):
    get=lambda path,default='':nested(event,path,default)
    uid=event_key(event); command=get('process.command_line')
    if not command:
        args=get('process.args',[])
        command=' '.join(map(str,args)) if isinstance(args,list) else str(args)
    parent=get('process.parent',{}); edata=get('winlog.event_data',{})
    return {'uid':uid,'timestamp':str(event.get('@timestamp','')),'host':str(get('host.name')).lower(),
      'channel':str(get('winlog.channel')),'provider':str(get('winlog.provider_name',get('event.provider'))),
      'event_code':str(get('winlog.event_id',get('event.code'))),'level':str(get('log.level')),
      'process_name':str(get('process.name',get('process.executable'))).split('\\')[-1].lower(),
      'parent_name':str(parent.get('name',parent.get('executable',edata.get('ParentImage','')))).split('\\')[-1].lower(),
      'command':str(command)[:6000],'message':str(event.get('message',''))[:6000],
      'parent_command':str(parent.get('command_line',edata.get('ParentCommandLine','')))[:6000],
      'entity':str(get('process.entity_id')).lower().strip('{}'),
      'parent_entity':str(parent.get('entity_id',edata.get('ParentProcessGuid',''))).lower().strip('{}'),
      'pid_present':int(bool(get('process.pid'))),
      'args_count':float(get('process.args_count',len(command.split()) if command else 0)),
      'label':1 if uid in labels['class1'] else 2 if uid in labels['class12'] else 0}

RAW_SCHEMA=pa.schema([(n,pa.string()) for n in ['uid','timestamp','host','channel','provider','event_code',
    'level','process_name','parent_name','command','message','parent_command','entity','parent_entity']]+
    [('pid_present',pa.int64()),('args_count',pa.float64()),('label',pa.int64())])

def archive_plan():
    path=ROOT/'system_logs_winlogbeat.zip'
    with zipfile.ZipFile(path) as archive:
        result=[]
        for info in archive.infolist():
            if info.filename.endswith('.jsonl.bz2'):
                match=re.search(r'(\d{4}-\d{2}-\d{2}T\d{2})_',info.filename)
                assert match,info.filename
                result.append({'hour':match[1],'member':info.filename,'inner_bz2_bytes':info.file_size,
                               'zip_crc32':info.CRC,'outer_compressed_bytes':info.compress_size})
        assert len(result)==672, f'예상과 다른 시간대 수: {len(result)}'
    return sorted(result,key=lambda r:r['hour'])

def extract_one(plan,labels,pilot_crcs):
    hour=plan['hour']; dest=RAW/(hour+'.parquet'); audit=RAW/(hour+'.json')
    signature={**plan,'version':VERSION,'zip_bytes':(ROOT/'system_logs_winlogbeat.zip').stat().st_size}
    if dest.exists() and audit.exists():
        old=json.loads(audit.read_text(encoding='utf-8'))
        if old.get('signature')==signature: return old
        raise RuntimeError('캐시 버전/원본이 달라졌습니다: '+str(audit))
    started=time.monotonic(); pilot=ROOT/'work'/'cache'/(hour+'.parquet')
    pilot_audit=ROOT/'work'/'cache'/(hour+'.json')
    if pilot.exists() and pilot_audit.exists() and pilot_crcs.get(plan['member'])==plan['zip_crc32']:
        prior=json.loads(pilot_audit.read_text(encoding='utf-8'))
        assert prior['member']==plan['member'] and prior['compressed_bz2_bytes']==plan['inner_bz2_bytes']
        # 정확한 동일 ZIP 멤버의 이전 전수 추출 캐시는 재사용한다. 20% 표본 캐시가 아니다.
        with pq.ParquetFile(pilot) as source, pq.ParquetWriter(dest,RAW_SCHEMA,compression='zstd') as writer:
            for batch in source.iter_batches(batch_size=2000):
                writer.write_table(pa.Table.from_batches([batch]).cast(RAW_SCHEMA))
        entry={**prior,'source':'verified_previous_raw_cache','signature':signature,
               'label_keys':[uid for b in pq.ParquetFile(dest).iter_batches(columns=['uid','label'])
                             for uid,label in zip(b.column(0).to_pylist(),b.column(1).to_pylist()) if label in [1,2]],
               'seconds_this_run':round(time.monotonic()-started,2)}
    else:
        tmp=dest.with_suffix('.partial.parquet'); rows=[]; seen=set(); found=set()
        scanned=kept=duplicates=invalid=class1=class2=0
        with (zipfile.ZipFile(ROOT/'system_logs_winlogbeat.zip') as archive,
              archive.open(plan['member']) as member, bz2.open(member,'rb') as stream,
              pq.ParquetWriter(tmp,RAW_SCHEMA,compression='zstd') as writer):
            for line in stream:
                scanned+=1
                if not any(host in line for host in [b'CLIENT1.breach.local',b'CLIENT2.breach.local',b'client1.breach.local',b'client2.breach.local']): continue
                try: event=json.loads(line)
                except (json.JSONDecodeError,UnicodeDecodeError):
                    invalid+=1; continue
                if str(nested(event,'host.name')).lower() not in HOSTS: continue
                row=flatten(event,labels)
                if row['uid'] in seen: duplicates+=1; continue
                seen.add(row['uid']); kept+=1
                # 분할 파일의 실제 이벤트 시각이 해당 시간대인지 검사한다.
                assert row['timestamp'][:13]==hour,(hour,row['timestamp'])
                if row['label']:
                    found.add(row['uid']); class1+=row['label']==1; class2+=row['label']==2
                rows.append(row)
                if len(rows)>=2000:
                    writer.write_table(pa.Table.from_pylist(rows,schema=RAW_SCHEMA)); rows=[]
            if rows: writer.write_table(pa.Table.from_pylist(rows,schema=RAW_SCHEMA))
        os.replace(tmp,dest)
        entry={'hour':hour,'member':plan['member'],'source':'full_zip_stream',
               'signature':signature,'scanned_lines':scanned,'kept_rows':kept,'duplicates':duplicates,
               'invalid_candidate_lines':invalid,'class1':class1,'class2':class2,'label_keys':sorted(found),
               'seconds_this_run':round(time.monotonic()-started,2)}
    audit.write_text(json.dumps(entry,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f"{hour} rows={entry['scanned_lines']:,} host_rows={entry['kept_rows']:,} class1={entry['class1']:,} {entry['source']} {entry['seconds_this_run']}s",flush=True)
    return entry

def extract_all():
    preserve_pilot(); labels=label_sets(); plan=archive_plan()
    pilot_path=ROOT/'work'/'pilot_archive'/'outputs'/'provenance.json'
    pilot_provenance=json.loads(pilot_path.read_text(encoding='utf-8')) if pilot_path.exists() else {}
    pilot_crcs={x['name']:x['crc32'] for x in pilot_provenance.get('selected_zip_members',[])}
    complete=[]
    with ThreadPoolExecutor(max_workers=EXTRACTION_WORKERS) as pool:
        pending=[pool.submit(extract_one,item,labels,pilot_crcs) for item in plan]
        for future in as_completed(pending):
            complete.append(future.result())
            (OUT/'extraction_progress.json').write_text(json.dumps({'done':len(complete),'total':len(plan),
                'scanned_lines':sum(x['scanned_lines'] for x in complete),'kept_rows':sum(x['kept_rows'] for x in complete)},indent=2),encoding='utf-8')
    complete.sort(key=lambda r:r['hour'])
    matched=set().union(*(set(x['label_keys']) for x in complete))
    matching={tag:{'expected':len(keys),'matched':len(keys&matched),'missing':len(keys-matched)} for tag,keys in labels.items()}
    assert all(x['missing']==0 for x in matching.values()),matching
    assert sum(x['invalid_candidate_lines'] for x in complete)==0
    pd.DataFrame([{k:v for k,v in x.items() if k not in ['label_keys','signature']} for x in complete]).to_csv(OUT/'dedale_extraction_audit.csv',index=False,encoding='utf-8-sig')
    (OUT/'dedale_join_audit.json').write_text(json.dumps(matching,indent=2),encoding='utf-8')
    (OUT/'archive_coverage.json').write_text(json.dumps({'archive_members':len(plan),'processed_members':len(complete),
        'all_hours_processed':True,'first_hour':plan[0]['hour'],'last_hour':plan[-1]['hour'],
        'total_inner_bz2_bytes':sum(x['inner_bz2_bytes'] for x in plan),'raw_lines':sum(x['scanned_lines'] for x in complete),
        'target_host_rows':sum(x['kept_rows'] for x in complete),'sampling_probability':1.0,
        'labelled_host_scope':sorted(HOSTS),'cached_members_reused':sum(x['source']=='verified_previous_raw_cache' for x in complete)},indent=2),encoding='utf-8')
    digest=hashlib.sha256(); started=time.monotonic()
    with (ROOT/'system_logs_winlogbeat.zip').open('rb') as stream:
        for chunk in iter(lambda:stream.read(8*1024*1024),b''): digest.update(chunk)
    (OUT/'archive_sha256.json').write_text(json.dumps({'file':'system_logs_winlogbeat.zip','bytes':(ROOT/'system_logs_winlogbeat.zip').stat().st_size,
        'sha256':digest.hexdigest(),'seconds':time.monotonic()-started},indent=2),encoding='utf-8')
    print('ALL ARCHIVE MEMBERS COMPLETE',json.dumps(matching),flush=True)

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    extract_all()
