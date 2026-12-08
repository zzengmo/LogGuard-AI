"""ACME4도 표집 없이 학습/선택/보정/공식 테스트 전체를 배치 처리한다."""
from pathlib import Path
import copy, hashlib, json, sys, time, collections
import joblib
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from scipy import sparse
from sklearn.metrics import average_precision_score
from full_prepare import ROOT,FULL,OUT,HASH_DIM,SEED,FPR_BUDGETS,hashing_vectorizer,normalize_full_text
from full_features import hashed_tfidf
from full_train import make_sgd
from full_evaluate import classification_metrics,ranking_metrics,threshold_for_budget

ACME=FULL/'acme'; ACME.mkdir(parents=True,exist_ok=True)
ACME_VERSION='acme-full-v2-deduplicated-processes'
ACME_FIELDS=['pid_hash','hostname','process_name','args','parent_pid_hash','first_seen','os_family','arch','red_team']
ACME_CAT=['process_name','os_family','arch']

def input_sha(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda:stream.read(8*1024*1024),b''): digest.update(chunk)
    return digest.hexdigest()

def acme_prepare_full():
    inputs=[ROOT/'train-process_uber_summary.parquet',ROOT/'test-process_uber_summary.parquet']
    signature=hashlib.sha256(json.dumps({'files':[(p.name,p.stat().st_size,p.stat().st_mtime_ns) for p in inputs],
        'version':ACME_VERSION},sort_keys=True).encode()).hexdigest()
    ready=ACME/'manifest.json'
    if ready.exists():
        old=json.loads(ready.read_text())
        if old['signature']==signature: return old
        raise RuntimeError('ACME 원본/설정이 변경되었습니다.')
    blocks=[]; category={name:set() for name in ACME_CAT}; df_counts=np.zeros(HASH_DIM,np.int64)
    counts=np.zeros((4,2),np.int64); inventory=[]; ids={}; process_counts=collections.Counter(); i=0
    for path in inputs:
        source_is_train=path.name.startswith('train-'); total=positive=missing_args=0; hosts=set(); times=[]
        identity=pq.read_table(path,columns=['pid_hash','red_team']).to_pandas()
        duplicate_keys=set(identity.loc[identity.pid_hash.duplicated(keep=False),'pid_hash'])
        if duplicate_keys:
            repeated=pq.read_table(path,columns=ACME_FIELDS,filters=[('pid_hash','in',list(duplicate_keys))]).to_pandas()
            assert (repeated.groupby('pid_hash').nunique(dropna=False)<=1).all().all(), '중복 프로세스의 입력/정답 충돌'
        ids[path.name]=np.unique(identity.pid_hash.to_numpy(dtype='S32'))
        seen_duplicates=set(); removed=0; unique_positive=0
        del identity
        for batch in pq.ParquetFile(path).iter_batches(batch_size=5000,columns=ACME_FIELDS):
            frame=batch.to_pandas(); assert frame.red_team.isin([0,1]).all()
            frame['first_seen']=pd.to_datetime(frame.first_seen,utc=True)
            total+=len(frame); positive+=int(frame.red_team.sum()); hosts.update(frame.hostname.dropna())
            missing_args+=int(frame.args.isna().sum()); times.extend([frame.first_seen.min(),frame.first_seen.max()])
            # 실제로 동일한 입력과 정답인 반복 프로세스만 한 번 남긴다. 원본 행 수도 별도 보존한다.
            keep=np.ones(len(frame),dtype=bool)
            for j in np.flatnonzero(frame.pid_hash.isin(duplicate_keys).to_numpy()):
                uid=frame.pid_hash.iloc[j]
                if uid in seen_duplicates: keep[j]=False; removed+=1
                else: seen_duplicates.add(uid)
            frame=frame.loc[keep].reset_index(drop=True); unique_positive+=int(frame.red_team.sum())
            frame['process_name']=frame.process_name.fillna('').astype(str).str.lower()
            frame['text']=[normalize_full_text(str(n)+' '+('' if pd.isna(a) else str(a))[:4000]) for n,a in zip(frame.process_name,frame.args)]
            frame['parent_present']=frame.parent_pid_hash.notna().astype(np.float32)
            frame['split_code']=(np.select([frame.first_seen<pd.Timestamp('2024-09-18',tz='UTC'),
                frame.first_seen<pd.Timestamp('2024-09-20',tz='UTC')],[0,1],default=2) if source_is_train else np.full(len(frame),3)).astype(np.uint8)
            frame=frame.drop(columns=['args','parent_pid_hash'])
            for code,part in frame.groupby('split_code'):
                part=part.reset_index(drop=True)
                for field in ACME_CAT: part[field]=part[field].fillna('').astype(str)
                path_name=f'rows_{i:05}.parquet'; part.to_parquet(ACME/path_name,index=False)
                blocks.append({'path':path_name,'split':int(code),'rows':len(part),'csr':f'text_{i:05}.npz'})
                for label,n in part.groupby('red_team').size().items(): counts[int(code),int(label)]+=int(n)
                if code==0:
                    frequencies=part.text.value_counts(sort=False)
                    binary=hashing_vectorizer(binary=True).transform(frequencies.index)
                    df_counts+=np.asarray(binary.T@frequencies.to_numpy(dtype=np.float64)).ravel().astype(np.int64)
                    for field in ACME_CAT: category[field].update(part[field].unique())
                    process_counts.update(part.process_name)
                i+=1
            if i%20==0: print('ACME normalized',path.name,'rows',total,flush=True)
        assert len(ids[path.name])==total-removed
        inventory.append({'file':path.name,'rows':total,'positive':positive,'columns':len(pq.ParquetFile(path).schema_arrow.names),
            'unique_rows':total-removed,'unique_positive':unique_positive,'duplicate_rows_removed':removed,
            'hosts':len(hosts),'first_seen_min':str(min(times)),'first_seen_max':str(max(times)),
            'missing_args_fraction':missing_args/total,'sha256':input_sha(path)})
    overlap=np.intersect1d(ids[inputs[0].name],ids[inputs[1].name],assume_unique=True)
    # 공식 파일은 중복 0개다. 입력이 바뀌어 중복이 생기면 누출을 묵인하지 않고 중단한다.
    assert len(overlap)==0,'공식 train/test PID_HASH 중복이 발견되었습니다.'
    ntrain=int(counts[0].sum()); idf=(np.log((1+ntrain)/(1+df_counts))+1).astype(np.float32)
    np.save(ACME/'idf.npy',idf)
    maps={}; offset=0
    for field in ACME_CAT:
        maps[field]={v:offset+j for j,v in enumerate(sorted(category[field]))}; offset+=len(maps[field])
    for number,block in enumerate(blocks):
        frame=pd.read_parquet(ACME/block['path'])
        sparse.save_npz(ACME/block['csr'],hashed_tfidf(frame.text,idf),compressed=True)
        if (number+1)%50==0: print('ACME TFIDF cache',number+1,'/',len(blocks),flush=True)
    result={'signature':signature,'version':ACME_VERSION,'blocks':blocks,'counts':counts.tolist(),
        'maps':maps,'struct_dim':offset+1,'inventory':inventory,'official_id_overlap':len(overlap),
        'training_process_counts':dict(process_counts),'sampling_probability':1.0,'row_limit':None}
    ready.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    (OUT/'acme_inventory.json').write_text(json.dumps(inventory,ensure_ascii=False,indent=2),encoding='utf-8')
    return result

