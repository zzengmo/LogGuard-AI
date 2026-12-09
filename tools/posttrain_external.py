"""고정 모델·고정 임계값으로 미학습 외부 로그 전체를 비교한다. 재학습·외부 보정 없음."""
from pathlib import Path
import collections,hashlib,json,sys,time
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score,roc_auc_score
from full_extract import ROOT
from full_predict import FullLogGuardDetector
from v2_predict import V2Detector
from v2_pipeline import family

OUT=ROOT/'outputs/posttrain';SOURCE=ROOT/'work/posttrain_sources'


def main():
    protocol=json.loads((OUT/'external_protocol.json').read_text(encoding='utf-8'))
    for name,digest in protocol['frozen_v2_models'].items():
        assert hashlib.sha256((ROOT/'outputs/v2/models'/(name+'.pt')).read_bytes()).hexdigest()==digest
    labels=json.loads((SOURCE/'labels.json').read_text())
    factories={'v1_consensus':lambda:FullLogGuardDetector(mode='consensus',budget=.0001),
               'v2_nlp_context':lambda:V2Detector(model_name='nlp_context'),
               'v2_no_text_context':lambda:V2Detector(model_name='no_text_context')}
    all_metrics=[];default_predictions={};all_count={}
    for name,factory in factories.items():
        saved=SOURCE/(name+'_predictions.parquet')
        model=factory();start=time.monotonic()
        if saved.exists():
            frame=pd.read_parquet(saved)
        else:
            rows=[];pending=[]
            def emit(events):
                result=model.score_events(events)
                codes={}
                from full_extract import event_key
                for event in events:codes[event_key(event)]=event['winlog']['event_id']
                for row in result.to_dict('records'):
                    record={k:row[k] for k in ['uid','risk_score','past_event_count','parent_context_available']}
                    for budget in protocol['budgets']:
                        key=f'{budget:g}'
                        threshold=(float(model.policy['thresholds'][key]) if name=='v1_consensus'
                                   else float(model.thresholds[str(family(codes[row['uid']]))][key]['threshold']))
                        record['threshold_'+key]=threshold
                    rows.append(record)
            with (SOURCE/'events.jsonl').open(encoding='utf-8') as stream:
                for line in stream:
                    pending.append(json.loads(line))
                    if len(pending)>=128:
                        emit(pending);pending=[]
                        if len(rows)%8192==0:print(name,'scored',len(rows),'elapsed',round(time.monotonic()-start,1),flush=True)
                if pending:emit(pending)
            frame=pd.DataFrame(rows);frame.to_parquet(saved,index=False,compression='zstd')
        assert frame.uid.is_unique
        all_count[name]=len(frame)
        evaluation=frame[frame.uid.isin(labels)].copy()
        assert len(evaluation)==len(labels)
        y=evaluation.uid.map(labels).to_numpy(dtype=bool);scores=evaluation.risk_score.to_numpy()
        for budget in protocol['budgets']:
            pred=scores>=evaluation['threshold_'+f'{budget:g}'].to_numpy()
            tp=int(np.sum(pred&y));fp=int(np.sum(pred&~y));fn=int(np.sum(~pred&y));tn=int(np.sum(~pred&~y))
            all_metrics.append({'model':name,'budget':budget,'n':len(y),'positive':int(y.sum()),'negative':int((~y).sum()),
                                'TP':tp,'FP':fp,'FN':fn,'TN':tn,'recall':tp/max(1,tp+fn),'precision':tp/max(1,tp+fp),
                                'FPR':fp/max(1,fp+tn),'accuracy':(tp+tn)/len(y),
                                'AP_raw_score':average_precision_score(y,scores),'ROC_AUC_raw_score':roc_auc_score(y,scores),
                                'all_normal_accuracy':float((~y).mean()),'threshold_fit_on_external':False})
            if budget==protocol['default_budget']:
                default_predictions[name]=dict(zip(evaluation.uid,pred.astype(bool)))
        print(name,'complete',len(frame),'observed;',len(evaluation),'labelled',flush=True)
        del model
    metrics=pd.DataFrame(all_metrics);metrics.to_csv(OUT/'external_metrics.csv',index=False,encoding='utf-8-sig')
    default=metrics[metrics.budget==protocol['default_budget']].set_index('model')
    v1=default.loc['v1_consensus'];v2=default.loc['v2_nlp_context']
    promote=bool(v2.TP>=v1.TP and v2.FP<=v1.FP and (v2.TP>v1.TP or v2.FP<v1.FP))
    positive_ids={uid for uid,value in labels.items() if value==1}
    extra=sum(default_predictions['v2_nlp_context'][uid] and not default_predictions['v1_consensus'][uid] for uid in positive_ids)
    lost=sum(default_predictions['v1_consensus'][uid] and not default_predictions['v2_nlp_context'][uid] for uid in positive_ids)
    outcome={'source':protocol['external_source'],'training_performed':False,'external_calibration_performed':False,
             'protocol_sha256':hashlib.sha256((OUT/'external_protocol.json').read_bytes()).hexdigest(),
             'all_observed_events_scored':all_count,'unique_labeled_events':len(labels),
             'default_budget':protocol['default_budget'],'extra_positive_events_vs_v1':int(extra),'lost_positive_events_vs_v1':int(lost),
             'v2_dominates_v1_at_frozen_default':promote,'recommended_app_model':'v2' if promote else 'v1',
             'decision_basis':'Predeclared default-budget TP/FP dominance, not new thresholds tuned to this corpus.',
             'external_20_7_percent_direct_comparison_valid':False,
             'limitation':'Source-provided process-associated labels; new source, not a guarantee for new organizations or future attacks.'}
    (OUT/'external_summary.json').write_text(json.dumps(outcome,ensure_ascii=False,indent=2),encoding='utf-8')
    print(default[['TP','FP','FN','recall','precision','FPR']].to_string(),flush=True)
    print(json.dumps(outcome,indent=2),flush=True)


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');main()
