def run_dedale(frame):
    prep,splits,tx,sx,features,parent_features,parent_mask,seq,gaps=prepare_features(frame)
    labels=(frame.label==1).to_numpy(dtype=np.float32)
    models={}; scores={}; history=[]
    combined=sparse.hstack([sx,tx],format='csr')
    for name,matrix in [('structured_LR',sx),('text_TFIDF_LR',tx),('structured_text_LR',combined)]:
        model=LogisticRegression(solver='liblinear',class_weight='balanced',max_iter=500,C=1,random_state=SEED)
        model.fit(matrix[splits['train']],labels[splits['train']])
        models[name]=model; scores[name]={s:model.decision_function(matrix[ix]) for s,ix in splits.items() if s!='train'}
        print(name,'tune AP=',round(average_precision_score(labels[splits['tune']],scores[name]['tune']),4),flush=True)
    tree=ExtraTreesClassifier(n_estimators=120,min_samples_leaf=3,max_depth=18,class_weight='balanced',n_jobs=2,random_state=SEED)
    tree.fit(sx[splits['train']],labels[splits['train']])
    models['structured_Trees']=tree
    scores['structured_Trees']={s:tree.predict_proba(sx[ix])[:,1] for s,ix in splits.items() if s!='train'}
    del combined; gc.collect()
    configs={
        'deep_current':dict(use_time=False,use_parent=False,use_text=True),
        'deep_time':dict(use_time=True,use_parent=False,use_text=True),
        'deep_parent':dict(use_time=False,use_parent=True,use_text=True),
        'deep_full':dict(use_time=True,use_parent=True,use_text=True),
        'deep_struct_context':dict(use_time=True,use_parent=True,use_text=False)}
    data=(features,parent_features,parent_mask,seq,gaps,labels)
    full_model=None
    for name,config in configs.items():
        model,hist=train_neural(name,SEED,config,*data,splits,prep['text_dim'])
        history.append(hist)
        scores[name]={s:neural_scores(model,ix,data) for s,ix in splits.items() if s!='train'}
        if name=='deep_full': full_model=model
        else: del model
    # 주 결과 seed=42를 고정한다. 추가 seed를 테스트 성능에 따라 고르지 않는다.
    for seed in [43,44]:
        name=f'deep_full_seed{seed}'
        model,hist=train_neural(name,seed,configs['deep_full'],*data,splits,prep['text_dim'])
        history.append(hist); scores[name]={s:neural_scores(model,ix,data) for s,ix in splits.items() if s!='train'}
        del model
    baseline=max(['structured_LR','structured_Trees'],key=lambda n:average_precision_score(labels[splits['tune']],scores[n]['tune']))
    # 보완 경보의 합집합도 FPR을 별도 보정한다. 두 모델을 그냥 OR하면 오탐 예산이 늘어난다.
    union_norm={}
    for name in [baseline,'deep_full']:
        values=scores[name]['tune'][labels[splits['tune']]==0]
        union_norm[name]=(float(np.median(values)),float(max(np.std(values),1e-4)))
    scores['complement_union']={s:np.maximum(*[(scores[name][s]-union_norm[name][0])/union_norm[name][1]
                                             for name in [baseline,'deep_full']]) for s in ['tune','calibration','test']}
    # 체크 이후 보고서만 수정하거나 검증을 이어갈 때도 학습을 반복하지 않도록 원점수를 보존한다.
    np.savez_compressed(RESULT/'dedale_score_arrays.npz',**{name+'__'+split:values for name,pred in scores.items() for split,values in pred.items()})
    np.savez_compressed(RESULT/'dedale_split_indices.npz',**splits)
    thresholds={}; rows=[]
    for name,predictions in scores.items():
        cal=predictions['calibration']; cy=labels[splits['calibration']]
        threshold=threshold_for_fpr(cal[cy==0]); thresholds[name]=threshold
        for split in ['tune','calibration','test']:
            rows.append({'model':name,'split':split,**metrics(labels[splits[split]],predictions[split],threshold)})
    result=pd.DataFrame(rows); result.to_csv(RESULT/'dedale_metrics.csv',index=False,encoding='utf-8-sig')
    pd.concat(history,ignore_index=True).to_csv(RESULT/'training_history.csv',index=False)
    test_ix=splits['test']; y=labels[test_ix]
    prediction_frame=frame.iloc[test_ix][['uid','host','timestamp','hour','label','process_name','text']].copy()
    for name in scores: prediction_frame[name]=scores[name]['test']
    prediction_frame.to_parquet(RESULT/'dedale_test_predictions.parquet',index=False)
    bp=scores[baseline]['test']>=thresholds[baseline]
    ap=scores['deep_full']['test']>=thresholds['deep_full']
    up=scores['complement_union']['test']>=thresholds['complement_union']
    comparison={'selected_structured_baseline':baseline,'main_neural_seed':SEED,
                'baseline_TP':int(np.sum(bp&(y==1))),'deep_TP':int(np.sum(ap&(y==1))),
                'deep_additional_TP':int(np.sum(ap&~bp&(y==1))),
                'deep_lost_TP':int(np.sum(~ap&bp&(y==1))),
                'union_additional_TP':int(np.sum(up&~bp&(y==1))),
                'union_lost_TP':int(np.sum(~up&bp&(y==1))),
                'union_net_TP_change':int(np.sum(up&(y==1))-np.sum(bp&(y==1)))}
    # 호스트-시간 단위 paired bootstrap. 이벤트 독립 가정보다 보수적이지만 표본 군집 수가 적다.
    groups=(frame.iloc[test_ix].host.astype(str)+'|'+frame.iloc[test_ix].hour.astype(str)).to_numpy()
    keys=np.unique(groups); sufficient=[]
    for key in keys:
        mask=groups==key
        sufficient.append([np.sum(mask&(y==1)),np.sum(mask&(y==1)&ap)-np.sum(mask&(y==1)&bp)])
    sufficient=np.asarray(sufficient,dtype=float); rng=np.random.default_rng(SEED); deltas=[]
    for _ in range(1000):
        totals=sufficient[rng.integers(len(keys),size=len(keys))].sum(0)
        if totals[0]>0: deltas.append(totals[1]/totals[0])
    comparison['paired_host_hour_bootstrap_recall_delta_CI95']=np.quantile(deltas,[.025,.975]).tolist()
    comparison['test_host_hour_clusters']=len(keys)
    # 반복 템플릿 성능과 새로운 텍스트 성능을 구분해 일반화를 과장하지 않는다.
    seen=set(frame.text.iloc[splits['train']]); novel=~frame.text.iloc[test_ix].isin(seen).to_numpy()
    comparison['test_normalized_text_seen_fraction']=float(1-novel.mean())
    comparison['novel_text_rows']=int(novel.sum()); comparison['novel_text_positive_rows']=int(y[novel].sum())
    if len(np.unique(y[novel]))==2:
        comparison['novel_text_metrics']={n:metrics(y[novel],scores[n]['test'][novel],thresholds[n]) for n in [baseline,'deep_full']}
    (RESULT/'dedale_complement_analysis.json').write_text(json.dumps(comparison,ensure_ascii=False,indent=2),encoding='utf-8')
    # 경보 예제는 테스트 리플레이다. 사용자 메시지에는 정답을 사용하지 않는다.
    alerts=[]
    for local in np.flatnonzero(ap)[:30]:
        row=frame.iloc[test_ix[local]]
        alerts.append({'event_uid':row.uid,'host':row.host,'timestamp':str(row.timestamp),
                      'risk_score':float(scores['deep_full']['test'][local]),'threshold':thresholds['deep_full'],
                      'title':'평소와 다른 실행 행위가 관측되었습니다',
                      'evidence':{'process':row.process_name,'normalized_log_excerpt':row.text[:420],
                                  'past_event_count':int((seq[test_ix[local]]>=0).sum()),
                                  'parent_context_available':bool(parent_mask[test_ix[local]])},
                      'recommended_action':'실행 주체와 명령의 목적을 확인하고, 의심되면 보안 담당자에게 원본 이벤트를 전달하세요.',
                      'notice':'학습 모델의 위험 점수이며 침해 확정 또는 감염 확률을 뜻하지 않습니다.'})
    (RESULT/'alert_examples.json').write_text(json.dumps(alerts,ensure_ascii=False,indent=2),encoding='utf-8')
    torch.save({'state_dict':full_model.state_dict(),'input_dim':features.shape[1],'text_dim':prep['text_dim'],
                'config':configs['deep_full']},RESULT/'models'/'logguard_deep.pt')
    joblib.dump({'preprocessing':prep,'linear_models':models,'thresholds':thresholds,
                 'baseline_name':baseline,'union_normalization':union_norm},RESULT/'models'/'logguard_preprocessing.joblib')
    print(result.loc[result.split=='test',['model','n','positive','TP','FP','recall','FPR','AP']].to_string(index=False),flush=True)
    print(json.dumps(comparison,ensure_ascii=False,indent=2),flush=True)
    return result,scores,thresholds,splits,full_model,prep

