"""DEDALE만 사용하는 격리 v2 실험. 기본은 상태 확인, 학습은 사용자 --run-training 전용.

동결한 v2 입력·모델·학습 루틴을 재사용한다. 기존 v1/v2 파일을 수정하지 않는다.
RulePilot·Cerberus 파일은 입력 계획이나 모델 선택, 보정에 접근하지 않는다.
"""
from contextlib import contextmanager
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import sys
import time

import numpy as np
import pandas as pd
import v2_pipeline as core

ROOT = core.ROOT
WORK = ROOT / 'work/v2_dedale_only'
OUT = ROOT / 'outputs/v2_dedale_only'
CONFIG = ROOT / 'configs/v2_dedale_only.json'
COMMAND = 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\train_v2_dedale.ps1 -Run'
EXPERIMENT = 'dedale-only-v1-data-comparison-1'
CORE_FILES = ('v2_input.py', 'v2_model.py', 'v2_pipeline.py')
CANONICAL_COLUMNS = ['uid', 'timestamp', 'host', 'entity', 'parent_entity', 'tokens',
                     'masked', 'hint_tokens', 'cats', 'numeric', 'label', 'family']


def config():
    cfg = core.read(CONFIG)
    original = core.read(ROOT / 'configs/v2.json')
    # Keep the original loss, architecture and training hyperparameters unchanged.
    changed = {'version', 'models', 'rulepilot_roles', 'rulepilot_use',
               'final_independent_test', 'source_raw_limit'}
    for key in original.keys() | cfg.keys():
        if key not in changed and cfg.get(key) != original.get(key):
            raise ValueError('기존 v2 하이퍼파라미터와 다릅니다: ' + key)
    if cfg['models'] != ['nlp_context'] or cfg['rulepilot_roles']:
        raise ValueError('이 실험은 NLP 모델 하나와 DEDALE만 허용합니다.')
    if cfg['event_sampling'] or cfg['training_row_cap'] is not None or cfg['auto_deploy']:
        raise ValueError('행 제한·표집·앱 자동 배포는 허용하지 않습니다.')
    if (cfg['token_length'], cfg['sequence_length']) != (512, 5):
        raise ValueError('동결 v2 입력 계약과 다릅니다.')
    return cfg


def verify_frozen():
    manifest = core.read(ROOT / 'outputs/final/frozen_artifacts.json')
    checked, missing = {}, []
    required = {'tools/' + name for name in CORE_FILES} | {'configs/v2.json'}
    for name, expected in manifest['sha256'].items():
        relative = name.replace('\\', '/')
        path = ROOT / relative
        if not path.exists():
            if relative in required:
                raise FileNotFoundError('동결 코드가 없습니다: ' + relative)
            missing.append(relative)
            continue
        actual = core.digest(path)
        if actual != expected:
            raise RuntimeError('동결 파일이 변경됐습니다. 기존 파일을 확인하세요: ' + relative)
        checked[relative] = actual
    if not required.issubset(checked):
        raise RuntimeError('동결 입력·모델·학습 코드의 검증 근거가 부족합니다.')
    return {'sha256': checked, 'missing_optional_legacy_files': missing}


def source_plan():
    prepared = core.read(ROOT / 'work/full/prepared_manifest.json')
    if prepared.get('sampling_probability') != 1.0 or prepared.get('fit_training_row_limit') is not None:
        raise ValueError('v1의 전수 DEDALE 원본 manifest가 필요합니다.')
    plan, seen = [], set()
    for item in prepared['parts']:
        hour = item['hour']
        if hour in seen or (seen and hour <= plan[-1]['hour']):
            raise ValueError('시간대가 중복되거나 정렬되지 않았습니다: ' + hour)
        seen.add(hour)
        role = ('train' if hour < '2025-01-09' else 'tune' if hour < '2025-01-10'
                else 'calibration' if hour < '2025-01-11' else 'test')
        path = ROOT / 'work/full/raw' / (hour + '.parquet')
        if not path.is_file():
            raise FileNotFoundError('DEDALE 원본 캐시를 복사하세요: ' + str(path))
        if int(item['rows']) < 0:
            raise ValueError('음수 행 수는 허용하지 않습니다.')
        plan.append({'name': 'dedale_' + hour, 'hour': hour, 'kind': 'dedale', 'role': role,
                     'group': 'dedale_' + role, 'paths': [path.relative_to(ROOT).as_posix()],
                     'rows': int(item['rows'])})
    if not plan or sum(p['rows'] for p in plan) != prepared['total_rows']:
        raise ValueError('원본 manifest의 총 행 수와 입력 계획이 다릅니다.')
    if {p['role'] for p in plan if p['rows']} != set(core.ROLES):
        raise ValueError('train/tune/calibration/test에 관측 행이 모두 필요합니다.')
    return plan, prepared


