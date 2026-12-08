"""저장된 실험 결과로 37번 셀 이후를 이어 실행한다. 학습을 반복하지 않는다."""
from pathlib import Path
import os,sys,asyncio
import nbformat
from nbclient import NotebookClient

ROOT=Path(__file__).resolve().parents[1]; os.chdir(ROOT)
if sys.platform=='win32': asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
os.environ.update(PYTHONUTF8='1',JUPYTER_PATH=str(ROOT/'.venv'/'share'/'jupyter'),
                  JUPYTER_RUNTIME_DIR=str(ROOT/'work'/'jupyter_runtime'),IPYTHONDIR=str(ROOT/'work'/'ipython'),
                  MPLCONFIGDIR=str(ROOT/'work'/'matplotlib'))
path=ROOT/'LogGuard_AI.ipynb'; original=nbformat.read(path,as_version=4)
warmup='''from pathlib import Path
from IPython.display import display,Image,Markdown
scope=globals()
scope['__name__']='notebook_resume'
for name in ['extraction_cells.py','model_cells.py','experiment_cells.py','inference_cells.py']:
    exec(compile((Path.cwd()/'tools'/name).read_text(encoding='utf-8'),name,'exec'),scope)
frame=pd.read_parquet(CACHE/'dedale_prepared.parquet')
extraction_audit=pd.read_csv(RESULT/'dedale_extraction_audit.csv')
inventory=pd.read_csv(RESULT/'input_inventory.csv').to_dict('records')
dedale_result=pd.read_csv(RESULT/'dedale_metrics.csv')
with np.load(RESULT/'dedale_score_arrays.npz') as arrays:
    dedale_scores={}
    for key in arrays.files:
        name,split=key.rsplit('__',1)
        dedale_scores.setdefault(name,{})[split]=arrays[key].copy()
with np.load(RESULT/'dedale_split_indices.npz') as arrays:
    splits={key:arrays[key].copy() for key in arrays.files}
bundle=joblib.load(RESULT/'models'/'logguard_preprocessing.joblib')
preprocessing=bundle['preprocessing']; thresholds=bundle['thresholds']
complement=json.loads((RESULT/'dedale_complement_analysis.json').read_text(encoding='utf-8'))
checks=json.loads((RESULT/'validation_checks.json').read_text(encoding='utf-8'))
assert all(str(v).startswith('PASS') for k,v in checks.items() if k!='replay_max_absolute_error')
print('Resume from completed DEDALE results; no retraining.')
'''
start=36
indices=([31,33,34,39,41] if '--validate-only' in sys.argv else
         [i for i in range(start,len(original.cells)) if original.cells[i].cell_type=='code'])
working=nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell(warmup)]+[original.cells[i] for i in indices],metadata=original.metadata)
client=NotebookClient(working,timeout=7200,kernel_name='logguard',resources={'metadata':{'path':str(ROOT)}})
def completed(cell,cell_index,**kwargs):
    if cell_index:
        original.cells[indices[cell_index-1]]=cell
        original.metadata['logguard']['tail_resumed_from_saved_dedale_results']=True
        nbformat.write(original,path)
    print('Completed resumed cell',cell_index,flush=True)
client.on_cell_executed=completed
try: client.execute()
finally:
    for j,index in enumerate(indices): original.cells[index]=working.cells[j+1]
    nbformat.write(original,path)
print('Resumed notebook complete',flush=True)
