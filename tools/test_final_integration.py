"""No-training checks for process evidence, grouping, migration and fixed-model parity."""
import copy
import datetime as dt
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

import numpy as np

from full_extract import ROOT, event_key
from full_service import LocalService
from full_review import observed
from test_release import FakeDetector, sample


def event(index, seconds, entity='', parent='', host='TEST-PC'):
    row = sample(index, (dt.datetime(2026, 12, 10, tzinfo=dt.timezone.utc)
                         + dt.timedelta(seconds=seconds)).isoformat())
    row['host']['name'] = host
    row['process'].update(entity_id=entity, parent={'entity_id': parent})
    return row


class ReviewTests(unittest.TestCase):
    def setUp(self):
        (ROOT / 'work/final_tests').mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=ROOT / 'work/final_tests')
        self.path = Path(self.temp.name) / 'live'
        self.service = LocalService(self.path, FakeDetector, model_version='v1')

    def tearDown(self):
        self.service.close()
        self.temp.cleanup()

    def test_process_identity_strict_past_host_source_and_horizon(self):
        rows = [event(1, 0, 'A'), event(2, 1, 'B'), event(3, 2, 'P'),
                event(4, 3, 'C', 'A'), event(5, 4, 'A', host='OTHER'),
                event(6, 700, 'A'), event(7, 701, 'P'), event(8, 702, 'C', 'A'),
                event(9, 703, 'B'), event(10, 704, 'A', 'P'), event(11, 704, 'A')]
        self.service.ingest(rows, 'unit')
        self.service.ingest([event(20, 703, 'A')], 'other-source')
        data = self.service.review_event('unit', event_key(rows[-2]))
        self.assertEqual({x['relationship'] for x in data['related_events']},
                         {'same_process', 'parent_process', 'child_process'})
        self.assertEqual({x['uid'] for x in data['related_events']},
                         {event_key(rows[i]) for i in [5, 6, 7]})
        self.assertFalse(data['changes_model_predictions'])

    def test_missing_identity_does_not_join_by_executable_name(self):
        rows = [event(1, 0), event(2, 1)]
        self.service.ingest(rows, 'unit')
        data = self.service.review_event('unit', event_key(rows[1]))
        self.assertEqual(data['related_events'], [])
        self.assertFalse(data['quality']['process_identity_available'])

    def test_five_minute_boundaries_dedup_and_late_preserve_counts(self):
        rows = [event(1, 299, 'A'), event(2, 300, 'A')]
        self.service.ingest(rows, 'unit')
        self.service.ingest(rows, 'unit')
        self.service.ingest([event(3, 298, 'A')], 'unit')
        state = self.service.snapshot()
        summary = state['five_minute_windows']
        self.assertEqual((state['processed'], state['alert_events'], state['late_events']), (3, 3, 1))
        self.assertEqual((summary['total_windows'], summary['alert_windows'], summary['preserved_alert_events']), (2, 2, 3))
        self.assertEqual(sum(x['event_count'] for x in summary['rows']), 3)

    def test_timezone_offsets_use_utc_buckets(self):
        rows = [event(1, 0), event(2, 1)]
        rows[0]['@timestamp'] = '2026-12-10T09:00:00+09:00'
        self.service.ingest(rows, 'unit')
        self.assertEqual(self.service.snapshot()['five_minute_windows']['total_windows'], 1)

    def test_old_database_migration_preserves_predictions_and_ack(self):
        self.service.ingest([event(1, 0, 'A')], 'unit')
        self.service.acknowledge(self.service.snapshot()['case_rows'][0]['id'])
        before = self.service.db.execute('SELECT payload,raw FROM events').fetchone()
        self.service.close()
        db = sqlite3.connect(self.path / 'logguard.sqlite3')
        try:
            db.executescript('DROP TABLE review_events; DROP TABLE review_windows;')
        finally:
            db.close()
        self.service = LocalService(self.path, FakeDetector, model_version='v1')
        after = self.service.db.execute('SELECT payload,raw FROM events').fetchone()
        self.assertEqual(tuple(before), tuple(after))
        self.assertEqual(self.service.snapshot()['open_cases'], 0)
        self.assertEqual(self.service.snapshot()['five_minute_windows']['preserved_alert_events'], 1)

    def test_v1_v2_indexes_are_separate(self):
        rows = [event(1, 0, 'A')]
        self.service.ingest(rows, 'unit')
        self.service.switch_model('v2')
        self.assertEqual(self.service.snapshot()['five_minute_windows']['total_windows'], 0)
        self.service.ingest(rows, 'unit')
        self.service.switch_model('v1')
        self.assertEqual(self.service.snapshot()['five_minute_windows']['preserved_alert_events'], 1)

    def test_window_detail_limit_preserves_all_event_counts(self):
        rows = [event(i, 1) for i in range(1, 206)]
        self.service.ingest(rows, 'unit')
        window = self.service.snapshot()['five_minute_windows']['rows'][0]
        data = self.service.review_window('unit', window['host'], window['bucket'])
        self.assertEqual(data['summary']['event_count'], 205)
        self.assertEqual(len(data['events']), 200)
        self.assertTrue(data['truncated'])

    def test_labels_are_not_review_features(self):
        original = event(1, 0, 'A')
        changed = copy.deepcopy(original)
        changed.update(label=1, y=1, attack_name='irrelevant')
        self.assertEqual(observed(original), observed(changed))

    def test_actual_v2_scores_and_alerts_match_frozen_detector(self):
        from v2_predict import V2Detector
        rows = [json.loads(line) for line in (ROOT / 'outputs/full/demo/harmless_sample.jsonl').read_text(encoding='utf-8').splitlines()]
        expected = V2Detector().score_events(copy.deepcopy(rows)).set_index('uid')
        self.service.close()
        self.service = LocalService(self.path, model_version='v2')
        self.service.ingest(rows, 'fixed-sample')
        actual = self.service.snapshot()
        by_uid = {x['uid']: x for x in actual['events']}
        np.testing.assert_allclose([by_uid[k]['risk_score'] for k in expected.index], expected.risk_score.to_numpy(), atol=1e-5)
        self.assertEqual([by_uid[k]['alert'] for k in expected.index], expected.alert.tolist())
        self.assertEqual(actual['five_minute_windows']['preserved_alert_events'], int(expected.alert.sum()))


if __name__ == '__main__':
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ReviewTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    out = ROOT / 'outputs/final'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'implementation_checks.json').write_text(json.dumps({
        'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
        'all_passed': result.wasSuccessful(), 'training_performed': False,
        'fixed_score_parity_checked': True, 'process_evidence_and_window_grouping_checked': True
    }, indent=2), encoding='utf-8')
    raise SystemExit(0 if result.wasSuccessful() else 1)
