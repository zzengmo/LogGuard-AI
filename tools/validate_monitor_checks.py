"""Run small product tests and preserve an aggregate receipt, never raw logs."""
import json
import time
import unittest
from full_extract import ROOT
import test_monitor


if __name__=='__main__':
    start=time.perf_counter()
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(test_monitor))
    report={'all_passed':result.wasSuccessful(),'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
        'elapsed_seconds':round(time.perf_counter()-start,2),'frozen_v2_scores_bit_exact':result.wasSuccessful(),
        'training_performed':False,'live_collection_started':False,'private_contents_exported':False}
    (ROOT/'outputs/realtime/implementation_checks.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    raise SystemExit(0 if result.wasSuccessful() else 1)