def expected_counts(prepared):
    result = {}
    for role, code in core.ROLES.items():
        values = np.asarray(prepared['counts'][code], dtype=np.int64).sum(axis=0)
        result[role] = {'background': int(values[0]), 'positive': int(values[1]),
                        'context_only': int(values[2]), 'binary_rows': int(values[:2].sum())}
    return result


def run_signature(cfg, plan):
    stats = []
    for part in plan:
        path = ROOT / part['paths'][0]
        stat = path.stat()
        stats.append({'path': part['paths'][0], 'bytes': stat.st_size, 'mtime_ns': stat.st_mtime_ns})
    protocol = {
        'experiment': EXPERIMENT, 'config': cfg, 'input_version': core.INPUT_VERSION,
        'code_sha256': {name: core.digest(ROOT / 'tools' / name) for name in CORE_FILES},
        'runner_sha256': core.digest(Path(__file__)),
        'dedale_prepared_manifest_sha256': core.digest(ROOT / 'work/full/prepared_manifest.json'),
        'raw_file_fingerprints': stats, 'raw_fingerprint_kind': 'size_and_mtime_ns; not a content hash',
        'sources_for_all_internal_roles': ['dedale'], 'rulepilot_in_any_internal_role': False,
        'cerberus_in_any_internal_role': False,
        'splits_utc': {'train_end_exclusive': '2025-01-09T00:00:00Z',
                       'tune_end_exclusive': '2025-01-10T00:00:00Z',
                       'calibration_end_exclusive': '2025-01-11T00:00:00Z'},
        'same_v1_dataset_and_time_split': True, 'architecture_only_ablation': False,
        'primary_v1_baseline': 'saved operational consensus; deep_full and deep_struct_context also reported',
        'selection': 'DEDALE tune AP only', 'calibration': 'DEDALE calibration background only',
        'class_2': 'context only; excluded from binary loss and metrics',
        'new_blind_test_completed': False, 'auto_deploy': False,
        'loss_routine': 'unchanged frozen v2, including fixed two-source weight denominator; source 1 has zero rows',
    }
    signature = hashlib.sha256(json.dumps(protocol, sort_keys=True).encode()).hexdigest()
    return signature, protocol


@contextmanager
def isolated_core():
    """Bind existing routines to this experiment in memory; never edit their files."""
    original = core.ROOT, core.WORK, core.OUT
    core.ROOT, core.WORK, core.OUT = ROOT, WORK, OUT
    try:
        yield
    finally:
        core.ROOT, core.WORK, core.OUT = original


@contextmanager
def experiment_lock():
    WORK.mkdir(parents=True, exist_ok=True)
    path = WORK / 'run.lock'
    with path.open('a+b') as handle:
        if path.stat().st_size == 0:
            handle.write(b'0')
            handle.flush()
        handle.seek(0)
        if os.name == 'nt':
            import msvcrt
            try:
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError as exc:
                raise RuntimeError('이 실험이 이미 실행 중입니다. 학습 창을 중복 실행하지 마세요.') from exc
        else:
            import fcntl
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            handle.seek(0)
            if os.name == 'nt':
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(handle, fcntl.LOCK_UN)


