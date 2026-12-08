"""작성용 소스 조각을 하나의 자립적인 메인 노트북으로 합친다."""
from pathlib import Path
import ast,sys
import nbformat as nbf

ROOT=Path(__file__).resolve().parents[1]
if '--pilot' not in sys.argv and (ROOT/'tools'/'build_full_notebook.py').exists():
    import runpy
    runpy.run_path(str(ROOT/'tools'/'build_full_notebook.py'),run_name='__main__')
    raise SystemExit(0)
cells=[]
existing=nbf.read(ROOT/'LogGuard_AI.ipynb',as_version=4) if '--preserve-outputs' in sys.argv and (ROOT/'LogGuard_AI.ipynb').exists() else None
def md(text): cells.append(nbf.v4.new_markdown_cell(text.strip()))
def code(text): cells.append(nbf.v4.new_code_cell(text.strip()))
def source(name):
    text=(ROOT/'tools'/name).read_text(encoding='utf-8')
    tree=ast.parse(text); pre=[]; defs={}
    for node in tree.body:
        if isinstance(node,(ast.FunctionDef,ast.ClassDef)):
            defs[node.name]=ast.get_source_segment(text,node)
        elif isinstance(node,ast.If) and '__name__' in ast.get_source_segment(text,node): pass
        elif isinstance(node,ast.Expr) and isinstance(node.value,ast.Constant) and isinstance(node.value.value,str): pass
        else: pre.append(ast.get_source_segment(text,node))
    return '\n'.join(pre),defs
extract_pre,extract=source('extraction_cells.py')
model_pre,model=source('model_cells.py')
experiment_pre,experiment=source('experiment_cells.py')
inference_pre,inference=source('inference_cells.py')
acme_pre,acme=source('acme_cells.py')

