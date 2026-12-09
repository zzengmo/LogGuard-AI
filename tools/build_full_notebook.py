"""모든 핵심 코드를 메인 ipynb에 직접 넣는다. 외부 학습 모듈 호출 래퍼가 아니다."""
from pathlib import Path
import ast,json,sys
import nbformat as nbf

ROOT=Path(__file__).resolve().parents[1]
cells=[]; sections=[]
def md(text):
    cells.append(nbf.v4.new_markdown_cell(text.strip()))
    sections.append({'cell':len(cells),'title':text.strip().splitlines()[0]})
def code(text): cells.append(nbf.v4.new_code_cell(text.strip()))
def module(name):
    text=(ROOT/'tools'/name).read_text(encoding='utf-8'); parsed=ast.parse(text); pre=[]; definitions={}
    for node in parsed.body:
        snippet=ast.get_source_segment(text,node)
        if isinstance(node,(ast.FunctionDef,ast.ClassDef)): definitions[node.name]=snippet
        elif isinstance(node,ast.ImportFrom) and (node.module or '').startswith('full_'): continue
        elif isinstance(node,ast.If) and '__name__' in (snippet or ''): continue
        elif isinstance(node,ast.Expr) and isinstance(node.value,ast.Constant) and isinstance(node.value.value,str): continue
        else: pre.append(snippet.replace("ROOT=Path(__file__).resolve().parents[1]","ROOT=Path.cwd()"))
    return '\n'.join(pre),definitions
ep,e=module('full_extract.py'); pp,p=module('full_prepare.py'); fp,f=module('full_features.py')
tp,t=module('full_train.py'); vp,v=module('full_evaluate.py'); ap,a=module('full_acme.py')
ip,i=module('full_predict.py'); qp,q=module('full_validate.py'); gp,g=module('full_visualize.py')
rp,r=module('full_research_extension.py'); op,o=module('full_operational.py')

