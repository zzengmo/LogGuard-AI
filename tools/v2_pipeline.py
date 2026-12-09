"""v2 전처리·학습·보정 실행기. 기본 동작은 상태 확인이며 학습은 명시적으로 실행한다."""
from pathlib import Path
import argparse
import base64
import collections
import copy
import hashlib
import json
import math
import os
import random
import sys
import time

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from full_extract import ROOT
from full_windows import parse_event_xml
from full_evaluate import classification_metrics,threshold_for_budget
from v2_input import canonical_event,byte_tokens,categorical_ids,window,INPUT_VERSION
from v2_model import LogGuardV2,torch,DEVICE

WORK=ROOT/'work/v2';OUT=ROOT/'outputs/v2'
ROLES={'train':0,'tune':1,'calibration':2,'test':3}
SOURCES={'dedale':0,'rulepilot':1}


def read(path):return json.loads(Path(path).read_text(encoding='utf-8'))


def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.partial')
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(path)


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as source:
        for block in iter(lambda:source.read(1024*1024),b''):h.update(block)
    return h.hexdigest()


def config():
    value=read(ROOT/'configs/v2.json')
    if value['event_sampling'] or value['training_row_cap'] is not None:raise ValueError('v2 원본 행 제한은 허용하지 않습니다.')
    if value['token_length']!=512 or value['sequence_length']!=5:raise ValueError('현재 v2 계약은 512바이트·과거 5개입니다. 변경 시 구현 버전도 변경하세요.')
    return value


def family(code):
    return 1 if str(code)=='1' else 2 if str(code) in {'4100','4103','4104','800'} else 0


def source_plan(cfg):
    prepared=read(ROOT/'work/full/prepared_manifest.json')
    plan=[]
    for item in prepared['parts']:
        hour=item['hour']
        role='train' if hour<'2025-01-09' else 'tune' if hour<'2025-01-10' else 'calibration' if hour<'2025-01-11' else 'test'
        path=ROOT/'work/full/raw'/(hour+'.parquet')
        if not path.exists():raise FileNotFoundError('DEDALE 원본 캐시가 필요합니다: '+str(path))
        plan.append({'name':'dedale_'+hour,'kind':'dedale','role':role,'group':'dedale_'+role,
                     'paths':[str(path.relative_to(ROOT))],'rows':item['rows']})
    gt=ROOT/'outputs/external/ground_truth_matches.csv'
    if not gt.exists():raise FileNotFoundError('외부 정답 연결이 필요합니다. prepare_external_test.py와 external_validate.py를 먼저 확인하세요.')
    base=ROOT/'work/external/rulepilot/Simulated-Atomic-Test-with-Ground-Truth/ttp_logs'
    for scenario,role in cfg['rulepilot_roles'].items():
        files=sorted((base/scenario).glob('*.xml64'))
        if not files:raise FileNotFoundError('외부 XML 읽기 캐시가 없습니다: '+scenario)
        plan.append({'name':'rulepilot_'+scenario,'kind':'rulepilot','role':role,
                     'group':'rulepilot_'+scenario,'paths':[str(p.relative_to(ROOT)) for p in files]})
    return plan


def run_signature(cfg):
    code={name:digest(ROOT/'tools'/name) for name in ['v2_input.py','v2_model.py','v2_pipeline.py']}
    value={'config':cfg,'input_version':INPUT_VERSION,'code_sha256':code,
           'dedale_prepared_manifest_sha256':digest(ROOT/'work/full/prepared_manifest.json'),
           'rulepilot_ground_truth_sha256':digest(ROOT/'outputs/external/ground_truth_matches.csv')}
    return hashlib.sha256(json.dumps(value,sort_keys=True).encode()).hexdigest(),value


