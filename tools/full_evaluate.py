"""전수 테스트, 동일 보정 오탐 예산, 오류 사례와 불확실성을 계산한다."""
from pathlib import Path
import bisect, gc, hashlib, json, math, sys, time
import joblib
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from sklearn.metrics import average_precision_score,roc_auc_score,roc_curve,precision_recall_curve,auc
from full_features import ROOT,FULL,OUT,FEATURES,NORM,FullFeatureStore
from full_train import MODELS,FullContextNet,DEEP_CONFIGS,linear_predict,neural_predict,split_labels,DEVICE
import torch
from full_prepare import FPR_BUDGETS,TARGET_FPR,SEED,SPLIT_NAMES

SCORES=OUT/'scores'; SCORES.mkdir(parents=True,exist_ok=True)
EVALUATION_VERSION='full-evaluation-v1'

def threshold_for_budget(normal_scores,budget=.01):
    normal=np.sort(np.asarray(normal_scores,dtype=np.float64))
    assert len(normal)>0 and np.isfinite(normal).all()
    allowed=int(np.floor(budget*len(normal)))
    return float(np.nextafter(normal[len(normal)-allowed-1],np.inf))

def wilson(success,total,z=1.96):
    if total==0: return [None,None]
    p=success/total; den=1+z*z/total
    mid=(p+z*z/(2*total))/den
    half=z*np.sqrt(p*(1-p)/total+z*z/(4*total*total))/den
    return [float(max(0,mid-half)),float(min(1,mid+half))]

def ranking_metrics(y,values):
    y=np.asarray(y); values=np.asarray(values,dtype=np.float64)
    if len(np.unique(y))<2: return {'AP':None,'ROC_AUC':None,'recall_at_budget':{f'{b:g}':None for b in FPR_BUDGETS}}
    fpr,tpr,_=roc_curve(y,values)
    return {'AP':float(average_precision_score(y,values)),'ROC_AUC':float(auc(fpr,tpr)),
            'recall_at_budget':{f'{b:g}':float(np.max(tpr[fpr<=b])) for b in FPR_BUDGETS}}

def classification_metrics(y,values,threshold,budget=.01,ranking=None):
    y=np.asarray(y,dtype=np.int8); values=np.asarray(values,dtype=np.float64)
    pred=values>=float(threshold); positive=y==1; negative=y==0
    tp=int(np.sum(pred&positive)); fp=int(np.sum(pred&negative)); fn=int(np.sum(~pred&positive)); tn=int(np.sum(~pred&negative))
    ci=wilson(fp,fp+tn)
    result={'n':len(y),'positive':int(positive.sum()),'negative':int(negative.sum()),'TP':tp,'FP':fp,'FN':fn,'TN':tn,
        'accuracy':(tp+tn)/max(len(y),1),'all_normal_accuracy':float(negative.mean()),
        'recall':tp/max(tp+fn,1),'precision':tp/max(tp+fp,1),'FPR':fp/max(fp+tn,1),
        'FP_per_10000':10000*fp/max(fp+tn,1),'threshold':float(threshold),
        'FPR_Wilson_low':ci[0],'FPR_Wilson_high':ci[1]}
    ranking=ranking_metrics(y,values) if ranking is None else ranking
    result.update(AP=ranking['AP'],ROC_AUC=ranking['ROC_AUC'],
                  retrospective_recall_at_budget=ranking['recall_at_budget'].get(f'{budget:g}'))
    return result

def valid_split_indices(store,code):
    lo,hi=store.split_range(code)
    return np.flatnonzero(store.arrays['label'][lo:hi]!=2).astype(np.int64)+lo

def load_deep(store,name,seed=42):
    checkpoint=torch.load(MODELS/(name+f'_seed{seed}.pt'),map_location='cpu',weights_only=True)
    model=FullContextNet(checkpoint['input_dim'],checkpoint['text_dim'],**checkpoint['config']).to(DEVICE)
    model.load_state_dict(checkpoint['state_dict']); model.eval(); return model

