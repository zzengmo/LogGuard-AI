"""v2 공통 입력·문맥·보정 검증. optimizer/backward/학습 함수는 호출하지 않는다."""
from pathlib import Path
import collections
import copy
import hashlib
import json
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
from full_extract import ROOT
from full_windows import parse_event_xml
from v2_input import canonical_event,byte_tokens,categorical_ids,window
from v2_model import LogGuardV2,torch,DEVICE
import v2_pipeline as pipeline
from v2_predict import V2Detector


def event(record=1,stamp='2024-01-01T00:00:00Z',host='PC',entity='a',parent=''):
    return {'@timestamp':stamp,'host':{'name':host},'event':{'code':1},'log':{'level':'information'},
        'winlog':{'event_id':1,'record_id':record,'channel':'Microsoft-Windows-Sysmon/Operational','provider_name':'Microsoft-Windows-Sysmon',
                  'event_data':{'Image':'C:\\Windows\\notepad.exe','CommandLine':'notepad.exe sample.txt','ProcessGuid':entity,'ParentProcessGuid':parent}},
        'process':{},'message':''}


def random_detector(model,cfg):
    """메모리 안의 미학습 모델로 변환 일치만 검사한다. 배포 파일을 만들지 않는다."""
    detector=V2Detector.__new__(V2Detector)
    detector.cfg=cfg;detector.mode='fixture';detector.key='.0001';detector.model=model
    detector.thresholds={str(f):{'.0001':{'threshold':0.,'low_support':False}} for f in [0,1,2]}
    detector.histories=collections.defaultdict(lambda:collections.deque(maxlen=5))
    detector.latest={};detector.relations={};detector.pending=[];detector.pending_stamp=None;detector.last_timestamp=None
    return detector


class InputTests(unittest.TestCase):
    def test_winlogbeat_flat_xml_equivalence(self):
        raw=event()
        xml='''<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event"><System><Provider Name="Microsoft-Windows-Sysmon"/><EventID>1</EventID><Level>4</Level><TimeCreated SystemTime="2024-01-01T00:00:00Z"/><EventRecordID>1</EventRecordID><Channel>Microsoft-Windows-Sysmon/Operational</Channel><Computer>PC</Computer></System><EventData><Data Name="Image">C:\\Windows\\notepad.exe</Data><Data Name="CommandLine">notepad.exe sample.txt</Data><Data Name="ProcessGuid">a</Data><Data Name="ParentProcessGuid"></Data></EventData></Event>'''
        wb=canonical_event(raw);converted=canonical_event(parse_event_xml(xml))
        flat={'uid':wb['uid'],'timestamp':raw['@timestamp'],'host':'pc','event_code':'1','channel':raw['winlog']['channel'],
            'provider':raw['winlog']['provider_name'],'level':'information','command':'notepad.exe sample.txt',
            'process_name':'notepad.exe','parent_name':'','parent_command':'','entity':'a','parent_entity':'',
            'message':'Process Create:\nImage: C:\\Windows\\notepad.exe\nCommandLine: notepad.exe sample.txt\nProcessGuid: a'}
        cached=canonical_event(flat)
        for key in ['command','script','details','masked_details','numeric','entity','parent_entity']:
            self.assertEqual(wb[key],converted[key],key);self.assertEqual(wb[key],cached[key],key)
        self.assertEqual(byte_tokens(wb),byte_tokens(cached))

    def test_source_image_is_not_lost(self):
        raw=event();raw['winlog']['event_id']=10
        raw['winlog']['event_data']={'SourceImage':'C:\\Windows\\reader.exe','SourceProcessGUID':'source-guid','TargetImage':'C:\\Windows\\target.exe'}
        row=canonical_event(raw)
        self.assertEqual(row['process_name'],'reader.exe');self.assertEqual(row['entity'],'source-guid')
        self.assertIn('targetimage=',row['details'])

    def test_powershell_flat_and_structured_script_match(self):
        raw=event();raw['winlog']['event_id']=4104;raw['winlog']['event_data']={'ScriptBlockText':'Get-Process | Select-Object Name'}
        a=canonical_event(raw)
        flat={'uid':'flat','timestamp':raw['@timestamp'],'host':'pc','event_code':'4104','channel':raw['winlog']['channel'],
              'provider':raw['winlog']['provider_name'],'level':'information','command':'','process_name':'','parent_name':'',
              'parent_command':'','entity':'','parent_entity':'',
              'message':'Creating Scriptblock text (1 of 1):\nGet-Process | Select-Object Name\n\nScriptBlock ID: irrelevant'}
        self.assertEqual(a['script'],canonical_event(flat)['script'])

    def test_labels_and_mitre_metadata_never_change_features(self):
        raw=event();a=canonical_event(raw)
        raw.update(label=1,red_team=True,mitre_technique='T0000',rule={'description':'malicious'})
        raw['winlog']['event_data']['User']='domain\\secret'
        b=canonical_event(raw)
        self.assertEqual(byte_tokens(a),byte_tokens(b));self.assertEqual(categorical_ids(a),categorical_ids(b))

    def test_long_command_keeps_tail_and_new_names_have_bytes(self):
        row=canonical_event(event());row['command']='head '+('a'*2000)+' tail-marker'
        data=byte_tokens(row)
        self.assertEqual(len(data),512);self.assertIn(b'tail-marker',data[:160])
        other=copy.deepcopy(row);other['details']='image=new-program.exe'
        self.assertNotEqual(data,byte_tokens(other))

    def test_process_identity_can_be_masked_without_erasing_command(self):
        row=canonical_event(event())
        self.assertNotEqual(byte_tokens(row),byte_tokens(row,True))
        self.assertEqual(byte_tokens(row)[:160],byte_tokens(row,True)[:160])


