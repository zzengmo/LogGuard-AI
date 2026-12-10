"""Execute only the new monitor definitions; preserve every historical notebook cell."""
import ast
import copy
import json
import os
from pathlib import Path
import nbformat
from nbclient import NotebookClient

ROOT=Path(__file__).resolve().parents[1]
MARKER='## 실시간 결과물: Windows 로그 감시와 알림'


def definitions(filename):
    source=(ROOT/'tools'/filename).read_text(encoding='utf-8')
    return '\n\n'.join(ast.get_source_segment(source,node) for node in ast.parse(source).body
        if not (isinstance(node,ast.If) and '__name__' in ast.get_source_segment(source,node)))


def main():
    path=ROOT/'LogGuard_AI.ipynb';notebook=nbformat.read(path,as_version=4)
    first=next((i for i,c in enumerate(notebook.cells) if MARKER in c.source),len(notebook.cells))
    previous=copy.deepcopy(notebook.cells[:first]);appendix=nbformat.v4.new_notebook()
    appendix.cells=[nbformat.v4.new_markdown_cell(MARKER+'''

**실행 결과물은 `LogGuard_AI_실시간감시.cmd`**입니다. 창을 열면 읽기 전용 Windows 수집 → 저장 v2 추론 → 화면 경보/관측 경로/Windows 알림으로 연결합니다. 사용법은 `handoff/REALTIME_APP.md`, 로컬 배포는 `dist/LogGuard_AI_realtime_app.zip`입니다. 개인 원본과 예측은 `work/monitor_v2`에 별도로 보관합니다.

아래 셀은 새 모듈 정의와 저장된 검사 결과만 실행합니다. **서버/실시간 수집/학습을 이 노트북에서 시작하지 않습니다.** 기존 입력·가중치·보정값·과거 셀 출력은 보존합니다. 새 경로 설명·알림 간격은 모델 점수를 바꾸지 않습니다. 외부 탐지율 27.29%, 실제 FPR 4.24%는 그대로입니다. Windows 알림 API 전송과 실제 팝업 표시를 구분하며, 수집 권한 부족도 표시합니다.
'''),nbformat.v4.new_code_cell('''from pathlib import Path
import hashlib,json,os,sys
os.environ['LOGGUARD_FORCE_CPU']='1'
MONITOR_ROOT=Path.cwd()
sys.path.insert(0,str(MONITOR_ROOT/'tools'))
from IPython.display import display
''')]
    for filename,label in [('monitor_collector.py','네이티브 Windows 수집과 저장 확인 후 위치 갱신'),('monitor_details.py','관측된 경로·대상·설명과 화면 마스킹'),('monitor_service.py','원래 추론을 보존하는 경보 저장·알림 전달'),('monitor_server.py','로컬 전용 화면 API와 프로그램 생명주기')]:
        appendix.cells.extend([nbformat.v4.new_markdown_cell('### '+label+'\n\n정의만 읽습니다. main과 수집 시작 함수를 호출하지 않습니다.'),nbformat.v4.new_code_cell(definitions(filename))])
    appendix.cells.extend([nbformat.v4.new_markdown_cell('### 실제 기능 검사와 동결 근거\n\n실제 개인 로그는 원문을 내보내지 않은 수집 집계만 읽습니다. 공개 재생 160건/24경보는 독립 공격 성능 평가가 아닙니다.'),nbformat.v4.new_code_cell('''frozen=json.loads((MONITOR_ROOT/'outputs/final/frozen_artifacts.json').read_text(encoding='utf-8'))
for relative,expected in frozen['sha256'].items():
    assert hashlib.sha256((MONITOR_ROOT/relative).read_bytes()).hexdigest()==expected,relative
for filename in ['implementation_checks.json','browser_validation.json','live_validation.json']:
    result=json.loads((MONITOR_ROOT/'outputs/realtime'/filename).read_text(encoding='utf-8'))
    assert result['all_passed'],filename
    display(result)
print('원래 가중치·입력·보정 보존. 이 새 섹션 실행 중 학습·서버 시작·실시간 수집: 없음.')
''')])
    os.environ.update(PYTHONUTF8='1',JUPYTER_RUNTIME_DIR=str(ROOT/'work/jupyter_runtime'),IPYTHONDIR=str(ROOT/'work/ipython'),JUPYTER_CONFIG_DIR=str(ROOT/'work/jupyter_config'))
    from jupyter_client.kernelspec import KernelSpecManager
    kernel='logguard' if 'logguard' in KernelSpecManager().find_kernel_specs() else 'python3'
    NotebookClient(appendix,timeout=180,kernel_name=kernel,resources={'metadata':{'path':str(ROOT)}}).execute()
    assert not [o for c in appendix.cells for o in c.get('outputs',[]) if o.output_type=='error']
    notebook.cells=previous+appendix.cells
    assert notebook.cells[:len(previous)]==previous
    nbformat.write(notebook,path)
    receipt={'historical_cells_preserved':len(previous),'new_cells':len(appendix.cells),'new_code_cells_executed':sum(c.cell_type=='code' for c in appendix.cells),
        'execution_errors':0,'all_old_cells_and_outputs_preserved':True,'training_performed':False,'live_collection_started_by_notebook':False}
    (ROOT/'outputs/realtime/notebook_validation.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    print(json.dumps(receipt,indent=2),flush=True)


if __name__=='__main__':main()
