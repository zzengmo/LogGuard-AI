"""사용자가 v2 학습을 완료한 뒤 사용하는 공통 입력·인과 문맥 추론기."""
from pathlib import Path
import argparse
import collections
import hashlib
import json
import sys
import numpy as np
import pandas as pd
from full_extract import ROOT
from v2_input import canonical_event,byte_tokens,categorical_ids,window,INPUT_VERSION
from v2_model import LogGuardV2,torch,DEVICE


class V2Detector:
    def __init__(self,budget=.0001,model_name='nlp_context',folder=None):
        self.folder=Path(folder or ROOT/'outputs/v2')
        if not (self.folder/'deployment.json').exists():
            raise FileNotFoundError('v2 학습 전입니다. train_v2.ps1 -Run을 사용자가 직접 실행해야 합니다.')
        self.bundle=json.loads((self.folder/'deployment.json').read_text(encoding='utf-8'))
        if self.bundle['input_version']!=INPUT_VERSION:raise ValueError('v2 입력 버전 불일치')
        self.cfg=self.bundle['config'];self.mode=model_name;self.key=f'{budget:g}'
        if model_name not in self.bundle['model_sha256']:raise ValueError('지원하지 않는 v2 모델')
        path=self.folder/'models'/(model_name+'.pt')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=self.bundle['model_sha256'][model_name]:raise ValueError('v2 모델 SHA-256 불일치')
        protocol=json.loads((self.folder/'training_protocol.json').read_text(encoding='utf-8'))
        for name in ['v2_input.py','v2_model.py']:
            if hashlib.sha256((ROOT/'tools'/name).read_bytes()).hexdigest()!=protocol['code_sha256'][name]:
                raise ValueError('학습 시점과 v2 입력/모델 코드가 다릅니다: '+name)
        cp=torch.load(path,map_location='cpu',weights_only=True)
        self.model=LogGuardV2(cp['use_text'],self.cfg['category_buckets'],self.cfg['history_dropout'],self.cfg['parent_dropout']).to(DEVICE)
        self.model.load_state_dict(cp['state_dict']);self.model.eval()
        self.thresholds=self.bundle['calibrations'][model_name]
        self.histories=collections.defaultdict(lambda:collections.deque(maxlen=5))
        self.latest={};self.relations={};self.pending=[];self.pending_stamp=None;self.last_timestamp=None

    def _commit(self):
        for record,feature,stamp,hint in sorted(self.pending,key=lambda r:(r[0]['host'],r[0]['uid'])):
            host=record['host'];entity=record['entity'];parent=record['parent_entity']
            self.histories[host].append((feature,stamp))
            if entity:
                self.latest[(host,entity)]=(feature,stamp)
                if parent or hint is not None:self.relations[(host,entity)]=(parent,hint,stamp)
        self.pending.clear()

    def score_events(self,events):
        from v2_pipeline import family
        records=[canonical_event(event) for event in events]
        if not records:return pd.DataFrame()
        unique={row['uid']:row for row in records}
        records=sorted(unique.values(),key=lambda row:(pd.Timestamp(row['timestamp']),row['host'],row['uid']))
        times=pd.to_datetime([row['timestamp'] for row in records],utc=True,format='mixed').as_unit('ns')
        if self.last_timestamp is not None and times.min()<self.last_timestamp:raise ValueError('v2 입력 시각이 역전됐습니다.')
        nodes=[];node_lookup={};refs=np.full((len(records),7),-1,np.int64);gaps=np.zeros((len(records),5),np.float32)
        def add(key,feature):
            if key not in node_lookup:node_lookup[key]=len(nodes);nodes.append(feature)
            return node_lookup[key]
        outputs=[]
        for i,(row,time_value) in enumerate(zip(records,times)):
            stamp=int(time_value.value)
            if self.pending_stamp is not None and stamp!=self.pending_stamp:self._commit()
            self.pending_stamp=stamp
            feature=(np.frombuffer(byte_tokens(row),dtype=np.uint8).copy(),np.array(categorical_ids(row,self.cfg['category_buckets']),np.int64),np.array(row['numeric'],np.float32),row['uid'])
            refs[i,0]=add('event:'+row['uid'],feature)
            history=[(value,t) for value,t in self.histories[row['host']] if 0<stamp-t<=self.cfg['horizon_seconds']*1e9]
            for k,(value,t) in enumerate(history):
                slot=5-len(history)+k
                refs[i,1+slot]=add('event:'+value[3],value)
                gaps[i,slot]=np.log1p((stamp-t)/1e9)/np.log1p(self.cfg['horizon_seconds'])
            hint=window('parent='+row['parent_text'],512) if row['parent_text'] else None
            relation=self.relations.get((row['host'],row['entity'])) if row['entity'] else None
            if relation:
                parent,known_hint,discovered=relation
                assert discovered<stamp
                if not row['parent_entity']:row['parent_entity']=parent
                if hint is None:hint=known_hint
            candidate=self.latest.get((row['host'],row['parent_entity'])) if row['parent_entity'] else None
            if candidate and 0<stamp-candidate[1]<=self.cfg['horizon_seconds']*1e9:
                refs[i,6]=add('event:'+candidate[0][3],candidate[0])
            elif hint is not None:
                key='hint:'+hashlib.sha256(hint).hexdigest()
                hint_feature=(np.frombuffer(hint,dtype=np.uint8).copy(),np.zeros(4,np.int64),np.zeros(9,np.float32),key)
                refs[i,6]=add(key,hint_feature)
            self.pending.append((row,feature,stamp,hint))
            bucket=family(row['event_code']);threshold=self.thresholds[str(bucket)][self.key]
            outputs.append({'uid':row['uid'],'timestamp':str(time_value),'host':row['host'],
                'process_name':row['process_name'],'text':'command='+row['command']+'\nscript='+row['script']+'\n'+row['details'],
                'past_event_count':len(history),'parent_context_available':bool(refs[i,6]>=0),
                'threshold':threshold['threshold'],'calibration_low_support':threshold['low_support'],
                'command_available':bool(row['numeric'][0]),'script_available':bool(row['numeric'][1]),
                'limited_observation':not any(row['numeric'][:3]),'model_version':'v2','mode':self.mode,
                'FPR_calibration_budget':float(self.key)})
        data=[np.stack([node[j] for node in nodes]) for j in [0,1,2]]+[refs,gaps]
        device=next(self.model.parameters()).device
        with torch.inference_mode():risk=self.model(*[torch.from_numpy(value).to(device) for value in data]).cpu().numpy().astype(float)
        result=pd.DataFrame(outputs);result['risk_score']=risk;result['alert']=risk>=result.threshold.to_numpy()
        self.last_timestamp=times.max()
        if len(self.latest)>50000:self.latest={k:v for k,v in self.latest.items() if int(times[-1].value)-v[1]<=self.cfg['horizon_seconds']*1e9}
        if len(self.relations)>100000:self.relations={k:v for k,v in self.relations.items() if int(times[-1].value)-v[2]<=86400e9}
        return result