def collect_scores(store):
    indices={code:valid_split_indices(store,code) for code in [1,2,3]}
    linear_bundle=joblib.load(MODELS/'linear_models.joblib'); linear=linear_bundle['models']
    model_paths=[MODELS/'linear_models.joblib']+[MODELS/(name+'_seed42.pt') for name in DEEP_CONFIGS]
    model_paths.extend([MODELS/'deep_full_seed43.pt',MODELS/'deep_full_seed44.pt'])
    model_hashes={path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in model_paths}
    signature=hashlib.sha256((OUT/'training_audit.json').read_bytes()+EVALUATION_VERSION.encode()+
                              json.dumps(model_hashes,sort_keys=True).encode()).hexdigest()
    ready=SCORES/'manifest.json'
    if ready.exists():
        old=json.loads(ready.read_text())
        if old['signature']==signature:
            return {name:{code:np.load(SCORES/(name+f'_{code}.npy'),mmap_mode='r') for code in [1,2,3]}
                    for name in old['models']},indices
    scores={}
    for code in [1,2,3]:
        values=linear_predict(linear,store,code)
        for name,score in values.items():
            np.save(SCORES/(name+f'_{code}.npy'),np.asarray(score,dtype=np.float64))
            scores.setdefault(name,{})[code]=score
        print('linear full scoring complete',SPLIT_NAMES[code],len(indices[code]),flush=True)
    jobs=[(name,42,name) for name in DEEP_CONFIGS]+[('deep_full',43,'deep_full_seed43'),('deep_full',44,'deep_full_seed44')]
    for name,seed,output_name in jobs:
        model=load_deep(store,name,seed)
        scores[output_name]={}
        for code in [1,2,3]:
            values=neural_predict(model,store,code)
            assert len(values)==len(indices[code])
            np.save(SCORES/(output_name+f'_{code}.npy'),values)
            scores[output_name][code]=values
            print(f'{output_name} scoring {SPLIT_NAMES[code]} rows={len(values):,}',flush=True)
        del model; gc.collect()
    ready.write_text(json.dumps({'signature':signature,'models':list(scores),'model_sha256':model_hashes},indent=2),encoding='utf-8')
    return scores,indices

def metadata_rows(store,indices):
    indices=np.asarray(indices,dtype=np.int64); parts=store.manifest['parts']; starts=[p['start'] for p in parts]
    groups={}
    for row in indices:
        part=bisect.bisect_right(starts,int(row))-1
        groups.setdefault(part,[]).append(int(row))
    result=[]
    for part_id,requested in groups.items():
        part=parts[part_id]
        frame=pd.read_parquet(NORM/(part['hour']+'.parquet')).sort_values(['timestamp','host','uid'],kind='stable').reset_index(drop=True)
        for row in requested:
            selected=frame.iloc[row-part['start']].to_dict(); selected['global_row']=row
            selected['timestamp']=str(selected['timestamp'])
            for key,value in list(selected.items()):
                if isinstance(value,np.generic): selected[key]=value.item()
            result.append(selected)
    return result