md('''# LogGuard AI
## 자연어 기반 Windows 침해 행위 탐지 연구 노트북

**연구 질문**: Windows 로그의 텍스트와 시간·프로세스 문맥을 함께 쓰면, 정형 필드만 쓰는 모델보다 같은 오탐 예산에서 더 많은 공격 연관 이벤트를 찾는가?

이 파일 하나에 데이터 소개 → 원본 처리 → 전처리 → 기준 모델 → GRU 결합 모델 → 비교 실험 → 경보 리플레이 → 검증 → 설명 PDF 생성까지 실제 분석 코드를 담았다. 한국어 설명은 **무엇을 하는지, 왜 하는지, 어디까지 결론을 낼 수 있는지**를 함께 다룬다.

작성 기준일: **2026-12-08 (KST)**. 실행 환경·실제 지표는 아래 실행 출력과 `outputs/`에 기록한다.

> 이 결과는 연구용 오프라인 프로토타입이다. 실시간 Windows 로그 수집기나 상용 백신의 미탐 자료가 제공되지 않았으므로, 실제 백신 미탐·제로데이 탐지를 입증했다고 해석하지 않는다. 데이터에서 성능 향상이 나타나지 않으면 그 결과도 그대로 보고한다.''')
md('''### 먼저 실행하는 방법

1. 이 노트북을 데이터 4개가 있는 프로젝트 루트에서 연다.
2. 첫 실행은 `setup.ps1`을 실행하거나 `requirements.txt`로 Python 3.12 가상환경을 준비한다.
3. 커널을 프로젝트의 `.venv` Python으로 선택하고 **위에서 아래로 모두 실행**한다. 현재 제공본에는 실제 실행 출력이 저장되어 있다.
4. 첫 DEDALE 추출은 여러 분 이상 걸린다. 한 번 읽은 시간대는 `work/cache/`에 저장하여 재사용한다. 학습도 CPU에서 실행한다.

**기본 분석 범위**: 2025-01-06~13의 UTC 08·10·11·15시, CLIENT1·CLIENT2. 이 시간대의 원본은 모두 읽고 정답 매칭을 검증한 뒤 UID 해시로 **각 클래스에 같은 확률인 20%**를 표집한다. 선택 시간대 밖의 로그를 평가했다고 말하지 않는다. `SAMPLE_MODULUS=1`이면 선택 시간대의 모든 이벤트를 모델링한다. `DEDALE_DAYS`, `DEDALE_HOURS`를 넓히면 더 많은 원본을 읽는다. 월 전체로 확장할 때는 날짜 범위와 분할 경계도 함께 검토한다.

ACME4는 학습 파일 내부를 다시 학습/선택/보정으로 나누고, **공식 테스트 전체**를 배치 평가한다.''')
md('''### 1. 실행 설정과 원본 경로

난수 시드 42를 주 실험에 고정한다. 오탐 예산은 정상 이벤트 100개 중 1개인 1%다. 이 값은 연구 설계의 예시이므로 실제 운영 환경에서는 더 엄격한 예산을 정하고 정상 로그로 다시 보정해야 한다. `ThreadPoolExecutor`는 독립 압축 파일을 읽는 I/O 작업에만 쓴다.''')
code(extract_pre+'\nfrom IPython.display import display, Image, Markdown\nassert all((ROOT/name).exists() for name in ["system_logs_winlogbeat.zip","system_logs_labels.zip","train-process_uber_summary.parquet","test-process_uber_summary.parquet"]), "데이터 4개가 있는 폴더에서 실행하세요."\nprint("프로젝트:", ROOT)')
md('''### 2. 데이터 4개 소개

| 파일 | 자료의 단위 | 역할 | 주의점 |
|---|---|---|---|
| system_logs_winlogbeat.zip | Windows 이벤트 JSONL, ZIP 내부에 시간별 bz2 | 주 실험의 원본 텍스트·시간·프로세스 정보 | 이중 압축이며 모든 호스트가 라벨링된 것은 아님 |
| system_logs_labels.zip | 공격 연관 이벤트의 JSONL 부분집합 | 원본과 정확히 매칭하여 정답 생성 | Windows는 CLIENT1·CLIENT2만 사용; Linux 서버 라벨 제외 |
| train-process_uber_summary.parquet | Wintap 프로세스 실행 요약 | ACME4 추가 실험 학습/선택/보정 | 정답 생성 열·프로세스 종료 후 집계는 모델 입력에서 제외 |
| test-process_uber_summary.parquet | Wintap 프로세스 실행 요약 | ACME4 공식 테스트 전체 평가 | 실제 날짜가 학습 파일보다 앞섬. 미래 예측 성능으로 해석 금지 |

DEDALE은 모의 기업 환경에서 생성된 APT 관련 자료다. ACME4의 `red_team`은 공격팀 연관 프로세스이지 모든 실행이 개별 악성 명령이라는 뜻은 아니다. 두 정답과 수집 형식이 달라 행을 합쳐 하나의 데이터로 만들지 않는다.

출처: [DEDALE 공식 자료·라벨 설명](https://dedale.inria.fr/download.html), [DEDALE 배포 DOI](https://doi.org/10.57745/Y5JLDG), [LLNL 데이터 소개](https://gdo-wintap.llnl.gov/), [ACME 라벨 설명](https://github.com/llnl/Wintap-PyUtil/blob/main/README-Labels.md).''')
code('''inventory=[]
for name in ['system_logs_winlogbeat.zip','system_logs_labels.zip','train-process_uber_summary.parquet','test-process_uber_summary.parquet']:
    path=ROOT/name
    row={'file':name,'bytes':path.stat().st_size,'GB_decimal':path.stat().st_size/1e9}
    if path.suffix=='.parquet':
        pf=pq.ParquetFile(path); row.update(rows=pf.metadata.num_rows,columns=len(pf.schema_arrow.names))
    else:
        with zipfile.ZipFile(path) as archive:
            row['archive_members']=len(archive.infolist())
    inventory.append(row)
display(pd.DataFrame(inventory))
pd.DataFrame(inventory).to_csv(RESULT/'input_inventory.csv',index=False)''')
md('''### 3. Windows 정답 연결

클래스 1은 공격 행위에 직접 연결된 이벤트다. 클래스 2는 부수·연관 이벤트이므로 **정상(0)으로 강제 처리하지 않고 이진 학습·평가에서 제외**한다. 다만 과거 로그 문맥에는 그 시점에 관측한 필드만 사용할 수 있다.

원본에 라벨 열이 없으므로 호스트·채널·공급자·레코드 번호·시각·이벤트 ID로 키를 만든다. 같은 시간이라는 이유만으로 공격을 전파하지 않는다. 라벨에 없는 이벤트는 제공 범위 내의 **미매칭 배경**으로 취급한다. 이것이 악성 흔적이 전혀 없는 확정 정상이라는 보장은 없다.''')
code('\n\n'.join(extract[n] for n in ['nested','event_key','read_label_sets','flatten_event']))
md('''### 4. 원본 스트리밍과 추출 감사

27GB ZIP 전체를 디스크에 풀지 않고, 필요한 시간별 bz2만 순차 해독한다. 다른 호스트를 문자열로 먼저 거른 뒤 실제 `host.name`으로 다시 확인한다. 원본을 읽은 행 수·보존 행 수·라벨 수·중복·파싱 오류·소요 시간을 CSV로 남긴다. 정답 파일에 있는 양성 이벤트를 원본에 임의로 덧붙이지 않는다.

캐시는 같은 입력과 설정의 반복 실행용이다. 원본 파일을 바꿨다면 `work/cache`를 다른 이름으로 보관하고 새 캐시로 실행한다.''')
code(extract['extract_dedale'])
code('''extraction_audit=extract_dedale()
display(extraction_audit[['hour','scanned_lines','kept_rows','class1','class2','seconds']])
print('스캔 행 수:',f'{extraction_audit.scanned_lines.sum():,}')''')
md('''### 5. 텍스트 전처리와 시간 분할

일반 문장용 형태소 분석기를 명령줄에 그대로 쓰면 `-ExecutionPolicy`, 경로, 파이프 같은 실행 정보를 잃기 쉽다. 여기서는 소문자화·계정/호스트/긴 해시/시각/GUID 치환을 하고 옵션·경로·연산자는 남긴다. 영어 불용어 목록도 일괄 적용하지 않는다. 식별자 치환이 모든 실험 환경의 지름길 학습을 제거하는 것은 아니다.

학습은 1/6~8, 모델 선택(tune)은 1/9, 경보 기준 보정(calibration)은 1/10, 최종 테스트는 1/11~13이다. 같은 호스트의 연속 로그를 무작위로 섞어 나누지 않는다. 원본 전체 코호트의 정답 매칭부터 검증하고, 그 뒤 정답과 독립적인 20% 해시 표집을 적용한다. 시각은 데이터의 UTC를 유지한다.''')
code(model_pre)
code('\n\n'.join(model[n] for n in ['normalize_text','load_dedale_frame']))
code('''frame=load_dedale_frame()
display(frame.groupby(['split','label']).size().unstack(fill_value=0).rename(columns={0:'배경',1:'클래스1',2:'클래스2'}))
display(frame[['timestamp','event_code','process_name','text']].head(3))
print('표집 후 이벤트:',f'{len(frame):,}')''')
md('''### 6. 수업 내용 연결: BoW, DTM, TF-IDF와 SVD

로그 한 건을 문서로 보고 단어/명령 토큰을 세면 DTM이 된다. TF-IDF는 자주 등장하는 일반 토큰의 상대적 가중치를 낮춘다. 여기서는 수업의 원리와 같은 scikit-learn 구현을 사용하되 식을 명시한다.

`TF = 1 + ln(count)` (등장할 때), `IDF = ln((1+학습 문서 수)/(1+등장 문서 수)) + 1`, 이후 문서 벡터 L2 정규화. 단어 1~2그램으로 `executionpolicy bypass` 같은 인접 관계를 일부 보존한다. 최대 10,000개 특징·최소 문서 빈도 2는 CPU와 메모리를 고려한 고정값이다. TF-IDF와 단어 사전은 **학습 부분만 fit**한다.

GRU에 수천 차원 희소 벡터를 직접 넣지 않고 SVD로 최대 48차원으로 줄인다. 이는 사전학습 의미 임베딩이 아닌 학습 코퍼스의 저차원 통계 표현이다. 분산 설명 비율을 기록하고, 압축 과정에서 공격 구별 정보도 손실될 수 있음을 한계로 남긴다.

수업 자료 연결: `카운트기반의단어표현_추가.pdf`의 DTM/TF-IDF, `NLP.pdf`의 토큰화·정규화·RNN 개념. 수업 문구를 정답처럼 복사하는 대신 보안 로그에 맞게 적용한다.''')
md('''### 7. 정형 필드 기준 모델과 과거 문맥

기준 모델은 이벤트 ID·채널·공급자·프로세스 이름·부모 이름 등의 정형 필드를 사용한다. 로지스틱 회귀와 ExtraTrees 중 **tune AP가 높은 모델**을 구조 기준으로 고른다. 텍스트 TF-IDF 회귀와 정형+텍스트 회귀도 함께 둬서, 개선이 단순한 모델 복잡도 때문인지 살펴본다.

이전 5개 이벤트는 같은 분할·호스트·수집 시간대에서 10분 이내의 **엄격히 이전 시각**만 연결한다. 같은 타임스탬프의 순서는 추정하지 않는다. 부모는 GUID로 연결하고, 재사용될 수 있는 PID만으로 부모를 만들어내지 않는다. 부모의 과거 로그가 없으면 현재 이벤트가 직접 제공한 부모 명령을 사용할 수 있다. 이벤트 표집과 시간대 선택 때문에 이 문맥은 전체 프로세스 트리와 다르다.

원본 message 자체에 부모 명령·이름이 포함될 수도 있다. 따라서 부모 분기를 끄는 비교는 **모든 부모 정보를 제거한 실험이 아니라 명시적 부모 표현 경로를 추가하는 효과**의 비교다.''')
code('\n\n'.join(model[n] for n in ['structured_dict','causal_indices','prepare_features']))
md('''### 8. 딥러닝 결합 모델

현재 이벤트의 TF-IDF→SVD 표현과 정형 벡터를 결합해 64차원으로 투영한다. 이전 이벤트 표현과 시간 간격을 32차원 GRU에 입력하고, 부모 정보의 64차원 표현을 더해 이진 분류한다. GRU는 반복 신경망의 일종이며 LSTM보다 게이트가 단순해 CPU 실험에 적합하다. 이 선택이 성능상 최선이라는 뜻은 아니다.

구성 요소 제거 실험은 현재 이벤트만 / 시간 추가 / 부모 추가 / 모두 결합 / 텍스트 없이 구조·문맥만의 다섯 가지다. 손실 함수는 가중 BCE, 학습은 AdamW·배치 512·최대 6 epoch다. tune AP가 가장 높은 epoch를 복원한다. 원본 학습 배경만 최대 50,000행 규모로 줄이며 양성은 유지한다. 평가 데이터는 이 학습용 재표집을 적용하지 않는다. 점수는 보정된 감염 확률이 아니다.''')
code('\n\n'.join(model[n] for n in ['ContextDataset','LogGuardNet','neural_scores','train_neural']))
md('''### 9. 오탐 예산과 평가 지표

각 모델의 경보 임계값은 calibration의 **배경 점수**에서만 정한다. 동점이 많으면 보수적으로 경보를 줄여 보정 데이터의 FPR ≤ 1%를 지킨다. 테스트 분포가 달라지면 테스트 FPR은 1%와 다를 수 있다.

- 재현율 = TP/(TP+FN): 공격 연관 이벤트를 얼마나 찾았는가.
- 정밀도 = TP/(TP+FP): 경보 중 공격 연관 이벤트 비중.
- FPR = FP/(FP+TN): 배경 중 잘못 경보한 비중. 정상 1만 건당 오탐 수도 함께 표시한다.
- AP: 불균형 분류에서 사용하는 PR 곡선의 요약 지표. 정확도만 보면 대부분 정상이라고 해도 높다.
- `retrospective_recall_at_1pct_FPR`: 테스트 ROC에서 오탐 ≤ 1%인 점의 최대 재현율. **동일 테스트 예산의 사후 비교**이며 실제 사용할 임계값이 아니다.

정형 모델과 AI 점수를 단순 OR하면 오탐이 늘 수 있다. 보완 경보는 tune 배경의 평균적 분포로 점수를 맞춘 뒤 최대값을 취하고, 그 합성 점수의 임계값도 calibration에서 다시 정한다. 그래서 기존 모델이 찾던 일부 이벤트를 잃을 수도 있다. 추가 TP·잃은 TP·순변화를 모두 보고한다.''')
code('\n\n'.join(model[n] for n in ['threshold_for_fpr','wilson_interval','metrics']))
md('''### 10. 실제 학습과 비교 실험

주 모델 seed=42는 미리 고정한다. seed 43·44는 초기화에 따른 흔들림을 확인하는 반복 실험이며 테스트가 잘 나온 seed를 골라 바꾸지 않는다. 테스트 결과를 보고 전처리·시간대·임계값을 다시 선택하지 않는다.''')
code(experiment['run_dedale'])
code('''dedale_result,dedale_scores,thresholds,splits,main_model,preprocessing=run_dedale(frame)
display(dedale_result.loc[dedale_result.split=='test',['model','n','positive','TP','FP','recall','precision','FPR','FP_per_10000','AP','retrospective_recall_at_1pct_FPR']])''')
md('''### 11. 분포·PR·ROC·구성 요소 비교 시각화

ROC의 낮은 오탐 구간은 사후 점수 분리 능력을 보여준다. 운영 가능한 임계값의 결과는 표의 실제 테스트 FPR과 함께 읽어야 한다. 날짜별 분포는 특정 대량 파일·DLL 이벤트가 평가를 지배하는지도 확인하게 해준다.''')
code(experiment['plot_dedale'])
code('''plot_dedale(frame,dedale_result,dedale_scores,splits)
for name in ['dedale_distribution.png','dedale_pr_roc.png','dedale_ablation.png']:
    display(Image(filename=str(RESULT/'figures'/name)))''')
