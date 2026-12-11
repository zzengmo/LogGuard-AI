"""사용자 학습 DEDALE 전용 v2와 고정 v1의 Cerberus 재평가. 학습·외부 보정·앱 변경 없음."""
from pathlib import Path
import argparse
import gc
import hashlib
import json
import math
import sys
import time

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve
import v2_dedale_only as trained
from dedale_io import atomic_json, retry_file_operation
from full_extract import event_key
from full_predict import FullLogGuardDetector
from v2_predict import V2Detector
from v2_pipeline import family
from fetch_posttrain_external import FILES, COMMIT

ROOT = trained.ROOT
SOURCE = ROOT / 'work/posttrain_sources'
CACHE = ROOT / 'work/v2_dedale_external'
OUT = ROOT / 'outputs/v2_dedale_only/external'
BUDGETS = [.01, .001, .0001]
DEFAULT = .0001
PRIMARY = ['v1_consensus', 'v2_dedale_only']
MODELS = ['v1_consensus', 'v1_nlp_single', 'v1_no_text_context', 'v2_dedale_only']
VERSION = 'dedale-only-external-fixed-models-1'


def read(path):
    return trained.core.read(path)


def digest(path):
    return trained.core.digest(path)


def save(path, value):
    return atomic_json(path, value)


def preserve_snapshot():
    paths = [ROOT / name.replace('\\', '/') for name in read(ROOT / 'outputs/final/frozen_artifacts.json')['sha256']]
    paths += list((ROOT / 'outputs/posttrain').glob('*'))
    paths += list(trained.OUT.glob('*.json')) + list(trained.OUT.glob('*.csv'))
    paths += list((trained.OUT / 'models').glob('*'))
    paths += [ROOT / 'tools' / name for name in ['full_extract.py', 'full_prepare.py', 'full_features.py',
                'full_train.py', 'full_predict.py', 'full_windows.py', 'v2_predict.py',
                'posttrain_prepare_external.py', 'read_external_evtx.ps1']]
    return {p.relative_to(ROOT).as_posix(): digest(p) for p in sorted(set(paths)) if p.is_file()}


def label_map_from_join(path):
    frame = pd.read_csv(path)
    frame = frame[frame.status == 'matched']
    if frame.groupby('uid').label.nunique().gt(1).any():
        raise ValueError('같은 외부 UID에 정답이 충돌합니다.')
    return {str(uid): int(label) for uid, label in zip(frame.uid, frame.label)}