def plot_dedale(frame,result,scores,splits):
    test=splits['test']; y=(frame.label.iloc[test]==1).to_numpy()
    names=['structured_LR','structured_Trees','text_TFIDF_LR','structured_text_LR','deep_current','deep_full','complement_union']
    fig,axes=plt.subplots(1,2,figsize=(12,4.5))
    for name in names:
        precision,recall,_=precision_recall_curve(y,scores[name]['test'])
        axes[0].plot(recall,precision,label=name)
        fpr,tpr,_=roc_curve(y,scores[name]['test']); axes[1].plot(fpr,tpr,label=name)
    axes[0].set(xlabel='재현율',ylabel='정밀도',title='DEDALE 테스트 PR 곡선')
    axes[1].set(xlabel='관측 오탐률',ylabel='재현율',xlim=(0,.05),ylim=(0,1.02),title='낮은 오탐 구간 ROC (사후 요약)')
    axes[1].axvline(TARGET_FPR,color='gray',ls='--'); axes[0].legend(fontsize=7)
    fig.tight_layout(); fig.savefig(RESULT/'figures'/'dedale_pr_roc.png'); plt.close(fig)
    daily=frame.groupby([frame.timestamp.dt.strftime('%m-%d'),'label']).size().unstack(fill_value=0)
    fig,ax=plt.subplots(figsize=(10,4)); daily.plot.bar(stacked=True,ax=ax,color=['#294c68','#e36c54','#bdab80'])
    ax.set(title='표집 후 일별 이벤트 분포',xlabel='UTC 날짜',ylabel='이벤트 수'); ax.legend(['배경(미매칭)','클래스 1','클래스 2'])
    fig.tight_layout(); fig.savefig(RESULT/'figures'/'dedale_distribution.png'); plt.close(fig)
    selected=result[(result.split=='test')&result.model.isin(['deep_current','deep_time','deep_parent','deep_full','deep_struct_context'])]
    fig,axes=plt.subplots(1,2,figsize=(11,4))
    axes[0].barh(selected.model,selected.recall,color='#3b82a0'); axes[0].set(xlabel='재현율',xlim=(0,1),title='구성 요소 제거 비교')
    axes[1].barh(selected.model,selected.FPR*100,color='#d19c62'); axes[1].axvline(1,color='gray',ls='--')
    axes[1].set(xlabel='실제 테스트 오탐률 (%)',title='동일한 검증 예산, 다른 테스트 오탐률')
    fig.tight_layout(); fig.savefig(RESULT/'figures'/'dedale_ablation.png'); plt.close(fig)
