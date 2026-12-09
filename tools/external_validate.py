"""외부 RulePilot EVTX와 제공 정답을 연결해 고정된 LogGuard 모델을 평가한다.

다운로드한 코드/명령은 실행하지 않는다. 원래 학습·정책·결과를 수정하지 않는다.
"""
from pathlib import Path
import argparse
import base64
import collections
import hashlib
import json
import re
import sys
import time

import numpy as np
import pandas as pd
from full_extract import ROOT, flatten
from full_prepare import normalize_full_text
from full_windows import parse_event_xml
from full_predict import FullLogGuardDetector
from full_evaluate import classification_metrics

WORK=ROOT/'work/external'
DEST=ROOT/'outputs/external'
SOURCE=WORK/'rulepilot/Simulated-Atomic-Test-with-Ground-Truth'
BUDGETS=[.0001,.001,.01]
VERSION='rulepilot-frozen-external-v1'


def sha(path):
    digest=hashlib.sha256()
    with Path(path).open('rb') as source:
        for block in iter(lambda:source.read(1024*1024),b''):digest.update(block)
    return digest.hexdigest()


def write_json(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.partial')
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    tmp.replace(path)


def match_key(host,channel,code,record):
    return json.dumps([str(host).lower(),str(channel),str(code),int(record)],separators=(',',':'))


def parse_ground_truth():
    annotations=[];problems=[]
    folder=SOURCE/'TTP_malicious_logs(Ground-Truth)'
    for path in sorted(folder.glob('*.txt')):
        scenario=path.name.split('_malicious_logs')[0].replace('_','.')
        content=path.read_text(encoding='utf-8-sig').replace('\r\n','\n')
        chunks=re.split(r'(?m)(?=^\d{1,2}/\d{1,2}/\d{4} \d{1,2}:\d{2}:\d{2} [AP]M\s*$)',content)
        for number,chunk in enumerate(chunks):
            if not re.match(r'^\d{1,2}/',chunk):continue
            fields={key:re.search(r'^'+key+r'=(.*)$',chunk,re.M) for key in ['LogName','EventCode','ComputerName','RecordNumber']}
            if not all(fields.values()):
                problems.append({'file':path.name,'block':number,'error':'missing identity fields'});continue
            fields={key:value.group(1).strip() for key,value in fields.items()}
            origin=re.search(r'source\s*=\s*[^\n]*[\\/]([^\\/\n]+\.evtx)sourcetype',chunk,re.I)
            utc=re.search(r'^UtcTime:\s*(.+)$',chunk,re.M)
            annotations.append({'scenario':scenario,'file':path.name,'block':number,
                'key':match_key(fields['ComputerName'],fields['LogName'],fields['EventCode'],fields['RecordNumber']),
                'source_file':origin.group(1) if origin else None,
                'utc_time':utc.group(1).strip() if utc else None})
    if not annotations:raise RuntimeError('외부 정답을 읽지 못했습니다.')
    return annotations,problems


def freeze_protocol():
    policy=ROOT/'outputs/release/operational_policy.json'
    models=ROOT/'outputs/full/models'
    artifacts=[policy,models/'deployment_bundle.joblib',models/'deep_full_seed42.pt',
               models/'deep_struct_context_seed42.pt',models/'deep_struct_current_seed42.pt']
    scenarios=sorted(p.name for p in (SOURCE/'ttp_logs').iterdir() if p.is_dir())
    value={'version':VERSION,'source':'https://sites.google.com/view/rulepilot/dataset',
        'source_download':'https://drive.google.com/uc?export=download&id=1WaVY19DJTPQsvRmL0dq3cywtiZGzaG91',
        'download_sha256':sha(WORK/'sources/rulepilot.zip'),
        'scenarios':scenarios,'selection':'all scenario folders and all EVTXs in the downloaded archive; no event sampling',
        'source_web_claimed_techniques':14,'actual_scenario_folders':len(scenarios),
        'primary_mode':'consensus','primary_budget':.0001,'secondary_budgets':BUDGETS[1:],
        'comparators':['deep_full','deep_struct_context','deep_struct_current'],
        'models_and_policy_frozen':{p.relative_to(ROOT).as_posix():sha(p) for p in artifacts},
        'retraining':False,'external_threshold_tuning':False,
        'conversion':'same parse_event_xml/flatten/normalization as local collector, without ground-truth text',
        'labels':'provided malicious annotations matched by host/channel/event ID/record number; UTC/source disambiguation if needed',
        'background':'unannotated events, conditional on provided annotation completeness; not guaranteed benign',
        'context':'all events, strict past same host, reset for each scenario capture',
        'deduplication':'uid within each scenario; overlapping exports across scenarios reported separately',
        'evaluation_units':['unique event within scenario','annotated technique scenario'],
        'scope_limit':'external simulated lab attacks; not production compromise detection guarantee'}
    path=DEST/'protocol.json'
    if path.exists() and json.loads(path.read_text(encoding='utf-8'))!=value:
        raise RuntimeError('프로토콜이 바뀌었습니다. 새 평가 버전을 사용하세요.')
    write_json(path,value)
    return value


def convert_sources():
    cache=WORK/'prepared';cache.mkdir(parents=True,exist_ok=True)
    inventory=[]
    for path in sorted((SOURCE/'ttp_logs').rglob('*.evtx')):
        relative=path.relative_to(SOURCE/'ttp_logs')
        dest=cache/(relative.as_posix().replace('/','__')+'.parquet')
        audit=dest.with_suffix('.json')
        signature={'version':VERSION,'source_sha256':sha(path)}
        if dest.exists() and audit.exists():
            old=json.loads(audit.read_text(encoding='utf-8'))
            if old['signature']!=signature:raise RuntimeError('외부 변환 캐시 변경')
            inventory.append(old);continue
        xml_path=path.with_suffix('.xml64')
        if not xml_path.exists():raise FileNotFoundError('read_external_evtx.ps1 변환 필요: '+str(path))
        rows=[]
        empty={'class1':set(),'class12':set()}
        with xml_path.open('r',encoding='ascii') as source:
            for number,line in enumerate(source,1):
                event=parse_event_xml(base64.b64decode(line).decode('utf-8'))
                row=flatten(event,empty)
                row['text']=normalize_full_text(row['command'][:1800]+'\n'+row['message'][:2200])
                row['parent_text']=normalize_full_text(row['parent_name']+' '+row['parent_command'][:2200])
                row['annotation_key']=match_key(row['host'],row['channel'],row['event_code'],event['winlog']['record_id'])
                row['source_file']=path.name
                row['scenario']=relative.parts[0]
                for key in ['command','message','parent_command','label']:row.pop(key)
                rows.append(row)
        frame=pd.DataFrame(rows)
        frame['timestamp']=pd.to_datetime(frame.timestamp,utc=True,format='mixed')
        frame.to_parquet(dest,index=False,compression='zstd')
        meta={'file':relative.as_posix(),'cache':str(dest.relative_to(ROOT)),
              'rows':len(frame),'signature':signature,'input_rows':number if rows else 0}
        write_json(audit,meta);inventory.append(meta)
        print('converted',relative.as_posix(),'rows',len(frame),flush=True)
    write_json(DEST/'conversion_audit.json',inventory)
    return inventory


def resolve_annotations(inventory,annotations,problems):
    observed=collections.defaultdict(dict)
    for item in inventory:
        frame=pd.read_parquet(ROOT/item['cache'],columns=['annotation_key','uid','timestamp','source_file'])
        for key,uid,stamp,name in frame.itertuples(index=False,name=None):
            observed[key].setdefault(uid,{'timestamp':stamp,'files':set()})['files'].add(name)
    positives=set();match_rows=[];ambiguous=set()
    for annotation in annotations:
        candidates=dict(observed.get(annotation['key'],{}))
        if len(candidates)>1 and annotation['source_file']:
            candidates={uid:v for uid,v in candidates.items() if annotation['source_file'] in v['files']}
        if len(candidates)>1 and annotation['utc_time']:
            stamp=pd.Timestamp(annotation['utc_time'],tz='UTC')
            candidates={uid:v for uid,v in candidates.items() if abs((v['timestamp']-stamp).total_seconds())<1}
        state='matched' if len(candidates)==1 else 'unmatched' if not candidates else 'ambiguous'
        if state=='matched':positives.update(candidates)
        elif state=='ambiguous':ambiguous.update(candidates)
        match_rows.append({**annotation,'status':state,'matched_uid':next(iter(candidates)) if len(candidates)==1 else None})
    pd.DataFrame(match_rows).to_csv(DEST/'ground_truth_matches.csv',index=False,encoding='utf-8-sig')
    report={'annotation_blocks':len(annotations),'matched_blocks':sum(x['status']=='matched' for x in match_rows),
        'unmatched_blocks':sum(x['status']=='unmatched' for x in match_rows),
        'ambiguous_blocks':sum(x['status']=='ambiguous' for x in match_rows),
        'unique_matched_positive_events':len(positives),'parse_problems':problems,
        'background_label_caveat':'Unannotated events are background under provided ground truth, not independently verified benign.'}
    write_json(DEST/'ground_truth_audit.json',report)
    return positives,ambiguous,report


def evaluate(inventory,positives,ambiguous,protocol):
    primary=protocol['primary_budget']
    calibration=json.loads((ROOT/'outputs/full/thresholds.json').read_text(encoding='utf-8'))['thresholds']
    policy=json.loads((ROOT/'outputs/release/operational_policy.json').read_text(encoding='utf-8'))
    all_rows=[];metrics=[];coverage=[];cases=[];global_uids=set();duplicate_scenarios=0
    for scenario in protocol['scenarios']:
        parts=[pd.read_parquet(ROOT/item['cache']) for item in inventory if item['file'].split('/')[0]==scenario]
        raw=pd.concat(parts,ignore_index=True)
        frame=raw.drop_duplicates('uid').sort_values(['timestamp','host','uid'],kind='stable').reset_index(drop=True)
        overlap=set(frame.uid)&global_uids;duplicate_scenarios+=len(overlap);global_uids.update(frame.uid)
        detector=FullLogGuardDetector(mode='consensus',budget=primary)
        chunks=[]
        for start in range(0,len(frame),512):
            prepared=frame.iloc[start:start+512].drop(columns=['annotation_key','source_file','scenario'])
            chunks.append(detector.score_prepared(prepared))
        scored=pd.concat(chunks,ignore_index=True)
        assert len(scored)==len(frame) and scored.uid.tolist()==frame.uid.tolist()
        scored['label']=scored.uid.isin(positives).astype(int)
        scored['evaluable']=~scored.uid.isin(ambiguous)
        scored['scenario']=scenario
        scored.to_parquet(DEST/(scenario+'_predictions.parquet'),index=False,compression='zstd')
        columns={'consensus':'risk_score','deep_full':'deep_score','deep_struct_context':'context_score','deep_struct_current':'baseline_score'}
        valid=scored.evaluable.to_numpy();y=scored.label.to_numpy()[valid]
        for name,column in columns.items():
            for budget in BUDGETS:
                threshold=policy['thresholds'][f'{budget:g}'] if name=='consensus' else calibration[name][f'{budget:g}']
                result=classification_metrics(y,scored[column].to_numpy()[valid],threshold,budget)
                if not result['positive']:result['recall']=None
                metrics.append({'scenario':scenario,'model':name,'budget':budget,**result})
        pred=scored.alert.to_numpy();actual=scored.label.to_numpy().astype(bool)
        coverage.append({'scenario':scenario,'input_rows':len(raw),'unique_rows':len(scored),
            'duplicates_removed':len(raw)-len(scored),'overlap_with_prior_scenarios':len(overlap),
            'positive':int(actual.sum()),'TP':int(np.sum(pred&actual)),'FP':int(np.sum(pred&~actual)),
            'annotated_attack_detected':bool(np.any(pred&actual)) if actual.any() else None})
        for category,mask in [('TP',pred&actual),('FN',~pred&actual),('FP',pred&~actual)]:
            selected=scored.loc[mask].head(2)
            for row in selected.to_dict('records'):
                row['timestamp']=str(row['timestamp']);row['category']=category;row['text']=row['text'][:700]
                cases.append(row)
        all_rows.append(scored[['uid','scenario','label','evaluable',*columns.values()]])
        print('external',scenario,'rows',len(scored),'positive',int(actual.sum()),'TP',int(np.sum(pred&actual)),'FP',int(np.sum(pred&~actual)),flush=True)
    event_data=pd.concat(all_rows,ignore_index=True)
    # 겹치는 EVTX의 동일 이벤트를 반복해서 세지 않는 pooled 지표도 별도로 계산한다.
    pooled=event_data.drop_duplicates('uid').reset_index(drop=True)
    for subset,data in [('all_scenario_rows',event_data),('unique_events_across_scenarios',pooled)]:
        data=data.loc[data.evaluable]
        for name,column in columns.items():
            for budget in BUDGETS:
                threshold=policy['thresholds'][f'{budget:g}'] if name=='consensus' else calibration[name][f'{budget:g}']
                result=classification_metrics(data.label.to_numpy(),data[column].to_numpy(),threshold,budget)
                metrics.append({'scenario':subset,'model':name,'budget':budget,**result})
    pd.DataFrame(metrics).to_csv(DEST/'metrics.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame(coverage).to_csv(DEST/'scenario_coverage.csv',index=False,encoding='utf-8-sig')
    write_json(DEST/'error_examples.json',cases)
    chosen=next(r for r in metrics if r['scenario']=='unique_events_across_scenarios' and r['model']=='consensus' and r['budget']==primary)
    summary={'source':'RulePilot simulated Atomic Tests, provided malicious event annotations',
        'protocol_version':VERSION,'primary_model':'consensus','primary_calibration_budget':primary,
        'scenarios':len(coverage),'scenarios_with_matched_attack_labels':sum(r['positive']>0 for r in coverage),
        'scenarios_with_annotated_attack_detected':sum(r['annotated_attack_detected'] is True for r in coverage),
        'cross_scenario_duplicate_rows':duplicate_scenarios,'unique_event_metrics':chosen,
        'retrained':False,'thresholds_changed':False,
        'operational_caveats':['Source labels may omit malicious events: FP/precision/FPR are conditional on provided annotations.',
            'Pooled repeated events have different available context in different captures; first scenario occurrence used for unique-event aggregation.',
            'Simulated attacks and source-specific logging are not production attack coverage.']}
    for name,digest in protocol['models_and_policy_frozen'].items():
        if sha(ROOT/name)!=digest:raise AssertionError('평가 도중 모델/정책 변경: '+name)
    write_json(DEST/'summary.json',summary)
    return summary


def main():
    DEST.mkdir(parents=True,exist_ok=True)
    protocol=freeze_protocol()
    annotations,problems=parse_ground_truth()
    inventory=convert_sources()
    positives,ambiguous,audit=resolve_annotations(inventory,annotations,problems)
    print('ground truth',json.dumps(audit),flush=True)
    summary=evaluate(inventory,positives,ambiguous,protocol)
    write_json(DEST/'completion.json',{'all_evtx_files_processed':len(inventory),
        'all_scenarios_processed':len(protocol['scenarios']),'original_models_and_policy_unchanged':True,
        'source_sha256':protocol['download_sha256'],'ground_truth_audit':audit})
    print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');main()