md('''# LogGuard AI — 전체 데이터 프로젝트
## 자연어 기반 Windows 침해 행위 탐지: 전수 학습·평가와 보완 경보

**연구 질문:** 명령줄·원본 텍스트와 시간·프로세스 문맥을 결합하면, 정형 필드 기준보다 같은 오탐 예산에서 더 많은 공격 연관 이벤트를 찾을 수 있는가?

이 메인 파일에 전체 ZIP 추출 → 데이터 소개 → 정규화 → 전수 특징 → 선형/GRU 학습 → 오탐 보정 → 전수 평가 → 추가 ACME4 실험 → 저장 모델 경보 → 검증 → 설명 PDF까지 **핵심 코드를 직접** 넣었다. tools/full_*.py는 동일 코드의 작성·유지보수·CLI 원본이다.

**범위:** 27GB ZIP의 시간별 bz2 **672개 모두**, 라벨 제공 범위 CLIENT1·CLIENT2의 **전 기간·전 시간대·모든 이벤트**. 이벤트 표집과 학습 5만 행 제한을 제거했다. ACME4도 학습 구간 전수 및 공식 테스트 전수를 처리한다. 동일 프로세스의 완전 중복은 별도 감사 후 정리한다.

작성 기준일: **2026-12-09 KST**. 자료의 시간과 분할은 UTC다. 연구용 오프라인 프로젝트이며 상용 보안 제품의 실제 미탐·제로데이 탐지 성공을 입증한 것은 아니다. 성능이 낮거나 NLP 기여가 확인되지 않은 결과도 그대로 보고한다.''')
md('''### 실행 안내

1. 데이터 4개를 이 파일과 같은 루트에 둔다. `setup.ps1`은 공통 CPU 환경, `setup_gpu.ps1`은 지원 NVIDIA GPU용 별도 패키지를 준비한다.
2. 새 `.venv` 커널에서 위에서 아래로 실행한다. GPU 패키지가 있으면 먼저 읽고 CUDA가 없으면 CPU로 실행한다.
3. 첫 실행은 전체 압축 로그를 해독하므로 오래 걸린다. 같은 원본/설정의 완료 캐시와 모델은 재사용하며, `FORCE_RETRAIN=True`면 모델을 다시 학습한다.
4. 출력은 `outputs/full/`, 재시작 캐시는 `work/full/`, 설명서는 `output/pdf/`다. 기존 표본 실험은 `work/pilot_archive/`에 보존했다.

학습/평가 데이터에 정답 없이 다른 장치를 정상으로 추가하지 않는다. “전체 ZIP 처리”는 라벨 범위의 모든 행을 사용한다는 뜻이며, 모든 Windows 장치에 완전한 정답이 생겼다는 뜻이 아니다.''')
md('''### 1. 원본·설정과 데이터 소개

DEDALE의 한 행은 Windows 이벤트, ACME4의 한 행은 프로세스 요약이다. 라벨 단위와 수집 형식이 달라 별도 실험으로 다룬다. 원본은 수정하지 않는다. 아래에서 실제 파일 크기·행 수·스키마를 확인한다.''')
code(ep+'\nfrom IPython.display import display,Image,Markdown\nFORCE_RETRAIN=False\nassert all((ROOT/name).exists() for name in ["system_logs_winlogbeat.zip","system_logs_labels.zip","train-process_uber_summary.parquet","test-process_uber_summary.parquet"])\nprint("Project:",ROOT)')
code('''inventory=[]
for name in ['system_logs_winlogbeat.zip','system_logs_labels.zip','train-process_uber_summary.parquet','test-process_uber_summary.parquet']:
    path=ROOT/name; item={'file':name,'bytes':path.stat().st_size,'GB_decimal':path.stat().st_size/1e9}
    if path.suffix=='.parquet':
        pf=pq.ParquetFile(path); item.update(rows=pf.metadata.num_rows,columns=len(pf.schema_arrow.names))
    else:
        with zipfile.ZipFile(path) as archive: item['archive_members']=len(archive.infolist())
    inventory.append(item)
display(pd.DataFrame(inventory))''')
md('''### 2. 정답 매칭과 원본 평탄화

Windows 라벨은 CLIENT1·CLIENT2에 제공된다. 클래스 1은 직접 공격 연결 이벤트, 클래스 2는 부수·연관 이벤트다. 클래스 2를 정상으로 강제 처리하지 않고 이진 학습/평가에서 제외하되 당시 관측한 문맥에는 사용할 수 있다.

호스트·채널·공급자·레코드 번호·시각·이벤트 ID로 정확히 연결한다. 시간상 가까운 이벤트를 일괄 공격으로 라벨링하지 않는다. 미매칭 행은 제공 범위 안의 배경이며 완전한 정상 보장은 아니다.''')
code('\n\n'.join(e[n] for n in ['preserve_pilot','nested','event_key','label_sets','flatten']))
md('''### 3. ZIP의 모든 시간대 스트리밍

672개 내부 bz2를 모두 해독하며 다른 장치도 원본 읽기 행 수에 포함한다. 대상 두 장치만 평탄화해 작은 Parquet 배치로 저장한다. 같은 ZIP CRC의 이전 **전수 원본 캐시**는 재사용할 수 있다. 캐시를 표본 데이터와 혼동하지 않는다.

전체 ZIP SHA-256, 처리 파일 수·기간·원본 행 수·대상 행 수, 라벨 누락과 파싱 오류를 감사한다. 다른 장치에는 임의의 정상 라벨을 붙이지 않는다.''')
code('\n\n'.join(e[n] for n in ['archive_plan','extract_one','extract_all']))
code('''extract_all()
coverage=json.loads((OUT/'archive_coverage.json').read_text())
display(coverage)
display(json.loads((OUT/'dedale_join_audit.json').read_text()))''')
md('''### 4. 전수 텍스트와 절대 날짜 분할

형태소 분석이나 일반 문장용 구두점 제거를 강제로 적용하지 않는다. 영문 명령 옵션·경로·연산자는 실행의 의미를 담기 때문이다. 소문자화와 계정·시각·GUID·긴 해시 치환을 하고, 원본 메시지의 부모 이름/명령 줄은 별도 부모 분기로 분리한다.

train은 2025-01-09 이전, tune은 1/9, calibration은 1/10, test는 1/11 이후 전체다. 12월을 포함하므로 월의 일 번호가 아닌 절대 UTC 날짜로 비교한다. 정답과 무관한 20% 표집도 제거했다.''')
code(pp+'\n\n'+'\n\n'.join(p[n] for n in ['normalize_full_text','split_codes','hashing_vectorizer','prepare_hour','prepare_all']))
code('''prepared_manifest=prepare_all(watch=False)
display(pd.read_csv(OUT/'dedale_split_counts.csv').groupby(['split','label']).rows.sum().unstack(fill_value=0))
print('원본 학습 문서 수:',f"{prepared_manifest['training_docs']:,}")''')
md('''### 5. 수업 내용 연결: 스트리밍 TF-IDF

로그를 문서로 보고 단어 1~2그램을 센다. 해시 버킷 65,536개에 비음수 빈도를 넣고, **전체 학습 문서**의 등장 빈도로 IDF를 누적한다. `TF=1+ln(count)`, `IDF=ln((1+N)/(1+df))+1`, 이후 L2 정규화다.

같은 문자열의 계산을 공유해도 원래 문서 수의 가중치를 반영하므로 문서를 버리는 표집이 아니다. 해시 충돌의 근사와 역해석 한계는 남는다. 평가 데이터로 IDF나 범주/스케일을 학습하지 않는다.

신경망은 64차원 고정 무작위 투영을 사용한다. 사전학습 의미 임베딩이 아니며 차원 축소 손실을 살피기 위해 압축하지 않은 TF-IDF 선형 모델도 함께 비교한다. 저장은 float16, 신경망 연산은 float32, 임계값 비교는 float64다.''')
code(fp+'\n\n'+'\n\n'.join(f[n] for n in ['hashed_tfidf','make_category_maps','encode_structure','sparse_structure','open_array']))
md('''### 6. 인과적인 시간·프로세스 문맥

이전 5개는 같은 장치·분할에서 10분 이내의 **엄격히 과거**인 이벤트다. 시간대 파일 경계는 이어지며 분할 경계에서는 초기화한다. 동일 시각 그룹은 모두 처리한 뒤 과거 상태로 반영한다.

부모 GUID의 과거 관측을 연결하고, 이전에 관측한 자식의 부모 메타데이터도 후속 이벤트에 전달한다. PID만으로 연결하지 않는다. 부모가 없으면 0벡터와 마스크를 쓴다. 현재 정형 필드에 부모 이름이 남을 수 있으므로 부모 분기 제거는 명시적 경로의 효과를 비교한다.

모든 이벤트의 큰 밀집 행렬을 RAM에 만들지 않는다. 특징·문맥 행 번호를 메모리맵에 저장하고 필요한 배치만 읽는다.''')
code(f['create_feature_store']+'\n\n'+f['FullFeatureStore'])
code('''feature_manifest=create_feature_store()
display(json.loads((OUT/'feature_audit.json').read_text()))''')
md('''### 7. 선형 기준·GRU 모델과 학습 설계

선형 기준은 `partial_fit`으로 모든 원본 학습 행을 순회한다. 정형, 텍스트, 정형+텍스트를 비교한다. 신경망은 현재/부모 32차원 투영과 과거 GRU 16차원을 결합한다. 현재만, 시간 추가, 부모 추가, 전체 결합, 텍스트 제외, 정형 현재만을 비교한다.

각 epoch에서 모든 원본 학습 행을 한 번씩 사용하고, 드문 양성을 배치당 16개 추가 재노출한다. 가중치에는 이 추가 노출을 반영한다. 평가에서는 재노출하거나 배경을 줄이지 않는다. 최대 3 epoch, tune AP로 epoch 선택, 미개선 시 조기 종료다. 주 seed 42와 결합 모델 seed 43·44를 고정했다.''')
code(tp+'\n\n'+t['FullContextNet'])
code('\n\n'.join(t[n] for n in ['training_fingerprint','split_labels','neural_predict','positive_rows','make_sgd','fit_linear_models','linear_predict','fit_deep_model','fit_all_full_models']))
code('''training_audit=fit_all_full_models(force=FORCE_RETRAIN)
display(pd.DataFrame([{k:m[k] for k in ['name','seed','original_training_rows_per_epoch','completed_epochs','best_tune_ap','device','device_name']} for m in training_audit['deep_models']]))
print('전체 원본 학습 행 사용:',training_audit['training_all_original_rows'],'/ 행 제한:',training_audit['row_limit'])''')
md('''### 8. 오탐 예산과 전수 평가

주 예산은 calibration 배경의 FPR ≤ 1%이고 0.1%, 0.01%도 보고한다. 동점은 보수적으로 제외하고 float64 비교를 사용한다. 테스트 정답으로 경보 기준을 고르지 않는다. 실제 테스트 FPR은 분포 변화로 달라질 수 있다.

정확도=(TP+TN)/전체, 재현율=TP/(TP+FN), 정밀도=TP/(TP+FP), FPR=FP/(FP+TN)다. 정상만 예측한 정확도도 함께 표시한다. AP와 테스트 ROC의 동일 예산 재현율은 순위 성능이며 사후 ROC 임계값을 배포에 사용하지 않는다.

강한 정형 기준은 tune AP로 구조 선형/현재 신경망/구조·문맥 신경망 중 선택한다. 보완 점수는 기준+AI를 정규화해 최대값을 취한 뒤 **합성 점수도 다시 보정**한다. 추가 TP뿐 아니라 상실 TP와 순변화도 계산한다.''')
code(vp+'\n\n'+'\n\n'.join(v[n] for n in ['threshold_for_budget','wilson','ranking_metrics','classification_metrics','valid_split_indices','load_deep','collect_scores','metadata_rows','evaluate_full']))
code('''dedale_metrics=evaluate_full()
display(dedale_metrics[(dedale_metrics.split=='test')&(dedale_metrics.budget==.01)][['model','n','positive','TP','FP','accuracy','recall','precision','FPR','AP']])
display(json.loads((OUT/'dedale_complement_analysis.json').read_text()))''')
md('''### 9. ACME4도 전수 실험

공식 학습 파일은 9/18 이전 학습, 9/18~19 tune, 9/20 이후 보정이다. 배경 10% 표집을 제거하여 **학습 구간 전수**를 사용한다. 공식 테스트 전체도 읽으며 같은 PID_HASH의 동일 입력·정답 중복만 별도 감사 후 정리한다.

red_team은 공격팀 연관 프로세스다. 개별 실행 자체가 악성이라는 의미는 아니며 DEDALE과 정답 의미가 다르다. 라벨/계정/장치/PID 값과 Sigma/MITRE/LOLBAS, 종료 후 수명 집계를 입력하지 않는다.

공식 테스트 시점은 학습보다 과거다. 이 추가 실험은 제공 분할의 분포 차이를 확인하며 미래 일반화나 DEDALE 모델의 무학습 전이를 증명하지 않는다.''')
code(ap+'\n\n'+'\n\n'.join(a[n] for n in ['input_sha','acme_prepare_full','acme_struct_full','acme_predict_full','run_acme_full','acme_model_path']))
code('''acme_metrics=run_acme_full()
display(pd.DataFrame(json.loads((OUT/'acme_inventory.json').read_text())))
display(acme_metrics[(acme_metrics.split=='official_test')&(acme_metrics.budget==.01)][['model','n','positive','TP','FP','accuracy','recall','precision','FPR','AP']])
display(pd.read_csv(OUT/'acme_process_error_analysis.csv').head(12))''')
md('''### 10. 그래프와 실패 원인 읽기

전수 지표로 분포·PR/ROC·제거 실험·예산별 경보 품질을 그린다. 그림에서는 곡선의 최대 2000개 점만 표시하지만 지표는 모든 행에서 계산한다. ACME 오탐은 프로그램명별로 분해하되 결과를 보고 공식 테스트 임계값을 바꾸지 않는다.''')
code(gp+'\n\n'+g['full_visualizations'])
code('''figure_manifest=full_visualizations()
for name in figure_manifest['figures']:
    display(Image(filename=str(FIGURES/name)))''')