def freeze_protocol():
    trained.verify_frozen()
    plan, _ = trained.source_plan()
    signature, training_protocol = trained.run_signature(trained.config(), plan)
    completed = trained.verify_completion(signature)
    if read(trained.OUT / 'training_protocol.json') != training_protocol:
        raise ValueError('사용자 학습 프로토콜과 현재 코드가 다릅니다.')
    if completed['rulepilot_rows'] or completed['cerberus_rows']:
        raise ValueError('DEDALE 전용 학습 여부를 확인할 수 없습니다.')
    for _, name, expected in FILES:
        if digest(SOURCE / name) != expected:
            raise ValueError('외부 원본 해시가 다릅니다: ' + name)
    audit = read(OUT / 'external_data_audit.json')
    if audit != read(ROOT / 'outputs/posttrain/external_data_audit.json'):
        raise ValueError('이전 평가와 외부 정답 연결 모집단이 다릅니다.')
    labels = {str(k): int(v) for k, v in read(SOURCE / 'labels.json').items()}
    if labels != label_map_from_join(ROOT / 'outputs/posttrain/external_label_join.csv'):
        raise ValueError('외부 UID별 정답이 이전 평가와 다릅니다.')
    if labels != label_map_from_join(OUT / 'external_label_join.csv'):
        raise ValueError('새 정답 연결 감사와 실제 평가 정답이 다릅니다.')
    bundle = trained.core.torch.load(trained.OUT / 'models/nlp_context.pt', map_location='cpu', weights_only=True)
    if bundle['signature'] != signature:
        raise ValueError('새 v2 가중치 서명이 다릅니다.')
    # Read frozen v1 scalar policies without fitting anything to external labels.
    import joblib
    v1_bundle = joblib.load(ROOT / 'outputs/full/models/deployment_bundle.joblib')
    v1_policy = read(ROOT / 'outputs/release/operational_policy.json')
    snapshot = preserve_snapshot()
    protocol = {
        'version': VERSION, 'source': audit['source'], 'source_commit': COMMIT,
        'model_comparison': MODELS, 'primary_models': PRIMARY,
        'training_signature': signature, 'v2_training_sources': ['dedale'],
        'v2_model_sha256': completed['models']['nlp_context'],
        'v2_deployment_sha256': digest(trained.OUT / 'deployment.json'),
        'v2_training_protocol_sha256': digest(trained.OUT / 'training_protocol.json'),
        'v1_policy_sha256': digest(ROOT / 'outputs/release/operational_policy.json'),
        'v1_consensus_thresholds': v1_policy['thresholds'],
        'v1_component_thresholds': {name: v1_bundle['thresholds'][name] for name in ['deep_full', 'deep_struct_context']},
        'budgets': BUDGETS, 'default_budget': DEFAULT,
        'source_sha256': {name: digest(SOURCE / name) for name in ['NLME.csv', 'NLME_EVTX.zip', 'events.jsonl', 'labels.json']},
        'data_audit': audit, 'batch_size': 128, 'row_sampling': False,
        'context': 'same original observations; strictly past within host; unlabeled events are context only',
        'external_labels_passed_to_model': False, 'external_threshold_fit': False,
        'training_performed': False, 'optimizer_steps': 0,
        'previously_observed_benchmark': True, 'new_blind_test': False,
        'app_changed': False, 'architecture_only_ablation': False,
        'retrospective_ROC': 'raw scores and default-policy decision margins; labels used only for ranking diagnostics, never deployment',
        'limitations': ['Author-supplied process-associated labels; not independent attack counts.',
                        'Ambiguous CSV matches are excluded from metrics and remain unlabeled context.',
                        'Fixed calibration budget does not guarantee equal external FP or FPR.',
                        'This known benchmark does not establish performance in all new environments.'],
        'code_sha256': {name: digest(ROOT / 'tools' / name) for name in [
            'evaluate_dedale_external.py', 'posttrain_prepare_external.py', 'v2_predict.py', 'full_predict.py']},
        'preserved_sha256': snapshot,
    }
    path = OUT / 'external_protocol.json'
    if path.exists() and read(path) != protocol:
        raise ValueError('기존 외부 실험과 입력·모델·코드가 다릅니다. 결과를 자동 덮어쓰지 않습니다.')
    save(path, protocol)
    return protocol, labels


def prediction_signature(protocol, name):
    return hashlib.sha256(json.dumps({'protocol': protocol, 'job': name}, sort_keys=True).encode()).hexdigest()


