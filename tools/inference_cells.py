class LogGuardDetector:
    """저장된 모델로 새 JSON 이벤트를 점수화한다. 명령 실행/삭제/네트워크 전송은 하지 않는다.

    이벤트 시각 순서로 입력한다. 기본값은 학습과 같은 UID 20% 표집이다.
    전체 이벤트 추론을 하려면 sample=False로 설정할 수 있으나 그 스트림에 맞춘 재검증이 필요하다.
    """
    def __init__(self,model_dir=RESULT/'models',sample=True,mode='complement_union'):
        bundle=joblib.load(Path(model_dir)/'logguard_preprocessing.joblib')
        checkpoint=torch.load(Path(model_dir)/'logguard_deep.pt',map_location='cpu',weights_only=True)
        if mode not in {'deep_full','complement_union','structured_baseline'}:
            raise ValueError('mode는 deep_full, complement_union, structured_baseline 중 하나입니다.')
        self.mode=mode; self.baseline_name=bundle['baseline_name']
        self.baseline=bundle['linear_models'][self.baseline_name]
        self.union_norm=bundle['union_normalization']
        self.prep=bundle['preprocessing']
        self.threshold=bundle['thresholds'][self.baseline_name if mode=='structured_baseline' else mode]
        self.model=LogGuardNet(checkpoint['input_dim'],checkpoint['text_dim'],**checkpoint['config'])
        self.model.load_state_dict(checkpoint['state_dict']); self.model.eval()
        self.history=None; self.last_timestamp=None; self.sample=sample

    def score_frame(self,prepared):
        # prepared에는 text/parent_text와 허용된 구조 필드만 필요하다. 정답 열은 읽지 않는다.
        block=prepared.copy().drop(columns=['label'],errors='ignore')
        block['timestamp']=pd.to_datetime(block.timestamp,utc=True)
        if block.empty: return pd.DataFrame()
        if self.last_timestamp is not None and block.timestamp.min()<self.last_timestamp:
            raise ValueError('이전 호출보다 과거 이벤트입니다. 시각 순서로 입력하거나 새 Detector를 만드세요.')
        requested=set(block.uid)
        frame=pd.concat([self.history,block],ignore_index=True) if self.history is not None else block
        frame=frame.drop_duplicates('uid').sort_values(['timestamp','host','uid'],kind='stable').reset_index(drop=True)
        frame['split']='stream'; frame['hour']=frame.timestamp.dt.strftime('%Y-%m-%dT%H')
        prep=self.prep; td=prep['text_dim']
        tx=prep['vectorizer'].transform(frame.text)
        text_dense=np.clip(prep['scaler'].transform(prep['svd'].transform(tx)),-8,8).astype(np.float32)
        sx=prep['struct_vectorizer'].transform([structured_dict(row) for row in frame.to_dict('records')]).tocsr()
        features=np.c_[text_dense,sx.toarray()].astype(np.float32)
        parent_features=np.zeros_like(features); present=(frame.parent_text.str.len()>0).to_numpy()
        if present.any():
            pt=prep['vectorizer'].transform(frame.loc[present,'parent_text'])
            parent_features[present,:td]=np.clip(prep['scaler'].transform(prep['svd'].transform(pt)),-8,8)
        seq,parent,gaps=causal_indices(frame)
        linked=parent>=0; parent_features[linked]=features[parent[linked]]
        pm=(linked|present).astype(np.float32)
        indices=np.flatnonzero(frame.uid.isin(requested).to_numpy())
        deep_values=neural_scores(self.model,indices,(features,parent_features,pm,seq,gaps,np.zeros(len(frame),np.float32)))
        if hasattr(self.baseline,'decision_function'):
            baseline_values=self.baseline.decision_function(sx[indices])
        else: baseline_values=self.baseline.predict_proba(sx[indices])[:,1]
        if self.mode=='deep_full': values=deep_values
        elif self.mode=='structured_baseline': values=baseline_values
        else:
            center,scale=self.union_norm[self.baseline_name]
            dcenter,dscale=self.union_norm['deep_full']
            values=np.maximum((baseline_values-center)/scale,(deep_values-dcenter)/dscale)
        out=frame.iloc[indices][['uid','timestamp','host','process_name']].copy()
        out['risk_score']=values; out['threshold']=self.threshold; out['alert']=values>=self.threshold
        out['mode']=self.mode; out['deep_score']=deep_values; out['baseline_score']=baseline_values
        out['past_event_count']=(seq[indices]>=0).sum(1)
        out['parent_context_available']=pm[indices].astype(bool)
        self.last_timestamp=frame.timestamp.max()
        self.history=frame.loc[frame.timestamp>=self.last_timestamp-pd.Timedelta(minutes=10)].copy()
        return out.reset_index(drop=True)

    def score_events(self,events):
        rows=[flatten_event(event) for event in events]
        if self.sample: rows=[row for row in rows if int(row['uid'][:8],16)%SAMPLE_MODULUS==0]
        if not rows: return pd.DataFrame()
        frame=pd.DataFrame(rows)
        frame['text']=[normalize_text(c[:1800]+' '+m[:2200]) for c,m in zip(frame.command,frame.message)]
        frame['parent_text']=[normalize_text(n+' '+c[:2200]) for n,c in zip(frame.parent_name,frame.parent_command)]
        return self.score_frame(frame.drop(columns=['message','command','parent_command','label']))