def prepare_parts(cfg, signature, plan):
    """Exact DEDALE branch of the frozen canonical conversion, without external CSV reads."""
    folder = WORK / 'canonical'
    folder.mkdir(parents=True, exist_ok=True)
    parts = []
    for number, item in enumerate(plan, 1):
        if item['kind'] != 'dedale' or item['group'] != 'dedale_' + item['role']:
            raise ValueError('DEDALE 외 출처 또는 잘못된 분할 문맥을 차단했습니다.')
        path = folder / (item['name'] + '.parquet')
        audit = path.with_suffix('.json')
        source = ROOT / item['paths'][0]
        stat = source.stat()
        key = {'signature': signature, 'source_fingerprint': [[stat.st_size, stat.st_mtime_ns]]}
        if path.exists() and audit.exists():
            meta = core.read(audit)
            if meta['key'] != key or meta['rows'] != item['rows']:
                raise RuntimeError('이 실험의 캐시 입력이 변경됐습니다: ' + item['name'])
        else:
            raw = pd.read_parquet(source).to_dict('records')
            rows = []
            for row in raw:
                label = int(row['label'])
                if label not in (0, 1, 2):
                    raise ValueError('DEDALE 정답은 0/1/2만 허용합니다.')
                event = core.canonical_event(row)
                if event['host'] not in ('client1.breach.local', 'client2.breach.local'):
                    raise ValueError('라벨 제공 두 호스트 외 입력을 차단했습니다.')
                rows.append({'uid': event['uid'], 'timestamp': event['timestamp'], 'host': event['host'],
                    'entity': event['entity'], 'parent_entity': event['parent_entity'],
                    'tokens': core.byte_tokens(event), 'masked': core.byte_tokens(event, True),
                    'hint_tokens': core.window('parent=' + event['parent_text'], 512) if event['parent_text'] else b'',
                    'cats': core.categorical_ids(event, cfg['category_buckets']), 'numeric': event['numeric'],
                    'label': label, 'family': core.family(event['event_code'])})
            frame = pd.DataFrame(rows, columns=CANONICAL_COLUMNS)
            frame['timestamp'] = pd.to_datetime(frame.timestamp, utc=True, format='mixed')
            expected_hour = pd.Timestamp(item['hour'] + ':00:00', tz='UTC')
            if not frame.timestamp.dt.floor('h').eq(expected_hour).all():
                raise ValueError('행 시각과 원본 UTC 시간대가 다릅니다: ' + item['name'])
            before = len(frame)
            frame = frame.drop_duplicates('uid').sort_values(['timestamp', 'host', 'uid'], kind='stable').reset_index(drop=True)
            if len(frame) != item['rows'] or before != len(frame):
                raise ValueError('DEDALE 원본 행 수 또는 UID 중복 검사가 실패했습니다: ' + item['name'])
            temporary = path.with_suffix('.parquet.partial')
            frame.to_parquet(temporary, index=False, compression='zstd')
            temporary.replace(path)
            meta = {**item, 'path': path.relative_to(ROOT).as_posix(), 'rows': len(frame),
                    'duplicates': 0, 'hint_rows': int(frame.hint_tokens.str.len().gt(0).sum()), 'key': key}
            core.save(audit, meta)
        parts.append(meta)
        core.save(OUT / 'preparation_progress.json', {'parts_done': number, 'parts_total': len(plan),
                  'rows': sum(p['rows'] for p in parts)})
        print('DEDALE canonical', number, '/', len(plan), item['name'], 'rows', meta['rows'], flush=True)
    return parts


def validate_store(store, prepared):
    expected = expected_counts(prepared)
    if store.manifest['rows'] != prepared['total_rows'] or store.manifest['sampling'] or store.manifest['row_cap'] is not None:
        raise ValueError('전수 특징 저장소의 행 수 또는 표집 계약이 다릅니다.')
    for part in store.manifest['parts']:
        if part['source'] != 0 or not part['name'].startswith('dedale_'):
            raise ValueError('외부 자료가 특징 저장소에 섞였습니다.')
    # Read compact label/source/role arrays only; never load all token arrays into RAM.
    a = store.a
    if np.any(a['source'] != 0) or not np.isin(a['label'], [0, 1, 2]).all():
        raise ValueError('출처 또는 정답 검증에 실패했습니다.')
    for role, code in core.ROLES.items():
        actual = np.bincount(np.asarray(a['label'][a['role'] == code], dtype=np.int64), minlength=3)
        wanted = expected[role]
        if actual.tolist() != [wanted['background'], wanted['positive'], wanted['context_only']]:
            raise ValueError('v1과 분할별 정답 수가 다릅니다: ' + role)
    core.save(OUT / 'dataset_audit.json', {'sources': ['dedale'], 'split_counts': expected,
              'all_original_rows': prepared['total_rows'], 'rulepilot_rows': 0, 'cerberus_rows': 0,
              'class_2_is_context_only': True})