def score_all(protocol, name):
    signature = prediction_signature(protocol, name)
    path = CACHE / (name + '_predictions.parquet')
    meta = path.with_suffix('.json')
    if path.exists() and meta.exists():
        saved = read(meta)
        if saved['signature'] != signature or saved['sha256'] != digest(path):
            raise ValueError('이 외부 실험의 예측 캐시가 다릅니다: ' + name)
        return pd.read_parquet(path), saved['seconds']
    model = (FullLogGuardDetector(mode='consensus', budget=DEFAULT) if name == 'v1_consensus'
             else V2Detector(folder=trained.OUT, model_name='nlp_context', budget=DEFAULT))
    started = time.monotonic()
    rows, pending = [], []

    def emit(events):
        if any('label' in event or 'node_id' in event or 'parent_node_id' in event for event in events):
            raise ValueError('정답/그래프 주석이 모델 입력에 섞였습니다.')
        identities = {event_key(event): event for event in events}
        result = model.score_events(events)
        if not result.uid.is_unique or set(result.uid) != set(identities):
            raise ValueError('입력과 출력 UID가 일치하지 않습니다.')
        for row in result.to_dict('records'):
            event = identities[row['uid']]
            code = event['winlog']['event_id']
            saved = {k: row[k] for k in ['uid', 'risk_score', 'past_event_count', 'parent_context_available']}
            saved.update(host=str(event['host']['name']).lower(), event_code=str(code))
            if name == 'v1_consensus':
                saved.update(deep_score=row['deep_score'], context_score=row['context_score'])
            for budget in protocol['budgets']:
                key = f'{budget:g}'
                saved['threshold_' + key] = (float(model.policy['thresholds'][key]) if name == 'v1_consensus'
                                            else float(model.thresholds[str(family(code))][key]['threshold']))
            rows.append(saved)

    with (SOURCE / 'events.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            pending.append(json.loads(line))
            if len(pending) == protocol['batch_size']:
                emit(pending)
                pending = []
                if len(rows) % 8192 == 0:
                    elapsed = round(time.monotonic() - started, 1)
                    progress = {'model': name, 'scored': len(rows), 'total': protocol['data_audit']['unique_observed_events'], 'seconds': elapsed}
                    save(OUT / 'inference_progress.json', progress)
                    print(json.dumps(progress), flush=True)
        if pending:
            emit(pending)
    frame = pd.DataFrame(rows)
    if len(frame) != protocol['data_audit']['unique_observed_events'] or not frame.uid.is_unique:
        raise ValueError('모든 외부 원본 이벤트를 점수화하지 못했습니다.')
    CACHE.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix('.parquet.partial')
    frame.to_parquet(temporary, index=False, compression='zstd')
    retry_file_operation(lambda: temporary.replace(path))
    seconds = round(time.monotonic() - started, 3)
    save(meta, {'signature': signature, 'sha256': digest(path), 'rows': len(frame), 'seconds': seconds})
    del model
    gc.collect()
    print(name, 'complete:', len(frame), 'events;', seconds, 'seconds', flush=True)
    return frame, seconds


def binary_metrics(y, prediction):
    y = np.asarray(y, dtype=bool)
    prediction = np.asarray(prediction, dtype=bool)
    tp, fp = int(np.sum(y & prediction)), int(np.sum(~y & prediction))
    fn, tn = int(np.sum(y & ~prediction)), int(np.sum(~y & ~prediction))
    return {'n': len(y), 'positive': int(y.sum()), 'negative': int((~y).sum()),
            'TP': tp, 'FP': fp, 'FN': fn, 'TN': tn, 'recall': tp / (tp + fn) if tp + fn else None,
            'precision': tp / (tp + fp) if tp + fp else None, 'FPR': fp / (fp + tn) if fp + tn else None,
            'FP_per_10000': 10000 * fp / (fp + tn) if fp + tn else None}


def retrospective_points(y, scores, model, score_kind):
    fpr, tpr, thresholds = roc_curve(y, scores, drop_intermediate=False)
    positives, negatives = int(np.sum(y)), int(np.sum(~y))
    fp, tp = np.rint(fpr * negatives).astype(int), np.rint(tpr * positives).astype(int)
    rows = []
    for budget in BUDGETS:
        cap = int(math.floor(budget * negatives))
        valid = np.flatnonzero(fp <= cap)
        best = valid[np.argmax(tp[valid])]
        rows.append({'model': model, 'score_kind': score_kind, 'target_actual_FPR': budget,
                     'FP_budget': cap, 'FP': int(fp[best]), 'TP': int(tp[best]),
                     'recall': float(tpr[best]), 'actual_FPR': float(fpr[best]),
                     'retrospective_only': True, 'applied_to_app': False})
    return rows


def compare_frames(v1, v2, labels, protocol):
    if set(v1.uid) != set(v2.uid) or not v1.uid.is_unique or not v2.uid.is_unique:
        raise ValueError('v1/v2의 관측 이벤트 모집단이 다릅니다.')
    uids = sorted(labels)
    if not set(uids).issubset(set(v1.uid)):
        raise ValueError('일부 정답 이벤트가 점수화되지 않았습니다.')
    a, b = v1.set_index('uid').loc[uids], v2.set_index('uid').loc[uids]
    if not a.host.equals(b.host):
        raise ValueError('호스트 메타데이터가 일치하지 않습니다.')
    y = np.array([labels[uid] for uid in uids], dtype=bool)
    specs = {
        'v1_consensus': (a, 'risk_score', None),
        'v1_nlp_single': (a, 'deep_score', 'deep_full'),
        'v1_no_text_context': (a, 'context_score', 'deep_struct_context'),
        'v2_dedale_only': (b, 'risk_score', None),
    }
    metrics, retrospective, predictions = [], [], {}
    for model, (frame, column, component) in specs.items():
        scores = frame[column].to_numpy(dtype=float)
        if not np.isfinite(scores).all():
            raise ValueError('유효하지 않은 추론 점수입니다.')
        for budget in BUDGETS:
            key = f'{budget:g}'
            thresholds = (np.full(len(y), protocol['v1_component_thresholds'][component][key]) if component
                          else frame['threshold_' + key].to_numpy(dtype=float))
            pred = scores >= thresholds
            predictions[(model, budget)] = pred
            metrics.append({'model': model, 'budget': budget, **binary_metrics(y, pred),
                            'AP_raw_score': float(average_precision_score(y, scores)),
                            'ROC_AUC_raw_score': float(roc_auc_score(y, scores)), 'threshold_fit_on_external': False})
            if budget == DEFAULT:
                retrospective += retrospective_points(y, scores, model, 'raw_score')
                retrospective += retrospective_points(y, scores - thresholds, model, 'default_policy_margin')
    paired, by_host = [], []
    for budget in BUDGETS:
        old, new = predictions[('v1_consensus', budget)], predictions[('v2_dedale_only', budget)]
        paired.append({'budget': budget, 'extra_TP': int(np.sum(y & ~old & new)),
                       'lost_TP': int(np.sum(y & old & ~new)), 'shared_TP': int(np.sum(y & old & new)),
                       'removed_FP': int(np.sum(~y & old & ~new)), 'added_FP': int(np.sum(~y & ~old & new)),
                       'shared_FP': int(np.sum(~y & old & new))})
        for host in sorted(a.host.unique()):
            mask = a.host.to_numpy() == host
            for model in MODELS:
                by_host.append({'host': host, 'model': model, 'budget': budget,
                                **binary_metrics(y[mask], predictions[(model, budget)][mask])})
    return pd.DataFrame(metrics), pd.DataFrame(paired), pd.DataFrame(retrospective), pd.DataFrame(by_host)


def chart(metrics):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    default = metrics[metrics.budget == DEFAULT].set_index('model').loc[PRIMARY]
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.8), constrained_layout=True)
    names = ['v1 consensus', 'v2 DEDALE only']
    for axis, key, title in zip(axes, ['recall', 'FPR', 'precision'], ['Detection rate', 'Actual false-positive rate', 'Alert precision']):
        values = default[key].to_numpy() * 100
        axis.barh(names[::-1], values[::-1], color=['#E48544', '#294969'], height=.48)
        axis.set_title(title)
        axis.set_xlim(0, max(15, float(values.max()) * 1.35))
        axis.set_xlabel('%')
        for i, value in enumerate(values[::-1]):
            axis.text(value + max(15, values.max()) * .025, i, f'{value:.2f}%', va='center')
        axis.spines[['top', 'right']].set_visible(False)
        axis.set_axisbelow(True)
        axis.grid(axis='x', alpha=.15)
    fig.suptitle('Cerberus Trace | fixed calibration budget 0.01% | 64,538 labeled events', fontsize=11)
    fig.savefig(OUT / 'external_comparison.png', dpi=180)
    plt.close(fig)


