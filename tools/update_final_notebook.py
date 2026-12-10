"""Append and execute only the no-training integration section; preserve old outputs."""
import ast
import copy
import json
import os
from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
MARKER = '## 최종 팀 통합: 추가 학습 없이 완료'


def definitions(filename):
    source = (ROOT / 'tools' / filename).read_text(encoding='utf-8')
    return '\n\n'.join(ast.get_source_segment(source, node) for node in ast.parse(source).body
        if not (isinstance(node, ast.If) and '__name__' in ast.get_source_segment(source, node)))


def main():
    path = ROOT / 'LogGuard_AI.ipynb'
    notebook = nbformat.read(path, as_version=4)
    first = next((i for i, cell in enumerate(notebook.cells) if MARKER in cell.source), len(notebook.cells))
    original = copy.deepcopy(notebook.cells[:first])
    appendix = nbformat.v4.new_notebook()
    appendix.cells = [nbformat.v4.new_markdown_cell(MARKER + '''

사용자 v2를 동결한 상태에서 서우상 코드의 프로세스 관계 검토와 김형민 코드의 UTC 5분 구간 요약 아이디어를 통합했다. **아래 셀은 정의·저장 결과 확인만 실행한다. 학습, 실제 로그 수집, 서버 시작을 호출하지 않는다.**

모델 입력·가중치·임계값은 그대로이며 새 탐지 성능 향상을 주장하지 않는다. 최종 PDF는 `output/pdf/LogGuard_AI_최종통합_설명서.pdf`, 결과는 `outputs/final/`에 있다.

최종 PDF는 데이터·NLP·학습·보정·평가·팀 코드·앱 사용·발표 질의응답을 담은 종합 상세판이다. 기존 18쪽 통합 문서는 `LogGuard_AI_최종통합_요약본.pdf`로 보존했다. 제작 범위는 `outputs/final/detailed_report_manifest.json`에서 확인한다.
'''), nbformat.v4.new_code_cell('''from pathlib import Path
import json
import hashlib
import pandas as pd
import sys
from IPython.display import display
FINAL_ROOT=Path.cwd()
sys.path.insert(0,str(FINAL_ROOT/'tools'))
def final_read(name):
    return json.loads((FINAL_ROOT/'outputs/final'/name).read_text(encoding='utf-8'))
display(final_read('integration_summary.json'))
'''), nbformat.v4.new_markdown_cell('### 프로세스 근거·고정 UTC 구간 코드 정의\n\n관측 메타데이터를 별도 검토 인덱스로 만든다. 기존 예측을 수정하지 않는다.'),
        nbformat.v4.new_code_cell(definitions('full_review.py')),
        nbformat.v4.new_markdown_cell('### 원본·경보·모델별 기록을 유지하는 서비스 코드 정의'),
        nbformat.v4.new_code_cell(definitions('full_service.py')),
        nbformat.v4.new_markdown_cell('### 로컬 API와 화면 연결 코드 정의\n\n서버 main 함수는 정의만 한다.'),
        nbformat.v4.new_code_cell(definitions('full_dashboard.py')),
        nbformat.v4.new_markdown_cell('### 고정 모델·실제 기능 검사·보존 성능 확인'),
        nbformat.v4.new_code_cell('''frozen=final_read('frozen_artifacts.json')
for relative,expected in frozen['sha256'].items():
    actual=hashlib.sha256((FINAL_ROOT/relative).read_bytes()).hexdigest()
    assert actual==expected,relative
display(final_read('implementation_checks.json'))
display(final_read('regression_validation.json'))
display(final_read('browser_validation.json'))
display(pd.read_csv(FINAL_ROOT/'outputs/final/frozen_external_metrics.csv'))
display(final_read('functional_examples.json'))
print('고정 가중치·정책 검증 통과. 이번 섹션의 새 학습·실시간 수집: 없음.')
''')]
    os.environ['PYTHONUTF8'] = '1'
    os.environ['JUPYTER_RUNTIME_DIR'] = str(ROOT / 'work/jupyter_runtime')
    os.environ['IPYTHONDIR'] = str(ROOT / 'work/ipython')
    os.environ['JUPYTER_CONFIG_DIR'] = str(ROOT / 'work/jupyter_config')
    from jupyter_client.kernelspec import KernelSpecManager
    kernels = KernelSpecManager().find_kernel_specs()
    kernel = 'logguard' if 'logguard' in kernels else 'python3'
    NotebookClient(appendix, timeout=180, kernel_name=kernel,
                   resources={'metadata': {'path': str(ROOT)}}).execute()
    errors = [output for cell in appendix.cells for output in cell.get('outputs', []) if output.output_type == 'error']
    assert not errors
    notebook.cells = original + appendix.cells
    notice = '> **최신: 추가 학습 없는 팀 통합 완료.** 마지막 「최종 팀 통합」 섹션과 최종통합 PDF를 확인하세요. 이전 학습 셀은 재현 기록이므로 무심코 전체 실행하지 않습니다.\n\n'
    if notebook.cells[0].cell_type == 'markdown' and notice not in notebook.cells[0].source:
        notebook.cells[0].source = notice + notebook.cells[0].source
    for before, after in zip(original, notebook.cells):
        if before.cell_type == 'code':
            assert before.source == after.source and before.outputs == after.outputs
            assert before.execution_count == after.execution_count
    nbformat.write(notebook, path)
    result = {'historical_cells_preserved': len(original), 'new_cells': len(appendix.cells),
              'new_code_cells_executed': sum(c.cell_type == 'code' for c in appendix.cells),
              'execution_errors': 0, 'old_code_and_outputs_preserved': True,
              'training_performed': False, 'live_collection_started': False}
    (ROOT / 'outputs/final/notebook_validation.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2), flush=True)


if __name__ == '__main__':
    main()