def evaluate_models(store, cfg, signature):
    rows, hashes, calibrations = [], {}, {}
    for name in cfg['models']:
        path = OUT / 'models' / (name + '.pt')
        cp = core.torch.load(path, map_location='cpu', weights_only=True)
        if cp['signature'] != signature:
            raise RuntimeError('다른 실험의 가중치입니다.')
        model = core.LogGuardV2(cp['use_text'], cfg['category_buckets'], cfg['history_dropout'], cfg['parent_dropout']).to(core.DEVICE)
        model.load_state_dict(cp['state_dict'])
        model.eval()
        hashes[name] = core.digest(path)
        print('DEDALE calibration scoring:', name, flush=True)
        cal_ix, cal_scores = core.predict(model, store, 2, cfg)
        calibration = core.calibrate(cal_scores, store.a['label'][cal_ix], store.a['family'][cal_ix],
                                     store.a['source'][cal_ix], cfg['fpr_budgets'])
        if any(set(policy['background_support']) != {'0'} for values in calibration.values() for policy in values.values()):
            raise ValueError('DEDALE 외 보정 자료를 차단했습니다.')
        calibrations[name] = calibration
        # Freeze thresholds before reading test scores. Test labels never select a model/policy.
        core.save(OUT / 'models' / (name + '_calibration.json'),
                  {'signature': signature, 'fit_split': 'DEDALE calibration background only',
                   'families': calibration, 'input_version': core.INPUT_VERSION})
        for role in (1, 2, 3):
            print('DEDALE evaluation:', name, next(k for k, v in core.ROLES.items() if v == role), flush=True)
            ix, scores = (cal_ix, cal_scores) if role == 2 else core.predict(model, store, role, cfg)
            y, families = store.a['label'][ix], store.a['family'][ix]
            for budget in cfg['fpr_budgets']:
                thresholds = np.array([calibration[str(int(f))][f'{budget:g}']['threshold'] for f in families])
                metric = core.classification_metrics(y, scores - thresholds, 0., budget)
                rows.append({'model': name, 'role': next(k for k, v in core.ROLES.items() if v == role),
                             'source': 'dedale', 'budget': budget, **metric})
        del model
    pd.DataFrame(rows).to_csv(OUT / 'metrics.csv', index=False, encoding='utf-8-sig')
    core.save(OUT / 'deployment.json', {'signature': signature, 'input_version': core.INPUT_VERSION,
              'config': cfg, 'model_sha256': hashes, 'calibrations': calibrations,
              'primary_model': cfg['default_model'], 'default_budget': cfg['default_budget'],
              'training_sources': ['dedale'], 'rulepilot_is_development_data': False,
              'rulepilot_excluded_from_all_internal_roles': True, 'new_blind_test_completed': False,
              'auto_deployed': False})
    return hashes