def evaluate_full():
    store=FullFeatureStore(); scores,indices=collect_scores(store)
    y={code:(store.arrays['label'][ix]==1).astype(np.int8) for code,ix in indices.items()}
    no_text_candidates=['structured_SGD','deep_struct_current','deep_struct_context']
    baseline=max(no_text_candidates,key=lambda name:average_precision_score(y[1],scores[name][1]))
    strict_baseline=max(['structured_SGD','deep_struct_current'],key=lambda name:average_precision_score(y[1],scores[name][1]))
    normalization={}
    for name in [baseline,'deep_full']:
        normal=scores[name][1][y[1]==0]
        normalization[name]=[float(np.median(normal)),float(max(np.std(normal),1e-4))]
    scores['complement_union']={}
    for code in [1,2,3]:
        scores['complement_union'][code]=np.maximum(*[(scores[name][code]-normalization[name][0])/normalization[name][1]
                                                      for name in [baseline,'deep_full']])
        np.save(SCORES/('complement_union'+f'_{code}.npy'),scores['complement_union'][code])
    thresholds={}; rows=[]
    for name,predictions in scores.items():
        thresholds[name]={}
        rankings={code:ranking_metrics(y[code],predictions[code]) for code in [1,2,3]}
        for budget in FPR_BUDGETS:
            key=f'{budget:g}'; threshold=threshold_for_budget(predictions[2][y[2]==0],budget)
            thresholds[name][key]=threshold
            assert np.mean(predictions[2][y[2]==0].astype(np.float64)>=threshold)<=budget+1e-12
            for code in [1,2,3]:
                result=classification_metrics(y[code],predictions[code],threshold,budget,ranking=rankings[code])
                rows.append({'model':name,'split':SPLIT_NAMES[code],'budget':budget,**result})
    metrics=pd.DataFrame(rows); metrics.to_csv(OUT/'dedale_metrics.csv',index=False,encoding='utf-8-sig')
    key=f'{TARGET_FPR:g}'; test_ix=indices[3]; labels=y[3]
    base=scores[baseline][3]>=thresholds[baseline][key]
    full=scores['deep_full'][3]>=thresholds['deep_full'][key]
    union=scores['complement_union'][3]>=thresholds['complement_union'][key]
    analysis={'baseline_name':baseline,'single_event_structured_baseline':strict_baseline,
        'baseline_selection':'tune AP only, selected before test metrics',
        'baseline_TP':int(np.sum(base&(labels==1))),'deep_TP':int(np.sum(full&(labels==1))),
        'deep_additional_TP':int(np.sum(full&~base&(labels==1))),'deep_lost_TP':int(np.sum(~full&base&(labels==1))),
        'union_additional_TP':int(np.sum(union&~base&(labels==1))),'union_lost_TP':int(np.sum(~union&base&(labels==1))),
        'union_net_TP_change':int(np.sum(union&(labels==1))-np.sum(base&(labels==1)))}
    # 같은 캠페인의 다수 이벤트를 독립 공격으로 세지 않는다. 호스트-날짜 군집으로 paired bootstrap.
    group=store.arrays['timestamp'][test_ix]//86_400_000_000_000*2+store.arrays['host'][test_ix]
    keys,inverse=np.unique(group,return_inverse=True)
    positives=np.bincount(inverse,weights=(labels==1).astype(float),minlength=len(keys))
    diff=np.bincount(inverse,weights=((full.astype(int)-base.astype(int))*(labels==1)),minlength=len(keys))
    rng=np.random.default_rng(SEED); draws=rng.integers(len(keys),size=(2000,len(keys)))
    denominators=positives[draws].sum(1); numerators=diff[draws].sum(1); valid=denominators>0
    analysis['paired_host_day_recall_delta_CI95']=np.quantile(numerators[valid]/denominators[valid],[.025,.975]).tolist()
    analysis['test_host_day_clusters']=len(keys)
    # 이전에 본 파일럿 테스트 행과, 새로 추가된 전수 테스트 행을 별도로 공개한다.
    timestamps=store.arrays['timestamp'][test_ix]
    hours=timestamps//3_600_000_000_000
    inspected_hours={pd.Timestamp(f'2025-01-{d:02}T{h:02}:00:00Z').value//3_600_000_000_000 for d in [11,12,13] for h in [8,10,11,15]}
    prior=np.isin(hours,list(inspected_hours))&(store.arrays['uid_prefix'][test_ix]%5==0)
    pilot_path=ROOT/'work'/'pilot_archive'/'outputs'/'dedale_metrics.csv'
    if not pilot_path.exists(): prior[:]=False
    analysis['previously_inspected_pilot_test_rows']=int(prior.sum())
    analysis['previously_inspected_pilot_test_positive']=int(labels[prior].sum())
    pilot_count=(int(pd.read_csv(pilot_path).query("split=='test' and model=='deep_full'").iloc[0].n)
                 if pilot_path.exists() else 0)
    assert int(prior.sum())==pilot_count,(prior.sum(),pilot_count)
    analysis['newly_added_test_rows']=int((~prior).sum()); analysis['newly_added_test_positive']=int(labels[~prior].sum())
    subset=[]
    for name in [baseline,'deep_full','complement_union']:
        subset.append({'model':name,'subset':'new_event_rows_outside_previous_pilot',
            **classification_metrics(labels[~prior],scores[name][3][~prior],thresholds[name][key])})
    pd.DataFrame(subset).to_csv(OUT/'new_test_rows_metrics.csv',index=False,encoding='utf-8-sig')
    (OUT/'dedale_complement_analysis.json').write_text(json.dumps(analysis,ensure_ascii=False,indent=2),encoding='utf-8')
    (OUT/'thresholds.json').write_text(json.dumps({'budgets':FPR_BUDGETS,'thresholds':thresholds,'baseline_name':baseline,
        'union_normalization':normalization},indent=2),encoding='utf-8')
    # 실제 TP/FP/FN 사례만 추출한다. 이 정답 정보는 사용자 경보 생성 입력에 사용하지 않는다.
    cases={}
    for category,mask in [('TP',union&(labels==1)),('FP',union&(labels==0)),('FN',~union&(labels==1))]:
        local=np.flatnonzero(mask)[:4]
        detail=metadata_rows(store,test_ix[local])
        for row,index in zip(detail,local):
            row['risk_score']=float(scores['complement_union'][3][index]); row['offline_evaluation_category']=category
        cases[category]=detail
    (OUT/'error_cases.json').write_text(json.dumps(cases,ensure_ascii=False,indent=2),encoding='utf-8')
    # 날짜·장치별 원점수/경보 수. 전체 테스트 예측은 여러 배치로 기록한다.
    daily=[]; writer=None
    try:
        for part in store.manifest['parts']:
            if part['split']!=3: continue
            raw=pd.read_parquet(NORM/(part['hour']+'.parquet'),columns=['uid','timestamp','host','event_code','process_name','label'])
            # 정렬용 전체 키는 원본 메타데이터와 동일하다.
            raw=raw.sort_values(['timestamp','host','uid'],kind='stable').reset_index(drop=True)
            global_rows=np.arange(part['start'],part['stop']); binary=raw.label.isin([0,1]).to_numpy()
            selected=global_rows[binary]; positions=np.searchsorted(test_ix,selected)
            frame=raw.loc[binary].copy(); frame['global_row']=selected
            for name in scores: frame[name]=scores[name][3][positions]
            frame['complement_alert']=union[positions]
            if len(frame):
                table=pa.Table.from_pandas(frame,preserve_index=False)
                if writer is None: writer=pq.ParquetWriter(OUT/'dedale_test_predictions.parquet',table.schema,compression='zstd')
                writer.write_table(table)
            for h,sub in frame.groupby('host'):
                predicted=sub.complement_alert.to_numpy(); actual=sub.label.to_numpy()==1
                daily.append({'hour':part['hour'],'host':h,'rows':len(sub),'positive':int(actual.sum()),
                    'TP':int(np.sum(predicted&actual)),'FP':int(np.sum(predicted&~actual))})
    finally:
        if writer is not None: writer.close()
    pd.DataFrame(daily).to_csv(OUT/'test_host_hour_errors.csv',index=False,encoding='utf-8-sig')
    # 모형과 추론 정책을 묶어 정답 없이 재사용한다.
    linear=joblib.load(MODELS/'linear_models.joblib')['models']
    joblib.dump({'preprocessing':store.prep,'linear_models':linear,'thresholds':thresholds,'baseline_name':baseline,
        'union_normalization':normalization,'target_fpr':TARGET_FPR,'sampling_probability':1.0},MODELS/'deployment_bundle.joblib')
    (OUT/'evaluation_complete.json').write_text(json.dumps({'version':EVALUATION_VERSION,'test_rows':len(test_ix),
        'test_positive':int(labels.sum()),'all_test_rows_evaluated':True,'models':list(scores),'budgets':FPR_BUDGETS},indent=2),encoding='utf-8')
    print(metrics[(metrics.split=='test')&(metrics.budget==TARGET_FPR)][['model','n','positive','accuracy','recall','precision','FPR','AP']].to_string(index=False),flush=True)
    return metrics

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    while not (OUT/'training_audit.json').exists(): time.sleep(2)
    evaluate_full()
