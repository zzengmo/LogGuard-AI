"""중간 결과도 저장하는 실제 Jupyter 실행기. 실패를 숨기지 않는다."""
from pathlib import Path
import os,sys,time,asyncio
import nbformat
from nbclient import NotebookClient

ROOT=Path(__file__).resolve().parents[1]
if sys.platform=='win32': asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
os.chdir(ROOT)
os.environ['PYTHONUTF8']='1'
os.environ['JUPYTER_PATH']=str(ROOT/'.venv'/'share'/'jupyter')
os.environ['JUPYTER_RUNTIME_DIR']=str(ROOT/'work'/'jupyter_runtime')
os.environ['IPYTHONDIR']=str(ROOT/'work'/'ipython')
os.environ['MPLCONFIGDIR']=str(ROOT/'work'/'matplotlib')
for key in ['JUPYTER_RUNTIME_DIR','IPYTHONDIR','MPLCONFIGDIR']: Path(os.environ[key]).mkdir(parents=True,exist_ok=True)
path=ROOT/'LogGuard_AI.ipynb'
notebook=nbformat.read(path,as_version=4)
client=NotebookClient(notebook,timeout=7200,kernel_name='logguard',resources={'metadata':{'path':str(ROOT)}})
def on_complete(cell,cell_index,**kwargs):
    nbformat.write(notebook,path)
    errors=[o.get('evalue','') for o in cell.get('outputs',[]) if o.get('output_type')=='error']
    print(f'cell {cell_index+1}/{len(notebook.cells)} completed'+(' ERROR '+str(errors) if errors else ''),flush=True)
client.on_cell_executed=on_complete
try:
    client.execute()
finally:
    nbformat.write(notebook,path)
errors=[(i,o.get('evalue')) for i,c in enumerate(notebook.cells) for o in c.get('outputs',[]) if o.get('output_type')=='error']
print('Notebook completed; errors=',errors,flush=True)
