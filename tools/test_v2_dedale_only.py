"""DEDALE 전용 실행기 검사. 작은 합성 로그만 사용하며 optimizer/backward를 호출하지 않는다."""
from pathlib import Path
from contextlib import ExitStack
import copy
import io
import json
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
import v2_dedale_only as experiment
import v2_pipeline as core

REAL_ROOT = experiment.ROOT
REAL_CONFIG = experiment.config()


def fixture_event(uid, timestamp, label=0, host='client1.breach.local', code='1', parent=''):
    return {'uid': uid, 'timestamp': timestamp, 'host': host, 'event_code': code,
            'channel': 'Microsoft-Windows-Sysmon/Operational', 'provider': 'Microsoft-Windows-Sysmon',
            'level': 'information', 'command': 'notepad.exe sample.txt',
            'process_name': 'notepad.exe', 'parent_name': 'explorer.exe',
            'parent_command': 'explorer.exe', 'entity': uid, 'parent_entity': parent,
            'message': 'Image: notepad.exe', 'label': label}


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=REAL_ROOT / 'work', prefix='dedale-only-test-')
        self.root = Path(self.temp.name).resolve()
        self.stack = ExitStack()
        self.stack.enter_context(patch.multiple(experiment, ROOT=self.root,
                                 WORK=self.root / 'work/experiment', OUT=self.root / 'outputs/experiment',
                                 CONFIG=self.root / 'configs/v2_dedale_only.json'))
        self.stack.enter_context(patch.object(experiment, 'config', return_value=copy.deepcopy(REAL_CONFIG)))
        # Any accidental attempt to construct an optimizer or run backward aborts a test.
        self.stack.enter_context(patch.object(core.torch.optim, 'AdamW', side_effect=AssertionError('training forbidden')))
        self.stack.enter_context(patch.object(core.torch.Tensor, 'backward', side_effect=AssertionError('backward forbidden')))
        self.rows_by_hour = {
            '2025-01-08T23': [
                fixture_event('a', '2025-01-08T23:59:50Z', 2),
                fixture_event('same-time', '2025-01-08T23:59:50Z', 0),
                fixture_event('b', '2025-01-08T23:59:51Z', 1, parent='a'),
                fixture_event('other-host', '2025-01-08T23:59:52Z', 0, 'client2.breach.local', parent='a'),
            ],
        }
        for hour in ['2025-01-09T00', '2025-01-10T00', '2025-01-11T00']:
            self.rows_by_hour[hour] = [fixture_event(hour + '-' + str(i), hour + ':00:0' + str(i) + 'Z',
                                                    i % 2, code=['7', '1', '4104'][i // 2]) for i in range(6)]
        raw = self.root / 'work/full/raw'
        raw.mkdir(parents=True)
        counts = np.zeros((4, 2, 3), dtype=int)
        parts = []
        for role, (hour, rows) in enumerate(self.rows_by_hour.items()):
            pd.DataFrame(rows).to_parquet(raw / (hour + '.parquet'), index=False)
            parts.append({'hour': hour, 'rows': len(rows)})
            for row in rows:
                counts[role, int(row['host'].startswith('client2')), row['label']] += 1
        self.prepared = {'parts': parts, 'counts': counts.tolist(), 'total_rows': int(counts.sum()),
                         'sampling_probability': 1.0, 'fit_training_row_limit': None}
        core.save(self.root / 'work/full/prepared_manifest.json', self.prepared)

    def tearDown(self):
        self.stack.close()
        self.temp.cleanup()

    def build_fixture(self):
        plan, _ = experiment.source_plan()
        with experiment.isolated_core():
            parts = experiment.prepare_parts(REAL_CONFIG, 'fixture', plan)
            core.build_store(REAL_CONFIG, 'fixture', parts)
        return parts

    def test_plan_needs_no_rulepilot_and_matches_v1_utc_boundaries(self):
        plan, prepared = experiment.source_plan()
        self.assertEqual([p['role'] for p in plan], list(core.ROLES))
        self.assertTrue(all(p['kind'] == 'dedale' and p['group'] == 'dedale_' + p['role'] for p in plan))
        self.assertEqual(sum(p['rows'] for p in plan), prepared['total_rows'])
        self.assertFalse((self.root / 'outputs/external').exists())

    def test_missing_raw_or_sampled_manifest_is_rejected(self):
        self.prepared['sampling_probability'] = .1
        core.save(self.root / 'work/full/prepared_manifest.json', self.prepared)
        with self.assertRaises(ValueError):
            experiment.source_plan()
        self.prepared['sampling_probability'] = 1.
        core.save(self.root / 'work/full/prepared_manifest.json', self.prepared)
        (self.root / 'work/full/raw/2025-01-08T23.parquet').unlink()
        with self.assertRaises(FileNotFoundError):
            experiment.source_plan()

    def test_canonical_conversion_matches_frozen_input_without_external_csv(self):
        plan, _ = experiment.source_plan()
        with patch.object(pd, 'read_csv', side_effect=AssertionError('external reads forbidden')):
            parts = experiment.prepare_parts(REAL_CONFIG, 'fixture', plan)
        frame = pd.read_parquet(self.root / parts[0]['path']).set_index('uid')
        for raw in self.rows_by_hour['2025-01-08T23']:
            row = frame.loc[raw['uid']]
            event = core.canonical_event(raw)
            self.assertEqual(row.tokens, core.byte_tokens(event))
            self.assertEqual(row.masked, core.byte_tokens(event, True))
            np.testing.assert_array_equal(row.cats, core.categorical_ids(event, REAL_CONFIG['category_buckets']))
            np.testing.assert_array_equal(row.numeric, event['numeric'])
            self.assertEqual(row['label'], raw['label'])
        self.assertFalse((experiment.OUT / 'models').exists())

    def test_empty_part_and_cache_resume_and_input_change(self):
        plan, _ = experiment.source_plan()
        source = self.root / 'empty.parquet'
        pd.DataFrame(self.rows_by_hour['2025-01-08T23']).iloc[:0].to_parquet(source)
        item = {'name': 'dedale_empty', 'hour': '2025-01-08T22', 'role': 'train', 'group': 'dedale_train',
                'kind': 'dedale', 'paths': ['empty.parquet'], 'rows': 0}
        plan = [item] + plan
        before = experiment.prepare_parts(REAL_CONFIG, 'fixture', plan)
        with patch.object(pd, 'read_parquet', side_effect=AssertionError('resume should reuse canonical cache')):
            after = experiment.prepare_parts(REAL_CONFIG, 'fixture', plan)
        self.assertEqual(before, after)
        with source.open('ab') as stream:
            stream.write(b'changed')
        with self.assertRaises(RuntimeError):
            experiment.prepare_parts(REAL_CONFIG, 'fixture', plan)

    def test_causal_features_keep_class2_context_and_reset_at_split(self):
        self.build_fixture()
        with experiment.isolated_core(), core.V2Store() as store:
            experiment.validate_store(store, self.prepared)
            np.testing.assert_array_equal(store.a['source'], np.zeros(self.prepared['total_rows']))
            self.assertEqual(store.a['parent'][2], 0)  # class 2 parent is context, never a target
            self.assertTrue(np.all(store.a['seq'][:2] == -1))  # equal timestamps excluded
            self.assertTrue(np.all(store.a['seq'][3] == -1))  # host separation
            for part in store.manifest['parts'][1:]:
                self.assertTrue(np.all(store.a['seq'][part['start']] == -1))
            train = np.concatenate(list(store.chunks(0, 2)))
            self.assertNotIn(0, train)
            self.assertEqual(len(train), 3)
            weights = core.group_weights(store, REAL_CONFIG)
            self.assertEqual(weights['source_counts'], {0: 3, 1: 0})
            self.assertEqual(weights['original_training_rows'], 3)
            self.assertTrue(all(source == 0 for source, _ in weights['positive_counts']))

    def test_bad_labels_hosts_and_hour_are_rejected_before_training(self):
        plan, _ = experiment.source_plan()
        source = self.root / plan[0]['paths'][0]
        for field, value in [('label', 9), ('host', 'unlabelled-host'), ('timestamp', '2025-01-09T00:00:00Z')]:
            rows = copy.deepcopy(self.rows_by_hour['2025-01-08T23'])
            rows[0][field] = value
            pd.DataFrame(rows).to_parquet(source, index=False)
            with self.assertRaises(ValueError):
                experiment.prepare_parts(REAL_CONFIG, 'fixture', plan)

    def test_status_and_cli_without_run_never_prepare_or_train(self):
        for name in ['prepare_parts', 'run_training']:
            self.stack.enter_context(patch.object(experiment, name, side_effect=AssertionError(name)))
        self.stack.enter_context(patch.object(experiment, 'verify_frozen', return_value={'sha256': {}}))
        self.stack.enter_context(patch.object(experiment, 'run_signature', return_value=('fixture', {})))
        with patch('sys.stdout', new=io.StringIO()):
            self.assertEqual(experiment.main([]), 0)
        self.assertFalse(experiment.OUT.exists())
        self.assertFalse(experiment.WORK.exists())

    def test_runtime_binding_is_restored_after_failure(self):
        before = core.ROOT, core.WORK, core.OUT
        with self.assertRaisesRegex(RuntimeError, 'fixture'):
            with experiment.isolated_core():
                self.assertEqual(core.OUT, experiment.OUT)
                raise RuntimeError('fixture')
        self.assertEqual((core.ROOT, core.WORK, core.OUT), before)

    def test_feature_checkpoint_resumes_without_reprocessing_finished_part(self):
        plan, _ = experiment.source_plan()
        parts = experiment.prepare_parts(REAL_CONFIG, 'fixture', plan)
        original_read = pd.read_parquet
        def interrupt(path, *args, **kwargs):
            if Path(path) == self.root / parts[1]['path']:
                raise RuntimeError('simulated interruption')
            return original_read(path, *args, **kwargs)
        with experiment.isolated_core():
            with patch.object(pd, 'read_parquet', side_effect=interrupt):
                with self.assertRaisesRegex(RuntimeError, 'simulated'):
                    core.build_store(REAL_CONFIG, 'fixture', parts)
            checkpoint = core.torch.load(experiment.WORK / 'features/checkpoint.pt', weights_only=True)
            self.assertEqual(checkpoint['done'], 1)
            self.assertEqual(checkpoint['offset'], 4)
            def resumed(path, *args, **kwargs):
                self.assertNotEqual(Path(path), self.root / parts[0]['path'])
                return original_read(path, *args, **kwargs)
            with patch.object(pd, 'read_parquet', side_effect=resumed):
                core.build_store(REAL_CONFIG, 'fixture', parts)
            with core.V2Store() as store:
                experiment.validate_store(store, self.prepared)
                self.assertEqual(store.manifest['rows'], 22)

    def test_lock_prevents_concurrent_run_and_can_be_reacquired(self):
        with experiment.experiment_lock():
            with self.assertRaises((RuntimeError, OSError)):
                with experiment.experiment_lock():
                    self.fail('double lock was accepted')
        with experiment.experiment_lock():
            pass

    def test_changed_protocol_stops_before_any_preparation_or_training(self):
        core.save(experiment.OUT / 'training_protocol.json', {'signature': 'old'})
        with patch.object(experiment, 'verify_frozen', return_value={}), \
             patch.object(experiment, 'run_signature', return_value=('new', {'signature': 'new'})), \
             patch.object(experiment, 'prepare_parts', side_effect=AssertionError('must stop first')):
            with self.assertRaises(RuntimeError):
                experiment.run_training(allow_cpu=True)
        self.assertEqual(core.read(experiment.OUT / 'training_protocol.json'), {'signature': 'old'})

    def test_completion_requires_real_artifacts(self):
        core.save(experiment.OUT / 'training_complete.json', {'signature': 'fixture', 'comparison': {'state': 'written'}})
        with self.assertRaises(ValueError):
            experiment.verify_completion('fixture')
        with self.assertRaises(ValueError):
            experiment.verify_completion('different')

    def test_evaluation_freezes_dedale_only_thresholds_before_test(self):
        self.build_fixture()
        model_path = experiment.OUT / 'models/nlp_context.pt'
        model_path.parent.mkdir(parents=True)
        model_path.write_bytes(b'synthetic fixture; not a trained checkpoint')
        class DummyModel:
            def __init__(self, *args): pass
            def to(self, *args): return self
            def load_state_dict(self, *args): pass
            def eval(self): return self
        with experiment.isolated_core(), core.V2Store() as store:
            def fixture_predict(model, incoming_store, role, cfg):
                if role == 3:
                    self.assertTrue((model_path.parent / 'nlp_context_calibration.json').exists())
                ix = np.concatenate(list(store.chunks(role, 2)))
                return ix, np.asarray(store.a['label'][ix], dtype=float)
            with patch.object(core.torch, 'load', return_value={'signature': 'fixture', 'use_text': True, 'state_dict': {}}), \
                 patch.object(core, 'LogGuardV2', DummyModel), patch.object(core, 'predict', side_effect=fixture_predict):
                experiment.evaluate_models(store, REAL_CONFIG, 'fixture')
        bundle = core.read(experiment.OUT / 'deployment.json')
        self.assertTrue(bundle['rulepilot_excluded_from_all_internal_roles'])
        for family in bundle['calibrations']['nlp_context'].values():
            for policy in family.values():
                self.assertEqual(set(policy['background_support']), {'0'})
        metrics = pd.read_csv(experiment.OUT / 'metrics.csv')
        self.assertEqual(len(metrics), 9)
        self.assertEqual(set(metrics.source), {'dedale'})
        self.assertFalse((experiment.OUT / 'training_complete.json').exists())

    def test_user_run_orchestration_is_isolated_with_training_mocked(self):
        fitted = []
        frozen = {'sha256': {'legacy': 'unchanged'}, 'missing_optional_legacy_files': []}
        self.stack.enter_context(patch.object(experiment, 'verify_frozen', return_value=frozen))
        self.stack.enter_context(patch.object(experiment, 'run_signature', return_value=('fixture', {'config': REAL_CONFIG})))
        def fit(store, name, cfg, signature):
            self.assertEqual(core.OUT, experiment.OUT)
            self.assertTrue(np.all(store.a['source'] == 0))
            self.assertEqual(set(store.a['label'][np.concatenate(list(store.chunks(0, 2)))]), {0, 1})
            fitted.append(name)
        self.stack.enter_context(patch.object(core, 'fit_model', side_effect=fit))
        self.stack.enter_context(patch.object(experiment, 'evaluate_models', return_value={'nlp_context': 'fixture'}))
        self.stack.enter_context(patch.object(experiment, 'compare_v1', return_value={'state': 'fixture'}))
        experiment.run_training(allow_cpu=True)
        self.assertEqual(fitted, ['nlp_context'])
        complete = core.read(experiment.OUT / 'training_complete.json')
        self.assertEqual(complete['rulepilot_rows'], 0)
        self.assertFalse(complete['auto_deployed'])
        self.assertFalse((self.root / 'outputs/v2').exists())

    def test_calibration_ignores_positive_scores_and_never_uses_source1(self):
        families = np.repeat([0, 1, 2], 12)
        labels = np.tile([0] * 10 + [1, 1], 3)
        scores = np.tile(np.arange(12, dtype=float), 3)
        sources = np.zeros(36, dtype=int)
        before = core.calibrate(scores, labels, families, sources, [.01])
        scores[labels == 1] = 1e6
        after = core.calibrate(scores, labels, families, sources, [.01])
        self.assertEqual(before, after)
        self.assertTrue(all(set(values['0.01']['background_support']) == {'0'} for values in before.values()))

    def test_v1_comparison_rejects_different_population(self):
        prepared_path = self.root / 'work/full/prepared_manifest.json'
        protocol = {'dedale_prepared_manifest_sha256': core.digest(prepared_path)}
        core.save(self.root / 'outputs/v2/training_protocol.json', protocol)
        old = []
        new = []
        for budget in REAL_CONFIG['fpr_budgets']:
            old.append({'model': 'consensus', 'split': 'test', 'budget': budget, 'n': 6, 'positive': 3, 'negative': 3})
            new.append({'model': 'nlp_context', 'role': 'test', 'source': 'dedale', 'budget': budget,
                        'n': 6, 'positive': 3, 'negative': 3})
        target = self.root / 'outputs/release/operational_comparison.csv'
        target.parent.mkdir(parents=True)
        experiment.OUT.mkdir(parents=True)
        pd.DataFrame(old).to_csv(target, index=False)
        pd.DataFrame(new).to_csv(experiment.OUT / 'metrics.csv', index=False)
        result = experiment.compare_v1(REAL_CONFIG, protocol)
        self.assertEqual(result['state'], 'written')
        combined = pd.read_csv(experiment.OUT / 'v1_comparison.csv')
        self.assertEqual(set(combined.experiment), {'v1_saved', 'v2_dedale_only'})
        new[0]['n'] = 7
        pd.DataFrame(new).to_csv(experiment.OUT / 'metrics.csv', index=False)
        with self.assertRaises(ValueError):
            experiment.compare_v1(REAL_CONFIG, protocol)


class RealConfigurationTests(unittest.TestCase):
    def test_real_config_is_only_the_requested_data_and_model_ablation(self):
        cfg = experiment.config()
        self.assertEqual(cfg['rulepilot_roles'], {})
        self.assertEqual(cfg['models'], ['nlp_context'])
        self.assertEqual(cfg['epochs'], 3)
        self.assertFalse(cfg['auto_deploy'])
        self.assertEqual(experiment.verify_frozen()['sha256']['tools/v2_input.py'],
                         core.digest(REAL_ROOT / 'tools/v2_input.py'))

    @unittest.skipUnless(core.DEVICE.type == 'cuda', 'CUDA optional for implementation tests')
    def test_actual_gpu_forward_without_optimizer_backward_or_saved_weights(self):
        model = core.LogGuardV2().to(core.DEVICE).eval()
        tokens = core.torch.full((2, 512), 65, dtype=core.torch.uint8, device=core.DEVICE)
        cats = core.torch.ones((2, 4), dtype=core.torch.int64, device=core.DEVICE)
        numeric = core.torch.zeros((2, 9), device=core.DEVICE)
        refs = core.torch.tensor([[0, -1, -1, -1, -1, -1, -1], [1, 0, -1, -1, -1, -1, -1]], device=core.DEVICE)
        with core.torch.inference_mode():
            result = model(tokens, cats, numeric, refs, core.torch.zeros((2, 5), device=core.DEVICE))
        self.assertTrue(core.torch.isfinite(result).all())
        self.assertFalse(result.requires_grad)


if __name__ == '__main__':
    sys = __import__('sys')
    sys.stdout.reconfigure(encoding='utf-8')
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    core.save(REAL_ROOT / 'outputs/v2_dedale_only/implementation_checks.json',
              {'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
               'all_passed': result.wasSuccessful(), 'synthetic_fixture_rows_only': True,
               'optimizer_steps': 0, 'backward_calls': 0, 'new_trained_model_saved': False,
               'training_started_by_agent': False})
    raise SystemExit(0 if result.wasSuccessful() else 1)
