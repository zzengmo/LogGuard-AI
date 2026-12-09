"""정답 없이 모든 입력 이벤트를 점수화하는 저장 모델 기반 보완 경보 추론기."""
from pathlib import Path
import argparse, collections, hashlib, json, sys
import joblib
import numpy as np
import pandas as pd
from full_extract import ROOT,OUT,flatten
from full_prepare import TEXT_DIM,normalize_full_text
from full_features import hashed_tfidf,encode_structure,sparse_structure
from full_train import FullContextNet,DEVICE
import torch

class FullLogGuardDetector:
    """모든 입력을 처리한다. 분류 정답을 받지 않고 명령 실행·삭제·차단도 하지 않는다."""
    def __init__(self,model_dir=None,budget=.01,mode='complement_union',policy_path=None):
        self.model_dir=Path(model_dir or OUT/'models')
        self.bundle=joblib.load(self.model_dir/'deployment_bundle.joblib'); self.prep=self.bundle['preprocessing']
        self.baseline_name=self.bundle['baseline_name']; self.mode=mode; self.key=f'{budget:g}'
        if mode not in {'complement_union','deep_full','structured_baseline','context_only','consensus'}: raise ValueError('지원하지 않는 추론 모드')
        self.policy=None
        if mode=='consensus':
            policy_file=Path(policy_path or ROOT/'outputs/release/operational_policy.json')
            self.policy=json.loads(policy_file.read_text(encoding='utf-8'))
            for name,expected in self.policy['model_sha256'].items():
                actual=hashlib.sha256((self.model_dir/(name+'_seed42.pt')).read_bytes()).hexdigest()
                if actual!=expected: raise ValueError('모델이 보정 정책과 다릅니다. 운영 정책을 새 버전으로 보정하세요.')
            self.threshold=float(self.policy['thresholds'][self.key])
        else:
            threshold_name=self.baseline_name if mode=='structured_baseline' else 'deep_struct_context' if mode=='context_only' else mode
            self.threshold=float(self.bundle['thresholds'][threshold_name][self.key])
        self.neural={}
        names={'deep_full',self.baseline_name}
        if mode in {'context_only','consensus'}: names.add('deep_struct_context')
        for name in names:
            if not name.startswith('deep_'): continue
            cp=torch.load(self.model_dir/(name+'_seed42.pt'),map_location='cpu',weights_only=True)
            model=FullContextNet(cp['input_dim'],cp['text_dim'],**cp['config']).to(DEVICE); model.load_state_dict(cp['state_dict']); model.eval()
            self.neural[name]=model
        self.histories=collections.defaultdict(lambda:collections.deque(maxlen=5))
        self.latest={}; self.relations={}; self.pending=[]; self.pending_stamp=None
        self.last_timestamp=None

    def _commit(self):
        # 동일 시각의 이벤트를 다른 호출로 나눠 넣어도 GUID 순으로 동일하게 연결한다.
        for uid,host,entity,parent_entity,hint,stamp,feature in sorted(self.pending,key=lambda r:(r[1],r[0])):
            self.histories[host].append((feature,stamp))
            if entity:
                self.latest[(host,entity)]=(feature,stamp)
                if parent_entity or hint is not None: self.relations[(host,entity)]=(parent_entity,hint,stamp)
        self.pending.clear()

    def score_events(self,events):
        empty={'class1':set(),'class12':set()}
        rows=[flatten(event,empty) for event in events]
        if not rows: return pd.DataFrame()
        frame=pd.DataFrame(rows)
        frame['text']=[normalize_full_text(c[:1800]+'\n'+m[:2200]) for c,m in zip(frame.command,frame.message)]
        frame['parent_text']=[normalize_full_text(n+' '+c[:2200]) for n,c in zip(frame.parent_name,frame.parent_command)]
        return self.score_prepared(frame.drop(columns=['label','message','command','parent_command']))

    def score_prepared(self,prepared):
        frame=prepared.copy().drop(columns=['label','red_team'],errors='ignore')
        if frame.empty: return pd.DataFrame()
        frame['timestamp']=pd.to_datetime(frame.timestamp,utc=True).dt.as_unit('ns')
        frame=frame.drop_duplicates('uid').sort_values(['timestamp','host','uid'],kind='stable').reset_index(drop=True)
        if self.last_timestamp is not None and frame.timestamp.min()<self.last_timestamp:
            raise ValueError('시간이 역전된 이벤트입니다. 시각 순으로 정렬하거나 새 추론기를 만드세요.')
        tx=hashed_tfidf(frame.text,self.prep['idf'])
        projection=self.prep['projector'].transform(tx).astype(np.float16).astype(np.float32)
        text=np.clip((projection-self.prep['text_mean'])/self.prep['text_scale'],-8,8)
        codes,numeric=encode_structure(frame,self.prep['category_maps'])
        numeric=numeric.astype(np.float16).astype(np.float32)
        sx=sparse_structure(codes,numeric,self.prep['struct_dim'])
        current=np.c_[text,sx.toarray()].astype(np.float32); dim=current.shape[1]
        hint_vectors={}
        present=frame.parent_text.str.len().to_numpy()>0
        if present.any():
            ids=np.flatnonzero(present)
            projected=self.prep['projector'].transform(hashed_tfidf(frame.parent_text.iloc[ids],self.prep['idf'])).astype(np.float16).astype(np.float32)
            projected=np.clip((projected-self.prep['text_mean'])/self.prep['text_scale'],-8,8)
            hint_vectors={int(i):v for i,v in zip(ids,projected)}
        history=np.zeros((len(frame),5,dim),np.float32); history_mask=np.zeros((len(frame),5),np.float32)
        gaps=np.zeros((len(frame),5),np.float32); parent=np.zeros_like(current); parent_mask=np.zeros(len(frame),np.float32)
        stamps=frame.timestamp.astype('int64').to_numpy()
        for i,row in enumerate(frame[['uid','host','entity','parent_entity']].itertuples(index=False,name=None)):
            uid,host,entity,parent_entity=row; stamp=int(stamps[i])
            if self.pending_stamp is not None and self.pending_stamp!=stamp: self._commit()
            self.pending_stamp=stamp
            valid=[(value,t) for value,t in self.histories[host] if 0<stamp-t<=600_000_000_000]
            if valid:
                history[i,-len(valid):]=np.stack([v for v,_ in valid])
                history_mask[i,-len(valid):]=1
                # 캐시 배열의 float16 시간 간격 정밀도와 일치시킨다.
                gaps[i,-len(valid):]=(np.log1p([(stamp-t)/1e9 for _,t in valid])/np.log1p(600)).astype(np.float16).astype(np.float32)
            hint=hint_vectors.get(i); relation=self.relations.get((host,entity)) if entity else None
            if relation is not None:
                known_parent,known_hint,discovered=relation; assert discovered<stamp
                if not parent_entity: parent_entity=known_parent
                if hint is None: hint=known_hint
            candidate=self.latest.get((host,parent_entity)) if parent_entity else None
            if candidate is not None and 0<stamp-candidate[1]<=600_000_000_000:
                parent[i]=candidate[0]; parent_mask[i]=1
            elif hint is not None:
                parent[i,:TEXT_DIM]=hint; parent_mask[i]=1
            self.pending.append((uid,host,entity,parent_entity,hint,stamp,current[i].copy()))
        data=[torch.from_numpy(x).to(DEVICE) for x in [current,history,parent,parent_mask,gaps,history_mask]]
        values={}
        with torch.inference_mode():
            for name,model in self.neural.items(): values[name]=model(*data).cpu().numpy().astype(np.float64)
        if not self.baseline_name.startswith('deep_'):
            values[self.baseline_name]=self.bundle['linear_models'][self.baseline_name].decision_function(sx).astype(np.float64)
        if self.mode=='consensus':
            normalized=[]
            for name in self.policy['components']:
                center,scale=self.policy['normalization'][name]
                normalized.append((values[name]-center)/scale)
            risk=np.minimum.reduce(normalized)
        elif self.mode=='context_only': risk=values['deep_struct_context']
        elif self.mode=='deep_full': risk=values['deep_full']
        elif self.mode=='structured_baseline': risk=values[self.baseline_name]
        else:
            normalized=[]
            for name in [self.baseline_name,'deep_full']:
                center,scale=self.bundle['union_normalization'][name]
                normalized.append((values[name]-center)/scale)
            risk=np.maximum(*normalized)
        out=frame[['uid','timestamp','host','process_name','text']].copy()
        out['risk_score']=risk; out['threshold']=self.threshold; out['alert']=risk>=self.threshold
        out['mode']=self.mode; out['FPR_calibration_budget']=float(self.key)
        out['deep_score']=values['deep_full']; out['baseline_score']=values[self.baseline_name]
        if 'deep_struct_context' in values: out['context_score']=values['deep_struct_context']
        out['past_event_count']=history_mask.sum(1).astype(int); out['parent_context_available']=parent_mask.astype(bool)
        self.last_timestamp=frame.timestamp.max()
        if len(self.latest)>50000: self.latest={k:v for k,v in self.latest.items() if int(stamps[-1])-v[1]<=600_000_000_000}
        if len(self.relations)>100000: self.relations={k:v for k,v in self.relations.items() if int(stamps[-1])-v[2]<=86_400_000_000_000}
        return out