def prepare_parts(cfg,signature,plan):
    folder=WORK/'canonical';folder.mkdir(parents=True,exist_ok=True)
    gt=pd.read_csv(ROOT/'outputs/external/ground_truth_matches.csv')
    positives=set(gt.loc[gt.status=='matched','matched_uid'])
    parts=[]
    for number,item in enumerate(plan):
        path=folder/(item['name']+'.parquet');audit=path.with_suffix('.json')
        originals=[ROOT/name for name in item['paths']]
        source_fingerprint=[(p.stat().st_size,p.stat().st_mtime_ns) for p in originals]
        key={'signature':signature,'source_fingerprint':source_fingerprint}
        if path.exists() and audit.exists():
            meta=read(audit)
            if json.dumps(meta['key'],sort_keys=True)!=json.dumps(key,sort_keys=True):raise RuntimeError('v2 캐시 입력이 바뀌었습니다: '+item['name'])
            parts.append(meta);continue
        if item['kind']=='dedale':
            raw=pd.read_parquet(originals[0]).to_dict('records')
            events=((canonical_event(row),int(row['label'])) for row in raw)
        else:
            def from_xml():
                for source in originals:
                    with source.open(encoding='ascii') as stream:
                        for line in stream:
                            event=canonical_event(parse_event_xml(base64.b64decode(line).decode('utf-8')))
                            yield event,int(event['uid'] in positives)
            events=from_xml()
        rows=[]
        for event,label in events:
            rows.append({'uid':event['uid'],'timestamp':event['timestamp'],'host':event['host'],
                'entity':event['entity'],'parent_entity':event['parent_entity'],
                'tokens':byte_tokens(event),'masked':byte_tokens(event,True),
                'hint_tokens':window('parent='+event['parent_text'],512) if event['parent_text'] else b'',
                'cats':categorical_ids(event,cfg['category_buckets']),'numeric':event['numeric'],
                'label':label,'family':family(event['event_code'])})
        columns=['uid','timestamp','host','entity','parent_entity','tokens','masked','hint_tokens','cats','numeric','label','family']
        frame=pd.DataFrame(rows,columns=columns)
        frame['timestamp']=pd.to_datetime(frame.timestamp,utc=True,format='mixed')
        before=len(frame)
        frame=frame.drop_duplicates('uid').sort_values(['timestamp','host','uid'],kind='stable').reset_index(drop=True)
        if item['kind']=='dedale' and len(frame)!=item['rows']:raise AssertionError('DEDALE 원본 행 수 변경')
        frame.to_parquet(path,index=False,compression='zstd')
        meta={**item,'path':str(path.relative_to(ROOT)),'rows':len(frame),'duplicates':before-len(frame),
              'hint_rows':int(frame.hint_tokens.str.len().gt(0).sum()),'key':key}
        save(audit,meta);parts.append(meta)
        save(OUT/'preparation_progress.json',{'parts_done':number+1,'parts_total':len(plan),'rows':sum(p['rows'] for p in parts)})
        print('v2 canonical',number+1,'/',len(plan),item['name'],'rows',len(frame),flush=True)
    return parts