class ModelTests(unittest.TestCase):
    @unittest.skipUnless(DEVICE.type=='cuda','CUDA is optional')
    def test_cuda_forward_without_optimizer_or_backward(self):
        model=LogGuardV2().to(DEVICE).eval()
        tokens=torch.full((16,512),65,dtype=torch.uint8,device=DEVICE)
        cats=torch.ones((16,4),dtype=torch.int64,device=DEVICE)
        numeric=torch.zeros((16,9),device=DEVICE)
        references=torch.full((16,7),-1,dtype=torch.int64,device=DEVICE)
        references[:,0]=torch.arange(16,device=DEVICE)
        with torch.inference_mode():risk=model(tokens,cats,numeric,references,torch.zeros((16,5),device=DEVICE))
        self.assertTrue(torch.isfinite(risk).all())

    def test_empty_text_and_missing_context_are_finite(self):
        torch.manual_seed(3);model=LogGuardV2().eval()
        tokens=torch.zeros((2,512),dtype=torch.uint8);cats=torch.zeros((2,4),dtype=torch.int64);numeric=torch.zeros((2,9))
        refs=torch.tensor([[0,-1,-1,-1,-1,-1,-1],[1,-1,-1,-1,-1,-1,-1]])
        with torch.inference_mode():output=model(tokens,cats,numeric,refs,torch.zeros(2,5))
        self.assertTrue(torch.isfinite(output).all())

    def test_no_text_comparator_is_invariant_to_token_changes(self):
        torch.manual_seed(4);model=LogGuardV2(use_text=False).eval()
        cats=torch.ones((2,4),dtype=torch.int64);numeric=torch.zeros((2,9));refs=torch.tensor([[0,-1,-1,-1,-1,-1,-1],[1,0,-1,-1,-1,-1,-1]])
        with torch.inference_mode():
            a=model(torch.ones((2,512),dtype=torch.uint8),cats,numeric,refs,torch.zeros(2,5))
            b=model(torch.full((2,512),125,dtype=torch.uint8),cats,numeric,refs,torch.zeros(2,5))
        torch.testing.assert_close(a,b,rtol=0,atol=0)


