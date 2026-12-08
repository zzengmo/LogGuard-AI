"""ACME4 추가 실험. 원본 전체 테스트를 배치로 평가하고 미래 집계를 입력에서 제외한다."""
ACME_COLUMNS=['pid_hash','hostname','process_name','args','parent_pid_hash','process_started',
              'first_seen','os_family','arch','red_team']

def acme_structs(frame):
    return [{'process_name':str(n).lower(),'os_family':str(o),'arch':str(a),
             'parent_present':float(bool(p) and str(p)!='nan')}
            for n,o,a,p in zip(frame.process_name,frame.os_family,frame.arch,frame.parent_pid_hash)]

def acme_texts(frame):
    return [normalize_text(str(n)+' '+('' if pd.isna(a) else str(a))[:4000])
            for n,a in zip(frame.process_name,frame.args)]

def run_acme():
    info=[]; parts=[]; official_train_ids=set(); official_test_duplicates=0
    # 파일 이름을 존중하되 시간상 train이 test보다 나중이라는 사실을 숨기지 않는다.
    for path in [ROOT/'train-process_uber_summary.parquet',ROOT/'test-process_uber_summary.parquet']:
        pf=pq.ParquetFile(path); total=positive=0; hosts=set(); min_time=max_time=None
        args_missing=parent_missing=0
        for batch in pf.iter_batches(batch_size=20000,columns=ACME_COLUMNS):
            block=batch.to_pandas(); t=pd.to_datetime(block.first_seen,utc=True)
            assert block.red_team.isin([0,1]).all()
            total+=len(block); positive+=int(block.red_team.sum()); hosts.update(block.hostname.dropna())
            args_missing+=int(block.args.isna().sum()); parent_missing+=int(block.parent_pid_hash.isna().sum())
            min_time=t.min() if min_time is None else min(min_time,t.min())
            max_time=t.max() if max_time is None else max(max_time,t.max())
            if path.name.startswith('train-'):
                official_train_ids.update(block.pid_hash)
                block['split']=np.select([t<pd.Timestamp('2024-09-18',tz='UTC'),
                                          t<pd.Timestamp('2024-09-20',tz='UTC')],['train','tune'],default='calibration')
                hash_sample=block.pid_hash.map(lambda uid:int(uid[:8],16)%10==0)
                # 보정 구간의 양성이 매우 드물다. tune/보정은 표집하지 않고 해당 기간 전수를 쓴다.
                selected=(block.split!='train')|hash_sample|((block.split=='train')&(block.red_team==1))
                parts.append(block.loc[selected].copy())
        info.append({'file':path.name,'rows':total,'columns':len(pf.schema_arrow.names),'red_team_rows':positive,
                     'hosts':len(hosts),'first_seen_min':str(min_time),'first_seen_max':str(max_time),
                     'args_missing_fraction':args_missing/total,'parent_id_missing_fraction':parent_missing/total})
    train=pd.concat(parts,ignore_index=True).drop_duplicates('pid_hash'); del parts
    (RESULT/'acme_inventory.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
    ids={s:np.flatnonzero(train.split.to_numpy()==s) for s in ['train','tune','calibration']}
    labels=train.red_team.to_numpy()
    assert all(len(np.unique(labels[ix]))==2 for ix in ids.values()), 'ACME 분할에서 두 클래스가 필요합니다.'
    train.groupby(['split','red_team']).size().rename('rows').reset_index().to_csv(RESULT/'acme_fit_counts.csv',index=False)
    vectorizer=TfidfVectorizer(token_pattern=r'(?u)[a-z_][a-z0-9_.:\\/-]*|[-/][a-z][a-z0-9_-]*|[|;&]',
                              ngram_range=(1,2),max_features=18000,min_df=2,sublinear_tf=True,dtype=np.float32)
    docs=acme_texts(train); vectorizer.fit([docs[i] for i in ids['train']]); tx=vectorizer.transform(docs)
    struct=DictVectorizer(dtype=np.float32); dictionaries=acme_structs(train)
    struct.fit([dictionaries[i] for i in ids['train']]); sx=struct.transform(dictionaries).tocsr()
    matrices={'ACME_struct':sx,'ACME_text':tx,'ACME_struct_text':sparse.hstack([sx,tx],format='csr')}
    models={}; thresholds={}; rows=[]
    for name,x in matrices.items():
        model=LogisticRegression(solver='liblinear',class_weight='balanced',C=1,max_iter=400,random_state=SEED)
        model.fit(x[ids['train']],labels[ids['train']])
        calibration=model.decision_function(x[ids['calibration']])
        thresholds[name]=threshold_for_fpr(calibration[labels[ids['calibration']]==0])
        rows.append({'model':name,'split':'calibration',**metrics(labels[ids['calibration']],calibration,thresholds[name])})
        models[name]=model
    # 추론과 실제 FPR 계산은 공식 테스트 전체에 대해 수행한다. 10%만 보고 전체인 척하지 않는다.
    scores={name:[] for name in models}; ys=[]; writer=None; alert_examples=[]
    try:
        for batch in pq.ParquetFile(ROOT/'test-process_uber_summary.parquet').iter_batches(batch_size=20000,columns=ACME_COLUMNS):
            block=batch.to_pandas(); overlap=block.pid_hash.isin(official_train_ids)
            official_test_duplicates+=int(overlap.sum()); block=block.loc[~overlap].copy()
            if block.empty: continue
            bt=vectorizer.transform(acme_texts(block)); bs=struct.transform(acme_structs(block)).tocsr()
            matrices={'ACME_struct':bs,'ACME_text':bt,'ACME_struct_text':sparse.hstack([bs,bt],format='csr')}
            y=block.red_team.to_numpy(); ys.append(y)
            out=block[['pid_hash','hostname','first_seen','red_team']].copy()
            for name,model in models.items():
                score=model.decision_function(matrices[name]); scores[name].append(score)
                out[name]=score
            table=pa.Table.from_pandas(out,preserve_index=False)
            if writer is None: writer=pq.ParquetWriter(RESULT/'acme_test_predictions.parquet',table.schema,compression='zstd')
            writer.write_table(table)
            pred=out['ACME_struct_text'].to_numpy()>=thresholds['ACME_struct_text']
            for j in np.flatnonzero(pred)[:3]:
                if len(alert_examples)<30:
                    r=block.iloc[j]
                    alert_examples.append({'hostname':r.hostname,'process_name':r.process_name,
                        'command':acme_texts(block.iloc[[j]])[0][:350],'score':float(out.ACME_struct_text.iloc[j]),
                        'red_team_for_offline_review_only':int(r.red_team)})
    finally:
        if writer is not None: writer.close()
    y=np.concatenate(ys)
    for name in models:
        rows.append({'model':name,'split':'official_test',**metrics(y,np.concatenate(scores[name]),thresholds[name])})
    result=pd.DataFrame(rows)
    result.to_csv(RESULT/'acme_metrics.csv',index=False,encoding='utf-8-sig')
    (RESULT/'acme_overlap_audit.json').write_text(json.dumps({'official_test_rows_removed_for_train_id_overlap':official_test_duplicates,
         'test_rows_evaluated':len(y),'read_columns_including_metadata':ACME_COLUMNS[:-1],
         'model_struct_fields':['process_name','os_family','arch','parent_present'],
         'model_text_fields':['process_name','args'],
         'excluded_by_allowlist':['red_team','bad_user','user_name','label_*','*sigma*','*mitre*','*lolbas*',
                                 'pid_hash','hostname','time','process_stop','duration','file/network/registry/DLL lifetime aggregates']},indent=2),encoding='utf-8')
    (RESULT/'acme_alert_examples.json').write_text(json.dumps(alert_examples,ensure_ascii=False,indent=2),encoding='utf-8')
    joblib.dump({'vectorizer':vectorizer,'struct_vectorizer':struct,'models':models,'thresholds':thresholds},RESULT/'models'/'acme_linear.joblib')
    print(result[['model','split','n','positive','recall','FPR','AP']].to_string(index=False),flush=True)
    return result