def build_store(cfg,signature,parts):
    folder=WORK/'features';folder.mkdir(parents=True,exist_ok=True)
    manifest_path=folder/'manifest.json'
    if manifest_path.exists():
        saved=read(manifest_path)
        if saved['signature']!=signature:raise RuntimeError('v2 특징 버전이 다릅니다.')
        return saved
    n=sum(p['rows'] for p in parts);hints=sum(p['hint_rows'] for p in parts)
    specs={'tokens':('uint8',(n,512)),'masked':('uint8',(n,512)),
        'hint_tokens':('uint8',(max(hints,1),512)),'cats':('uint16',(n,4)),
        'numeric':('float32',(n,9)),'label':('int8',(n,)),'role':('uint8',(n,)),
        'source':('uint8',(n,)),'family':('uint8',(n,)),'timestamp':('int64',(n,)),
        'seq':('int64',(n,5)),'gaps':('float32',(n,5)),
        'parent':('int64',(n,)),'hint':('int64',(n,))}
    cp=folder/'checkpoint.pt'
    state=torch.load(cp,map_location='cpu',weights_only=True) if cp.exists() else None
    if state and state['signature']!=signature:raise RuntimeError('v2 재개 버전 불일치')
    mode='r+' if state else 'w+'
    arrays={name:np.lib.format.open_memmap(folder/(name+'.npy'),mode=mode,dtype=dtype,shape=shape) for name,(dtype,shape) in specs.items()}
    if state:
        offset=state['offset'];hint_ptr=state['hint_ptr'];spans=state['spans'];last_group=state['last_group']
        histories={key:collections.deque(value,maxlen=5) for key,value in state['histories'].items()}
        latest=state['latest'];relations=state['relations'];pending=state['pending'];pending_stamp=state['pending_stamp'];done=state['done']
    else:
        offset=hint_ptr=done=0;spans=[];last_group=None;histories={};latest={};relations={};pending=[];pending_stamp=None
    def commit():
        for index,host,entity,parent,hint,stamp in pending:
            histories.setdefault(host,collections.deque(maxlen=5)).append((index,stamp))
            if entity:
                latest[(host,entity)]=(index,stamp)
                if parent or hint>=0:relations[(host,entity)]=(parent,hint,stamp)
        pending.clear()
    for number,part in enumerate(parts):
        if number<done:continue
        frame=pd.read_parquet(ROOT/part['path']);lo=offset;hi=lo+len(frame)
        arrays['seq'][lo:hi]=-1;arrays['gaps'][lo:hi]=0;arrays['parent'][lo:hi]=-1;arrays['hint'][lo:hi]=-1
        if len(frame):
            arrays['tokens'][lo:hi]=np.stack([np.frombuffer(v,dtype=np.uint8) for v in frame.tokens])
            arrays['masked'][lo:hi]=np.stack([np.frombuffer(v,dtype=np.uint8) for v in frame.masked])
            arrays['cats'][lo:hi]=np.array(frame.cats.tolist(),np.uint16)
            arrays['numeric'][lo:hi]=np.array(frame.numeric.tolist(),np.float32)
        for name in ['label','family']:arrays[name][lo:hi]=frame[name].to_numpy()
        arrays['role'][lo:hi]=ROLES[part['role']];arrays['source'][lo:hi]=SOURCES[part['kind']]
        stamps=frame.timestamp.dt.as_unit('ns').astype('int64').to_numpy();arrays['timestamp'][lo:hi]=stamps
        if part['group']!=last_group:
            commit();histories={};latest={};relations={};pending_stamp=None;last_group=part['group']
        for local,(uid,host,entity,parent,own_hint) in enumerate(frame[['uid','host','entity','parent_entity','hint_tokens']].itertuples(index=False,name=None)):
            i=lo+local;stamp=int(stamps[local])
            if pending_stamp is not None and pending_stamp!=stamp:commit()
            pending_stamp=stamp;hint=-1
            if own_hint:
                hint=hint_ptr;arrays['hint_tokens'][hint_ptr]=np.frombuffer(own_hint,dtype=np.uint8);hint_ptr+=1
            relation=relations.get((host,entity)) if entity else None
            if relation:
                previous_parent,previous_hint,discovered=relation
                assert discovered<stamp
                if not parent:parent=previous_parent
                if hint<0:hint=previous_hint
            history=[(index,t) for index,t in histories.get(host,[]) if 0<stamp-t<=cfg['horizon_seconds']*1e9]
            if history:
                indices=[index for index,_ in history]
                arrays['seq'][i,-len(indices):]=indices
                arrays['gaps'][i,-len(indices):]=np.log1p([(stamp-t)/1e9 for _,t in history])/np.log1p(cfg['horizon_seconds'])
            candidate=latest.get((host,parent)) if parent else None
            if candidate and 0<stamp-candidate[1]<=cfg['horizon_seconds']*1e9:arrays['parent'][i]=candidate[0]
            arrays['hint'][i]=hint
            pending.append((i,host,entity,parent,hint,stamp))
        offset=hi
        spans.append({'name':part['name'],'start':lo,'stop':hi,'role':ROLES[part['role']],'source':SOURCES[part['kind']],'path':part['path']})
        if len(latest)>50000 and len(frame):latest={key:value for key,value in latest.items() if int(stamps[-1])-value[1]<=cfg['horizon_seconds']*1e9}
        if len(relations)>100000 and len(frame):relations={key:value for key,value in relations.items() if int(stamps[-1])-value[2]<=86400e9}
        for array in arrays.values():array.flush()
        torch.save({'signature':signature,'offset':offset,'hint_ptr':hint_ptr,'spans':spans,
            'last_group':last_group,'histories':{key:list(value) for key,value in histories.items()},
            'latest':latest,'relations':relations,'pending':pending,'pending_stamp':pending_stamp,'done':number+1},cp.with_suffix('.partial'))
        cp.with_suffix('.partial').replace(cp)
        save(OUT/'feature_progress.json',{'parts_done':number+1,'parts_total':len(parts),'rows':offset,'total_rows':n})
        print('v2 features',number+1,'/',len(parts),'rows',offset,'/',n,flush=True)
    assert offset==n and hint_ptr==hints
    result={'signature':signature,'rows':n,'hint_rows':hints,'parts':spans,'sampling':False,'row_cap':None,'input_version':INPUT_VERSION}
    save(manifest_path,result);return result