def compare_v1(cfg, protocol):
    path = ROOT / 'outputs/release/operational_comparison.csv'
    if not path.exists():
        return {'state': 'unavailable', 'reason': 'v1 saved operational comparison is missing'}
    original_protocol = ROOT / 'outputs/v2/training_protocol.json'
    if not original_protocol.exists() or core.read(original_protocol)['dedale_prepared_manifest_sha256'] != protocol['dedale_prepared_manifest_sha256']:
        raise ValueError('저장 v1/v2 비교 자료와 DEDALE 원본 manifest가 다릅니다.')
    old = pd.read_csv(path)
    old = old[(old['split'] == 'test') & old.model.isin(['consensus', 'deep_full', 'deep_struct_context'])].copy()
    new = pd.read_csv(OUT / 'metrics.csv')
    new = new[(new.role == 'test') & (new.source == 'dedale')].copy()
    for budget in cfg['fpr_budgets']:
        before, after = old[np.isclose(old.budget, budget)], new[np.isclose(new.budget, budget)]
        if before.empty or after.empty or len(set(map(tuple, pd.concat([before, after])[['n', 'positive', 'negative']].to_numpy()))) != 1:
            raise ValueError('v1/v2 평가 모집단 또는 보정 예산이 다릅니다.')
    old['experiment'] = 'v1_saved'; new['experiment'] = 'v2_dedale_only'
    # Scores have different scales. Published AP values are retained with their definition.
    old['ranking_score'] = 'v1 saved scalar operational score'
    new['ranking_score'] = 'v2 logit minus frozen family threshold'
    combined = pd.concat([old, new], ignore_index=True)
    combined.to_csv(OUT / 'v1_comparison.csv', index=False, encoding='utf-8-sig')
    return {'state': 'written', 'file': 'v1_comparison.csv', 'v1_metrics_sha256': core.digest(path),
            'same_calibration_budget_not_same_actual_test_FPR': True,
            'architecture_only_ablation': False, 'test_already_observed': True,
            'external_test_performed_in_this_run': False,
            'note': 'Compare recall AND actual FPR/FP/precision; input and training methods also differ.'}


def status():
    cfg = config()
    state = {'experiment': EXPERIMENT, 'training_started_by_agent': False,
             'run_command': COMMAND, 'config': str(CONFIG.relative_to(ROOT)),
             'outputs': str(OUT.relative_to(ROOT)), 'cache': str(WORK.relative_to(ROOT)),
             'models': cfg['models'], 'epochs': cfg['epochs'], 'device': str(core.DEVICE),
             'gpu': core.torch.cuda.get_device_name(0) if core.DEVICE.type == 'cuda' else None,
             'rulepilot_in_any_internal_role': False, 'auto_deploy': False}
    try:
        frozen = verify_frozen()
        plan, prepared = source_plan()
        signature, protocol = run_signature(cfg, plan)
        previous = OUT / 'training_protocol.json'
        if previous.exists() and core.read(previous) != protocol:
            raise ValueError('이 실험의 설정·코드·입력이 이전 실행과 다릅니다. 기존 결과를 확인하세요.')
        complete = OUT / 'training_complete.json'
        if complete.exists():
            verify_completion(signature)
        state.update(inputs_ready=True, parts=len(plan), rows=prepared['total_rows'],
                     split_counts=expected_counts(prepared), frozen_files_checked=len(frozen['sha256']),
                     state='completed' if complete.exists() else 'awaiting_user_run',
                     feature_cache_ready=(WORK / 'features/manifest.json').exists(),
                     disk_free_GiB=round(shutil.disk_usage(ROOT).free / 2**30, 1))
    except (FileNotFoundError, ValueError, RuntimeError, KeyError) as exc:
        state.update(inputs_ready=False, state='not_ready', reason=str(exc))
    state['progress'] = {name: core.read(OUT / name) for name in
                         ('run_state.json', 'preparation_progress.json', 'feature_progress.json', 'training_progress.json')
                         if (OUT / name).exists()}
    print(json.dumps(state, ensure_ascii=False, indent=2), flush=True)
    return state


def verify_completion(signature):
    completed = core.read(OUT / 'training_complete.json')
    if completed['signature'] != signature:
        raise ValueError('완료 파일이 현재 실험 버전과 다릅니다.')
    required = ['deployment.json', 'metrics.csv', 'comparison_protocol.json', 'dataset_audit.json',
                'frozen_before.json', 'frozen_after.json']
    if completed['comparison']['state'] == 'written':
        required.append('v1_comparison.csv')
    if any(not (OUT / name).is_file() for name in required):
        raise ValueError('완료 표시는 있지만 결과 파일이 부족합니다. 기존 결과를 확인하세요.')
    deployment = core.read(OUT / 'deployment.json')
    if deployment['signature'] != signature or deployment['model_sha256'] != completed['models']:
        raise ValueError('완료 표시와 추론 정책의 실험 버전 또는 모델 해시가 다릅니다.')
    for name, digest in completed['models'].items():
        if core.digest(OUT / 'models' / (name + '.pt')) != digest:
            raise ValueError('완료된 실험의 모델 파일이 변경됐습니다: ' + name)
    return completed