def predict_jsonl(input_path,output_path,budget=.01,alerts_only=False,batch_size=1024,mode='complement_union',policy_path=None):
    detector=FullLogGuardDetector(budget=budget,mode=mode,policy_path=policy_path); seen=scored=alerts=0; pending=[]
    input_path=Path(input_path); output_path=Path(output_path); output_path.parent.mkdir(parents=True,exist_ok=True)
    temporary=output_path.with_suffix(output_path.suffix+'.partial')
    with input_path.open('r',encoding='utf-8') as source, temporary.open('w',encoding='utf-8') as dest:
        def emit(events):
            nonlocal scored,alerts
            results=detector.score_events(events); scored+=len(results); alerts+=int(results.alert.sum())
            for row in results.to_dict('records'):
                if alerts_only and not row['alert']: continue
                row['timestamp']=str(row['timestamp']); row['text']=row['text'][:1000]
                row['notice']='관측 로그에 대한 연구 모델의 위험 점수이며, 감염 확정이나 감염 확률을 뜻하지 않습니다.'
                dest.write(json.dumps(row,ensure_ascii=False,default=lambda v:v.item() if isinstance(v,np.generic) else str(v))+'\n')
        for line in source:
            if not line.strip(): continue
            pending.append(json.loads(line)); seen+=1
            if len(pending)>=batch_size: emit(pending); pending=[]
        if pending: emit(pending)
    temporary.replace(output_path)
    return {'input_rows':seen,'scored_rows':scored,'alert_rows':alerts,'event_sampling':False,'output':str(output_path)}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description='Winlogbeat JSONL의 모든 이벤트를 보완 경보 모델로 점수화')
    parser.add_argument('--input',required=True); parser.add_argument('--output',required=True)
    parser.add_argument('--budget',type=float,default=.01,choices=[.01,.001,.0001]); parser.add_argument('--alerts-only',action='store_true')
    parser.add_argument('--mode',default='complement_union',choices=['complement_union','deep_full','structured_baseline','context_only','consensus'])
    parser.add_argument('--policy')
    args=parser.parse_args(); print(json.dumps(predict_jsonl(args.input,args.output,args.budget,args.alerts_only,mode=args.mode,policy_path=args.policy),ensure_ascii=False,indent=2))