class V2Store:
    def __init__(self):
        folder=WORK/'features';self.manifest=read(folder/'manifest.json')
        self.a={path.stem:np.load(path,mmap_mode='r') for path in folder.glob('*.npy')}

    def close(self):
        for array in self.a.values():
            if getattr(array,'_mmap',None) is not None:array._mmap.close()
        self.a.clear()

    def __enter__(self):return self

    def __exit__(self,*args):self.close()

    def chunks(self,role,batch,shuffle=False,seed=42):
        spans=[]
        for part in self.manifest['parts']:
            if part['role']==role:
                spans.extend((start,min(start+batch,part['stop'])) for start in range(part['start'],part['stop'],batch))
        rng=np.random.default_rng(seed)
        if shuffle:rng.shuffle(spans)
        for start,stop in spans:
            ix=np.arange(start,stop);ix=ix[self.a['label'][ix]!=2]
            if shuffle:np.random.default_rng(seed+start).shuffle(ix)
            if len(ix):yield ix

    def batch(self,indices,cfg,augment=False,seed=42):
        a=self.a;ix=np.asarray(indices,dtype=np.int64)
        refs=np.c_[ix,a['seq'][ix],a['parent'][ix]]
        valid=refs>=0;unique=np.unique(refs[valid])
        local=np.full(refs.shape,-1,np.int64);local[valid]=np.searchsorted(unique,refs[valid])
        tokens=np.array(a['tokens'][unique],copy=True)
        if augment:
            drop=np.random.default_rng(seed).random(len(unique))<cfg['process_identity_dropout']
            tokens[drop]=a['masked'][unique[drop]]
        cats=np.array(a['cats'][unique],dtype=np.int64);numeric=np.array(a['numeric'][unique],dtype=np.float32)
        hints=a['hint'][ix];fallback=(refs[:,-1]<0)&(hints>=0)
        if fallback.any():
            unique_hints=np.unique(hints[fallback]);local[fallback,-1]=len(unique)+np.searchsorted(unique_hints,hints[fallback])
            tokens=np.r_[tokens,a['hint_tokens'][unique_hints]]
            cats=np.r_[cats,np.zeros((len(unique_hints),4),np.int64)]
            numeric=np.r_[numeric,np.zeros((len(unique_hints),9),np.float32)]
        return (tokens,cats,numeric,local,np.array(a['gaps'][ix],dtype=np.float32))


def group_weights(store,cfg):
    """행을 버리거나 복제하지 않고 train의 source/행위군 빈도로만 손실을 보정한다."""
    a=store.a;train=(a['role']==0)&(a['label']!=2)
    source_counts={s:int(np.sum(train&(a['source']==s))) for s in [0,1]}
    total=sum(source_counts.values())
    source_weight={s:min(cfg['source_weight_cap'],total/(2*max(source_counts[s],1))) for s in [0,1]}
    groups={};positive=int(np.sum(train&(a['label']==1)))
    for source in [0,1]:
        for f in [0,1,2]:
            count=int(np.sum(train&(a['label']==1)&(a['source']==source)&(a['family']==f)))
            if count:groups[(source,f)]=count
    weights={key:min(cfg['positive_group_weight_cap'],positive/(len(groups)*count)) for key,count in groups.items()}
    negative_weight=sum(int(np.sum(train&(a['source']==s)&(a['label']==0)))*source_weight[s]*cfg['background_confidence'][name] for name,s in SOURCES.items())
    positive_weight=sum(count*source_weight[s]*weights[(s,f)] for (s,f),count in groups.items())
    class_weight=min(cfg['positive_class_weight_cap'],negative_weight/max(positive_weight,1))
    return {'source':source_weight,'positive_groups':weights,'class_weight':class_weight,
            'original_training_rows':total,'source_counts':source_counts,'positive_counts':groups}