def run_training(allow_cpu=False):
    """User-only entry point. Never invoked by status or implementation checks."""
    cfg = config()
    frozen = verify_frozen()
    plan, prepared = source_plan()
    signature, protocol = run_signature(cfg, plan)
    if core.DEVICE.type != 'cuda' and not allow_cpu:
        raise RuntimeError('GPU를 사용할 수 없습니다. CPU를 의도했다면 -CPU 옵션을 명시하세요.')
    with experiment_lock(), isolated_core():
        OUT.mkdir(parents=True, exist_ok=True)
        previous = OUT / 'training_protocol.json'
        if previous.exists() and core.read(previous) != protocol:
            raise RuntimeError('기존 DEDALE 전용 실험과 설정·입력이 다릅니다. 자동 덮어쓰기를 중단했습니다.')
        if (OUT / 'training_complete.json').exists():
            verify_completion(signature)
            print('이미 완료된 DEDALE 전용 실험입니다. 기존 결과를 재사용합니다.', flush=True)
            return
        # Budget for arrays (worst-case hints), canonical files and checkpoints on a fresh run.
        remaining_rows = prepared['total_rows']
        checkpoint = WORK / 'features/checkpoint.pt'
        if checkpoint.exists():
            saved = core.torch.load(checkpoint, map_location='cpu', weights_only=True)
            if saved['signature'] != signature:
                raise RuntimeError('특징 체크포인트의 실험 버전이 다릅니다.')
            remaining_rows = max(0, remaining_rows - saved['offset'])
        required = max(2 * 2**30, remaining_rows * 3500)
        if not (WORK / 'features/manifest.json').exists() and shutil.disk_usage(ROOT).free < required:
            raise RuntimeError(f'전처리 여유 공간이 부족합니다. 약 {required / 2**30:.1f} GiB 이상 필요합니다.')
        core.save(previous, protocol)
        core.save(OUT / 'frozen_before.json', frozen)
        started = time.time()
        def phase(name, **extra):
            core.save(OUT / 'run_state.json', {'phase': name, 'signature': signature,
                      'started_by_user': True, 'training_started_by_agent': False,
                      'elapsed_seconds_this_invocation': round(time.time() - started, 1), **extra})
            print('\n[DEDALE ONLY]', name, flush=True)
        try:
            phase('1/5 canonical preparation')
            parts = prepare_parts(cfg, signature, plan)
            phase('2/5 causal features')
            core.build_store(cfg, signature, parts)
            with core.V2Store() as store:
                validate_store(store, prepared)
                phase('3/5 NLP training: 3 epochs')
                for name in cfg['models']:
                    core.fit_model(store, name, cfg, signature)
                phase('4/5 calibration and internal evaluation')
                hashes = evaluate_models(store, cfg, signature)
            phase('5/5 v1 comparison and frozen file verification')
            comparison = compare_v1(cfg, protocol)
            after = verify_frozen()
            if after != frozen:
                raise RuntimeError('학습 도중 기존 모델·코드·정책이 변경됐습니다.')
            core.save(OUT / 'frozen_after.json', after)
            core.save(OUT / 'comparison_protocol.json', comparison)
            core.save(OUT / 'training_complete.json', {'state': 'trained_and_internal_evaluated',
                      'signature': signature, 'models': hashes, 'training_sources': ['dedale'],
                      'rulepilot_rows': 0, 'cerberus_rows': 0, 'auto_deployed': False,
                      'new_blind_test_completed': False, 'comparison': comparison,
                      'performance_improvement_verified': False})
            phase('complete')
            print('DEDALE-ONLY COMPLETE: outputs/v2_dedale_only/v1_comparison.csv', flush=True)
        except BaseException as exc:
            phase('interrupted', reason=type(exc).__name__ + ': ' + str(exc), resume_command=COMMAND)
            raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-training', action='store_true', help='사용자가 직접 전처리·학습·내부 평가 시작')
    parser.add_argument('--allow-cpu', action='store_true', help='GPU 없이 CPU 학습을 명시적으로 허용')
    args = parser.parse_args(argv)
    if args.run_training:
        run_training(args.allow_cpu)
        return 0
    return 0 if status()['inputs_ready'] else 1


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(main())
