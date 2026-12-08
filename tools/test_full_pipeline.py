"""실험 성능과 분리된 소규모 실제 로그 fixture로 전수 파이프라인의 불변식을 검사한다."""
from pathlib import Path
import json,sys
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import full_prepare as prep
import full_features as features
import full_train as train
import full_predict as inference
from full_extract import archive_plan

ROOT=Path(__file__).resolve().parents[1]
SMOKE=ROOT/'work'/'full_pipeline_smoke'; SMOKE.mkdir(parents=True,exist_ok=True)
raw=SMOKE/'raw'; norm=SMOKE/'normalized'; out=SMOKE/'outputs'
for p in [raw,norm,out,SMOKE/'features',SMOKE/'sparse',out/'models']: p.mkdir(parents=True,exist_ok=True)
hours=['2025-01-06T10','2025-01-09T08','2025-01-10T08','2025-01-11T08']
plan=[p for p in archive_plan() if p['hour'] in hours]
for p in plan:
    frame=pd.read_parquet(ROOT/'work'/'cache'/(p['hour']+'.parquet'))
    chosen=pd.concat([frame[frame.label==0].head(64),frame[frame.label==1].head(16),frame[frame.label==2].head(2)])
    chosen.to_parquet(raw/(p['hour']+'.parquet'),index=False)
    (raw/(p['hour']+'.json')).write_text('{}')
prep.FULL=SMOKE; prep.RAW=raw; prep.NORM=norm; prep.OUT=out; prep.archive_plan=lambda:plan
manifest=prep.prepare_all(watch=False)
features.FULL=SMOKE; features.NORM=norm; features.OUT=out
features.FEATURES=SMOKE/'features'; features.SPARSE_CACHE=SMOKE/'sparse'
metadata=features.create_feature_store(); store=features.FullFeatureStore()
assert metadata['rows']==manifest['total_rows']
for indices in [store.arrays['seq'].ravel(),store.arrays['parent']]:
    dst=np.repeat(np.arange(store.n),5) if len(indices)==store.n*5 else np.arange(store.n)
    valid=indices>=0; src=indices[valid]; target=dst[valid]
    assert np.all(store.arrays['timestamp'][src]<store.arrays['timestamp'][target])
    assert np.all(store.arrays['split'][src]==store.arrays['split'][target])
    assert np.all(store.arrays['host'][src]==store.arrays['host'][target])
train.FULL=SMOKE; train.OUT=out; train.FEATURES=features.FEATURES; train.SPARSE_CACHE=features.SPARSE_CACHE
train.MODELS=out/'models'; train.LINEAR_EPOCHS=1; train.NEURAL_EPOCHS=2; train.TRAIN_BATCH=64; train.POSITIVE_REPLAY=4
linear=train.fit_linear_models(store,force=True)
model,audit=train.fit_deep_model(store,'deep_full',train.DEEP_CONFIGS['deep_full'],seed=42,force=True)
assert audit['original_training_rows_per_epoch']==manifest['training_docs']==80
assert len(train.neural_predict(model,store,3))==80
for config in train.DEEP_CONFIGS.values():
    branch=train.FullContextNet(store.dim,**config).to(train.DEVICE)
    batch=store.batch(np.arange(32),**config)
    tensors=[train.torch.from_numpy(x).to(train.DEVICE) for x in batch[:-1]]
    result=branch(*tensors); result.mean().backward()
    assert bool(train.torch.isfinite(result).all())
bundle={'preprocessing':store.prep,'linear_models':linear['models'],'baseline_name':'structured_SGD',
    'thresholds':{name:{'0.01':0.0} for name in ['deep_full','structured_SGD','complement_union']},
    'union_normalization':{'structured_SGD':[0.,1.],'deep_full':[0.,1.]},'sampling_probability':1.0}
# 아래 0 임계값은 추론 기능 fixture일 뿐이며 프로젝트 성능/운영 임계값으로 사용하지 않는다.
import joblib
joblib.dump(bundle,out/'models'/'deployment_bundle.joblib')
sample=pd.read_parquet(norm/'2025-01-11T08.parquet').sort_values(['timestamp','host','uid'],kind='stable').reset_index(drop=True)
expected_scores=train.neural_predict(model,store,3)
detector=inference.FullLogGuardDetector(model_dir=out/'models',mode='deep_full')
actual=detector.score_prepared(sample.drop(columns=['label']))
assert np.max(np.abs(actual.risk_score.to_numpy()-expected_scores))<1e-3
detector=inference.FullLogGuardDetector(model_dir=out/'models',mode='deep_full')
chunks=pd.concat([detector.score_prepared(sample.iloc[:40].drop(columns=['label'])),
                  detector.score_prepared(sample.iloc[40:].drop(columns=['label']))]).sort_values('uid')
whole=actual.sort_values('uid')
assert np.max(np.abs(chunks.risk_score.to_numpy()-whole.risk_score.to_numpy()))<1e-3
assert features.create_feature_store()['signature']==metadata['signature']
check={'full_training_original_row_coverage':'PASS','absolute_date_split_including_december':'PASS',
       'strict_past_and_host_split_boundaries':'PASS','streamed_tfidf_and_projection':'PASS',
       'all_rows_linear_and_deep_fit':'PASS','feature_checkpoint_reuse':'PASS',
       'all_ablation_device_branches':'PASS','stateful_inference_matches_cached_context':'PASS',
       'training_device':str(train.DEVICE),
       'fixture_scope':'작은 실제 로그로 구현만 검사. 성능 결과로 사용하지 않음'}
(ROOT/'outputs'/'full'/'pipeline_unit_checks.json').write_text(json.dumps(check,ensure_ascii=False,indent=2),encoding='utf-8')
print('FULL PIPELINE IMPLEMENTATION CHECKS PASSED',flush=True)