def loss_weights(store,ix,weights,cfg):
    labels=store.a['label'][ix];sources=store.a['source'][ix];families=store.a['family'][ix]
    result=np.ones(len(ix),np.float32)
    for name,source in SOURCES.items():
        mask=sources==source;result[mask]*=weights['source'][source]
        result[mask&(labels==0)]*=cfg['background_confidence'][name]
    for (source,f),value in weights['positive_groups'].items():result[(labels==1)&(sources==source)&(families==f)]*=value
    result[labels==1]*=weights['class_weight']
    return result


def predict(model,store,role,cfg):
    indices=[];scores=[];model.eval()
    with torch.inference_mode():
        for ix in store.chunks(role,cfg['batch_size']):
            data=[torch.from_numpy(value).to(DEVICE) for value in store.batch(ix,cfg)]
            scores.append(model(*data).cpu().numpy().astype(np.float64));indices.append(ix)
    return np.concatenate(indices),np.concatenate(scores)


def tune_quality(store,indices,scores):
    values=[]
    for source in [0,1]:
        mask=store.a['source'][indices]==source;labels=store.a['label'][indices[mask]]
        if (labels==1).any() and (labels==0).any():values.append(float(average_precision_score(labels,scores[mask])))
    return float(np.mean(values)) if values else 0.


