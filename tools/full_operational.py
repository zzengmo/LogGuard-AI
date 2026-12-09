"""두 고정 모델의 합의 점수를 보정 구간에서만 보정하고 오탐/누락을 전수 평가한다."""
import hashlib
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from full_extract import ROOT, OUT
from full_features import FullFeatureStore
from full_evaluate import threshold_for_budget, classification_metrics, valid_split_indices
from full_prepare import FPR_BUDGETS

DEST=ROOT/'outputs/release'
COMPONENTS=['deep_full','deep_struct_context']


def build_operational_policy():
    DEST.mkdir(parents=True,exist_ok=True)
    store=FullFeatureStore()
    cal_ix=valid_split_indices(store,2)
    y_cal=store.arrays['label'][cal_ix]
    normalization={}; cal=[]
    model_hashes={name:hashlib.sha256((OUT/'models'/f'{name}_seed42.pt').read_bytes()).hexdigest() for name in COMPONENTS}
    for name in COMPONENTS:
        values=np.load(OUT/'scores'/f'{name}_2.npy',mmap_mode='r')
        background=values[y_cal==0]
        center=float(np.median(background)); scale=max(float(np.std(background)),1e-6)
        normalization[name]=[center,scale]
        cal.append((values-center)/scale)
    cal_score=np.minimum.reduce(cal)
    policy={'version':'consensus-calibration-v1','components':COMPONENTS,
        'combine':'minimum of standardized component logits',
        'normalization':normalization,'thresholds':{f'{b:g}':threshold_for_budget(cal_score[y_cal==0],b) for b in FPR_BUDGETS},
        'default_budget':.0001,'default_budget_reason':'fixed conservative operating profile; not selected using test labels',
        'fit_split':'calibration background only','model_sha256':model_hashes,
        'score_manifest_sha256':hashlib.sha256((OUT/'scores/manifest.json').read_bytes()).hexdigest(),
        'test_used_for_threshold_fit':False,'event_scoring': 'all events; no allowlist or label-dependent suppression',
        'known_test_exposure':'exploratory extension after inspecting original test results',
        'grouping':{'window_seconds':300,'key':'host, process name, normalized text',
                    'raw_events_preserved':True}}
    # 신규 테스트 값을 읽기 전에 정책을 동결한다.
    path=DEST/'operational_policy.json'
    if path.exists() and json.loads(path.read_text(encoding='utf-8'))!=policy:
        raise RuntimeError('보정 정책이 바뀌었습니다. 기존 파일을 덮어쓰지 말고 버전을 분리하세요.')
    path.write_text(json.dumps(policy,ensure_ascii=False,indent=2),encoding='utf-8')
    rows=[]
    for code,split in [(1,'tune'),(2,'calibration'),(3,'test')]:
        ix=valid_split_indices(store,code); y=store.arrays['label'][ix]
        score=np.minimum.reduce([(np.load(OUT/'scores'/f'{name}_{code}.npy',mmap_mode='r')-normalization[name][0])/normalization[name][1] for name in COMPONENTS])
        for budget in FPR_BUDGETS:
            result=classification_metrics(y,score,policy['thresholds'][f'{budget:g}'],budget)
            rows.append({'model':'consensus','split':split,'budget':budget,**result})
        np.save(ROOT/'work/release'/f'consensus_{code}.npy',score)
    metrics=pd.DataFrame(rows)
    metrics.to_csv(DEST/'operational_metrics.csv',index=False,encoding='utf-8-sig')
    reference=pd.read_csv(OUT/'dedale_metrics.csv')
    all_metrics=pd.concat([reference,metrics],ignore_index=True)
    comparison=all_metrics[(all_metrics.split=='test') & all_metrics.model.isin(['deep_full','deep_struct_context','deep_struct_current','complement_union','consensus'])]
    comparison.to_csv(DEST/'operational_comparison.csv',index=False,encoding='utf-8-sig')
    original=reference[(reference.model=='deep_full') & (reference.split=='test') & (reference.budget==.01)].iloc[0]
    chosen=metrics[(metrics.split=='test') & (metrics.budget==policy['default_budget'])].iloc[0]
    summary={'policy':'consensus','budget':policy['default_budget'],'original_reference_budget':.01,
        'original_TP':int(original.TP),'original_FP':int(original.FP),
        'TP':int(chosen.TP),'FP':int(chosen.FP),'FN':int(chosen.FN),
        'recall':float(chosen.recall),'precision':float(chosen.precision),'FPR':float(chosen.FPR),
        'FP_reduction_vs_original_1pct':float(1-chosen.FP/original.FP),
        'additional_missed_events_vs_original':int(original.TP-chosen.TP),
        'comparison_note':'Different calibration budgets: this is an operating tradeoff, not NLP gain at equal FPR.'}
    (DEST/'operational_summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print(metrics[metrics.split=='test'][['budget','TP','FP','FN','recall','precision','FPR']].to_string(index=False),flush=True)
    return summary


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    (ROOT/'work/release').mkdir(parents=True,exist_ok=True)
    build_operational_policy()
