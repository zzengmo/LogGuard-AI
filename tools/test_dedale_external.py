"""외부 평가 집계·누출 방지·캐시 검증. 합성 예제만 사용하며 학습하지 않는다."""
from pathlib import Path
import copy
import json
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
import evaluate_dedale_external as evaluate
from test_v2 import event


class ExternalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=evaluate.ROOT / 'work', prefix='external-evaluation-test-')
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def frames(self):
        a = pd.DataFrame({'uid': ['u' + str(i) for i in range(8)], 'host': ['host'] * 8,
                          'risk_score': [2, -1, 2, 2, -1, 2, 99, 99],
                          'deep_score': [2, -1, 2, 2, -1, 2, 99, 99],
                          'context_score': [2, -1, 2, 2, -1, 2, 99, 99]})
        b = a.copy()
        b['risk_score'] = [-1, 2, 2, -1, 2, -1, 99, 99]
        for budget in evaluate.BUDGETS:
            a['threshold_' + f'{budget:g}'] = 0.
            b['threshold_' + f'{budget:g}'] = 0.
        protocol = {'v1_component_thresholds': {name: {f'{budget:g}': 0. for budget in evaluate.BUDGETS}
                                               for name in ['deep_full', 'deep_struct_context']}}
        labels = {'u' + str(i): int(i < 3) for i in range(6)}
        return a, b, labels, protocol

    def test_metrics_and_paired_changes_use_same_labeled_population_only(self):
        a, b, labels, protocol = self.frames()
        metrics, paired, roc, hosts = evaluate.compare_frames(a, b, labels, protocol)
        self.assertEqual(len(metrics), 12)
        self.assertTrue(metrics.n.eq(6).all())
        self.assertFalse(metrics.threshold_fit_on_external.any())
        row = metrics[(metrics.model == 'v2_dedale_only') & (metrics.budget == evaluate.DEFAULT)].iloc[0]
        self.assertEqual((row.TP, row.FP, row.FN, row.TN), (2, 1, 1, 2))
        changes = paired[paired.budget == evaluate.DEFAULT].iloc[0]
        self.assertEqual((changes.extra_TP, changes.lost_TP, changes.removed_FP, changes.added_FP), (1, 1, 2, 1))
        self.assertTrue(roc.retrospective_only.all())
        self.assertFalse(roc.applied_to_app.any())

    def test_different_or_duplicate_observed_population_is_rejected(self):
        a, b, labels, protocol = self.frames()
        with self.assertRaises(ValueError):
            evaluate.compare_frames(a, b.iloc[:-1], labels, protocol)
        with self.assertRaises(ValueError):
            evaluate.compare_frames(pd.concat([a, a.iloc[:1]]), b, labels, protocol)

    def test_no_positive_host_has_undefined_recall(self):
        metric = evaluate.binary_metrics([False, False], [True, False])
        self.assertIsNone(metric['recall'])
        self.assertEqual(metric['FP'], 1)
        self.assertIsNone(evaluate.binary_metrics([True], [False])['precision'])

    def test_roc_respects_discrete_fp_budget_and_tied_scores(self):
        y = np.array([True, False, True, False], dtype=bool)
        rows = evaluate.retrospective_points(y, np.array([1., 1., .5, 0.]), 'fixture', 'raw_score')
        self.assertTrue(all(row['FP'] <= row['FP_budget'] for row in rows))
        self.assertTrue(all(row['TP'] == 0 for row in rows))  # highest score has an inseparable FP tie

    def test_join_excludes_ambiguous_and_rejects_conflicting_labels(self):
        path = self.root / 'join.csv'
        pd.DataFrame({'uid': ['a', 'b'], 'status': ['matched', 'ambiguous'], 'label': [1, 0]}).to_csv(path, index=False)
        self.assertEqual(evaluate.label_map_from_join(path), {'a': 1})
        pd.DataFrame({'uid': ['a', 'a'], 'status': ['matched', 'matched'], 'label': [1, 0]}).to_csv(path, index=False)
        with self.assertRaises(ValueError):
            evaluate.label_map_from_join(path)

    def test_score_cache_uses_every_observation_without_passing_labels(self):
        source, cache, out = self.root / 'source', self.root / 'cache', self.root / 'out'
        source.mkdir()
        observed = [event(i + 1, '2024-01-01T00:00:0' + str(i) + 'Z') for i in range(3)]
        (source / 'events.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in observed), encoding='utf-8')
        protocol = {'batch_size': 2, 'budgets': evaluate.BUDGETS, 'data_audit': {'unique_observed_events': 3}}
        seen = []
        class Detector:
            def __init__(self, **kwargs):
                self.thresholds = {str(f): {f'{b:g}': {'threshold': 0.} for b in evaluate.BUDGETS} for f in [0, 1, 2]}
            def score_events(self, rows):
                for row in rows:
                    if 'label' in row:
                        raise AssertionError('labels leaked')
                seen.extend(rows)
                return pd.DataFrame([{'uid': evaluate.event_key(row), 'risk_score': 1.,
                                      'past_event_count': 0, 'parent_context_available': False} for row in rows])
        with patch.multiple(evaluate, SOURCE=source, CACHE=cache, OUT=out), patch.object(evaluate, 'V2Detector', Detector):
            frame, _ = evaluate.score_all(protocol, 'v2_dedale_only')
            self.assertEqual(len(frame), 3)
            self.assertEqual(len(seen), 3)
            with patch.object(evaluate, 'V2Detector', side_effect=AssertionError('must reuse cache')):
                saved, _ = evaluate.score_all(protocol, 'v2_dedale_only')
                pd.testing.assert_frame_equal(frame, saved)
            with self.assertRaises(ValueError):
                evaluate.score_all({**protocol, 'different_model_hash': 'changed'}, 'v2_dedale_only')
            forbidden = copy.deepcopy(observed)
            forbidden[0]['label'] = 1
            (source / 'events.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in forbidden), encoding='utf-8')
            with self.assertRaises(ValueError):
                evaluate.score_all(protocol, 'another-fixture-job')


if __name__ == '__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ExternalTests))
    evaluate.save(evaluate.OUT / 'implementation_checks.json',
                  {'tests': result.testsRun, 'all_passed': result.wasSuccessful(),
                   'failures': len(result.failures), 'errors': len(result.errors),
                   'optimizer_steps': 0, 'backward_calls': 0, 'training_performed': False})
    raise SystemExit(0 if result.wasSuccessful() else 1)