md('''### 12. 보완 탐지·불확실성·새 텍스트

호스트-시간 단위를 함께 재표집하는 paired bootstrap으로 재현율 차이의 95% 구간을 계산한다. 군집 수가 적고 같은 공격 캠페인의 반복 이벤트가 있으므로 이 구간을 전체 보안 환경의 성능 보장으로 보지 않는다. 새로운 텍스트 부분집합은 **정규화된 문자열이 학습에 없던 경우**이지 미학습 공격 유형이나 제로데이 정답은 아니다.''')
code('''complement=json.loads((RESULT/'dedale_complement_analysis.json').read_text(encoding='utf-8'))
display(complement)
display(dedale_result[(dedale_result.split=='test')&dedale_result.model.isin(['deep_full','deep_full_seed43','deep_full_seed44'])][['model','recall','FPR','AP']])
linear=joblib.load(RESULT/'models'/'logguard_preprocessing.joblib')['linear_models']['text_TFIDF_LR']
vocabulary=preprocessing['vectorizer'].get_feature_names_out()
weights=pd.DataFrame({'token':vocabulary,'weight':linear.coef_[0]})
display(weights.nlargest(15,'weight'))
print('계수는 텍스트 선형 모델의 연관성입니다. GRU 판단의 인과 설명으로 해석하지 않습니다.')''')
md('''### 13. 저장 모델과 경보 리플레이

`LogGuardDetector`는 저장한 모델을 다시 읽어 새 JSON 이벤트 또는 라벨 없는 준비 프레임에 위험 점수를 부여한다. 기본 `mode='complement_union'`은 재보정한 구조+AI 보완 경보다. `mode='deep_full'`은 주 신경망만, `mode='structured_baseline'`은 구조 기준만 점수화한다. 호출 사이에는 최근 10분의 관측 기록을 보존한다. 정답을 입력하지 않으며 명령줄을 실제 실행하지 않는다. 이벤트는 시간순으로 넣어야 한다. 실시간 수집·상용 EDR 연결·자동 차단 기능은 이 연구 범위에 포함하지 않는다.

경보에는 시각·프로세스·관측 텍스트·문맥 존재 여부를 보여주고 사용자 확인을 요청한다. 이 관측 증거를 신경망의 인과적 판단 근거라고 주장하지 않는다.''')
code(inference['LogGuardDetector'])
md('''### 14. 구현 검증

의미 있는 오류를 막는 검증만 수행한다: 동점 임계값, 정답/식별자 입력 금지, 옵션 보존, 보정 오탐 예산, 원본 정답 매칭, 시간·호스트·분할 문맥, 저장 모델의 라벨 없는 리플레이, 호출 경계에서 문맥 유지. 모든 테스트가 통과해야 아래에 PASS가 출력된다.''')
code(inference['validate_implementation'])
code('''checks,replay_output=validate_implementation(frame,dedale_result,dedale_scores,splits)
display(checks)
display(replay_output.head(8))
alerts=json.loads((RESULT/'alert_examples.json').read_text(encoding='utf-8'))
display(alerts[:1])''')
md('''### 15. ACME4 추가 실험

파일을 합치거나 DEDALE 모델을 그대로 이식하지 않고 별도 선형 기준 실험을 한다. 입력은 프로세스명·args 텍스트와 OS/아키텍처/부모 ID 존재 여부다. `red_team`, `bad_user`, `user_name`, 라벨·Sigma·MITRE·LOLBAS 파생 필드, 호스트·계정·PID·해시, 종료 이후의 파일/네트워크 집계는 입력하지 않는다.

공식 학습 파일에서 9/18 이전은 학습, 9/18~19는 tune, 9/20 이후는 보정이다. 학습은 배경 10%와 양성 전부를 쓰고, **tune/보정은 해당 기간의 모든 이벤트**를 사용한다. 양성이 매우 드물어 10% 표집 시 보정 양성이 0개가 되는 문제를 데이터 점검에서 확인했기 때문이다. 테스트는 겹치는 프로세스 ID를 제거한 공식 테스트 전체다. 테스트 파일이 과거이므로 이 실험은 **제공된 분할에서의 분포 차이 평가**다. 새 시점 일반화의 증명으로 쓰지 않는다.

ACME4는 프로세스 시작 시점 순서만으로 원본 로그 전체의 관측 순서를 복원할 수 없다. 수명 전체 집계를 제외해 미래 정보 위험을 줄였지만, 요약 파일 자체의 정보 가용 시점을 완전히 검증한 것은 아니다.''')
code(acme_pre+'\n\n'+'\n\n'.join(acme[n] for n in ['acme_structs','acme_texts','run_acme']))
code('''acme_result=run_acme()
display(pd.DataFrame(json.loads((RESULT/'acme_inventory.json').read_text(encoding='utf-8'))))
display(acme_result.loc[acme_result.split=='official_test',['model','n','positive','TP','FP','recall','precision','FPR','AP','retrospective_recall_at_1pct_FPR']])''')
md('''### 16. 재현 정보·데이터 계보·결론

원본은 수정하지 않는다. 파일 크기·수정 시각과 작은 원본들의 SHA-256을 저장한다. 27GB ZIP 전체 해시는 기본 실행에서 생략하고, 선택 ZIP 멤버 이름과 CRC를 함께 기록한다. 이 정보는 완전한 원본 전체 무결성 검사의 대체물이 아니다. 실제 패키지 버전·Python·난수 시드·코호트 설정도 저장한다.''')
code('''import importlib.metadata as metadata
provenance={'created_date_kst':'2026-12-08','python':platform.python_version(),'platform':platform.platform(),
 'seed':SEED,'target_fpr':TARGET_FPR,'dedale_days':DEDALE_DAYS,'dedale_hours_utc':DEDALE_HOURS,
 'sample_modulus':SAMPLE_MODULUS,'packages':{p:metadata.version(p) for p in ['numpy','pandas','pyarrow','scikit-learn','torch','matplotlib','nbformat','nbclient','reportlab','pymupdf']},'inputs':[]}
for row in inventory:
    path=ROOT/row['file']; record={'file':path.name,'bytes':path.stat().st_size,'mtime_ns':path.stat().st_mtime_ns,'sha256':None}
    if path.stat().st_size<1_000_000_000:
        digest=hashlib.sha256()
        with path.open('rb') as stream:
            for chunk in iter(lambda:stream.read(8*1024*1024),b''): digest.update(chunk)
        record['sha256']=digest.hexdigest()
    provenance['inputs'].append(record)
with zipfile.ZipFile(ROOT/'system_logs_winlogbeat.zip') as archive:
    provenance['selected_zip_members']=[{'name':name,'crc32':archive.getinfo(name).CRC} for name in extraction_audit.member]
(RESULT/'provenance.json').write_text(json.dumps(provenance,ensure_ascii=False,indent=2),encoding='utf-8')
test=dedale_result[dedale_result.split=='test'].set_index('model')
baseline=complement['selected_structured_baseline']; delta=float(test.loc['deep_full','recall']-test.loc[baseline,'recall'])
fair_delta=float(test.loc['deep_full','retrospective_recall_at_1pct_FPR']-test.loc[baseline,'retrospective_recall_at_1pct_FPR'])
display(Markdown(f"""**실험의 결론**: 정형 기준은 `{baseline}`이다. 고정된 보정 임계값에서 주 결합 모델의 재현율 차이는 {100*delta:+.1f}% 포인트이다. 두 모델의 실제 테스트 FPR도 함께 확인해야 한다. 테스트 ROC의 동일 1% 오탐 예산에서 재현율 차이는 {100*fair_delta:+.1f}% 포인트이다. 이 값은 사후 비교다.

이 결과로 특정 연구 코호트에서의 탐지 성능은 비교할 수 있다. 실제 기존 보안 제품이 놓친 공격, 다른 조직·기기·공격 유형, 또는 미래 제로데이 성능은 추가 자료 없이 결론 내릴 수 없다."""))
display(provenance['packages'])''')
md('''### 17. 설명 PDF 생성

PDF는 실제 CSV·JSON·그림을 읽어 데이터 소개, 각 선택의 근거, 전체 과정, 지표의 해석, 실행법, 발표용 질문·한계를 정리한다. `tools/build_report.py`는 보고서의 서식 작업만 담당하며 학습·평가 코드는 모두 이 노트북 안에 있다. PDF를 다시 생성해도 모델은 재학습하지 않는다.''')
code('''import subprocess,sys
report_script=ROOT/'tools'/'build_report.py'
if report_script.exists():
    completed=subprocess.run([sys.executable,str(report_script)],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
    print(completed.stdout)
    if completed.returncode: raise RuntimeError(completed.stderr)
else:
    print('설명 PDF 생성 스크립트가 없습니다. 프로젝트 전체 폴더를 사용하세요.')
print('분석 완료. outputs/의 지표·모델·경보와 output/pdf/의 설명서를 확인하세요.')''')

notebook=nbf.v4.new_notebook(cells=cells)
notebook.metadata={'kernelspec':{'display_name':'Python (LogGuard AI)','language':'python','name':'logguard'},
 'language_info':{'name':'python','version':'3.12.14'},'logguard':{'date_kst':'2026-12-08','entrypoint':True}}
if existing is not None:
    notebook.metadata['logguard'].update(existing.metadata.get('logguard',{}))
    saved={cell.source:cell for cell in existing.cells if cell.cell_type=='code'}
    for cell in notebook.cells:
        old=saved.get(cell.source) if cell.cell_type=='code' else None
        if old is not None:
            cell.outputs=old.outputs; cell.execution_count=old.execution_count; cell.metadata=old.metadata
nbf.write(notebook,ROOT/'LogGuard_AI.ipynb')
print('written',ROOT/'LogGuard_AI.ipynb','cells',len(cells))
