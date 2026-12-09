"""저장 모델 재현, 경보 보존/그룹화, 수집 변환, HTTP 경계의 회귀 검증."""
import copy
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import numpy as np
import pandas as pd
from full_extract import ROOT, event_key
from full_service import LocalService, validate_event
from full_windows import parse_event_xml, WindowsCollector
from full_dashboard import handler_for


def sample(index=1,stamp='2026-12-09T00:00:00Z'):
    return {'@timestamp':stamp,'host':{'name':'TEST-PC'},
        'winlog':{'record_id':index,'event_id':1,'channel':'Test','provider_name':'Test'},
        'process':{'name':'notepad.exe','command_line':'notepad.exe sample.txt'}}


class FakeDetector:
    """경보 보존/그룹화 경로를 검사하기 위한 고정 점수. 성능 평가에 사용하지 않는다."""
    def __init__(self,budget): self.last_timestamp=None
    def score_events(self,events):
        rows=[]
        for event in events:
            rows.append({'uid':event_key(event),'timestamp':event['@timestamp'],
                'host':event['host']['name'],'process_name':'notepad.exe','text':'notepad.exe sample.txt',
                'alert':True,'risk_score':2.,'threshold':1.,'past_event_count':0,'parent_context_available':False})
        self.last_timestamp=pd.Timestamp(events[-1]['@timestamp'])
        return pd.DataFrame(rows).drop_duplicates('uid')


class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/'work/release')
        self.service=LocalService(Path(self.temp.name),FakeDetector,model_version='v1')
    def tearDown(self):
        self.service.close(); self.temp.cleanup()
    def test_dedup_group_ack_and_restart(self):
        self.service.ingest([sample(1),sample(2,'2026-12-09T00:00:01Z')],'unit')
        self.service.ingest([sample(1)],'unit')
        state=self.service.snapshot()
        self.assertEqual((state['processed'],state['alert_events'],state['cases']),(2,2,1))
        self.assertEqual(state['case_rows'][0]['event_count'],2)
        self.service.acknowledge(state['case_rows'][0]['id'])
        self.assertEqual(self.service.snapshot()['open_cases'],0)
        self.service.close()
        self.service=LocalService(Path(self.temp.name),FakeDetector,model_version='v1')
        self.assertEqual(self.service.snapshot()['processed'],2)
        self.assertEqual(self.service.snapshot()['open_cases'],0)
    def test_late_input_preserved_and_isolated(self):
        self.service.ingest([sample(2,'2026-12-09T00:01:00Z')],'unit')
        self.service.ingest([sample(1)],'unit')
        self.assertEqual(self.service.snapshot()['late_events'],1)
        self.assertEqual(self.service.snapshot()['processed'],2)
        self.assertEqual(str(self.service.detector('unit').last_timestamp),'2026-12-09 00:01:00+00:00')
    def test_invalid_import_is_rejected_before_queue(self):
        with self.assertRaises(ValueError): self.service.enqueue([sample(),{'host':{'name':'bad'}}],'unit')
        self.assertEqual(self.service.snapshot()['processed'],0)
        self.assertTrue(self.service.jobs.empty())
    def test_case_window_does_not_merge_unrelated_times(self):
        self.service.ingest([sample(1),sample(2,'2026-12-09T00:06:00Z')],'unit')
        self.assertEqual(self.service.snapshot()['cases'],2)
    def test_http_csrf_host_and_static_paths(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(self.service,'unit-token'))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        base=f'http://127.0.0.1:{server.server_port}'
        try:
            with urllib.request.urlopen(base+'/') as response:
                self.assertIn(b'LogGuard',response.read()); self.assertIn("frame-ancestors 'none'",response.headers['Content-Security-Policy'])
            def denied(path,headers,expected,method='POST'):
                req=urllib.request.Request(base+path,data=b'{}' if method=='POST' else None,headers=headers,method=method)
                with self.assertRaises(urllib.error.HTTPError) as error: urllib.request.urlopen(req)
                self.assertEqual(error.exception.code,expected)
            denied('/api/demo',{'Content-Type':'application/json'},403)
            denied('/api/demo',{'Content-Type':'application/json','X-LogGuard-Token':'unit-token','Origin':'https://example.org'},403)
            denied('/api/status',{'Host':'attacker.example'},403,'GET')
            denied('/reports/../../README.md',{},404,'GET')
            req=urllib.request.Request(base+'/api/demo',data=b'{}',headers={'Content-Type':'application/json','X-LogGuard-Token':'unit-token'})
            with urllib.request.urlopen(req) as response:self.assertEqual(response.status,200)
            self.service.jobs.join();self.assertGreater(self.service.snapshot()['processed'],0)
        finally:server.shutdown();server.server_close();thread.join()