def fit_model(store,name,cfg,signature):
    """오직 --run-training 경로에서 호출한다. 준비·테스트 경로는 호출하지 않는다."""
    folder=OUT/'models';folder.mkdir(parents=True,exist_ok=True)
    dest=folder/(name+'.pt');checkpoint=folder/(name+'.checkpoint.pt')
    if dest.exists():
        saved=torch.load(dest,map_location='cpu',weights_only=True)
        if saved['signature']!=signature:raise RuntimeError('기존 v2 모델 버전이 다릅니다.')
        print('Reusing v2 model',name,flush=True);return
    random.seed(cfg['seed']);np.random.seed(cfg['seed']);torch.manual_seed(cfg['seed'])
    if DEVICE.type=='cuda':torch.cuda.manual_seed_all(cfg['seed'])
    model=LogGuardV2(name=='nlp_context',cfg['category_buckets'],cfg['history_dropout'],cfg['parent_dropout']).to(DEVICE)
    optimizer=torch.optim.AdamW(model.parameters(),lr=cfg['learning_rate'],weight_decay=cfg['weight_decay'])
    history=[];best_ap=-1.;best_state=None;start_epoch=1;next_step=0;seen=0;total_loss=0.
    if checkpoint.exists():
        cp=torch.load(checkpoint,map_location='cpu',weights_only=True)
        if cp['signature']!=signature:raise RuntimeError('학습 재개 버전이 다릅니다.')
        model.load_state_dict(cp['model']);optimizer.load_state_dict(cp['optimizer'])
        history=cp['history'];best_ap=cp['best_ap'];best_state=cp['best_state'];start_epoch=cp['epoch'];next_step=cp['next_step'];seen=cp['seen'];total_loss=cp['total_loss']
        torch.random.set_rng_state(cp['torch_rng'])
        if DEVICE.type=='cuda' and cp.get('cuda_rng') is not None:torch.cuda.set_rng_state_all(cp['cuda_rng'])
    weights=group_weights(store,cfg)
    save(OUT/'training_weights.json',{'source':weights['source'],'positive_groups':{str(k):v for k,v in weights['positive_groups'].items()},
        'class_weight':weights['class_weight'],'original_training_rows':weights['original_training_rows'],
        'positive_counts':{str(k):v for k,v in weights['positive_counts'].items()},'sampling':False})
    def checkpoint_save(epoch,step):
        state={'signature':signature,'model':model.state_dict(),'optimizer':optimizer.state_dict(),
            'history':history,'best_ap':best_ap,'best_state':best_state,'epoch':epoch,'next_step':step,
            'seen':seen,'total_loss':total_loss,'torch_rng':torch.random.get_rng_state(),
            'cuda_rng':torch.cuda.get_rng_state_all() if DEVICE.type=='cuda' else None}
        torch.save(state,checkpoint.with_suffix('.partial'));checkpoint.with_suffix('.partial').replace(checkpoint)
    for epoch in range(start_epoch,cfg['epochs']+1):
        model.train();started=time.monotonic()
        if epoch!=start_epoch:seen=0;total_loss=0.;next_step=0
        for step,ix in enumerate(store.chunks(0,cfg['batch_size'],True,cfg['seed']+epoch)):
            if step<next_step:continue
            data=[torch.from_numpy(value).to(DEVICE) for value in store.batch(ix,cfg,True,cfg['seed']+epoch*1000000+step)]
            labels=torch.from_numpy((store.a['label'][ix]==1).astype(np.float32)).to(DEVICE)
            weight=torch.from_numpy(loss_weights(store,ix,weights,cfg)).to(DEVICE)
            optimizer.zero_grad(set_to_none=True)
            losses=torch.nn.functional.binary_cross_entropy_with_logits(model(*data),labels,reduction='none')
            loss=(losses*weight).mean();loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),cfg['gradient_clip']);optimizer.step()
            seen+=len(ix);total_loss+=float(loss.detach())*len(ix)
            if (step+1)%cfg['checkpoint_every_batches']==0:
                checkpoint_save(epoch,step+1)
                save(OUT/'training_progress.json',{'model':name,'epoch':epoch,'epochs':cfg['epochs'],
                    'original_rows':seen,'total_original_rows':weights['original_training_rows'],'next_batch':step+1})
                print('v2',name,'epoch',epoch,'rows',seen,'/',weights['original_training_rows'],flush=True)
        assert seen==weights['original_training_rows']
        indices,scores=predict(model,store,1,cfg);quality=tune_quality(store,indices,scores)
        history.append({'epoch':epoch,'original_training_rows':seen,'loss':total_loss/seen,
                        'macro_source_tune_AP':quality,'seconds':time.monotonic()-started})
        if quality>best_ap:best_ap=quality;best_state={k:v.detach().cpu().clone() for k,v in model.state_dict().items()}
        save(folder/(name+'_audit.json'),{'signature':signature,'model':name,'history':history,'device':str(DEVICE),'test_used_for_selection':False})
        seen=0;total_loss=0.;next_step=0;checkpoint_save(epoch+1,0)
    torch.save({'signature':signature,'state_dict':best_state,'config':cfg,'use_text':name=='nlp_context',
                'input_version':INPUT_VERSION,'best_macro_source_tune_AP':best_ap},dest)


def calibrate(scores,labels,families,sources,budgets):
    """분포별 배경 보정만 사용. 각 행위군에서 출처별 임계값의 최대값으로 보수적으로 결합."""
    output={}
    for f in [0,1,2]:
        output[str(f)]={}
        for budget in budgets:
            values=[];support={}
            for source in [0,1]:
                mask=(labels==0)&(families==f)&(sources==source)
                if mask.any():
                    values.append(threshold_for_budget(scores[mask],budget));support[str(source)]=int(mask.sum())
            if not values:raise RuntimeError('행위군별 보정 배경이 부족합니다: '+str(f))
            threshold=max(values)
            output[str(f)][f'{budget:g}']={'threshold':threshold,'background_support':support,
                'low_support':any(int(math.floor(budget*n))<5 for n in support.values())}
    return output