def acme_struct_full(frame,meta):
    cols=np.column_stack([frame[name].map(meta['maps'][name]).fillna(-1).to_numpy(dtype=int) for name in ACME_CAT])
    rows=np.repeat(np.arange(len(frame)),3); values=cols.ravel(); valid=values>=0
    result=sparse.csr_matrix((np.ones(valid.sum(),np.float32),(rows[valid],values[valid])),shape=(len(frame),meta['struct_dim']))
    numeric=sparse.csr_matrix((frame.parent_present.to_numpy(dtype=np.float32),
        (np.arange(len(frame)),np.full(len(frame),meta['struct_dim']-1))),shape=result.shape)
    return (result+numeric).tocsr()

def acme_predict_full(models,meta,code):
    values={name:[] for name in models}; labels=[]
    for b in meta['blocks']:
        if b['split']!=code: continue
        frame=pd.read_parquet(ACME/b['path']); labels.append(frame.red_team.to_numpy(dtype=np.int8))
        tx=sparse.load_npz(ACME/b['csr']); sx=acme_struct_full(frame,meta)
        for name,model in models.items():
            matrix=sx if name=='ACME_struct' else tx if name=='ACME_text' else sparse.hstack([sx,tx],format='csr')
            values[name].append(model.decision_function(matrix).astype(np.float64))
    return {k:np.concatenate(v) for k,v in values.items()},np.concatenate(labels)