def predict_file(input_path,output_path,mode='nlp_context',budget=.0001):
    source=Path(input_path);target=Path(output_path)
    if source.resolve()==target.resolve():raise ValueError('입력 원본과 출력 경로를 구분하세요.')
    detector=V2Detector(budget,mode);target.parent.mkdir(parents=True,exist_ok=True)
    temporary=target.with_suffix(target.suffix+'.partial');seen=scored=alerts=0;pending=[]
    with source.open(encoding='utf-8') as stream,temporary.open('w',encoding='utf-8') as output:
        def emit(events):
            nonlocal scored,alerts
            rows=detector.score_events(events);scored+=len(rows);alerts+=int(rows.alert.sum())
            for row in rows.to_dict('records'):
                row['text']=row['text'][:1500]
                output.write(json.dumps(row,ensure_ascii=False)+'\n')
        for line in stream:
            if not line.strip():continue
            pending.append(json.loads(line));seen+=1
            if len(pending)>=128:emit(pending);pending=[]
        if pending:emit(pending)
    temporary.replace(target)
    return {'input_rows':seen,'scored_rows':scored,'alerts':alerts,'output':str(target)}


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True);parser.add_argument('--output',required=True)
    parser.add_argument('--mode',choices=['nlp_context','no_text_context'],default='nlp_context')
    parser.add_argument('--budget',type=float,choices=[.01,.001,.0001],default=.0001)
    args=parser.parse_args();print(json.dumps(predict_file(args.input,args.output,args.mode,args.budget),ensure_ascii=False,indent=2))