def evaluate_models(store,cfg,signature):
    rows=[];model_hashes={};calibrations={}
    folder=OUT/'models'
    for name in cfg['models']:
        path=folder/(name+'.pt');cp=torch.load(path,map_location='cpu',weights_only=True)
        assert cp['signature']==signature
        model=LogGuardV2(cp['use_text'],cfg['category_buckets'],cfg['history_dropout'],cfg['parent_dropout']).to(DEVICE)
        model.load_state_dict(cp['state_dict']);model.eval();model_hashes[name]=digest(path)
        cal_ix,cal_scores=predict(model,store,2,cfg)
        calibration=calibrate(cal_scores,store.a['label'][cal_ix],store.a['family'][cal_ix],store.a['source'][cal_ix],cfg['fpr_budgets'])
        calibrations[name]=calibration
        # 항상 test 점수 계산 이전에 calibration 정책을 저장한다.
        save(folder/(name+'_calibration.json'),{'fit_split':'calibration background only','families':calibration,'input_version':INPUT_VERSION})
        for role in [1,2,3]:
            ix,scores=(cal_ix,cal_scores) if role==2 else predict(model,store,role,cfg)
            for source in np.unique(store.a['source'][ix]):
                mask=store.a['source'][ix]==source;y=store.a['label'][ix[mask]]
                fam=store.a['family'][ix[mask]];values=scores[mask]
                for budget in cfg['fpr_budgets']:
                    thresholds=np.array([calibration[str(int(f))][f'{budget:g}']['threshold'] for f in fam])
                    # classification_metrics accepts a scalar threshold: subtract each frozen family threshold.
                    metric=classification_metrics(y,values-thresholds,0.,budget)
                    rows.append({'model':name,'role':next(k for k,v in ROLES.items() if v==role),
                        'source':next(k for k,v in SOURCES.items() if v==source),'budget':budget,**metric})
        del model
    pd.DataFrame(rows).to_csv(OUT/'metrics.csv',index=False,encoding='utf-8-sig')
    bundle={'signature':signature,'input_version':INPUT_VERSION,'config':cfg,'model_sha256':model_hashes,
        'calibrations':calibrations,'primary_model':cfg['default_model'],'default_budget':cfg['default_budget'],
        'rulepilot_is_development_data':True,'new_blind_test_completed':False,'auto_deployed':False}
    save(OUT/'deployment.json',bundle)
    save(OUT/'training_complete.json',{'state':'trained_and_development_evaluated','signature':signature,
        'new_blind_test_completed':False,'models':model_hashes,'auto_deployed':False})


def status():
    cfg=config()
    completed=(OUT/'training_complete.json').exists()
    try:
        plan=source_plan(cfg);inputs={'ready':True,'parts':len(plan),
            'dedale_hours':sum(p['kind']=='dedale' for p in plan),
            'rulepilot_scenarios':sum(p['kind']=='rulepilot' for p in plan)}
    except (FileNotFoundError,ValueError) as exc:inputs={'ready':False,'reason':str(exc)}
    state={'state':'trained_development_only' if completed else 'requires_user_training','training_started_by_agent':False,
        'config':'configs/v2.json','run_command':'powershell -NoProfile -ExecutionPolicy Bypass -File .\\train_v2.ps1 -Run',
        'legacy_models_preserved':True,'new_blind_test_supplied':False,'inputs':inputs,
        'stages':{name:(OUT/name).exists() for name in ['preparation_progress.json','feature_progress.json','training_progress.json','training_complete.json']}}
    print(json.dumps(state,ensure_ascii=False,indent=2),flush=True);return state


def run_training():
    cfg=config();plan=source_plan(cfg);signature,protocol=run_signature(cfg)
    WORK.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    previous=OUT/'training_protocol.json'
    if previous.exists() and read(previous)!=protocol:raise RuntimeError('v2 설정·코드가 변경됐습니다. 기존 v2 결과를 보존하고 새 버전을 사용하세요.')
    save(previous,protocol)
    readiness=read(OUT/'readiness.json') if (OUT/'readiness.json').exists() else {}
    readiness.update(state='started_by_user',training_started_by_user=True,training_started_by_agent=False)
    save(OUT/'readiness.json',readiness)
    parts=prepare_parts(cfg,signature,plan);build_store(cfg,signature,parts)
    store=V2Store()
    for name in cfg['models']:fit_model(store,name,cfg,signature)
    evaluate_models(store,cfg,signature)
    readiness.update(state='trained_development_evaluated',performance_improvement_verified=False,
                     next_action='Review metrics.csv and evaluate on new independent labelled data before deployment')
    save(OUT/'readiness.json',readiness)


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-training',action='store_true',help='새로운 전처리와 실제 학습을 시작한다. 사용자 직접 실행용.')
    args=parser.parse_args()
    run_training() if args.run_training else status()
