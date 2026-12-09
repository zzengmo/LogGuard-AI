"""기존 공개 로그의 메타데이터를 재구성한 시연 입력. 명령을 실행하지 않는다."""
import json
import sys
import pandas as pd
import numpy as np
from full_extract import ROOT
from full_features import FullFeatureStore


def build_demo():
    dest=ROOT/'outputs/release';dest.mkdir(parents=True,exist_ok=True)
    store=FullFeatureStore();lo,hi=store.split_range(3)
    positive=int(np.flatnonzero(store.arrays['label'][lo:hi]==1)[0])+lo
    part=next(p for p in store.manifest['parts'] if p['start']<=positive<p['stop'])
    frame=pd.read_parquet(ROOT/'work/full/raw'/(part['hour']+'.parquet'))
    frame=frame.sort_values(['timestamp','host','uid'],kind='stable').reset_index(drop=True)
    local=positive-part['start'];subset=frame.iloc[max(0,local-128):local+32]
    rows=[]
    for index,row in subset.iterrows():
        rows.append({'@timestamp':str(row.timestamp),'host':{'name':row.host},
            'winlog':{'record_id':int(part['start']+index+1),'event_id':str(row.event_code),
                'channel':row.channel,'provider_name':row.provider},
            'event':{'code':str(row.event_code)},'log':{'level':row.level},
            'process':{'name':row.process_name,'command_line':row.command,'entity_id':row.entity,
                'pid':1 if row.pid_present else 0,'args_count':float(row.args_count),
                'parent':{'name':row.parent_name,'command_line':row.parent_command,'entity_id':row.parent_entity}},
            'message':row.message,
            'logguard_demo':{'source':'DEDALE public log metadata reconstruction','executes_commands':False}})
    (dest/'demo_replay.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    meta={'source':'https://dedale.inria.fr/download.html','source_doi':'https://doi.org/10.57745/Y5JLDG',
        'rows':len(rows),'source_hour_utc':part['hour'],'record_id':'reconstructed stable identifier; not original Windows record id',
        'selection':'window around first class-1 test event, for UI demonstration only',
        'labels_in_input':False,'not_used_in_metrics':True,'executes_commands':False}
    (dest/'demo_replay_provenance.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Public metadata replay fixture:',len(rows),'rows')


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');build_demo()