def evaluate():
    OUT.mkdir(parents=True, exist_ok=True)
    protocol, labels = freeze_protocol()
    print('Frozen protocol: DEDALE-only weights and DEDALE thresholds; no external fitting.', flush=True)
    v1, v1_seconds = score_all(protocol, 'v1_consensus')
    v2, v2_seconds = score_all(protocol, 'v2_dedale_only')
    metrics, paired, retrospective, by_host = compare_frames(v1, v2, labels, protocol)
    legacy = pd.read_csv(ROOT / 'outputs/posttrain/external_metrics.csv')
    replay = []
    for budget in BUDGETS:
        previous = legacy[(legacy.model == 'v1_consensus') & (legacy.budget == budget)].iloc[0]
        current = metrics[(metrics.model == 'v1_consensus') & (metrics.budget == budget)].iloc[0]
        replay.append({'budget': budget, 'counts_match': all(int(previous[k]) == int(current[k]) for k in ['TP', 'FP', 'FN', 'TN'])})
    for name, frame in [('external_metrics.csv', metrics), ('paired_changes.csv', paired),
                        ('retrospective_roc.csv', retrospective), ('external_by_host.csv', by_host)]:
        frame.to_csv(OUT / name, index=False, encoding='utf-8-sig')
    chart(metrics)
    if preserve_snapshot() != protocol['preserved_sha256']:
        raise ValueError('기존 모델·정책·내부 결과·과거 외부 결과가 변경됐습니다.')
    default = metrics[metrics.budget == DEFAULT].set_index('model')
    old, new = default.loc['v1_consensus'], default.loc['v2_dedale_only']
    summary = {'state': 'external_evaluation_complete', 'source': protocol['source'],
               'training_signature': protocol['training_signature'],
               'v2_model_sha256': protocol['v2_model_sha256'], 'new_model_is_dedale_only': True,
               'all_observed_events_scored_per_model': len(v1), 'evaluated_labeled_events': len(labels),
               'positive': int(new.positive), 'negative': int(new.negative), 'default_budget': DEFAULT,
               'default_metrics': {name: {k: (None if pd.isna(default.loc[name, k]) else float(default.loc[name, k])) if k in ['recall', 'precision', 'FPR']
                                          else int(default.loc[name, k]) for k in ['TP', 'FP', 'FN', 'TN', 'recall', 'precision', 'FPR']}
                                   for name in MODELS},
               'paired_default': paired[paired.budget == DEFAULT].iloc[0].to_dict(),
               'v2_TP_FP_dominates_v1_at_default': bool(new.TP >= old.TP and new.FP <= old.FP and (new.TP > old.TP or new.FP < old.FP)),
               'v1_replay': replay, 'inference_seconds': {'v1': v1_seconds, 'v2': v2_seconds},
               'legacy_artifacts_unchanged': True, 'training_performed': False, 'external_threshold_fit': False,
               'new_blind_test': False, 'app_changed': False, 'limitations': protocol['limitations']}
    save(OUT / 'external_summary.json', summary)
    files = ['external_protocol.json', 'external_metrics.csv', 'paired_changes.csv', 'retrospective_roc.csv',
             'external_by_host.csv', 'external_summary.json', 'external_comparison.png', 'external_data_audit.json', 'external_label_join.csv']
    save(OUT / 'completion.json', {'state': 'verified_external_evaluation_complete',
              'training_performed': False, 'optimizer_steps': 0, 'external_threshold_fit': False,
              'legacy_artifacts_unchanged': True, 'artifacts_sha256': {name: digest(OUT / name) for name in files}})
    print(metrics[metrics.budget == DEFAULT][['model', 'TP', 'FP', 'FN', 'recall', 'precision', 'FPR']].to_string(index=False), flush=True)
    print('EXTERNAL EVALUATION COMPLETE:', str(OUT), flush=True)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare', action='store_true', help='기존 고정 원본을 읽어 EVTX/CSV 정답 연결; 다운로드는 별도')
    parser.add_argument('--evaluate', action='store_true', help='고정 모델 추론·비교. 학습은 하지 않는다.')
    args = parser.parse_args(argv)
    if args.prepare:
        import posttrain_prepare_external as prepare
        original_source, original_out = prepare.SOURCE, prepare.OUT
        try:
            prepare.SOURCE, prepare.OUT = SOURCE, OUT
            prepare.main()
        finally:
            prepare.SOURCE, prepare.OUT = original_source, original_out
    if args.evaluate:
        evaluate()
    if not args.prepare and not args.evaluate:
        print(json.dumps({'trained_model': str(trained.OUT), 'output': str(OUT),
                          'source_ready': (SOURCE / 'events.jsonl').exists(), 'training_performed': False,
                          'evaluate_command': '.\\.venv\\Scripts\\python.exe tools\\evaluate_dedale_external.py --evaluate'}, indent=2))


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
