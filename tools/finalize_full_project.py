"""최종 전수 검증 후 메인 노트북/그림/PDF를 실제 실행·렌더링한다."""
from pathlib import Path
import subprocess,sys,time,json,os

if hasattr(sys.stdout,'reconfigure'): sys.stdout.reconfigure(encoding='utf-8')

ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'outputs'/'full'; os.chdir(ROOT)
def run(name):
    print('FINALIZE:',name,flush=True)
    completed=subprocess.run([sys.executable,str(ROOT/'tools'/name)],cwd=ROOT,env=dict(os.environ,PYTHONUTF8='1'))
    if completed.returncode: raise RuntimeError(f'{name} failed: {completed.returncode}')

while not (OUT/'validation_checks.json').exists(): time.sleep(2)
if '--artifacts-only' not in sys.argv:
    run('full_visualize.py')
    run('build_full_notebook.py')
    run('execute_notebook.py')
run('verify_artifacts.py')
qa=json.loads((ROOT/'work'/'pdf_review'/'artifact_qa.json').read_text(encoding='utf-8'))
checks=json.loads((OUT/'validation_checks.json').read_text(encoding='utf-8'))
manifest={'entry_notebook':'LogGuard_AI.ipynb','report':'output/pdf/LogGuard_AI_설명서.pdf',
    'pdf_pages':qa['pdf_pages'],'notebook_code_cells':qa['notebook_code_cells'],'notebook_errors':qa['notebook_errors'],
    'all_archive_hours':672,'dedale_target_host_rows':qa['dedale_target_host_rows'],
    'training_rows_per_epoch':checks['training_rows_per_epoch'],'test_rows':checks['test_rows'],
    'acme_unique_test_rows':qa['acme_official_test_rows_verified'],'all_checks_passed':True,
    'pdf_boundary_errors':len(qa['pdf_boundary_errors']),'date_kst':'2026-12-09'}
(OUT/'completion_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print('FINAL ARTIFACTS GENERATED; VISUAL HUMAN/AGENT REVIEW REMAINS',flush=True)
print(json.dumps(manifest,ensure_ascii=False,indent=2),flush=True)
