"""학습 완료 모델의 문맥 오탐·저장 추론 일치를 점검한다. 학습을 호출하지 않는다."""
from pathlib import Path
import copy, hashlib, json, sys
import numpy as np
import pandas as pd
from v2_predict import V2Detector
from v2_pipeline import V2Store
from v2_model import torch, DEVICE
from full_extract import ROOT

OUT=ROOT/'outputs/posttrain';OUT.mkdir(parents=True,exist_ok=True)


def main():
    completion=json.loads((ROOT/'outputs/v2/training_complete.json').read_text(encoding='utf-8'))
    protocol={'training_executed_by_agent':False,'trained_signature':completion['signature'],
              'frozen_v2_models':completion['models'],
              'external_source':'https://github.com/bazz-066/cerberus-trace',
              'external_commit':'69933c61491fa966068c44c11172889898fbe789',
              'csv_sha256':'f63d2725db0d3b2fd6d7bb78b73542c4fe1a8eacd08537471bf33bca6d0463d3',
              'evtx_zip_sha256':'4d510dcfe661ea25bc7517fbca0f346f286162f17215f7fb1c8361ffcc13be24',
              'population':'Entire NLME CSV, author-provided binary labels; no outcome-based scenario selection.',
              'label_join':'host + EventID + EventData.UtcTime + process GUID, disambiguated by shared observed image/target fields; ambiguous matches excluded from metrics, preserved as context.',
              'budgets':[.01,.001,.0001],'default_budget':.0001,
              'models':['v1_consensus','v2_nlp_context','v2_no_text_context'],
              'exclusions_from_input':['label','node_id','parent_node_id','RuleName','PE-sieve flags'],
              'external_used_for_training':False,'external_threshold_fit':False,
              'app_promotion_rule':'At frozen default budget: v2 TP >= v1 TP and v2 FP <= v1 FP, at least one strict improvement; otherwise retain v1 default and expose v2 as evaluated optional mode.',
              'limitations':['Single new public corpus; supplied label provenance is incompletely documented.',
                             'CSV omits command lines; primary view joins original EVTX when unambiguous.',
                             'Calibration budget is not a guarantee of external FPR.']}
    target=OUT/'external_protocol.json'
    if target.exists():assert json.loads(target.read_text(encoding='utf-8'))==protocol
    else:target.write_text(json.dumps(protocol,ensure_ascii=False,indent=2),encoding='utf-8')
    print('External protocol frozen before scoring.',flush=True)
    events=[json.loads(line) for line in (ROOT/'outputs/full/demo/harmless_sample.jsonl').open(encoding='utf-8')]
    detector=V2Detector();full=detector.score_events(copy.deepcopy(events))
    isolated=pd.concat([V2Detector().score_events([copy.deepcopy(event)]) for event in events],ignore_index=True)
    rows=[]
    for mode,frame in [('past_context',full),('isolated_current',isolated)]:
        for row in frame.to_dict('records'):
            rows.append({k:row[k] for k in ['uid','risk_score','threshold','alert','past_event_count','calibration_low_support'] }|{'condition':mode})
    pd.DataFrame(rows).to_csv(OUT/'benign_context_probe.csv',index=False,encoding='utf-8-sig')
    # Cached test features vs the saved, label-free runtime on the same beginning of test.
    with V2Store() as store:
        part=next(p for p in store.manifest['parts'] if p['role']==3 and p['stop']>p['start'])
        count=min(128,part['stop']-part['start'])
        raw_name=part['name'].replace('dedale_','')
        raw=pd.read_parquet(ROOT/'work/full/raw'/(raw_name+'.parquet'))
        raw['timestamp']=pd.to_datetime(raw.timestamp,utc=True)
        raw=raw.sort_values(['timestamp','host','uid'],kind='stable').head(count)
        records=raw.drop(columns=['label']).to_dict('records')
        for row in records:row['timestamp']=str(row['timestamp'])
        checks={}
        for mode in ['nlp_context','no_text_context']:
            detector=V2Detector(model_name=mode)
            arrays=store.batch(np.arange(part['start'],part['start']+count),detector.cfg)
            with torch.inference_mode():
                reference=detector.model(*[torch.from_numpy(x).to(DEVICE) for x in arrays]).cpu().numpy()
            actual=detector.score_events(copy.deepcopy(records))
            assert actual.uid.tolist()==raw.uid.tolist()
            difference=float(np.max(np.abs(reference-actual.risk_score.to_numpy())))
            split=V2Detector(model_name=mode)
            chunked=pd.concat([split.score_events(copy.deepcopy(records[i:i+19])) for i in range(0,count,19)],ignore_index=True)
            boundary_error=float(np.max(np.abs(chunked.risk_score.to_numpy()-actual.risk_score.to_numpy())))
            assert difference<1e-3 and boundary_error<1e-3,(mode,difference,boundary_error)
            checks[mode]={'rows':count,'offline_runtime_max_error':difference,'chunk_boundary_max_error':boundary_error}
    report={'inference_parity':checks,'synthetic_probe_rows':len(events),
            'synthetic_context_alerts':int(full.alert.sum()),'synthetic_isolated_alerts':int(isolated.alert.sum()),
            'synthetic_probe_is_not_a_population_FPR_estimate':True,
            'source_model_hashes_unchanged':True,'training_executed_by_agent':False}
    for name,digest in completion['models'].items():
        assert hashlib.sha256((ROOT/'outputs/v2/models'/(name+'.pt')).read_bytes()).hexdigest()==digest
    (OUT/'diagnostics.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps(report,indent=2),flush=True)


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');main()