def validate_implementation(frame,metrics_frame,scores,splits):
    tests={}
    for data in [np.zeros(100),np.arange(100),np.array([0]*99+[1])]:
        threshold=threshold_for_fpr(data,.01)
        assert np.mean(data>=threshold)<=.01
    tests['threshold_budget_with_ties']='PASS'
    float32_scores=np.array([0.1]*98+[0.2,0.3],dtype=np.float32)
    boundary=threshold_for_fpr(float32_scores,.01)
    assert np.mean(float32_scores.astype(np.float64)>=boundary)<=.01
    tests['float32_float64_threshold_boundary']='PASS'
    tiny=pd.DataFrame({'timestamp':pd.to_datetime(['2025-01-01T00:00:00Z','2025-01-01T00:09:00Z',
                                                  '2025-01-01T00:20:00Z','2025-01-01T00:20:00Z'],utc=True),
        'host':['a']*4,'split':['test']*4,'hour':['2025-01-01T00']*4,
        'uid':['a','b','c','d'],'entity':['p0','p1','p2','p3'],'parent_entity':['','p0','p0','p2']})
    tiny_seq,tiny_parent,_=causal_indices(tiny)
    assert tiny_seq[1,-1]==0 and tiny_parent[1]==0
    assert (tiny_seq[2:]==-1).all() and (tiny_parent[2:]==-1).all()
    tests['ten_minute_horizon_and_equal_timestamp']='PASS'
    row=frame.iloc[0].to_dict(); before=structured_dict(row)
    row.update(label=1,uid='changed',host='changed',timestamp='1900-01-01',red_team=1,bad_user='BAD')
    assert structured_dict(row)==before
    tests['structured_allowlist_ignores_labels_and_ids']='PASS'
    assert 'baduser3' not in normalize_text(r'c:\users\baduser3\a.exe')
    assert '-executionpolicy' in normalize_text('powershell.exe -ExecutionPolicy Bypass')
    tests['identity_masking_preserves_command_switch']='PASS'
    # 매칭/시각/호스트/분할 검증은 원본 준비와 문맥 생성 과정에서도 assert로 검사했다.
    assert (metrics_frame.loc[metrics_frame.split=='calibration','FPR']<=TARGET_FPR+1e-12).all()
    tests['all_calibration_models_respect_budget']='PASS'
    # 저장한 체크포인트로 동일 시간대 첫 부분을 다시 예측한다. 정답은 함수에 넘기지 않는다.
    first_hour=frame.loc[frame.split=='test','hour'].iloc[0]
    replay=frame[(frame.split=='test')&(frame.hour==first_hour)].head(1000).copy()
    detector=LogGuardDetector(sample=False,mode='deep_full')
    out=detector.score_frame(replay.drop(columns=['label']))
    expected={frame.uid.iloc[i]:v for i,v in zip(splits['test'],scores['deep_full']['test'])}
    matched=out[out.uid.isin(expected)]
    assert len(matched)>0
    error=float(np.max(np.abs(matched.risk_score.to_numpy()-matched.uid.map(expected).to_numpy())))
    assert error<1e-4, f'저장/로드 추론 점수 불일치: {error}'
    tests['saved_model_unlabeled_replay']='PASS'; tests['replay_max_absolute_error']=error
    # 서로 다른 호출 사이에서도 최근 문맥이 이어져야 한다.
    mid=len(replay)//2
    # 같은 timestamp 묶음은 하나의 호출에 두어 순서를 임의로 만들지 않는다.
    boundary=replay.timestamp.iloc[mid]; left=replay[replay.timestamp<boundary]; right=replay[replay.timestamp>=boundary]
    stream=LogGuardDetector(sample=False,mode='deep_full')
    first=stream.score_frame(left.drop(columns=['label'])); second=stream.score_frame(right.drop(columns=['label']))
    merged=pd.concat([first,second]).sort_values('uid'); whole=out.sort_values('uid')
    assert np.max(np.abs(merged.risk_score.to_numpy()-whole.risk_score.to_numpy()))<1e-4
    tests['stateful_batch_boundary_replay']='PASS'
    complement_detector=LogGuardDetector(sample=False,mode='complement_union')
    complement_out=complement_detector.score_frame(replay.drop(columns=['label']))
    union_expected={frame.uid.iloc[i]:v for i,v in zip(splits['test'],scores['complement_union']['test'])}
    union_matched=complement_out[complement_out.uid.isin(union_expected)]
    assert np.max(np.abs(union_matched.risk_score.to_numpy()-union_matched.uid.map(union_expected).to_numpy()))<1e-4
    tests['complement_union_saved_model_replay']='PASS'
    tests['data_join_and_causal_invariants']='PASS (checked during preparation)'
    (RESULT/'validation_checks.json').write_text(json.dumps(tests,indent=2),encoding='utf-8')
    return tests,out