md('''### 11. 전체 이벤트를 점수화하는 저장 모델

FullLogGuardDetector는 정답을 입력받지 않는다. 모든 이벤트를 처리하고 호출 사이의 최근 문맥을 보존한다. 기본 보완 모드와 개별 AI/구조 모드를 제공하고 보정 예산도 선택할 수 있다.

로그의 명령을 실제로 실행하거나 파일을 삭제/차단하지 않는다. 출력은 관측 증거와 위험 원점수다. 감염 확정이나 감염 확률이 아니며, 사용자가 실행 주체·명령 목적을 확인하도록 돕는다.''')
code(ip+'\n\n'+i['FullLogGuardDetector']+'\n\n'+i['predict_jsonl'])
md('''### 12. 최종 구현 검증

672개 시간대와 정답 키 전체, 원본 학습 행 수, 모든 문맥의 시각·호스트·분할, 동점/정밀도, 저장 모델의 라벨 없는 리플레이, 호출 경계, 시간 역전 거부, JSONL 전수 점수화를 확인한다. 합성 무해 입력은 기능 검사이며 공격 성능 결과에 포함하지 않는다.''')
code(qp+'\n\n'+q['validate_full_project'])
code('''validation=validate_full_project()
display(validation['checks'])
display(validation['replay_max_absolute_error'])
display(pd.read_csv(OUT/'demo'/'actual_test_replay.csv').head(10))''')
md('''### 13. 전체 결과를 해석하는 결론

이전 파일럿에서 본 테스트 행이 있으므로 전수 확장 평가를 완전히 새로운 블라인드라고 부르지 않는다. 새로 추가된 행도 같은 캠페인에 속할 수 있다. 호스트-날짜 군집 bootstrap과 반복 시드는 참고치이며 독립 공격·다른 조직의 성능 보장은 아니다.

정확도 하나보다 기준 대비 추가/상실 탐지, 실제 FPR, 정밀도, 텍스트 제거 결과와 ACME 실패를 함께 설명한다. 성능이 기대와 다르면 그 결과를 연구 결론으로 남긴다.''')
code('''primary=dedale_metrics[(dedale_metrics.split=='test')&(dedale_metrics.budget==.01)].set_index('model')
comparison=json.loads((OUT/'dedale_complement_analysis.json').read_text())
baseline=comparison['baseline_name']; neural=primary.loc['deep_full']; complement=primary.loc['complement_union']
display(Markdown(f"**전수 결과:** 주 AI 정확도 {neural.accuracy:.2%}, 재현율 {neural.recall:.2%}, FPR {neural.FPR:.2%}. 보완 경보 정확도 {complement.accuracy:.2%}, 재현율 {complement.recall:.2%}, 정밀도 {complement.precision:.2%}, FPR {complement.FPR:.2%}. 구조 기준은 `{baseline}`이며 보완 경보 순 TP 변화는 {comparison['union_net_TP_change']:+d}개다."))
display(pd.read_csv(OUT/'new_test_rows_metrics.csv'))''')
md('''### 14. NLP 기여: 호스트를 통째로 제외한 추가 검증

각 호스트를 학습·전처리·보정에서 완전히 제외하고, 같은 문맥의 텍스트 유무 모델을 다시 학습한다. IDF·범주·스케일은 학습 호스트에서만 계산한다. 각 fold의 학습 원본 행은 모두 사용하며 3 epoch와 seed 42를 고정한다. 테스트 호스트의 과거 이벤트는 관측 문맥으로만 사용한다.

실행 파일명 미학습과 정규화 텍스트 미학습도 구분한다. 공격 라벨이 없는 구간의 재현율은 미정이다. 기존 결과를 확인한 뒤 보강한 탐색적 실험이며 두 호스트·한 캠페인의 결과를 새로운 조직이나 공격 계열의 성능으로 일반화하지 않는다.''')
code(rp+'\n\n'+'\n\n'.join(r[n] for n in ['save_json','protocol','HostStore','prepare_fold','selected_batches','score','train_fold','novelty_analysis','run']))
code('''research_extension=run()
display(pd.read_csv(ROOT/'outputs/release/host_holdout_metrics.csv'))
display(pd.read_csv(ROOT/'outputs/release/nlp_novelty_metrics.csv').query('budget == 0.0001'))''')
md('''### 15. 오탐을 줄이는 합의 경보와 실제 사용

고정된 텍스트·문맥 모델과 무텍스트·문맥 모델의 점수를 보정 배경에서만 표준화한다. 두 점수의 최소값을 합의 점수로 쓰고, 보정 배경의 1%·0.1%·0.01% 임계값을 각각 동결한 뒤 테스트를 계산한다. 기본 운영 설정은 0.01%다. 더 느슨한 기존 1% 설정과의 오탐 감소는 운영 절충이며 동일 오탐에서의 NLP 효과로 소개하지 않는다.

`start.ps1`은 로컬 대시보드를 연다. Windows 수집, JSONL 가져오기, 공개 기록 재생, 사건 묶기와 확인 상태 저장을 제공한다. 모든 원본과 예측은 로컬에 보존하며 늦게 도착한 이벤트도 따로 기록한다. 수집 불가·권한 부족과 문맥 부족을 표시한다. 기록된 명령은 실행하지 않는다.''')
code(op+'\n\n'+o['build_operational_policy'])
code('''operational_summary=build_operational_policy()
display(operational_summary)
display(pd.read_csv(ROOT/'outputs/release/operational_comparison.csv'))
print('대시보드 실행: powershell -NoProfile -ExecutionPolicy Bypass -File .\\\\start.ps1')''')
md('''### 16. 실행 환경·원본 계보·설명 PDF

전체 ZIP SHA-256, ACME 원본 SHA-256, ZIP CRC, 전수 범위, 모든 모델의 학습 노출 수와 실제 패키지/장치를 보존한다. PDF 생성 스크립트는 이 실제 산출물에서 데이터 소개·근거·결과·한계·실행 방법을 서식화한다.''')
code('''import importlib.metadata as metadata
provenance={'date_kst':'2026-12-09','scope':'all archive hours, all labelled-host events, no row caps',
 'source_zip':json.loads((OUT/'archive_sha256.json').read_text()),'coverage':coverage,
 'training_device':training_audit['deep_models'][0]['device_name'],
 'training_torch':training_audit['deep_models'][0]['torch_version'],
 'packages':{name:metadata.version(name) for name in ['numpy','pandas','pyarrow','scikit-learn','scipy','matplotlib','nbformat','nbclient','reportlab','pymupdf']}}
(OUT/'provenance.json').write_text(json.dumps(provenance,ensure_ascii=False,indent=2),encoding='utf-8')
display(provenance)
import subprocess
completed=subprocess.run([sys.executable,str(ROOT/'tools'/'build_full_report.py')],cwd=ROOT,capture_output=True,text=True,encoding='utf-8')
print(completed.stdout)
if completed.returncode: raise RuntimeError(completed.stderr)
print('전체 프로젝트 실행 완료. outputs/full과 output/pdf를 확인하세요.')''')

