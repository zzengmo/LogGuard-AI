"""기존 노트북 실행 결과를 보존하고 v2 핵심 정의·후속 검증 결과만 추가·실행한다."""
from pathlib import Path
import ast,copy,hashlib,json,os,sys
import nbformat
from nbclient import NotebookClient

ROOT=Path(__file__).resolve().parents[1]
MARKER='## v2 사용자 학습 이후: 오탐 분석·외부 평가·앱 연결'


def definitions(name):
    text=(ROOT/'tools'/name).read_text(encoding='utf-8')
    nodes=ast.parse(text).body
    return '\n\n'.join(ast.get_source_segment(text,node) for node in nodes
                      if not (isinstance(node,ast.If) and '__name__' in ast.get_source_segment(text,node)))


def main():
    path=ROOT/'LogGuard_AI.ipynb';nb=nbformat.read(path,as_version=4)
    first=next((i for i,c in enumerate(nb.cells) if MARKER in c.source),len(nb.cells))
    nb.cells=nb.cells[:first];old_count=len(nb.cells);cells=[]
    notice='> **최신 상태: v2 사용자 학습·오탐 분석·미학습 외부 평가·앱 연결 완료.** 최신 결과는 마지막 「v2 사용자 학습 이후」 섹션에 있습니다. 해당 섹션은 코드 정의와 결과 확인만 수행합니다. 이전 v1 전체 파이프라인은 학습 재현용 기록으로 보존했습니다.\n\n'
    if nb.cells and nb.cells[0].cell_type=='markdown' and '최신 상태: v2 사용자 학습·오탐 분석' not in nb.cells[0].source:
        nb.cells[0].source=notice+nb.cells[0].source
    md=lambda text:cells.append(nbformat.v4.new_markdown_cell(text.strip()))
    code=lambda text:cells.append(nbformat.v4.new_code_cell(text.strip()))
    md(f'''{MARKER}

사용자가 v2 학습을 직접 완료했다. 아래는 **학습을 실행하지 않고** 저장된 결과·가중치와 독립 외부 로그를 확인한 후속 작업이다. 기존 v1 셀과 출력은 보존했다. 추가한 핵심 코드 셀은 정의만 하며 `run_training()`을 호출하지 않는다.

이번 외부 비교: Cerberus Trace. 고정 보정 예산 0.01%에서 기존 v1 탐지율 7.78% / FP 7,285, v2 탐지율 27.29% / FP 2,034. v2의 실제 외부 FPR은 4.24%이며 이전 RulePilot 20.7%와 직접 비교하지 않는다.

자세한 데이터 소개·선택 근거·원인 분석·한계: [v2 검증 및 앱 연결 설명서](output/pdf/LogGuard_AI_v2_검증_앱연결.pdf).''')
    code('''from pathlib import Path
import sys,json,hashlib
from IPython.display import display,Image
ROOT=Path.cwd()
if str(ROOT/'tools') not in sys.path:sys.path.insert(0,str(ROOT/'tools'))
REVIEW=ROOT/'outputs/posttrain'
def read_review(name):return json.loads((REVIEW/name).read_text(encoding='utf-8'))
print('현재 섹션은 저장 결과를 읽고 코드 정의만 실행합니다. 모델 학습은 시작하지 않습니다.')''')
    md('''### v2 공통 입력 계약과 자연어 표현

정답·호스트·계정·규칙 이름을 학습 텍스트에서 제외하고 명령·스크립트·기타 관측을 512바이트로 표현한다. 아래는 실제 유지보수 원본이다. 이 셀은 함수만 정의하고 대규모 전처리를 시작하지 않는다.''')
    code(definitions('v2_input.py'))
    md('''### v2 모델: 현재 이벤트 + 게이트를 통과한 문맥 잔차

바이트 임베딩·CNN·attention과 과거 GRU·부모 문맥을 결합한다. 현재 입력만으로 구분하는 점수와 문맥이 보탠 점수를 분리할 수 있어 오탐의 원인을 통제 점검했다.''')
    code(definitions('v2_model.py'))
    md('''### 학습·보정·개발 평가 코드 정의

실제로 사용한 전체 실행기 코드를 보관한다. **아래 셀은 정의만 하며 학습을 호출하지 않는다.** 이미 완료한 가중치는 `outputs/v2/models/`에 있다. 재학습은 사용자가 별도 버전과 입력을 준비하여 직접 결정한다.''')
    code(definitions('v2_pipeline.py'))
    md('''### 저장 모델 추론 코드

가중치와 입력·모델 코드의 SHA-256을 검사한다. 정답 없이 이벤트를 분석하고 엄격히 이전 시각의 문맥을 유지한다. 아래 셀은 추론기를 정의하며 로그 분석을 자동 시작하지 않는다.''')
    code(definitions('v2_predict.py'))
    md('''### 1. 실제 오탐 원인 분석

DEDALE 테스트 4,329,738행 전체를 재추론해 TP 601 / FP 295 / FN 102를 재현했다. 문맥 제거 점검은 원인 분석용이며 앱 정책을 바꾸지 않았다. 메모장 시연은 3행짜리 기능 점검이라 실제 환경의 오탐률 추정에 사용하지 않는다.''')
    code('''import pandas as pd
display(read_review('false_positive_summary.json'))
display(pd.read_csv(REVIEW/'dedale_error_cases.csv').head(12))
display(read_review('diagnostics.json'))''')
    md('''### 2. 학습에 쓰지 않은 외부 로그 비교

[Cerberus Trace](https://github.com/bazz-066/cerberus-trace)의 원본 EVTX 81,568개를 모두 점수화했다. 공개 CSV 제공 정답을 원본의 호스트·ID·시각·프로세스 GUID·관측 필드로 연결한 64,538개만 평가했다. 모호한 6,479행은 성능 계산에서 제외했다.

이 자료의 정답으로 모델·보정 임계값을 조정하지 않았다. 제공 라벨을 독립적으로 다시 주석한 결과는 아니며 이벤트 수를 독립 공격 횟수로 부르지 않는다.''')
    code('''display(read_review('external_data_audit.json'))
external_metrics=pd.read_csv(REVIEW/'external_metrics.csv')
display(external_metrics[['model','budget','TP','FP','FN','recall','precision','FPR']])
display(Image(filename=str(REVIEW/'external_comparison.png')))
display(read_review('external_summary.json'))''')
    md('''### 3. 같은 실제 FPR에서의 순위 진단

아래 표는 외부 정답을 사용해 사후 계산한 ROC 진단이며 앱의 운영 임계값이 아니다. 아주 엄격한 실제 FPR 0.01%에서 v2가 v1보다 낮은 경우도 보존한다. 모든 조건에서 v2 또는 NLP가 우수하다고 결론내리지 않는다.''')
    code("display(pd.read_csv(REVIEW/'external_retrospective_roc.csv'))\ndisplay(pd.read_csv(REVIEW/'external_by_host.csv'))")
    md('''### 4. 앱 연결과 검증

사전에 고정한 기본 조건에서 v2가 더 많은 악성 표시 이벤트를 잡고 오탐도 줄여 기본 연결로 선택했다. 앱에서 v1·v2를 바꿀 수 있고 각 모델의 기록·확인 상태는 별도로 보존한다. 0.01%는 보정 예산이며 외부 실제 FPR 4.24%를 보장값으로 바꿔 표시하지 않는다.

실행: `powershell -NoProfile -ExecutionPolicy Bypass -File .\\start.ps1` 후 `http://127.0.0.1:8765`. 화면의 **샘플 분석**, **연구 결과**, **분석 모델 선택**을 사용한다. 학습 명령을 다시 실행할 필요는 없다.''')
    code('''display(read_review('application_tests.json'))
display(read_review('browser_validation.json'))
completed=json.loads((ROOT/'outputs/v2/training_complete.json').read_text(encoding='utf-8'))
for name,digest in completed['models'].items():
    assert hashlib.sha256((ROOT/'outputs/v2/models'/(name+'.pt')).read_bytes()).hexdigest()==digest
print('사용자가 학습한 두 모델의 SHA-256이 유지됩니다. 이 섹션에서 재학습하지 않았습니다.')''')
    md('''### 해석과 다음 검증

이번 외부 자료에서는 v2가 기본 비교 모델보다 개선됐지만 탐지율은 27.29%이고 실제 FPR은 4.24%다. 새로운 조직·미래 공격·제로데이 성능을 입증하지 않았다. 이 자료도 이미 결과를 관찰했으므로 다음 모델 개발에서는 개발·회귀 자료로 취급하고, 최종 주장은 또 다른 독립 자료로 검증해야 한다.

재현: `verify_v2.ps1`은 고정 모델 외부 추론만 수행한다. `-DedaleAudit`는 전체 기존 캐시가 있을 때 오탐 전수 분석을 추가한다. 모델 학습은 실행하지 않는다.''')
    # Execute just this new section in a fresh kernel; never rerun historical training cells.
    os.environ['JUPYTER_PATH']=str(ROOT/'.venv/share/jupyter')
    os.environ['JUPYTER_RUNTIME_DIR']=str(ROOT/'work/jupyter_runtime')
    os.environ['IPYTHONDIR']=str(ROOT/'work/ipython')
    os.environ['MPLCONFIGDIR']=str(ROOT/'work/matplotlib')
    for name in ['JUPYTER_RUNTIME_DIR','IPYTHONDIR','MPLCONFIGDIR']:Path(os.environ[name]).mkdir(parents=True,exist_ok=True)
    if sys.platform=='win32':
        import asyncio
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    tail=nbformat.v4.new_notebook(cells=copy.deepcopy(cells))
    NotebookClient(tail,kernel_name='logguard',timeout=180,resources={'metadata':{'path':str(ROOT)}}).execute()
    errors=[o for c in tail.cells for o in c.get('outputs',[]) if o.get('output_type')=='error'];assert not errors
    nb.cells.extend(tail.cells);nb.metadata['posttrain']={'old_cells_preserved':old_count,'new_cells_executed':len(tail.cells),'training_called':False}
    nbformat.write(nb,path)
    record={'historical_cells_preserved':old_count,'new_cells_executed':len(tail.cells),'new_code_cells':sum(c.cell_type=='code' for c in tail.cells),'errors':0,'training_called':False}
    (ROOT/'outputs/posttrain/notebook_validation.json').write_text(json.dumps(record,indent=2),encoding='utf-8')
    print(json.dumps(record,indent=2),flush=True)


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');main()
