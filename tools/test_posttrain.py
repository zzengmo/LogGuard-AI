"""학습 없이 실제 저장 모델·앱 전환·기록 분리·외부 평가 집계를 검증한다."""
from pathlib import Path
import json,tempfile,threading,time,unittest,urllib.request,urllib.error
import numpy as np
import pandas as pd
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from full_extract import ROOT
from full_service import LocalService
from full_dashboard import handler_for
from test_release import FakeDetector,sample


class ModelSwitchTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'work/posttrain_tests').mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/'work/posttrain_tests')
        self.service=LocalService(Path(self.temp.name)/'live',lambda budget:FakeDetector(budget),model_version='v1')
    def tearDown(self):
        self.service.close();self.temp.cleanup()
    def test_models_keep_separate_records_and_acknowledgements(self):
        self.service.ingest([sample()], 'test');self.assertEqual(self.service.snapshot()['processed'],1)
        self.service.switch_model('v2');self.assertEqual(self.service.snapshot()['processed'],0)
        self.service.ingest([sample()], 'test');state=self.service.snapshot()
        self.assertEqual(state['events'][0]['model_version'],'v2')
        self.service.acknowledge(state['case_rows'][0]['id'])
        self.service.switch_model('v1');self.assertEqual(self.service.snapshot()['processed'],1)
        self.assertEqual(self.service.snapshot()['open_cases'],1)
        self.service.switch_model('v2');self.assertEqual(self.service.snapshot()['open_cases'],0)
    def test_switch_is_blocked_during_a_real_queued_analysis(self):
        entered=threading.Event();release=threading.Event()
        class Blocking(FakeDetector):
            def score_events(self,events):
                entered.set();release.wait(10);return super().score_events(events)
        self.service.detector_factory=lambda budget:Blocking(budget)
        self.service.enqueue([sample()], 'queued');self.assertTrue(entered.wait(5))
        self.assertEqual(self.service.snapshot()['pending_jobs'],1)
        try:
            with self.assertRaises(ValueError):self.service.switch_model('v2')
        finally:release.set()
        self.service.jobs.join();self.service.switch_model('v2')
        self.assertEqual(self.service.snapshot()['model']['selected'],'v2')
    def test_http_model_change_and_external_report(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),handler_for(self.service,'test-token'))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        url=f'http://127.0.0.1:{server.server_port}'
        try:
            request=urllib.request.Request(url+'/api/model',data=b'{"model":"v2"}',headers={'Content-Type':'application/json','X-LogGuard-Token':'test-token'})
            with urllib.request.urlopen(request) as response:self.assertEqual(json.load(response)['selected'],'v2')
            with urllib.request.urlopen(url+'/api/posttrain') as response:
                result=json.load(response);self.assertEqual(result['summary']['unique_labeled_events'],64538)
            request=urllib.request.Request(url+'/api/model',data=b'{"model":"v1"}',headers={'Content-Type':'application/json'})
            with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(request)
            self.assertEqual(error.exception.code,403)
        finally:server.shutdown();server.server_close();thread.join()


class SavedResultTests(unittest.TestCase):
    def test_unreviewed_weights_are_not_activated(self):
        from app_models import make_detector
        with patch('app_models.read_result',return_value={'weights':{'nlp_context':'0'*64}}):
            with self.assertRaises(ValueError):make_detector('v2',.0001)
    def test_all_external_rows_are_scored_and_metrics_recompute(self):
        from sklearn.metrics import confusion_matrix
        base=ROOT/'work/posttrain_sources';labels=json.loads((base/'labels.json').read_text())
        metrics=pd.read_csv(ROOT/'outputs/posttrain/external_metrics.csv')
        for name in ['v1_consensus','v2_nlp_context','v2_no_text_context']:
            frame=pd.read_parquet(base/(name+'_predictions.parquet'))
            self.assertEqual(len(frame),81568);self.assertTrue(frame.uid.is_unique)
            frame=frame[frame.uid.isin(labels)]
            self.assertEqual(len(frame),64538)
            y=frame.uid.map(labels).to_numpy()
            pred=frame.risk_score.to_numpy()>=frame['threshold_0.0001'].to_numpy()
            tn,fp,fn,tp=confusion_matrix(y,pred,labels=[0,1]).ravel()
            row=metrics[(metrics.model==name)&(metrics.budget==.0001)].iloc[0]
            self.assertEqual((tp,fp,fn,tn),(row.TP,row.FP,row.FN,row.TN))
    def test_real_v2_service_matches_saved_cli_inference(self):
        from v2_predict import V2Detector
        with (ROOT/'outputs/full/demo/harmless_sample.jsonl').open(encoding='utf-8') as stream:
            events=[json.loads(line) for line in stream]
        reference=V2Detector().score_events(events)
        with tempfile.TemporaryDirectory(dir=ROOT/'work/posttrain_tests') as folder:
            service=LocalService(Path(folder)/'live',model_version='v2')
            try:
                service.ingest(events,'sample');state=service.snapshot()
                actual=pd.DataFrame(state['events']).set_index('uid').loc[reference.uid]
                np.testing.assert_allclose(actual.risk_score.to_numpy(),reference.risk_score.to_numpy(),atol=1e-5)
                self.assertEqual(state['processed'],3);self.assertEqual(state['alert_events'],2)
            finally:service.close()


if __name__=='__main__':unittest.main()
