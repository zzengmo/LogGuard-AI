"""외부 정답의 식별자 연결·중복·모호성 처리를 검증한다."""
from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import patch
import pandas as pd
import external_validate as target


class AnnotationTests(unittest.TestCase):
    def test_parse_uses_record_identity_not_attack_command(self):
        with tempfile.TemporaryDirectory(dir=target.WORK) as folder:
            root=Path(folder);gt=root/'TTP_malicious_logs(Ground-Truth)';gt.mkdir()
            text='''Atomic Test #1 - Example
Log1
09/03/2024 02:52:09 PM
LogName=Microsoft-Windows-Sysmon/Operational
EventCode=1
ComputerName=TEST-PC
RecordNumber=42
Message=Process Create:
UtcTime: 2024-09-03 06:52:09.460
CommandLine: notepad.exe
host = TEST-PCsource = C:\\capture\\T1195.evtxsourcetype = WinEventLog
'''
            (gt/'T1195_malicious_logs(GT).txt').write_text(text,encoding='utf-8')
            with patch.object(target,'SOURCE',root): rows,problems=target.parse_ground_truth()
            self.assertFalse(problems);self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['key'],target.match_key('test-pc','Microsoft-Windows-Sysmon/Operational','1',42))
            self.assertEqual(rows[0]['source_file'],'T1195.evtx')
            self.assertNotIn('CommandLine',rows[0])

    def resolve(self,records,annotations):
        with tempfile.TemporaryDirectory(dir=target.WORK) as folder:
            root=Path(folder)
            (root/'outputs').mkdir()
            frame=pd.DataFrame(records);frame.timestamp=pd.to_datetime(frame.timestamp,utc=True)
            frame.to_parquet(root/'records.parquet',index=False)
            with patch.multiple(target,ROOT=root,DEST=root/'outputs'):
                return target.resolve_annotations([{'cache':'records.parquet'}],annotations,[])

    def test_duplicate_exports_match_one_unique_event(self):
        key=target.match_key('pc','channel',1,3)
        records=[{'annotation_key':key,'uid':'same','timestamp':'2024-01-01T00:00:00Z','source_file':n} for n in ['a.evtx','b.evtx']]
        positives,ambiguous,audit=self.resolve(records,[{'key':key,'source_file':None,'utc_time':None}])
        self.assertEqual(positives,{'same'});self.assertFalse(ambiguous)
        self.assertEqual(audit['matched_blocks'],1)

    def test_reused_record_number_requires_disambiguation(self):
        key=target.match_key('pc','channel',1,3)
        records=[{'annotation_key':key,'uid':uid,'timestamp':stamp,'source_file':'a.evtx'} for uid,stamp in [('old','2024-01-01T00:00:00Z'),('new','2024-02-01T00:00:00Z')]]
        positives,ambiguous,audit=self.resolve(records,[{'key':key,'source_file':None,'utc_time':None}])
        self.assertFalse(positives);self.assertEqual(ambiguous,{'old','new'})
        self.assertEqual(audit['ambiguous_blocks'],1)

    def test_utc_identity_resolves_reused_record(self):
        key=target.match_key('pc','channel',1,3)
        records=[{'annotation_key':key,'uid':uid,'timestamp':stamp,'source_file':'a.evtx'} for uid,stamp in [('old','2024-01-01T00:00:00Z'),('new','2024-02-01T00:00:00Z')]]
        positives,ambiguous,audit=self.resolve(records,[{'key':key,'source_file':None,'utc_time':'2024-02-01 00:00:00'}])
        self.assertEqual(positives,{'new'});self.assertFalse(ambiguous)


if __name__=='__main__':
    import sys
    sys.stdout.reconfigure(encoding='utf-8')
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    target.write_json(target.DEST/'implementation_validation.json',{'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'all_passed':result.wasSuccessful()})
    raise SystemExit(0 if result.wasSuccessful() else 1)
