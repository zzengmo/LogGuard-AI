"""실측 CSV에서 NLP 기여와 검증할 수 없는 범위를 기계 판독 형태로 정리한다."""
from pathlib import Path
import json
import sys
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]


def summarize():
    folder=ROOT/'outputs/release'
    host=pd.read_csv(folder/'host_holdout_metrics.csv')
    selected=host[(host.held_out_host=='client1.breach.local')&(host.budget==.0001)].set_index('model')
    before=selected.loc['structured_context'];after=selected.loc['text_context']
    novelty=pd.read_csv(folder/'nlp_novelty_metrics.csv')
    tool=novelty[(novelty.subset=='unseen_executable_name')&(novelty.model=='deep_full')&(novelty.budget==.0001)].iloc[0]
    value={'study':'exploratory host holdout with train-host-only preprocessing',
        'held_out_host':'client1.breach.local','calibration_budget':.0001,
        'structured_context':{'TP':int(before.TP),'FP':int(before.FP),'AP':float(before.AP),
            'FPR':float(before.FPR),'recall':float(before.recall),
            'retrospective_recall_at_equal_test_FPR':float(before.retrospective_recall_at_budget)},
        'text_context':{'TP':int(after.TP),'FP':int(after.FP),'AP':float(after.AP),
            'FPR':float(after.FPR),'recall':float(after.recall),
            'retrospective_recall_at_equal_test_FPR':float(after.retrospective_recall_at_budget)},
        'AP_delta':float(after.AP-before.AP),
        'retrospective_equal_FPR_recall_delta':float(after.retrospective_recall_at_budget-before.retrospective_recall_at_budget),
        'unseen_executable_rows':int(tool.n),'unseen_executable_positives':int(tool.positive),
        'unseen_malicious_tool_detection_verified':False,
        'universal_NLP_superiority_supported':False,
        'interpretation':'Text improved held-out-host ranking and some strict-budget recall, with higher operating FP. Original no-text context model had higher AP. No universal claim.'}
    (folder/'nlp_contribution.json').write_text(json.dumps(value,indent=2),encoding='utf-8')
    print(json.dumps({'AP_delta':value['AP_delta'],'retrospective_equal_FPR_recall_delta':value['retrospective_equal_FPR_recall_delta']},indent=2))
    return value


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');summarize()
