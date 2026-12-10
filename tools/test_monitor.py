"""Meaningful product checks: frozen inference parity, collector cursor safety and alert presentation."""
import copy
import datetime as dt
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from urllib.request import Request,urlopen
from urllib.error import HTTPError

os.environ['LOGGUARD_FORCE_CPU']='1'
from full_extract import ROOT
from full_service import timestamp
from monitor_collector import NativeCollector
from monitor_details import observed_details,redact
from monitor_service import MonitorService
from monitor_server import monitor_handler,LocalHTTPServer
from test_release import FakeDetector,sample


def xml(record,stamp,channel='Test'):
    return f'<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event"><System><Provider Name="Test"/><EventID>1</EventID><TimeCreated SystemTime="{stamp}"/><EventRecordID>{record}</EventRecordID><Channel>{channel}</Channel><Computer>TEST-PC</Computer></System><EventData><Data Name="Image">C:\\Windows\\notepad.exe</Data><Data Name="CommandLine">notepad.exe demo.txt</Data></EventData></Event>'


class TestAPI:
    def __init__(self,events=None):self.events=events or [];self.fail=False
    def enabled(self,ch):return True
    def query(self,ch,xpath,limit,reverse=False):
        if self.fail:raise OSError(5,'permission')
        return list(reversed(self.events))[:limit] if reverse else self.events[:limit]


class CollectorTests(unittest.TestCase):
    def test_poll_does_not_advance_checkpoint_before_storage_ack(self):
        with tempfile.TemporaryDirectory() as folder:
            api=TestAPI([xml(8,'2026-12-10T00:00:00Z')]);c=NativeCollector(folder,api,channels=['Test'],clock=lambda:dt.datetime(2026,12,10,0,1,tzinfo=dt.timezone.utc))
            events,cursors=c.poll();self.assertEqual(len(events),1);self.assertEqual(c.cursors,{})
            self.assertFalse(c.path.exists());c.commit(cursors);self.assertEqual(c.cursors,{'Test':8})
            self.assertEqual(NativeCollector(folder,api,channels=['Test']).cursors,{'Test':8})
    def test_unavailable_channel_is_not_reported_healthy(self):
        with tempfile.TemporaryDirectory() as folder:
            api=TestAPI();api.fail=True;c=NativeCollector(folder,api,channels=['Test'])
            events,cursors=c.poll();self.assertFalse(events);self.assertEqual(c.status[0]['state'],'denied');self.assertFalse(c.status[0]['available'])
    def test_reset_detected_without_losing_the_previous_checkpoint(self):
        with tempfile.TemporaryDirectory() as folder:
            api=TestAPI([xml(2,'2026-12-10T00:00:00Z')]);c=NativeCollector(folder,api,channels=['Test']);c.commit({'Test':99})
            events,proposed=c.poll();self.assertTrue(c.status[0]['reset']);self.assertEqual(c.cursors['Test'],99);self.assertEqual(proposed['Test'],2)
    def test_backlog_frontier_keeps_cross_channel_order(self):
        class API(TestAPI):
            def query(self,ch,xpath,limit,reverse=False):
                values=[xml(1,'2026-12-10T00:00:00Z',ch),xml(2,'2026-12-10T00:00:01Z',ch)] if ch=='A' else [xml(9,'2026-12-10T00:01:00Z',ch)]
                return list(reversed(values))[:1] if reverse else values[:limit]
        with tempfile.TemporaryDirectory() as folder:
            c=NativeCollector(folder,API(),channels=['A','B'],limit=2);events,cursors=c.poll()
            self.assertEqual([e['winlog']['channel'] for e in events],['A','A']);self.assertNotIn('B',cursors)


class PresentationTests(unittest.TestCase):
    def test_paths_are_observed_and_missing_paths_are_not_invented(self):
        event=sample();event['process']={'name':'demo.exe'}
        d=observed_details(event,{'alert':True,'process_name':'demo.exe'})
        self.assertIsNone(d['primary_path']);self.assertEqual(d['path_status'],'not_recorded')
        event['process']['executable']=r'C:\Apps\demo.exe';d=observed_details(event,{'alert':True})
        self.assertEqual(d['primary_path'],r'C:\Apps\demo.exe');self.assertFalse(d['changes_prediction'])
    def test_access_target_is_not_labelled_as_the_executing_file(self):
        event=sample();event['winlog'].update(event_id=10,provider_name='Microsoft-Windows-Sysmon',event_data={'SourceImage':r'C:\Tools\inspect.exe','TargetImage':r'C:\Windows\System32\lsass.exe'})
        d=observed_details(event,{'alert':True});self.assertEqual(d['process'],'inspect.exe');self.assertEqual(d['primary_path'],r'C:\Tools\inspect.exe')
        self.assertEqual(d['paths'][-1]['role'],'접근 대상');self.assertIn('인증 관련',d['category'])
    def test_normal_event_is_not_described_as_a_threshold_exceedance(self):
        self.assertIn('넘지 않았',observed_details(sample(),{'alert':False})['description'])
    def test_common_authentication_values_are_not_shown(self):
        text=redact('password="private-value" token=abc -secret xyz')
        self.assertNotIn('private-value',text);self.assertNotIn('abc',text);self.assertNotIn('xyz',text)


class ProductTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.service=MonitorService(Path(self.temp.name)/'live',detector_factory=FakeDetector,model_version='v2')
    def tearDown(self):self.service.close();self.temp.cleanup()
    def test_duplicate_input_does_not_duplicate_alarms_or_native_outbox(self):
        e=sample();e['process']['executable']=r'C:\Apps\demo.exe'
        self.service.ingest([e],'live');self.service.ingest([e],'live')
        state=self.service.monitor_snapshot();self.assertEqual((state['processed'],state['alerts'],state['unread']),(1,1,1))
        self.assertEqual(self.service.db.execute('SELECT count(*) FROM monitor_notifications').fetchone()[0],1)
    def test_repeat_popup_pacing_preserves_all_model_alarms(self):
        self.service.ingest([sample(1,'2026-12-10T00:00:00Z'),sample(2,'2026-12-10T00:00:01Z')],'live')
        self.assertEqual(self.service.monitor_snapshot()['alerts'],2)
        self.assertEqual(self.service.db.execute('SELECT count(*) FROM monitor_notifications').fetchone()[0],1)
    def test_replay_does_not_pollute_live_counts_or_native_alerts(self):
        self.service.ingest([sample()],'dataset-replay')
        self.assertEqual(self.service.monitor_snapshot()['processed'],0);self.assertEqual(self.service.monitor_snapshot('replay')['processed'],1)
        self.assertEqual(self.service.db.execute('SELECT count(*) FROM monitor_notifications').fetchone()[0],0)
    def test_ack_does_not_change_the_model_prediction(self):
        self.service.ingest([sample()],'live');row=self.service.monitor_snapshot()['alert_rows'][0]
        before=self.service.db.execute('SELECT payload,raw FROM events').fetchone();self.service.mark_seen(row['id'])
        self.assertEqual(tuple(before),tuple(self.service.db.execute('SELECT payload,raw FROM events').fetchone()))
        self.assertEqual((self.service.monitor_snapshot()['alerts'],self.service.monitor_snapshot()['unread']),(1,0))
    def test_connectivity_popup_is_not_counted_as_a_detection(self):
        self.service.test_notification();n=self.service.claim_notification()['notification']
        self.assertIn('테스트',n['title']);self.assertEqual(self.service.monitor_snapshot()['alerts'],0)
        self.assertIsNone(self.service.claim_notification()['notification'])
    def test_http_rejects_cross_origin_or_missing_token_mutation(self):
        server=LocalHTTPServer(('127.0.0.1',0),monitor_handler(self.service,'test-token'));thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();base=f'http://127.0.0.1:{server.server_port}'
        try:
            with urlopen(base+'/api/monitor') as r:self.assertEqual(json.load(r)['app'],'LogGuard AI Realtime')
            for headers in [{'Content-Type':'application/json'},{'Content-Type':'application/json','X-LogGuard-Token':'test-token','Origin':'https://example.com'}]:
                with self.assertRaises(HTTPError) as e:urlopen(Request(base+'/api/monitor/test-notification',data=b'{}',headers=headers))
                self.assertEqual(e.exception.code,403)
        finally:server.shutdown();server.server_close();thread.join()

    def test_notification_preference_survives_restart(self):
        self.service.set_notifications(False);self.service.close()
        self.service=MonitorService(Path(self.temp.name)/'live',detector_factory=FakeDetector,model_version='v2')
        self.assertFalse(self.service.monitor_snapshot()['native']['enabled'])


class FrozenParityTests(unittest.TestCase):
    def test_real_saved_v2_inference_is_unchanged_by_product_adapter(self):
        import numpy as np
        from v2_predict import V2Detector
        events=[json.loads(l) for l in (ROOT/'outputs/full/demo/harmless_sample.jsonl').read_text(encoding='utf-8').splitlines() if l.strip()]
        expected=V2Detector().score_events(copy.deepcopy(events))
        with tempfile.TemporaryDirectory() as folder:
            service=MonitorService(Path(folder)/'live',model_version='v2')
            try:
                service.ingest(copy.deepcopy(events),'dataset-replay')
                got=[json.loads(r['payload']) for r in service.db.execute('SELECT payload FROM events ORDER BY timestamp,id')]
                target=expected.sort_values(['timestamp','uid'])
                got=sorted(got,key=lambda x:(x['timestamp'],x['uid']))
                np.testing.assert_allclose([r['risk_score'] for r in got],target.risk_score.to_numpy(),rtol=0,atol=0)
                self.assertEqual([r['alert'] for r in got],target.alert.tolist())
                for r in got:self.assertFalse(service.event_detail(next(s['id'] for s in service.monitor_snapshot('replay')['events'] if s['uid']==r['uid']))['changes_prediction'])
            finally:service.close()


if __name__=='__main__':unittest.main(verbosity=2)