class PipelineTests(unittest.TestCase):
    def test_canonical_prepare_handles_empty_and_nonempty_cache_without_training(self):
        cfg=pipeline.config()
        with tempfile.TemporaryDirectory(dir=ROOT/'work',prefix='v2-prepare-test-') as folder:
            root=Path(folder).resolve();self.assertTrue(root.is_relative_to((ROOT/'work').resolve()))
            (root/'outputs/external').mkdir(parents=True)
            pd.DataFrame({'status':['matched'],'matched_uid':['other']}).to_csv(root/'outputs/external/ground_truth_matches.csv',index=False)
            fields={'uid':'one','timestamp':'2024-01-01T00:00:00Z','host':'pc','event_code':'1','channel':'channel','provider':'provider','level':'information',
                    'command':'notepad.exe','message':'Image: notepad.exe','process_name':'notepad.exe','parent_name':'','parent_command':'','entity':'a','parent_entity':'','label':1}
            pd.DataFrame([fields]).to_parquet(root/'one.parquet',index=False)
            pd.DataFrame([fields]).iloc[:0].to_parquet(root/'empty.parquet',index=False)
            plan=[{'name':name,'kind':'dedale','role':'train','group':'train','paths':[name+'.parquet'],'rows':rows} for name,rows in [('one',1),('empty',0)]]
            with patch.multiple(pipeline,ROOT=root,WORK=root/'work',OUT=root/'outputs/v2'):
                parts=pipeline.prepare_parts(cfg,'fixture',plan)
                self.assertEqual([p['rows'] for p in parts],[1,0])
                saved=pd.read_parquet(root/parts[0]['path'])
                self.assertEqual(saved.label.tolist(),[1]);self.assertEqual(len(saved.tokens.iloc[0]),512)
                self.assertFalse((root/'outputs/v2/models').exists())

    def test_training_weights_ignore_test_labels(self):
        cfg=pipeline.config()
        class Store:pass
        store=Store();store.a={'role':np.array([0]*9+[3]*2),'source':np.array([0]*5+[1]*6),
            'label':np.array([0,0,0,1,1,0,0,1,2,0,1]),'family':np.array([0,0,0,0,1,0,0,2,2,0,1])}
        before=pipeline.group_weights(store,cfg);store.a['label'][-2:]=[1,0]
        self.assertEqual(before,pipeline.group_weights(store,cfg));self.assertEqual(before['original_training_rows'],8)

    def test_calibration_budgets_hold_for_each_family_and_source(self):
        scores=np.tile(np.array([0.,0.,1.,2.,3.,4.,5.,6.,7.,8.]),6)
        families=np.repeat([0,1,2],20);sources=np.tile(np.repeat([0,1],10),3);labels=np.zeros(60,dtype=int)
        result=pipeline.calibrate(scores,labels,families,sources,[.1,.01])
        for f in [0,1,2]:
            for s in [0,1]:
                for budget in [.1,.01]:
                    threshold=result[str(f)][f'{budget:g}']['threshold']
                    self.assertLessEqual(float(np.mean(scores[(families==f)&(sources==s)]>=threshold)),budget+1e-12)

    def test_cached_and_streaming_context_match_without_training(self):
        cfg=pipeline.config();events=[event(1,entity='a'),event(2,entity='b',parent='a'),
            event(3,'2024-01-01T00:00:01Z',entity='c',parent='a'),
            event(4,'2024-01-01T00:00:02Z',host='OTHER',entity='d',parent='a'),
            event(5,'2024-01-01T00:00:03Z',entity='c')]
        records=[canonical_event(raw) for raw in events]
        records=sorted(records,key=lambda row:(pd.Timestamp(row['timestamp']),row['host'],row['uid']))
        with tempfile.TemporaryDirectory(dir=ROOT/'work',prefix='v2-test-') as folder:
            path=Path(folder).resolve();self.assertTrue(path.is_relative_to((ROOT/'work').resolve()))
            rows=[]
            for row in records:
                rows.append({'uid':row['uid'],'timestamp':pd.Timestamp(row['timestamp']),'host':row['host'],
                    'entity':row['entity'],'parent_entity':row['parent_entity'],'tokens':byte_tokens(row),'masked':byte_tokens(row,True),
                    'hint_tokens':window('parent='+row['parent_text'],512) if row['parent_text'] else b'',
                    'cats':categorical_ids(row),'numeric':row['numeric'],'label':0,'family':1})
            frame=pd.DataFrame(rows);frame.to_parquet(path/'canonical.parquet',index=False)
            with patch.multiple(pipeline,ROOT=path,WORK=path/'work',OUT=path/'outputs'):
                pipeline.build_store(cfg,'fixture',[{'name':'fixture','path':'canonical.parquet','rows':len(rows),'hint_rows':0,'group':'one','role':'train','kind':'dedale'}])
            with patch.multiple(pipeline,ROOT=path,WORK=path/'work',OUT=path/'outputs'),pipeline.V2Store() as store:
                batch=store.batch(np.arange(len(rows)),cfg)
                self.assertTrue(np.all(store.a['seq'][:][store.a['seq'][:]>=0]<np.repeat(np.arange(len(rows)),5)[(store.a['seq'][:]>=0).ravel()]))
                torch.manual_seed(5);model=LogGuardV2().eval()
                with torch.inference_mode():offline=model(*[torch.from_numpy(value) for value in batch]).numpy()
                detector=random_detector(model,cfg)
                streamed=detector.score_events(events).set_index('uid').loc[frame.uid]
                np.testing.assert_allclose(offline,streamed.risk_score.to_numpy(),rtol=2e-5,atol=2e-5)
                # Equal-timestamp records split across calls must produce the same causal state.
                detector=random_detector(model,cfg)
                together=pd.concat([detector.score_events(events[:1]),detector.score_events(events[1:])]).set_index('uid').loc[frame.uid]
                np.testing.assert_allclose(offline,together.risk_score.to_numpy(),rtol=2e-5,atol=2e-5)


if __name__=='__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    folder=ROOT/'outputs/v2';folder.mkdir(parents=True,exist_ok=True)
    pipeline.save(folder/'implementation_checks.json',{'tests':result.testsRun,'failures':len(result.failures),
        'errors':len(result.errors),'all_passed':result.wasSuccessful(),'optimizer_steps':0,'new_model_weights_saved':False})
    raise SystemExit(0 if result.wasSuccessful() else 1)
