"""Collect final evidence with frozen models. Does not fit or calibrate anything."""
from pathlib import Path
import hashlib
import json
import tempfile

import pandas as pd

from full_extract import ROOT

OUT = ROOT / 'outputs/final'


def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def save(name, value):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_hashes():
    completion = read('outputs/v2/training_complete.json')
    protocol = read('outputs/v2/training_protocol.json')
    checks = {}
    for name, expected in completion['models'].items():
        path = ROOT / 'outputs/v2/models' / (name + '.pt')
        checks[str(path.relative_to(ROOT))] = sha(path)
        assert checks[str(path.relative_to(ROOT))] == expected
    for name, expected in protocol['code_sha256'].items():
        path = ROOT / 'tools' / name
        checks[str(path.relative_to(ROOT))] = sha(path)
        assert checks[str(path.relative_to(ROOT))] == expected
    assert read('configs/v2.json') == protocol['config']
    deployment = read('outputs/posttrain/app_deployment.json')
    assert deployment['weights'] == completion['models']
    for name in ['outputs/v2/deployment.json', 'outputs/v2/training_protocol.json',
                 'outputs/release/operational_policy.json', 'configs/v2.json',
                 'outputs/full/models/deployment_bundle.joblib',
                 'outputs/full/models/deep_full_seed42.pt',
                 'outputs/full/models/deep_struct_context_seed42.pt',
                 'outputs/full/models/deep_struct_current_seed42.pt']:
        checks[name] = sha(ROOT / name)
    return checks


def main():
    from full_service import LocalService
    checks = frozen_hashes()
    audit = read('work/team_code_review/review_summary.json')
    # The audit includes no log texts, serialized weights or personal live records.
    save('team_audit.json', audit)
    frames = pd.read_csv(ROOT / 'outputs/posttrain/external_metrics.csv')
    rows = frames.loc[frames.budget == .0001,
                      ['model', 'n', 'positive', 'negative', 'TP', 'FP', 'FN', 'TN',
                       'recall', 'precision', 'FPR', 'AP_raw_score']]
    for row in rows.to_dict('records'):
        assert row['n'] == row['TP'] + row['FP'] + row['FN'] + row['TN']
        assert abs(row['recall'] - row['TP'] / row['positive']) < 1e-12
        assert abs(row['FPR'] - row['FP'] / row['negative']) < 1e-12
    OUT.mkdir(parents=True, exist_ok=True)
    rows.to_csv(OUT / 'frozen_external_metrics.csv', index=False, encoding='utf-8-sig')
    examples = []
    folder = ROOT / 'work/final_examples'
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=folder) as temporary:
        for version in ['v1', 'v2']:
            service = LocalService(Path(temporary) / version, model_version=version)
            try:
                for source, name in [('synthetic-demo', 'outputs/full/demo/harmless_sample.jsonl'),
                                     ('public-reconstructed-replay', 'outputs/release/demo_replay.jsonl')]:
                    events = [json.loads(line) for line in (ROOT / name).read_text(encoding='utf-8').splitlines()]
                    service.ingest(events, source)
                state = service.snapshot()
                examples.append({'model': version, 'input_events': state['processed'],
                    'preserved_alert_events': state['alert_events'],
                    'repeated_action_cases': state['cases'],
                    'all_five_minute_windows': state['five_minute_windows']['total_windows'],
                    'alert_five_minute_windows': state['five_minute_windows']['alert_windows'],
                    'summary_preserves_all_alerts': state['alert_events'] == state['five_minute_windows']['preserved_alert_events'],
                    'performance_evaluation': False,
                    'sample_scope': '3 harmless synthetic rows + 160 reconstructed public rows; not an independent attack evaluation'})
            finally:
                service.close()
    assert checks == frozen_hashes()
    save('functional_examples.json', {'examples': examples, 'training_performed': False,
                                    'personal_logs_used': False})
    save('frozen_artifacts.json', {'all_v2_hashes_match_training': True,
        'all_models_and_policies_preserved_during_integration': True,
        'training_performed': False, 'new_model_weights_created': False, 'sha256': checks})
    save('integration_summary.json', {
        'version': 'final-no-retraining-1', 'date_kst': '2026-12-10',
        'state': 'implementation_verified_report_and_distribution_pending',
        'default_model': 'v2', 'training_performed': False,
        'model_score_or_threshold_changed': False, 'detection_performance_improvement_claimed': False,
        'team_integration': [
            {'source': '사용자 v2', 'adopted': '고정 NLP 탐지·실시간 수집·모델 전환·저장·배포 기반'},
            {'source': '서우상 코드', 'adopted': '동일 프로세스·부모 관계와 엄격한 과거 문맥을 검토 근거로 연결',
             'boundary': '사후 검토용이며 학습된 v2 입력·가중치를 변경하지 않음'},
            {'source': '김형민 코드', 'adopted': '호스트별 UTC 5분 구간 경보 요약',
             'boundary': '경보와 정상 판정을 보존하며 두 모델 OR 결합은 채택하지 않음'}],
        'features': ['observed_process_evidence', 'utc_five_minute_summary',
                     'original_prediction_preservation', 'old_database_migration',
                     'separate_v1_v2_records', 'final_pdf'],
        'evidence': {'implementation': 'outputs/final/implementation_checks.json',
                     'model_freeze': 'outputs/final/frozen_artifacts.json',
                     'source_audit': 'outputs/final/team_audit.json',
                     'external_metrics': 'outputs/final/frozen_external_metrics.csv'},
        'limits': ['v2 external recall remains 27.29%, actual FPR remains 4.24%.',
                   'No unified three-person predictive-model ranking; Seo weights were not supplied.',
                   'Previously observed external data is development/regression evidence.',
                   'Process/window views are review features, not additional classifier decisions.']})
    print(json.dumps({'frozen_models_verified': True, 'functional_examples': examples,
                      'training_performed': False}, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    main()