class WindowsTests(unittest.TestCase):
    def test_sysmon_xml_preserves_process_and_parent(self):
        xml='''<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event"><System><Provider Name="Microsoft-Windows-Sysmon"/><EventID>1</EventID><Level>4</Level><TimeCreated SystemTime="2026-12-09T00:00:00Z"/><EventRecordID>12</EventRecordID><Channel>Microsoft-Windows-Sysmon/Operational</Channel><Computer>TEST-PC</Computer></System><EventData><Data Name="Image">C:\\Windows\\notepad.exe</Data><Data Name="CommandLine">notepad.exe sample.txt</Data><Data Name="ProcessGuid">{child}</Data><Data Name="ParentProcessGuid">{parent}</Data><Data Name="ProcessId">123</Data><Data Name="ParentImage">C:\\Windows\\explorer.exe</Data></EventData></Event>'''
        event=parse_event_xml(xml);validate_event(event)
        self.assertEqual(event['process']['name'],'notepad.exe')
        self.assertEqual(event['process']['parent']['entity_id'],'{parent}')
        self.assertEqual(event['process']['pid'],123)
        self.assertEqual(event['winlog']['record_id'],12)
    def test_security_hex_pid_and_cursor_restart(self):
        xml='''<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event"><System><Provider Name="Microsoft-Windows-Security-Auditing"/><EventID>4688</EventID><TimeCreated SystemTime="2026-12-09T00:00:00Z"/><EventRecordID>2</EventRecordID><Channel>Security</Channel><Computer>PC</Computer></System><EventData><Data Name="NewProcessName">C:\\Windows\\cmd.exe</Data><Data Name="NewProcessId">0x100</Data></EventData></Event>'''
        self.assertEqual(parse_event_xml(xml)['process']['pid'],256)
        with tempfile.TemporaryDirectory(dir=ROOT/'work/release') as folder:
            collector=WindowsCollector(folder);collector.commit({'Security':12})
            self.assertEqual(WindowsCollector(folder).cursors,{'Security':12})


class SavedModelTests(unittest.TestCase):
    def test_consensus_saved_model_reproduces_offline_scores(self):
        from full_features import FullFeatureStore
        from full_predict import FullLogGuardDetector
        from full_evaluate import metadata_rows, valid_split_indices
        store=FullFeatureStore();lo,hi=store.split_range(3)
        ix=np.arange(lo,min(lo+256,hi))
        frame=pd.DataFrame(metadata_rows(store,ix))
        detector=FullLogGuardDetector(mode='consensus',budget=.0001)
        results=detector.score_prepared(frame)
        binary=store.arrays['label'][ix]!=2
        test_ix=valid_split_indices(store,3)
        positions=np.searchsorted(test_ix,ix[binary])
        expected=np.load(ROOT/'work/release/consensus_3.npy',mmap_mode='r')[positions]
        np.testing.assert_allclose(results.risk_score.to_numpy()[binary],expected,rtol=1e-5,atol=1e-5)
        mutated=frame.copy();mutated['label']=1;mutated['red_team']=True
        other=FullLogGuardDetector(mode='consensus',budget=.0001).score_prepared(mutated)
        np.testing.assert_array_equal(results.risk_score.to_numpy(),other.risk_score.to_numpy())


if __name__=='__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    ROOT.joinpath('work/release').mkdir(parents=True,exist_ok=True)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    summary={'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
        'all_passed':result.wasSuccessful(),'test_ids':[test.id() for test,_ in result.failures+result.errors]}
    (ROOT/'outputs/release/release_validation.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    raise SystemExit(0 if result.wasSuccessful() else 1)
