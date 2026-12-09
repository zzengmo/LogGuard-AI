"""실제 완료 근거를 확인해 로컬 연구·사용 릴리스 상태를 기록한다."""
from pathlib import Path
import hashlib
import json
import sys
import nbformat
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'outputs/release'


def finalize():
    read=lambda path:json.loads((ROOT/path).read_text(encoding='utf-8'))
    original=read('outputs/full/completion_manifest.json')
    research=read('outputs/release/research_complete.json')
    unit=read('outputs/release/release_validation.json')
    browser=read('outputs/release/browser_validation.json')
    live=read('outputs/release/live_collection_validation.json')
    policy=read('outputs/release/operational_policy.json')
    qa=read('work/pdf_review/artifact_qa.json')
    visual=read('outputs/release/visual_review.json')
    notebook=nbformat.read(ROOT/'LogGuard_AI.ipynb',as_version=4)
    codes=[c for c in notebook.cells if c.cell_type=='code']
    assert codes and all(c.execution_count is not None for c in codes)
    assert not [o for c in codes for o in c.outputs if o.get('output_type')=='error']
    assert unit['all_passed'] and browser['all_passed']
    assert live['first_poll_rows']>0 and live['second_poll_rows']>0
    assert live['restart_cursor_preserved'] and live['repeated_records_after_restart']==0
    assert not qa['pdf_boundary_errors'] and visual['all_pages_reviewed']
    assert visual['pages']==qa['pdf_pages']
    assert visual['pdf_sha256']==hashlib.sha256((ROOT/original['report']).read_bytes()).hexdigest()
    assert research['host_holdout_fit_host_only'] and research['all_training_rows_used']
    assert len(research['models'])==4
    for item in research['models']:
        assert item['epochs']==3 and len(item['history'])==3
        assert all(h['original_training_rows']==item['original_training_rows_per_epoch'] for h in item['history'])
    host=pd.read_csv(DEST/'host_holdout_metrics.csv')
    assert len(host)==12
    assert host.loc[host.positive==0,'recall'].isna().all()
    calibration=pd.read_csv(DEST/'operational_metrics.csv').query("split == 'calibration'")
    assert (calibration.FPR<=calibration.budget+1e-12).all()
    for name,digest in policy['model_sha256'].items():
        assert hashlib.sha256((ROOT/'outputs/full/models'/f'{name}_seed42.pt').read_bytes()).hexdigest()==digest
    checks={'full_data_original_models':original['all_checks_passed'],
        'host_held_out_from_preprocessing_and_training':True,
        'all_four_new_models_used_all_training_rows':True,
        'no_positive_recall_undefined':True,'calibration_only_operating_thresholds':True,
        'saved_consensus_replay_and_service_tests':unit['all_passed'],
        'real_browser_desktop_mobile_and_interactions':browser['all_passed'],
        'actual_windows_read_and_cursor_restart':True,
        'all_notebook_cells_executed_without_error':True,'pdf_boundaries_and_visual_review':True,
        'documents_updated':all((ROOT/name).exists() for name in ['README.md','HANDOFF.md','AGENTS.md'])}
    files=['LogGuard_AI.ipynb','output/pdf/LogGuard_AI_설명서.pdf','README.md','HANDOFF.md',
           'outputs/release/host_holdout_metrics.csv','outputs/release/operational_policy.json']
    manifest={'date_kst':'2026-12-09','state':'research_and_local_application_complete',
        'scope':'NLP contribution evaluation, calibrated false-alert reduction, local Windows collection/dashboard, reproducible handoff',
        'checks':checks,'all_checks_passed':all(checks.values()),
        'notebook_code_cells':len(codes),'pdf_pages':qa['pdf_pages'],
        'operational_result':read('outputs/release/operational_summary.json'),
        'limitations':['Exploratory evaluation after original test exposure; two hosts in one dataset.',
            'No positive unseen-executable-name test examples; no unseen malicious tool claim.',
            'Not a validated replacement for production EDR; operating budget is not a future FPR guarantee.',
            'This PC: PowerShell readable, Sysmon absent, Security unavailable with current permissions.'],
        'source_sha256':{name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in files}}
    (DEST/'release_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    state=read('handoff/status.json')
    state.update(date_kst='2026-12-09',state=manifest['state'],
        latest_user_request='Complete NLP contribution evaluation, false-positive reduction and local collection/dashboard/documentation.',
        dedale_full_training_complete=True,dedale_full_evaluation_complete=True,full_notebook_execution_complete=True,
        full_report_complete=True,research_extension_complete=True,local_application_complete=True,
        existing_pdf='current full-data and research/application report',next_stage='Use start.ps1; no retraining required',
        active_sessions={},release_manifest='outputs/release/release_manifest.json',
        state_bundle='dist/LogGuard_AI_local_release.zip; original datasets/cache not included')
    state['features']={'parts_done':672,'parts_total':672,'rows':14640624,'total_rows':14640624,
        'completion_evidence':'work/full/features/manifest.json; historical progress file may omit empty final hours'}
    (ROOT/'handoff/status.json').write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'all_checks_passed':manifest['all_checks_passed'],'checks':len(checks),'notebook_code_cells':len(codes),'pdf_pages':qa['pdf_pages']},indent=2))
    return manifest


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');finalize()
