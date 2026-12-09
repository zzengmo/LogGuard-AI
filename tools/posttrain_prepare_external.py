"""독립 외부 CSV 정답을 원본 EVTX 관측과 연결한다. 로그에 든 명령을 실행하지 않는다."""
from pathlib import Path
import base64,collections,hashlib,json,subprocess,sys,zipfile
import pandas as pd
from full_extract import ROOT,event_key
from full_windows import parse_event_xml

SOURCE=ROOT/'work/posttrain_sources';OUT=ROOT/'outputs/posttrain'


def key(host,code,stamp,guid):
    return (str(host).lower().rstrip('.'),str(int(code)),str(pd.Timestamp(stamp).tz_localize('UTC')
            if pd.Timestamp(stamp).tzinfo is None else pd.Timestamp(stamp).tz_convert('UTC')),str(guid).lower().strip('{}'))


def comparable(value):
    if pd.isna(value):return ''
    if isinstance(value,(float,int)) and float(value).is_integer():return str(int(value))
    return str(value).strip().casefold()


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    xml=SOURCE/'xml';xml.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(SOURCE/'NLME_EVTX.zip') as archive:
        for info in archive.infolist():
            assert Path(info.filename).name==info.filename and info.filename.endswith('.evtx')
            path=SOURCE/info.filename
            if not path.exists():path.write_bytes(archive.read(info))
    files=[{'name':p.name,'input':str(p),'output':str(xml/(p.stem+'.xml64'))} for p in sorted(SOURCE.glob('*.evtx'))]
    request=SOURCE/'read_request.json';request.write_text(json.dumps({'files':files}),encoding='utf-8')
    if not all(Path(item['output']).exists() for item in files):
        r=subprocess.run(['powershell','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',str(ROOT/'tools/read_external_evtx.ps1'),'-RequestPath',str(request)],capture_output=True,text=True,encoding='utf-8',creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if r.returncode:raise RuntimeError(r.stderr[-1600:])
        print(r.stdout[-1500:],flush=True)
    source=pd.read_csv(SOURCE/'NLME.csv',low_memory=False)
    assert len(source)==71017 and set(source.label.unique())=={0,1}
    labels=collections.defaultdict(list)
    for i,row in source.iterrows():
        labels[key(row.host_name,row.EventID,row.UtcTime,row.ProcessGuid)].append((i,int(row.label)))
    records={};candidates=collections.defaultdict(set);raw_count=0
    for item in files:
        with Path(item['output']).open(encoding='ascii') as stream:
            for line in stream:
                raw_count+=1
                event=parse_event_xml(base64.b64decode(line).decode('utf-8'))
                data=event['winlog']['event_data']
                # Exclude rule names from both versions; preserve only observed raw fields.
                data.pop('RuleName',None)
                event['message']='\n'.join(k+': '+v for k,v in data.items())
                uid=event_key(event)
                if uid in records:continue
                records[uid]=event
                if data.get('UtcTime'):
                    for field in ['ProcessGuid','SourceProcessGUID','SourceProcessGuid','TargetProcessGUID','TargetProcessGuid']:
                        if data.get(field):candidates[key(event['host']['name'],event['winlog']['event_id'],data['UtcTime'],data[field])].add(uid)
        print('Parsed',item['name'],'unique events',len(records),flush=True)
    matched={};audit=[]
    observed_fields=['Image','TargetFilename','TargetObject','TargetImage','DestinationIp','DestinationPort','EventType','PreviousCreationUtcTime']
    for identity,items in labels.items():
        base=candidates.get(identity,set())
        for row_index,label in items:
            row=source.iloc[row_index];ids=set(base)
            for field in observed_fields:
                value=comparable(row.get(field,''))
                if value:
                    ids={uid for uid in ids if comparable(records[uid]['winlog']['event_data'].get(field,''))==value}
            status='matched' if len(ids)==1 else 'ambiguous' if ids else 'unmatched'
            uid=next(iter(ids)) if status=='matched' else ''
            if uid:
                if uid in matched and matched[uid]!=label:raise ValueError('Source labels conflict for one original event: '+uid)
                matched[uid]=label
            audit.append({'csv_row':row_index,'label':label,'status':status,'uid':uid})
    pd.DataFrame(audit).to_csv(OUT/'external_label_join.csv',index=False,encoding='utf-8-sig')
    ordered=sorted(records.items(),key=lambda x:(pd.Timestamp(x[1]['@timestamp']),x[1]['host']['name'],x[0]))
    with (SOURCE/'events.jsonl').open('w',encoding='utf-8') as events,(SOURCE/'labels.json').open('w',encoding='utf-8') as dest:
        for uid,event in ordered:events.write(json.dumps(event,ensure_ascii=False)+'\n')
        json.dump(matched,dest)
    summary={'source':'https://github.com/bazz-066/cerberus-trace','csv_rows':len(source),
             'csv_label_counts':{str(k):int(v) for k,v in source.label.value_counts().items()},
             'raw_evtx_rows':raw_count,'unique_observed_events':len(records),
             'csv_join_status':dict(collections.Counter(row['status'] for row in audit)),
             'unique_evaluation_events':len(matched),'evaluation_positive':sum(matched.values()),
             'evaluation_negative':len(matched)-sum(matched.values()),
             'unlabeled_events_used_only_as_context':len(records)-len(matched),
             'labels_are_author_supplied_not_independently_reannotated':True,
             'prediction_input_contains_no_labels':True,'training_performed':False}
    (OUT/'external_data_audit.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2),flush=True)


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');main()