def run_acme_full():
    meta=acme_prepare_full(); ready=OUT/'acme_complete.json'
    if ready.exists() and json.loads(ready.read_text())['signature']==meta['signature']:
        print('Reusing completed ACME full-data experiment',flush=True); return pd.read_csv(OUT/'acme_metrics.csv')
    models={name:make_sgd(SEED) for name in ['ACME_struct','ACME_text','ACME_struct_text']}
    blocks=[b for b in meta['blocks'] if b['split']==0]; ptx=[]; psx=[]
    for b in blocks:
        frame=pd.read_parquet(ACME/b['path']); pos=np.flatnonzero(frame.red_team.to_numpy()==1)
        if len(pos):
            ptx.append(sparse.load_npz(ACME/b['csr'])[pos]); psx.append(acme_struct_full(frame.iloc[pos],meta))
    positive_text=sparse.vstack(ptx,format='csr'); positive_struct=sparse.vstack(psx,format='csr')
    nneg,npos=meta['counts'][0]; replay_count=16; weight=nneg/(npos+replay_count*len(blocks))
    best={name:-1 for name in models}; chosen={}; history=[]
    for epoch in range(1,4):
        rng=np.random.default_rng(SEED+epoch); seen=0
        for k in rng.permutation(len(blocks)):
            b=blocks[int(k)]; frame=pd.read_parquet(ACME/b['path'])
            order=rng.permutation(len(frame)); y=frame.red_team.to_numpy(dtype=np.int64)[order]
            tx=sparse.load_npz(ACME/b['csr'])[order]; sx=acme_struct_full(frame,meta)[order]
            seen+=len(frame); replay=rng.integers(positive_text.shape[0],size=replay_count)
            tx=sparse.vstack([tx,positive_text[replay]],format='csr'); sx=sparse.vstack([sx,positive_struct[replay]],format='csr')
            y=np.r_[y,np.ones(replay_count,np.int64)]; sample_weight=np.where(y==1,.5*weight,.5)
            for name,model in models.items():
                matrix=sx if name=='ACME_struct' else tx if name=='ACME_text' else sparse.hstack([sx,tx],format='csr')
                model.partial_fit(matrix,y,classes=np.array([0,1]),sample_weight=sample_weight)
        assert seen==sum(meta['counts'][0])
        tune,tune_y=acme_predict_full(models,meta,1)
        for name in models:
            ap=float(average_precision_score(tune_y,tune[name])); history.append({'model':name,'epoch':epoch,
                'original_training_rows':seen,'replayed_positive_rows':replay_count*len(blocks),'tune_ap':ap})
            if ap>best[name]: best[name]=ap; chosen[name]=copy.deepcopy(models[name])
        print('ACME full training epoch',epoch,'original_rows',seen,'tune AP',best,flush=True)
        pd.DataFrame(history).to_csv(OUT/'acme_training_history.csv',index=False)
    models=chosen; cal,cy=acme_predict_full(models,meta,2); test,ty=acme_predict_full(models,meta,3)
    thresholds={}; rows=[]
    for name in models:
        thresholds[name]={}; ranks={2:ranking_metrics(cy,cal[name]),3:ranking_metrics(ty,test[name])}
        for budget in FPR_BUDGETS:
            threshold=threshold_for_budget(cal[name][cy==0],budget); thresholds[name][f'{budget:g}']=threshold
            for code,y,score in [(2,cy,cal[name]),(3,ty,test[name])]:
                result=classification_metrics(y,score,threshold,budget,ranks[code])
                rows.append({'model':name,'split':'calibration' if code==2 else 'official_test','budget':budget,**result})
    metrics=pd.DataFrame(rows); metrics.to_csv(OUT/'acme_metrics.csv',index=False,encoding='utf-8-sig')
    assert len(ty)==meta['inventory'][1]['unique_rows']
    assert (metrics[metrics.split=='calibration'].FPR<=metrics[metrics.split=='calibration'].budget+1e-12).all()
    # 시험 데이터의 오탐을 프로그램별로 분해한다. 이 분석 결과로 시험 임계값을 다시 고르지 않는다.
    offset=0; groups=collections.defaultdict(lambda:[0,0,0,0]); writer=None
    try:
        for b in meta['blocks']:
            if b['split']!=3: continue
            frame=pd.read_parquet(ACME/b['path']); end=offset+len(frame); y=ty[offset:end]
            for name in models: frame[name]=test[name][offset:end]
            flag=test['ACME_struct_text'][offset:end]>=thresholds['ACME_struct_text']['0.01']
            known=frame.process_name.isin(meta['maps']['process_name']).to_numpy()
            for (process,known_flag),positions in frame.groupby(['process_name',pd.Series(known,index=frame.index)]).indices.items():
                ix=np.asarray(positions); actual=y[ix]==1; pred=flag[ix]
                key=(str(process),bool(known_flag)); groups[key][0]+=len(ix); groups[key][1]+=int(actual.sum())
                groups[key][2]+=int(np.sum(pred&~actual)); groups[key][3]+=int(np.sum(pred&actual))
            table=pa.Table.from_pandas(frame[['pid_hash','hostname','first_seen','red_team','process_name']+list(models)],preserve_index=False)
            if writer is None: writer=pq.ParquetWriter(OUT/'acme_test_predictions.parquet',table.schema,compression='zstd')
            writer.write_table(table); offset=end
    finally:
        if writer is not None: writer.close()
    shift=[]
    for (process,known),(n,p,fp,tp) in groups.items():
        shift.append({'process_name':process,'seen_in_training':known,'test_rows':n,'positive':p,'FP':fp,'TP':tp,'FPR':fp/max(1,n-p)})
    pd.DataFrame(shift).sort_values('FP',ascending=False).to_csv(OUT/'acme_process_error_analysis.csv',index=False,encoding='utf-8-sig')
    joblib.dump({'models':models,'idf':np.load(ACME/'idf.npy'),'maps':meta['maps'],'struct_dim':meta['struct_dim'],
        'thresholds':thresholds,'signature':meta['signature']},acme_model_path())
    summary={'signature':meta['signature'],'all_training_rows_used':True,'all_official_test_rows_used':True,
        'test_rows':len(ty),'training_rows':sum(meta['counts'][0]),'counts':meta['counts'],
        'raw_official_test_rows':meta['inventory'][1]['rows'],
        'identical_duplicate_test_rows_removed':meta['inventory'][1]['duplicate_rows_removed'],
        'id_overlap':meta['official_id_overlap'],'probability_sampling':1.0,'row_limit':None,
        'date_order_warning':'공식 테스트 시점이 학습보다 과거인 제공 분할. 미래 일반화의 증거가 아님.',
        'tune_positive_support':meta['counts'][1][1],'calibration_positive_support':meta['counts'][2][1]}
    ready.write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(metrics[(metrics.split=='official_test')&(metrics.budget==.01)][['model','accuracy','recall','precision','FPR','AP']].to_string(index=False),flush=True)
    return metrics

def acme_model_path():
    path=OUT/'models'; path.mkdir(parents=True,exist_ok=True)
    return path/'acme_full.joblib'

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    run_acme_full()
