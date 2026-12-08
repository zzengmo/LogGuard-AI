"""전체 범위 처리·누출 방지·저장 모델·호출 경계·실제 JSON 추론을 검증한다."""
from pathlib import Path
import json,sys,time
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from full_features import ROOT,FULL,OUT,NORM,FullFeatureStore
from full_prepare import FPR_BUDGETS
from full_evaluate import valid_split_indices,threshold_for_budget
from full_predict import FullLogGuardDetector,predict_jsonl

def validate_full_project():
    tests={}; store=FullFeatureStore()
    coverage=json.loads((OUT/'archive_coverage.json').read_text())
    join=json.loads((OUT/'dedale_join_audit.json').read_text())
    assert coverage['archive_members']==coverage['processed_members']==672
    assert coverage['all_hours_processed'] and coverage['sampling_probability']==1.0
    assert coverage['target_host_rows']==store.n
    tests['all_672_archive_hours_processed']='PASS'
    assert join['class1']['matched']==join['class1']['expected']==9566
    assert join['class12']['matched']==join['class12']['expected']==10593
    assert join['class1']['missing']==join['class12']['missing']==0
    tests['all_windows_label_keys_matched']='PASS'
    training=json.loads((OUT/'training_audit.json').read_text())
    prep=json.loads((FULL/'prepared_manifest.json').read_text())
    expected=prep['training_docs']
    assert training['linear']['original_training_rows_per_epoch']==expected
    assert all(m['original_training_rows_per_epoch']==expected and m['row_limit'] is None for m in training['deep_models'])
    tests['all_original_training_rows_used_without_cap']='PASS'
    metrics=pd.read_csv(OUT/'dedale_metrics.csv')
    cal=metrics[metrics.split=='calibration']; assert (cal.FPR<=cal.budget+1e-12).all()
    tests['all_models_all_calibration_FPR_budgets']='PASS'
    for values in [np.zeros(100,dtype=np.float32),np.r_[np.zeros(98),.2,.3].astype(np.float32)]:
        boundary=threshold_for_budget(values,.01)
        assert np.mean(values.astype(np.float64)>=boundary)<=.01
    tests['threshold_ties_and_float32_comparison']='PASS'
    # 일부 이벤트가 아닌 모든 문맥 연결을 검사한다. 검사 배열도 배치로 읽는다.
    for lo in range(0,store.n,20000):
        hi=min(lo+20000,store.n); targets=np.arange(lo,hi)
        for source,dest in [(store.arrays['seq'][lo:hi].ravel(),np.repeat(targets,5)),
                            (store.arrays['parent'][lo:hi],targets)]:
            mask=source>=0; src=source[mask]; dst=dest[mask]
            delta=store.arrays['timestamp'][dst]-store.arrays['timestamp'][src]
            assert np.all((delta>0)&(delta<=600_000_000_000))
            assert np.all(store.arrays['host'][src]==store.arrays['host'][dst])
            assert np.all(store.arrays['split'][src]==store.arrays['split'][dst])
    tests['all_context_links_are_past_same_host_same_split']='PASS'
    first=[p for p in store.manifest['parts'] if p['split']==3][0]
    prefix=[]; prefix_rows=0
    for part in store.manifest['parts']:
        if part['split']!=3: continue
        section=pd.read_parquet(NORM/(part['hour']+'.parquet')).sort_values(['timestamp','host','uid'],kind='stable')
        prefix.append(section); prefix_rows+=len(section)
        if prefix_rows>=4096: break
    replay=pd.concat(prefix,ignore_index=True).head(4096)
    indices=np.arange(first['start'],first['start']+len(replay)); test_indices=valid_split_indices(store,3)
    binary=replay.label.isin([0,1]).to_numpy(); position=np.searchsorted(test_indices,indices[binary])
    errors={}
    for mode,score_name in [('deep_full','deep_full'),('complement_union','complement_union')]:
        detector=FullLogGuardDetector(mode=mode); actual=detector.score_prepared(replay.drop(columns=['label']))
        reference=np.load(OUT/'scores'/(score_name+'_3.npy'),mmap_mode='r')[position]
        error=float(np.max(np.abs(actual.risk_score.to_numpy()[binary]-reference)))
        assert error<1e-3,(mode,error)
        errors[mode]=error
    tests['saved_models_without_labels_reproduce_scores']='PASS'
    whole=FullLogGuardDetector().score_prepared(replay.drop(columns=['label']))
    detector=FullLogGuardDetector(); middle=len(replay)//2
    left=detector.score_prepared(replay.iloc[:middle].drop(columns=['label']))
    right=detector.score_prepared(replay.iloc[middle:].drop(columns=['label']))
    chunks=pd.concat([left,right]).sort_values('uid'); single=whole.sort_values('uid')
    assert np.max(np.abs(chunks.risk_score.to_numpy()-single.risk_score.to_numpy()))<1e-3
    tests['state_survives_batch_and_timestamp_boundaries']='PASS'
    before=detector.last_timestamp
    try:
        detector.score_prepared(replay.head(1).drop(columns=['label']))
    except ValueError: pass
    else: raise AssertionError('과거 시각 입력을 거부하지 않았습니다.')
    assert detector.last_timestamp==before
    tests['out_of_order_input_rejected_without_state_change']='PASS'
    altered=replay.head(64).copy(); altered['label']=1-altered.label
    original=FullLogGuardDetector().score_prepared(replay.head(64))
    changed=FullLogGuardDetector().score_prepared(altered)
    assert np.allclose(original.risk_score,changed.risk_score,atol=1e-5)
    tests['ground_truth_columns_have_no_effect_on_inference']='PASS'
    # JSONL 기능 검사는 무해한 합성 입력이다. 실제 공격 성능과 혼동하지 않는다.
    demo=OUT/'demo'; demo.mkdir(parents=True,exist_ok=True)
    events=[]
    for i in range(3):
        events.append({'@timestamp':f'2026-12-08T09:00:0{i}Z','host':{'name':'DEMO-PC'},
            'event':{'code':1},'winlog':{'event_id':1,'channel':'Microsoft-Windows-Sysmon/Operational',
            'provider_name':'Microsoft-Windows-Sysmon','record_id':i+1},
            'process':{'name':'notepad.exe','pid':100+i,'entity_id':f'demo-{i}',
                       'command_line':'notepad.exe sample.txt'},'message':'Process created: notepad.exe sample.txt'})
    source=demo/'harmless_sample.jsonl'; source.write_text('\n'.join(json.dumps(e) for e in events)+'\n',encoding='utf-8')
    summary=predict_jsonl(source,demo/'harmless_predictions.jsonl',batch_size=2)
    assert summary['input_rows']==summary['scored_rows']==3 and not summary['event_sampling']
    tests['jsonl_CLI_scores_every_input_event']='PASS'
    acme=json.loads((OUT/'acme_complete.json').read_text())
    assert acme['raw_official_test_rows']==1092559 and acme['test_rows']==1092540
    assert acme['identical_duplicate_test_rows_removed']==19 and acme['id_overlap']==0
    assert acme['training_rows']==541959 and acme['row_limit'] is None
    acme_metrics=pd.read_csv(OUT/'acme_metrics.csv'); ac=acme_metrics[acme_metrics.split=='calibration']
    assert (ac.FPR<=ac.budget+1e-12).all()
    tests['ACME_full_scope_and_exact_duplicate_audit']='PASS'
    result={'checks':tests,'replay_max_absolute_error':errors,'archive_scope':coverage,
            'training_rows_per_epoch':expected,'test_rows':len(test_indices),'raw_command_execution':False}
    (OUT/'validation_checks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    whole.drop(columns=['text']).head(50).to_csv(demo/'actual_test_replay.csv',index=False,encoding='utf-8-sig')
    print(json.dumps(tests,ensure_ascii=False,indent=2),flush=True)
    return result

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    while not ((OUT/'evaluation_complete.json').exists() and (OUT/'acme_complete.json').exists()): time.sleep(2)
    validate_full_project()
