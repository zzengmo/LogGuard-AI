"""기존 DEDALE 테스트 전수 추론으로 실제 오탐·미탐을 설명한다. optimizer/backward 없음."""
from pathlib import Path
import collections,hashlib,json,sys,time
import numpy as np
import pandas as pd
from v2_pipeline import V2Store,family
from v2_predict import V2Detector
from v2_model import torch,DEVICE
from full_extract import ROOT

OUT=ROOT/'outputs/posttrain';CACHE=ROOT/'work/posttrain_sources'


def forward(model,arrays):
    with torch.inference_mode():return model(*[torch.from_numpy(a).to(DEVICE) for a in arrays]).cpu().numpy()


def main():
    detector=V2Detector();store=V2Store();cfg=detector.cfg
    score_path=CACHE/'dedale_v2_test_scores.npz'
    if score_path.exists():
        saved=np.load(score_path);indices=saved['indices'];scores=saved['scores']
    else:
        chunks=[];values=[];started=time.monotonic();seen=0
        for ix in store.chunks(3,256):
            if not np.all(store.a['source'][ix]==0):raise AssertionError('Unexpected non-DEDALE test source')
            chunks.append(ix);values.append(forward(detector.model,store.batch(ix,cfg)))
            seen+=len(ix)
            if seen%262144<256:print('DEDALE audit scored',seen,'elapsed seconds',round(time.monotonic()-started,1),flush=True)
        indices=np.concatenate(chunks);scores=np.concatenate(values)
        np.savez(score_path,indices=indices,scores=scores)
    y=store.a['label'][indices]==1;fam=store.a['family'][indices]
    thresholds=np.array([detector.thresholds[str(int(f))]['0.0001']['threshold'] for f in fam])
    pred=scores>=thresholds
    fp=indices[pred&~y];fn=indices[~pred&y];tp=int(np.sum(pred&y))
    assert (tp,len(fp),len(fn))==(601,295,102),(tp,len(fp),len(fn))
    targets=set(map(int,np.r_[fp,fn]));records=[]
    for part in store.manifest['parts']:
        relevant=sorted(i for i in targets if part['start']<=i<part['stop'])
        if not relevant:continue
        hour=part['name'].replace('dedale_','')
        frame=pd.read_parquet(ROOT/'work/full/raw'/(hour+'.parquet'))
        frame['timestamp']=pd.to_datetime(frame.timestamp,utc=True)
        frame=frame.sort_values(['timestamp','host','uid'],kind='stable').reset_index(drop=True)
        for i in relevant:
            row=frame.iloc[i-part['start']];pos=int(np.searchsorted(indices,i))
            record={'global_index':i,'error':'FP' if int(store.a['label'][i])==0 else 'FN',
                    'uid':row.uid,'timestamp':str(row.timestamp),'host':row.host,'event_code':str(row.event_code),
                    'process_name':row.process_name,'command':str(row.command)[:1500],
                    'history_count':int(np.sum(store.a['seq'][i]>=0)),'parent_available':bool(store.a['parent'][i]>=0 or store.a['hint'][i]>=0),
                    'score':float(scores[pos]),'threshold':float(thresholds[pos]),
                    'calibration_low_support':detector.thresholds[str(int(store.a['family'][i]))]['0.0001']['low_support']}
            arrays=store.batch(np.array([i]),cfg)
            isolated=list(arrays);isolated[3]=isolated[3].copy();isolated[3][:,1:]=-1;isolated[4]=np.zeros_like(isolated[4])
            current_score=float(forward(detector.model,isolated)[0])
            record.update(current_only_counterfactual_score=current_score,context_logit_delta=float(scores[pos])-current_score,
                          current_only_would_alert=current_score>=thresholds[pos])
            records.append(record)
    errors=pd.DataFrame(records);errors.to_csv(OUT/'dedale_error_cases.csv',index=False,encoding='utf-8-sig')
    f=errors[errors.error=='FP'];n=errors[errors.error=='FN']
    summary={'test_rows':len(indices),'test_positive':int(y.sum()),'TP':tp,'FP':len(fp),'FN':len(fn),
             'recall':tp/int(y.sum()),'precision':tp/(tp+len(fp)),
             'top_false_positive_processes':f.process_name.value_counts().head(12).to_dict(),
             'false_positive_event_codes':f.event_code.value_counts().to_dict(),
             'false_positives_with_low_calibration_support':int(f.calibration_low_support.sum()),
             'false_positives_with_history':int((f.history_count>0).sum()),
             'false_positives_cleared_in_current_only_counterfactual':int((~f.current_only_would_alert).sum()),
             'false_negatives_recovered_in_current_only_counterfactual':int(n.current_only_would_alert.sum()),
             'counterfactual_is_exploratory_not_a_recalibrated_policy':True,
             'thresholds_and_weights_changed':False,'training_performed':False}
    (OUT/'false_positive_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True);store.close()


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');main()