if (ROOT/'configs/v2.json').exists():
    md(r'''### 17. V2 개선판 — 사용자 직접 학습 대기

기존 v1의 외부 평가 결과는 공격 정답 TP 19/92, 배경 경보 6,826개였다. 위 DEDALE 결과를 외부 성능으로 해석하지 않는다.

v2는 공통 입력 변환, SourceImage·ScriptBlockText 지원, 바이트 CNN·Transformer 텍스트 인코더, 문맥/프로세스 이름 dropout, 출처·행위군별 손실 가중치와 보정을 구현한 별도 버전이다. 코드는 tools/v2_input.py, v2_model.py, v2_pipeline.py, v2_predict.py이고 설정은 configs/v2.json이다.

**새 학습은 사용자가 직접 실행한다.** 에이전트는 optimizer/backward나 전체 v2 전처리를 실행하지 않았다. 무학습 기능 검사만 수행했으며 v2의 성능 개선은 아직 검증되지 않았다. 기존 v1 코드 셀·출력·모델을 보존한다.

상태만 확인: `powershell -NoProfile -ExecutionPolicy Bypass -File .\train_v2.ps1`

사용자 학습 시작: `powershell -NoProfile -ExecutionPolicy Bypass -File .\train_v2.ps1 -Run`

전용 명령은 기존 원본 캐시를 재사용해 입력 → 특징/문맥 → NLP·텍스트 제외 비교 모델 → 보정·개발 평가를 진행한다. 결과는 outputs/v2, 캐시는 work/v2다. 기존 앱에 자동 적용하지 않는다. 이미 관찰한 RulePilot은 개발 자료이며 새로운 블라인드 테스트가 아니다. 다음 최종 평가에는 별도 독립 정답 자료가 필요하다.''')

nb=nbf.v4.new_notebook(cells=cells)
nb.metadata={'kernelspec':{'display_name':'Python (LogGuard AI)','language':'python','name':'logguard'},
 'language_info':{'name':'python','version':'3.12'},'logguard':{'full_archive':True,'sampling_probability':1.0,
 'row_limit':None,'date_kst':'2026-12-09','entrypoint':True}}
path=ROOT/'LogGuard_AI.ipynb'
if '--preserve-outputs' in sys.argv and path.exists():
    old=nbf.read(path,as_version=4); saved={c.source:c for c in old.cells if c.cell_type=='code'}
    for c in nb.cells:
        prior=saved.get(c.source) if c.cell_type=='code' else None
        if prior is not None: c.outputs=prior.outputs; c.execution_count=prior.execution_count; c.metadata=prior.metadata
for index,c in enumerate(nb.cells):
    if c.cell_type=='code': compile(c.source,f'full-notebook-cell-{index+1}','exec')
nbf.write(nb,path)
(ROOT/'outputs'/'full'/'notebook_structure.json').write_text(json.dumps({'cells':len(cells),'sections':sections},ensure_ascii=False,indent=2),encoding='utf-8')
print('Full-data notebook written:',path,'cells:',len(cells))
