"""전수 실험 산출물만 사용해 한국어 설명서를 생성한다. 학습/평가는 하지 않는다."""
from pathlib import Path
import json,sys
import numpy as np
import pandas as pd
from reportlab.platypus import SimpleDocTemplate
from reportlab.lib.pagesizes import A4
import build_report as design

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs'/'full'

def full_footer(c,doc):
    c.setStrokeColor(design.LINE); c.line(42,41,A4[0]-42,41)
    c.setFont('Korean',7); c.setFillColor(design.MUTED)
    c.drawString(42,28,'LogGuard AI  |  전수 연구·구현 설명서  |  2026-12-09 KST')
    c.drawRightString(A4[0]-42,28,f'{doc.page:02}')
    if doc.page>1:
        c.setFont('Korean',7); c.drawRightString(A4[0]-42,A4[1]-30,'DATA  /  LANGUAGE  /  CONTEXT')

def build_full_report():
    required=['validation_checks.json','dedale_metrics.csv','acme_metrics.csv','archive_sha256.json']
    for name in required:
        if not (OUT/name).exists(): raise FileNotFoundError('전수 실험/검증을 먼저 완료하세요: '+name)
    design.OUT=OUT; design.story.clear(); design.section_no=0
    P,H,T,page,box,figure=design.P,design.H,design.T,design.page,design.box,design.figure
    num=lambda v:f'{int(v):,}'
    pct=lambda v,d=2:f'{float(v)*100:.{d}f}%'
    J=lambda name:json.loads((OUT/name).read_text(encoding='utf-8'))
    coverage=J('archive_coverage.json'); joins=J('dedale_join_audit.json'); prep=J('preprocessing_audit.json')
    feature=J('feature_audit.json'); training=J('training_audit.json'); comparison=J('dedale_complement_analysis.json')
    validate=J('validation_checks.json'); sha=J('archive_sha256.json'); acme_meta=J('acme_complete.json')
    data=pd.read_csv(OUT/'dedale_metrics.csv'); test=data[(data.split=='test')&(data.budget==.01)].set_index('model')
    acme=pd.read_csv(OUT/'acme_metrics.csv'); atest=acme[(acme.split=='official_test')&(acme.budget==.01)].set_index('model')
    base=comparison['baseline_name']; strict=comparison['single_event_structured_baseline']
    b=test.loc[base]; main=test.loc['deep_full']; union=test.loc['complement_union']
    split=pd.read_csv(OUT/'dedale_split_counts.csv').groupby(['split','label']).rows.sum().unstack(fill_value=0)
    errors=J('error_cases.json'); device=training['deep_models'][0]
    source_inventory=J('acme_inventory.json')
    check_count=len(validate['checks']); ntrain=prep['training_docs']

    page('LogGuard AI','전체 ZIP 범위 · 전수 학습·평가 · 재현 가능한 연구 프로젝트')
    P('전 기간 로그에서\n텍스트와 실행 문맥을 읽다','cover')
    P('단일 메인 노트북과 실제 실행 결과에 기반한 프로젝트 설명서','sub')
    P('이 문서는 27GB Windows 로그 ZIP의 모든 시간대를 처리한 최종 전수 실험을 설명한다. 데이터 소개, 처리한 범위, 각 구현의 근거, 학습·평가 결과, 오류와 일반화 한계, 실행 방법을 함께 담았다.')
    T(['원본 시간별 파일','대상 이벤트','학습 원본 행/epoch'],[[f"{coverage['processed_members']} / {coverage['archive_members']}",num(coverage['target_host_rows']),num(ntrain)]])
    box(f"보완 경보의 전수 테스트: 정확도 {pct(union.accuracy)}, 공격 이벤트 재현율 {pct(union.recall)}, 실제 오탐률 {pct(union.FPR)}, 경보 정밀도 {pct(union.precision)}. 정상만 예측한 정확도는 {pct(union.all_normal_accuracy)}이므로 정확도 하나로 평가하지 않는다.")
    P(f"ACME4 추가 실험의 정형+텍스트 모델 테스트 FPR은 {pct(atest.loc['ACME_struct_text','FPR'])}였다. 성능 향상과 실패 모두 기록하며, 실제 백신 미탐이나 제로데이 탐지를 입증했다고 주장하지 않는다.",'small')
    P('작성 기준일 2026-12-09 KST. 실제 데이터 시각과 학습 분할은 UTC다. 기본 전수 실험에 더해 outputs/release의 추가 호스트 제외 평가, 합의 경보, 로컬 대시보드와 Windows 읽기 전용 수집을 뒤쪽에서 설명한다. 수집 범위와 실제 검증 여부는 해당 결과로 확인한다.','small')

    page('무엇을 완성했는가')
    T(['산출물','완료 내용'],[
      ['LogGuard_AI.ipynb','전처리·특징·모델·평가·검증·경보 코드와 한국어 설명이 들어 있는 단일 메인'],
      ['전체 ZIP 처리','672개 시간별 bz2를 모두 처리. CLIENT1·CLIENT2 전체 기간/시간대 보존'],
      ['전수 학습','20% 표집과 학습 5만 행 제한 제거. 배치마다 모든 원본 학습 행을 순회'],
      ['공정한 평가','날짜 4분할, 보정 FPR 1%·0.1%·0.01%, 실제 테스트 FPR과 정밀도 공개'],
      ['추가 실험','ACME4 전체 학습 구간과 공식 테스트, 동일 프로세스 중복·시간 역전 분석'],
      ['추론·검증','저장 모델 재로딩, 호출 사이 문맥 유지, 라벨 없는 JSONL 전체 이벤트 점수화'],
      ['설명과 재현','실제 CSV/JSON/그림, 원본 SHA-256, 학습 노출 행 수, 환경과 실행 방법']],[140,design.WIDTH-140])
    P('이 프로젝트의 완성은 검증 가능한 연구 구현과 산출물의 완성을 뜻한다. 보안 제품 수준의 무결점 탐지 성능을 뜻하지 않는다. 가설이 일부 지표에서 지지되지 않아도 결과를 그대로 해석한다.')
    P('기존 20% 파일럿은 work/pilot_archive에 별도로 보관했다. 이 설명서의 주 지표와 outputs/full은 전체 범위 실험 결과다.')

    page('문제 정의와 연구 질문')
    P('기존 경보가 공격을 놓치면 사용자는 침해를 인지하지 못할 수 있다. Windows 로그에는 명령줄·이벤트 순서·프로세스 관계가 남지만, 정상 관리 작업과 공격이 같은 실행 파일을 쓰고 로그 양도 많아 수동 구분이 어렵다.')
    H('검증할 질문')
    box('명령줄과 원본 로그의 텍스트 특징에 시간·프로세스 문맥을 더하면, 정형 필드만 사용한 기준보다 같은 보정 오탐 예산에서 더 많은 공격 연관 이벤트를 탐지하는가?')
    T(['표현','실험의 정확한 의미'],[
      ['자연어 처리','영문 메시지·명령 옵션·경로·연산자를 통계적 텍스트 벡터로 표현'],
      ['침해 행위','자료가 제공한 공격 연관 이벤트 라벨. 독립적인 공격 건수와 다름'],
      ['미탐 대리 평가','기준 모델이 놓친 양성을 AI/보완 경보가 추가로 찾는지 비교'],
      ['보완 경보','기준 점수와 AI 점수의 합성. 합성 점수의 임계값도 독립 보정'],
      ['일반화','날짜가 다른 평가와 별도 자료의 분포 차이 확인. 새 공격 계열 증명과 구분']],[115,design.WIDTH-115])
    P('상용 백신이나 EDR의 실제 미탐 정답은 제공되지 않았다. 따라서 이 결과는 보완 탐지 가능성을 조사하는 연구 증거이며 특정 보안 제품의 미탐을 해결했다는 주장은 아니다.')

    page('데이터 4개와 관측 단위')
    files=['system_logs_winlogbeat.zip','system_logs_labels.zip','train-process_uber_summary.parquet','test-process_uber_summary.parquet']
    meanings=['시간별 Windows 이벤트 JSONL.bz2','공격 연관 이벤트의 정답 부분집합','Wintap 공식 학습 프로세스 요약','Wintap 공식 테스트 프로세스 요약']
    T(['파일','실제 크기','단위/역할'],[[name,f'{(ROOT/name).stat().st_size/1e6:,.1f} MB',meaning] for name,meaning in zip(files,meanings)],[197,80,design.WIDTH-277])
    P('DEDALE은 이벤트 한 건이 한 행이다. 한 공격 실행이 파일·DLL·프로세스 로그 수천 건을 만들 수 있다. ACME4는 프로세스 실행 요약 한 건이 한 행이다. 서로 다른 단위와 라벨 의미를 섞어 하나의 분류 데이터로 합치지 않는다.')
    T(['ACME 원본','전체 원본 행','고유 프로세스','정답 양성(고유)'],[[x['file'].split('-')[0],num(x['rows']),num(x['unique_rows']),num(x['unique_positive'])] for x in source_inventory],[75,140,140,design.WIDTH-355])
    P('필요한 열만 읽는 Parquet 배치 처리와 ZIP 내부 bz2 스트리밍을 사용했다. 원본 ZIP 전체를 거대한 JSON 텍스트 폴더로 풀거나 메모리에 올리지 않는다. 출처는 DEDALE·LLNL 공식 배포와 사용자가 제공한 다운로드 가이드다. [D1][D2][A1][A2]')

    page('Windows 로그에서 읽는 필드')
    T(['필드','의미','용도'],[
      ['@timestamp','이벤트 시각','UTC 분할·과거 연결. 날짜 자체는 모델 입력 제외'],
      ['host.name','발생 장치','정답 범위·호스트 경계. 장치 이름은 입력 제외'],
      ['winlog.event_id / channel','이벤트 종류·채널','정형 필드 기준 입력'],
      ['process.name / args / command_line','실행 파일·옵션·인수','프로그램 범주와 비정형 텍스트'],
      ['message','원본 이벤트 설명','식별자 정규화·부모 줄 분리 후 텍스트'],
      ['entity_id / parent.entity_id','프로세스 GUID 관계','과거 부모/자식 연결에 사용. GUID 값은 입력 제외'],
      ['record_id','채널 내 이벤트 식별값','정답 매칭·중복 확인에만 사용']],[161,135,design.WIDTH-296])
    P('powershell.exe라는 이름이나 이벤트 ID가 같아도 인수에 따라 행위가 달라진다. 명령 옵션과 실행 구문의 차이를 텍스트 특징으로 표현한 이유다. 반면 날짜·계정·장치·GUID를 외우는 방법은 새 환경에서 무너질 수 있어 입력에서 분리한다.')
    P('PID만으로 부모를 추정하지 않는다. PID는 재사용될 수 있으므로 GUID와 관측 시각을 함께 사용한다. 원본 명령은 문자열로만 처리하고 실행하지 않는다.')

    page('정답 연결과 클래스 2 처리')
    T(['정답 파일','고유 키','원본 매칭','누락'],[[tag,num(joins[tag]['expected']),num(joins[tag]['matched']),joins[tag]['missing']] for tag in ['class1','class12']],[180,110,110,design.WIDTH-400])
    P('클래스 1은 공격 행위에 직접 연결된 이벤트다. 클래스 2는 공격의 결과·부수·연관 이벤트가 포함되어 직접 악성 또는 정상으로 단정하기 어렵다. 주 이진 학습과 평가에서는 클래스 2를 제외하고, 당시 관측한 필드는 과거 문맥으로 사용할 수 있게 했다.')
    P('호스트·채널·공급자·레코드 번호·이벤트 시각·이벤트 ID를 직렬화해 SHA-256 키를 만든다. 레코드 번호가 없으면 메시지를 보조값으로 쓴다. 시간상 가깝다는 이유만으로 주변 이벤트까지 공격으로 라벨링하지 않는다.')
    box('정답 제공 범위인 CLIENT1·CLIENT2만 이진 평가한다. 다른 Windows 장치나 Linux internal_server를 정답 없이 정상으로 넣지 않는다. 정답에 없는 행은 해당 범위의 미매칭 배경이며 완전한 정상 보장은 아니다.')
    P('모든 Windows 정답 키의 연결을 표집 전 원본 범위에서 확인했다. 행 수만 비슷한지 확인한 것이 아니라 실제 정답 키가 모두 존재하는지 검사했다.')

    page('27GB 전체를 어떻게 사용했는가')
    T(['범위','실제 처리'],[
      ['원본 ZIP',f"{sha['bytes']:,} bytes, SHA-256 전체 파일 계산"],
      ['시간별 파일',f"{coverage['processed_members']} / {coverage['archive_members']}개 모두 완료"],
      ['전체 기간',coverage['first_hour']+' ~ '+coverage['last_hour']+' UTC'],
      ['읽은 원본 행',num(coverage['raw_lines'])+' (다른 장치 포함)'],
      ['대상 장치 이벤트',num(coverage['target_host_rows'])+' (두 장치의 전 기간·전 시간대)'],
      ['이벤트 표집','없음: 보존 확률 100%'],
      ['기존 캐시 재사용',str(coverage['cached_members_reused'])+'개 전수 원본 캐시를 ZIP CRC와 대조하여 재사용']],[156,design.WIDTH-156])
    P('전체 ZIP을 읽는 것과 모든 장치에 정답을 부여하는 것은 별개의 문제다. 전체 시간대를 처리하고, 제공된 정답으로 평가할 수 있는 두 장치의 모든 이벤트를 보존했다. 타 장치의 로그는 읽은 행 수에 포함하되 이진 정답을 임의로 만들지 않는다.')
    P('전체 원본 SHA-256: '+sha['sha256'],'small')
    P('체크포인트는 같은 입력·버전의 반복 작업을 줄인다. 이전 32개 시간대 캐시는 20% 표본이 아니라 해당 시간대 두 장치의 전수 추출 결과였다. 동일 ZIP 멤버 CRC를 확인한 뒤 재사용했다.','small')

    page('날짜 분할과 전수 클래스 분포')
    T(['부분','UTC 경계','배경','클래스 1','클래스 2'],[[s,
      {'train':'2025-01-09 이전','tune':'2025-01-09','calibration':'2025-01-10','test':'2025-01-11 이후'}[s],
      num(split.loc[s,0]),num(split.loc[s,1]),num(split.loc[s,2])] for s in ['train','tune','calibration','test']],[76,130,105,100,design.WIDTH-411])
    P('train은 특징의 IDF·범주·스케일과 모델을 학습한다. tune은 epoch와 구조 기준을 고른다. calibration은 경보 임계값만 정한다. test는 최종 보고용이다. 12월도 포함되므로 월의 일 번호가 아닌 절대 날짜로 비교한다.')
    P('무작위 행 분할을 하지 않는다. 같은 시점·같은 실행의 유사 로그가 학습과 평가로 섞이면 성능이 부풀 수 있기 때문이다. 분할 경계에서는 과거 문맥을 초기화해 평가 구간끼리 입력 창을 공유하지 않는다.')
    P(f"전체 원본 학습 행 {num(ntrain)}개를 매 epoch 모두 사용한다. 클래스 2 제외는 정답 정의에 따른 처리이며, 정상 배경 표집이나 학습 행 수 제한이 아니다.")
    P('이전 파일럿에서 테스트 기간 일부를 이미 관찰했다. 따라서 이번 전체 테스트를 완전히 새로운 블라인드 테스트라고 부르지 않는다. 이전에 본 이벤트와 새로 추가된 이벤트의 결과를 별도로 제시한다.')

    page('데이터 분포: 정상 로그와 공격의 집중')
    figure('full_distribution.png')
    P('위는 두 장치의 전체 이벤트 수, 아래는 직접 공격·연관 라벨 수다. 정상 로그가 훨씬 많고 공격 이벤트는 특정 시기에 몰린다. 단일 실행에서 대량으로 발생한 파일·DLL 이벤트가 전체 재현율에 큰 영향을 줄 수 있다.')
    P('그래서 정확도, 이벤트 재현율, 경보 정밀도와 FP 건수를 함께 보고하고, 모델 차이의 불확실성은 호스트-날짜 단위로 재표집한다. 많은 로그 행을 많은 독립 공격으로 해석하지 않는다.')

    page('누출과 지름길 학습을 막는 설계')
    T(['위험','통제','남는 한계'],[
      ['정답 열','label/red_team/bad_user 및 라벨 파생 입력 금지','제공 라벨 자체의 누락·범위 한계'],
      ['장치/계정 암기','장치·계정·GUID·긴 해시 치환/입력 분리','실험 고유 파일명·명령 흔적은 남을 수 있음'],
      ['평가 분포 사전 학습','IDF·범주·스케일은 전체 train만 fit','같은 공격 캠페인 반복은 날짜 분할로 모두 제거되지 않음'],
      ['미래 프로세스 정보','엄격한 과거 이벤트, 부모 GUID, 종료 집계 제외','원본 시각 오차와 동시 이벤트 순서 불확실'],
      ['테스트 임계값 튜닝','정상 calibration에서만 임계값 결정','테스트 분포가 바뀌면 실제 FPR 증가 가능'],
      ['약한 비교 대상','동일 문맥의 텍스트 없는 모델도 기준 후보','최고 모델을 테스트 결과로 바꾸지 않음']],[100,205,design.WIDTH-305])
    P('안전한 필드 목록으로 구조 입력을 만들고, 텍스트에서도 식별 흔적을 줄였다. 이것이 모든 지름길을 제거하는 익명화 도구라는 뜻은 아니다. 서로 다른 조직·공격 캠페인을 통째로 분리한 검증이 추가로 필요하다.')

    page('텍스트 전처리의 이유')
    T(['처리','왜 필요한가'],[
      ['소문자화','Windows 실행 파일·경로·옵션의 표기 변동 축소'],
      ['시각·GUID·IP·긴 해시 치환','특정 실험 인스턴스와 장치를 외우는 위험 완화'],
      ['사용자 경로/계정 치환','baduser 등 라벨과 직접 연결된 계정 이름의 영향 축소'],
      ['부모 줄을 별도 분기로 분리','원본 message의 ParentImage/ParentCommandLine을 현재 텍스트에서 분리'],
      ['옵션·경로·구문 기호 보존','-ExecutionPolicy, 파이프, 세미콜론 같은 실행 의미 유지'],
      ['명령 앞 1800자 + 메시지 앞 2200자','계산량과 문서 길이 제한. 뒤쪽 구문의 손실은 한계로 기록']],[171,design.WIDTH-171])
    P('이 자료는 한국어 일반 문장이 아니라 영문 로그·명령줄·경로가 중심이다. 따라서 한국어 형태소 분석이나 영어 불용어·구두점 일괄 제거를 강제로 적용하지 않았다. 한 기호가 명령의 의미를 바꿀 수 있기 때문이다.')
    box('예: C:\\Users\\baduser3\\tool.exe -Mode Read → c:\\users\\account\\tool.exe -mode read')
    P('부모 분기를 꺼도 현재 정형 필드의 부모 이름은 남을 수 있다. 제거 실험은 명시적 부모 표현 경로의 효과를 측정하며 모든 부모 정보가 제거된 완전한 인과 실험으로 해석하지 않는다.','small')

    page('수업 연결: DTM과 스트리밍 TF-IDF')
    P('로그 한 건을 문서, 명령·옵션·경로 조각을 토큰으로 본다. 단어의 개수를 문서별로 세면 DTM이며 TF-IDF는 문서 내 빈도와 문서 간 희귀도를 반영한다. 수업의 원리를 전수 처리에 맞게 확장했다. [C1][C2][S1]')
    T(['구성','이번 구현'],[
      ['토큰','단어 1그램+2그램. 옵션·경로·일부 연산자를 보존'],
      ['특징 공간','비음수 해시 버킷 65,536개. 거대한 단어 사전을 메모리에 저장하지 않음'],
      ['TF','등장하면 1 + ln(버킷 빈도), 미등장은 0'],
      ['IDF','ln((1+전체 학습 문서 수)/(1+버킷 등장 문서 수)) + 1'],
      ['정규화','TF × IDF 뒤 문서 벡터 L2 정규화'],
      ['중복 텍스트 계산 공유','동일 문자열의 빈도 가중치를 합산. 실제 문서 기여 수는 그대로 유지']],[139,design.WIDTH-139])
    P(f"IDF에는 표본이 아닌 학습 원본 {num(ntrain)}문서가 모두 기여한다. HashingVectorizer 자체는 IDF를 학습하지 않으므로 문서 빈도를 별도 누적하고 적용했다.")
    P('해시 충돌로 다른 토큰이 같은 버킷에 들어갈 수 있다. 따라서 일반 단어 사전 TF-IDF와 수치가 완전히 같지 않으며 버킷 계수를 단일 단어의 중요도라고 설명할 수 없다. 이 계산 근사와 해석 한계를 공개한다.')

    page('저차원 표현과 디스크 특징 저장')
    P('신경망에 65,536차원 희소 벡터를 직접 넣으면 전수 이벤트의 계산량이 크다. 이번에는 시드 42의 고정 희소 무작위 투영으로 64차원으로 바꾼다. 사전학습 언어모델이나 의미를 보장하는 임베딩이 아니다. [S2]')
    T(['결정','근거와 영향'],[
      ['64차원·투영 밀도 0.1','모든 행을 처리하면서 계산/저장을 줄이는 고정 설계. 최적 차원이라는 주장은 하지 않음'],
      ['학습 전체 평균·표준편차','학습 문서의 원래 빈도로 스케일을 fit하고 평가에는 그대로 적용'],
      ['저장은 float16, 연산은 float32','메모리맵 파일 크기를 줄이되 신경망 계산은 32비트 유지'],
      ['구조 범주는 작은 코드로 저장','배치에서만 one-hot을 만들어 전체 dense 구조 행렬을 피함'],
      ['과거·부모는 행 번호로 연결','같은 특징을 창마다 중복 저장하지 않음'],
      ['시간대별 체크포인트','중단 후 완료된 원본/정규화/특징부터 재시작 가능']],[160,design.WIDTH-160])
    P('기존 표본 실험의 SVD와 학습 알고리즘도 바뀌었다. 따라서 파일럿과 전수 실험의 차이를 모두 데이터 양 증가 때문이라고 단정하지 않는다. 압축하지 않은 TF-IDF 선형 모델도 함께 두어 투영 손실과 신경망 효과를 비교한다.')

    page('비교 모델과 강한 정형 기준')
    T(['모델','입력/역할'],[
      ['structured_SGD','정형 필드만 쓰는 스트리밍 로지스틱 손실 분류기'],
      ['text_TFIDF_SGD','압축하지 않은 TF-IDF 텍스트 선형 기준'],
      ['structured_text_SGD','정형 + TF-IDF, 문맥 없는 결합 선형 기준'],
      ['deep_struct_current','현재 정형 필드만 쓰는 신경망'],
      ['deep_current / deep_time / deep_parent','현재 정형+텍스트에 시간 또는 부모 경로를 추가'],
      ['deep_struct_context','텍스트 없이 구조와 같은 시간·부모 경로를 사용'],
      ['deep_full','텍스트+구조+시간+부모를 모두 사용한 주 모델']],[185,design.WIDTH-185])
    P(f"주 정형 기준은 tune AP로 선택한 {base}다. 후보는 structured_SGD, deep_struct_current, deep_struct_context이며 테스트 결과로 바꾸지 않았다. 단일 이벤트 기준도 별도로 {strict}를 기록했다.")
    P('같은 시간·부모 문맥을 쓰되 텍스트만 제외한 모델을 비교해야 NLP의 추가 기여를 살펴볼 수 있다. 약한 선형 기준 하나만 이겼다는 결과로 텍스트의 효과를 과장하지 않는다.')
    P('SGDClassifier는 partial_fit으로 배치마다 가중치를 업데이트하고 평균 가중치를 사용한다. 원본 학습 행을 모두 순회할 수 있도록 대용량 최적화 방법을 선택했다. [S3]')

    page('과거·부모 문맥과 시간의 경계')
    T(['규칙','구현'],[
      ['시간 순서','UTC 시각, 호스트, 이벤트 키 순으로 정렬. 현재 시각과 같은 그룹은 아직 과거에 넣지 않음'],
      ['이전 이벤트','같은 호스트·분할의 10분 이내 이전 최대 5개. 시간대 파일 경계는 이어짐'],
      ['부모 GUID','같은 호스트의 엄격히 과거 부모 관측을 연결. PID만으로 연결하지 않음'],
      ['자식 메타데이터','과거 생성 이벤트에서 관측한 부모 관계·명령을 후속 이벤트에 인과적으로 전달'],
      ['부모가 관측되지 않을 때','당시 직접 제공/이전에 관측한 부모 텍스트, 없으면 0벡터와 마스크'],
      ['분할 경계','train/tune/calibration/test 사이 문맥 초기화']],[154,design.WIDTH-154])
    T(['실제 연결률','전체 대상 이벤트 기준'],[
      ['이전 이벤트 존재',pct(feature['previous_context_coverage'])],['과거 부모 GUID 연결',pct(feature['parent_guid_coverage'])],
      ['직접·전달 부모 정보 포함',pct(feature['parent_any_coverage'])]],[320,design.WIDTH-320])
    P('동시 이벤트의 진짜 내부 순서는 복원할 수 없어 키로 결정적 순서를 쓴다. 같은 시각의 현재 동료 이벤트를 미래처럼 사용하지 않는다. 모든 연결의 시각·호스트·분할 조건을 전수 검사했다.')

    page('딥러닝 구조와 전수 학습')
    T(['경로/설정','값과 이유'],[
      ['현재 입력',f"무작위 투영 텍스트 64 + 정형 {feature['struct_dimensions']}차원"],
      ['현재·부모 인코더','공유 Linear → LayerNorm → ReLU → Dropout 0.1, 32차원'],
      ['시간 분기','이전 표현 32 + 로그 시간 간격 1 → GRU 은닉 16'],
      ['분류기','현재 32 + 시간 16 + 부모 32 + 마스크 2 → 32 → 원점수 1'],
      ['업데이트','AdamW lr=0.0005, weight_decay=0.0005, 기울기 clip 2.0'],
      ['배치·epoch','원본 최대 4096행/배치, 최대 3 epoch, tune AP 미개선 시 조기 종료'],
      ['반복','주 seed 42 고정. deep_full의 seed 43·44 추가. 테스트 최고 seed로 교체하지 않음'],
      ['실행 장치',device.get('device_name','CPU')+' / '+device.get('torch_version','')]], [143,design.WIDTH-143])
    P('GRU는 과거 정보 중 유지할 것과 갱신할 것을 학습하는 반복 신경망이다. 작은 구조를 선택한 이유는 전수 처리와 재현 가능한 비교이며, 더 큰 Transformer보다 항상 우수하다는 주장은 하지 않는다.')
    P('위험 점수는 원시 로짓이며 감염 확률이 아니다. 학습 재균형과 별도 경보 임계값 보정이 있어 sigmoid만 취해 실제 감염 확률로 읽으면 안 된다.')

    page('학습 행 수 제한을 없앤 방법')
    P(f"모든 원본 학습 행 {num(ntrain)}개가 매 epoch 한 번씩 방문된다. 행 수를 5만으로 자르거나 정상 행을 해시 표집하지 않는다. 날짜별/디스크 배치 순서는 시드로 섞고, 각 이벤트의 문맥은 이미 인과적으로 고정된 행 번호로 읽는다.")
    H('드문 양성의 재노출')
    P('정상은 모두 사용하면서 각 학습 배치에 양성 16개를 추가 재노출한다. 양성의 추가 노출을 반영한 가중치로 손실의 불균형을 보정한다. 평가에는 재노출·재표집·가중치 조정을 적용하지 않는다.')
    box('양성 가중치 ≈ 정상 원본 수 / (양성 원본 수 + 16 × 배치 수).\n가중 BCE: L = -w·y·ln(p) -(1-y)·ln(1-p). 추가 양성은 오직 train에서 가져온다.')
    T(['확인','실제 감사 기록'],[
      ['선형 모델 원본 행/epoch',num(training['linear']['original_training_rows_per_epoch'])],
      ['딥러닝 각 모델 원본 행/epoch',num(training['deep_models'][0]['original_training_rows_per_epoch'])],
      ['원본 행 표집 확률','100%'],['학습 행 수 상한','없음'],['학습 제외','클래스 2: 이진 정답 정의에 따른 제외']],[260,design.WIDTH-260])
    P('같은 원본 행의 재노출 수와 원본 행 수를 구분하여 저장했다. 학습 노출 횟수를 독립적인 데이터 행 수로 부풀려 보고하지 않는다.')

    page('지표와 오탐 예산을 읽는 법')
    T(['지표','계산과 의미'],[
      ['정확도','(TP+TN)/전체. 정상 비중이 크면 공격을 못 찾아도 높을 수 있음'],
      ['재현율','TP/(TP+FN). 공격 라벨 이벤트 중 찾은 비율'],
      ['정밀도','TP/(TP+FP). 경보 중 공격 라벨의 비율'],
      ['FPR','FP/(FP+TN). 배경 중 잘못 경보한 비율'],
      ['AP','불균형 자료에서 PR 순위 성능을 요약'],
      ['동일 예산 ROC 재현율','테스트 정답을 참조하는 사후 순위 비교. 운영 임계값이 아님']],[145,design.WIDTH-145])
    P('각 모델의 정상 calibration 점수를 정렬해 허용 FP 수를 넘지 않는 경계 바로 위를 임계값으로 삼는다. 경계 동점은 보수적으로 제외하고 float64로 비교하여 float32 반올림으로 동점이 다시 포함되는 오류를 막았다.')
    box('주 비교 예산: 정상 calibration FPR ≤ 1%.\n추가 예산: 0.1%, 0.01%. 테스트 분포가 달라지면 관측 테스트 FPR은 이 값과 달라질 수 있다.')
    P('FPR Wilson 구간은 이벤트 독립 가정의 근사다. 이벤트 상관을 고려하려고 재현율 차이는 호스트-날짜 paired bootstrap도 함께 제공한다.')

    page('DEDALE 전수 테스트: 실제 결과')
    names=list(test.index)
    T(['모델','정확도','재현율','정밀도','FPR','AP'],[[name,pct(test.loc[name,'accuracy']),pct(test.loc[name,'recall']),pct(test.loc[name,'precision']),pct(test.loc[name,'FPR']),f"{test.loc[name,'AP']:.3f}"] for name in names],
      [160,70,70,70,70,design.WIDTH-440])
    P(f"테스트 배경 {num(main.negative)}개, 공격 라벨 {num(main.positive)}개다. 모든 테스트 행을 평가했다. 주 딥러닝은 TP {num(main.TP)}, FP {num(main.FP)}, 보완 경보는 TP {num(union.TP)}, FP {num(union.FP)}였다.")
    P(f"정상만 예측한 정확도는 {pct(main.all_normal_accuracy)}다. 따라서 높은 정확도가 공격 탐지의 성공을 보장하지 않는다. 경보 부담과 누락을 함께 평가한다.")

    page('PR·ROC와 동일 예산의 사후 비교')
    figure('full_pr_roc.png')
    T(['모델','실제 테스트 FPR','ROC 재현율 @ FPR ≤ 1%'],[[name,pct(test.loc[name,'FPR']),pct(test.loc[name,'retrospective_recall_at_budget'])] for name in [base,'structured_text_SGD','deep_full','complement_union']],[230,130,design.WIDTH-360])
    P('곡선의 최대 2000개 점을 가독성을 위해 표시하지만, 표의 AP·ROC·혼동행렬은 전체 테스트 행에서 계산했다. 사후 ROC의 좋은 점을 골라 실제 저장 모델의 임계값을 바꾸지 않는다.')

    page('더 엄격한 경보 예산에서는?')
    figure('full_budgets.png')
    budget_rows=data[(data.split=='test')&(data.model=='complement_union')].sort_values('budget',ascending=False)
    T(['보정 예산','TP / FP','재현율','정밀도','실제 FPR'],[[pct(r.budget),f'{int(r.TP)} / {int(r.FP)}',pct(r.recall),pct(r.precision),pct(r.FPR)] for r in budget_rows.itertuples()],
      [100,125,95,95,design.WIDTH-415])
    P('1%는 연구 비교용 예산이며 많은 로그에서는 상당한 경보 수가 된다. 더 낮은 예산이 탐지율과 경보 정밀도에 어떤 영향을 주는지 확인한다. 실제 운영에서는 경보 묶음 단위·처리량·정상 사용자 확인 부담도 검증해야 한다.')

    page('구성 요소 제거와 NLP 기여')
    figure('full_ablation.png')
    no_text=test.loc['deep_struct_context']
    P(f"같은 문맥을 쓰고 텍스트만 제외한 모델의 재현율은 {pct(no_text.recall)}, FPR은 {pct(no_text.FPR)}였다. 주 텍스트 결합 모델은 각각 {pct(main.recall)}, {pct(main.FPR)}였다.")
    P('현재·시간·부모·텍스트를 바꾼 결과를 함께 읽는다. 특정 구성의 재현율이 높아도 실제 FPR이 다르면 그것만으로 같은 오탐 조건에서 개선했다고 말할 수 없다. 텍스트 없는 모델이 더 좋은 지표를 보이면 NLP의 추가 기여가 입증되었다고 주장하지 않는다.')
    P('경로를 끈 모델도 같은 기본 클래스를 사용하지만 사용하지 않는 경로로 학습 신호가 흐르지 않는다. 부모 정보 존재 마스크나 현재 정형 부모 이름은 남을 수 있어 완전한 정보 제거의 인과 실험과 구분한다.','small')

    page('반복 시드와 불확실성')
    seed_names=['deep_full','deep_full_seed43','deep_full_seed44']
    T(['주 모델 시드','재현율','실제 FPR','AP'],[[42 if n=='deep_full' else int(n[-2:]),pct(test.loc[n,'recall']),pct(test.loc[n,'FPR']),f"{test.loc[n,'AP']:.3f}"] for n in seed_names],[110,135,135,design.WIDTH-380])
    ci=comparison['paired_host_day_recall_delta_CI95']
    P(f"고정 보정 기준의 주 AI-구조 기준 재현율 차이에 대한 호스트-날짜 paired bootstrap 95% 구간은 [{100*ci[0]:+.2f}, {100*ci[1]:+.2f}]% 포인트다. 군집 {comparison['test_host_day_clusters']}개를 2000번 재표집했으며 양성이 없는 재표집은 제외했다.")
    P('단일 캠페인의 많은 이벤트가 포함되고 독립 공격의 수는 적다. 이 구간을 다른 조직의 성능 보장이나 제로데이 성공률로 해석하지 않는다. 세 시드도 초기화 변동의 참고이며 충분한 외부 반복 검증은 아니다.')
    P('주 시드 42는 고정되어 있다. 테스트에서 잘 나온 시드로 주 결과를 바꾸지 않았다. GPU·라이브러리·부동소수점 차이 때문에 다른 환경의 점수가 완전히 동일하다고 보장하지 않는다.')

    page('보완 경보: 추가 TP와 상실 TP')
    T(['항목','전수 테스트 이벤트 수'],[
      ['선택 구조 기준',base],['기준 TP',comparison['baseline_TP']],['주 AI TP',comparison['deep_TP']],
      ['AI만 추가로 찾은 양성',comparison['deep_additional_TP']],['기준은 찾고 AI는 놓친 양성',comparison['deep_lost_TP']],
      ['재보정 보완 경보 추가 TP',comparison['union_additional_TP']],['재보정 보완 경보 상실 TP',comparison['union_lost_TP']],
      ['보완 경보 순 TP 변화',f"{comparison['union_net_TP_change']:+d}"]],[345,design.WIDTH-345])
    P('기준과 AI 경보를 단순 OR하면 오탐 예산이 늘 수 있다. tune 배경의 중앙값·표준편차로 점수 스케일을 맞춰 최대값을 취하고, 그 합성 점수도 calibration에서 다시 보정했다. 따라서 기존 기준의 TP 일부를 잃을 수 있어 추가·상실·순변화를 모두 기록한다.')
    P(f"보완 경보 {num(union.TP+union.FP)}개 중 공격 정답은 {num(union.TP)}개다. 정밀도 {pct(union.precision)}를 함께 보고 높은 재현율이 실사용 경보 품질과 같은 의미인지 확인한다.")

    page('파일럿에서 본 행과 새로 추가된 행')
    T(['구분','전수 테스트 내 행 수','공격 라벨 수'],[
      ['기존 파일럿에서 관찰',num(comparison['previously_inspected_pilot_test_rows']),num(comparison['previously_inspected_pilot_test_positive'])],
      ['새로 추가된 행',num(comparison['newly_added_test_rows']),num(comparison['newly_added_test_positive'])]],[210,160,design.WIDTH-370])
    fresh=pd.read_csv(OUT/'new_test_rows_metrics.csv')
    T(['새 행 부분집합 모델','재현율','FPR','정밀도'],[[r.model,pct(r.recall),pct(r.FPR),pct(r.precision)] for r in fresh.itertuples()],[220,100,100,design.WIDTH-420])
    P('이 분해는 이전 결과를 본 사실을 숨기지 않기 위한 진단이다. 새 이벤트 행은 새 공격 계열이나 새 환경을 뜻하지 않는다. 같은 캠페인의 비슷한 파일·명령·DLL 이벤트가 반복될 수 있다.')
    P('원래 보안 제품의 미탐을 더 발견하는지 확인하려면 해당 제품의 실제 경보·미탐 정답과 관측 지연, 경보 중복을 포함한 운영 평가가 필요하다. 이번에 그 자료가 새로 생긴 것은 아니다.')

    page('실제 오류 사례를 읽는 방법')
    for category,title in [('TP','공격 라벨 경보 예'),('FP','배경 오탐 예'),('FN','공격 라벨 누락 예')]:
        H(title)
        cases=errors.get(category,[])
        if not cases: P('이 기준의 테스트에서 해당 유형 사례가 없었다. 다른 예산이나 환경의 무오류를 보장하지 않는다.'); continue
        r=cases[0]
        T(['항목','실제 관측'],[['시각/장치',str(r['timestamp'])+' / '+r['host']],['프로세스',r['process_name']],
          ['원점수',f"{r['risk_score']:.5f}"],['정규화 텍스트',r['text'][:230]]],[100,design.WIDTH-100])
    P('사례 선택에는 사후 평가 정답을 사용했지만 사용자 경보 생성 입력에는 정답을 넣지 않았다. 원문은 관측 증거이며 신경망 판단의 인과 설명이 아니다.','small')

    page('ACME4: 라벨과 시간 역전')
    T(['공식 파일','첫 관측 최소(UTC)','첫 관측 최대(UTC)'],[[r['file'].split('-')[0],r['first_seen_min'][:19],r['first_seen_max'][:19]] for r in source_inventory],[85,213,design.WIDTH-298])
    P('red_team은 공격팀 연관 프로세스 라벨이다. 공격 계정의 브라우저·메모장처럼 개별 실행 자체는 정상인 행위도 포함될 수 있다. DEDALE의 직접 공격 이벤트와 같은 정답 의미로 합치지 않는다.')
    P('공식 test 시점이 train보다 과거다. 파일 이름만 보고 미래 일반화 실험이라고 설명하면 잘못이다. 제공 분할에서의 분포 차이 실험으로 보고한다. 학습 파일 내부는 9/18 이전 train, 9/18~19 tune, 9/20 이후 calibration이다.')
    T(['실제 모델 입력','제외'],[['프로세스명·args 텍스트','red_team/bad_user/user_name/label_*'],
      ['OS 계열·아키텍처','장치·계정·PID·해시 식별값'],['부모 ID 존재 여부','Sigma/MITRE/LOLBAS 파생값, 종료/수명 전체 집계']],[225,design.WIDTH-225])
    P('원본 요약의 정보 가용 시점을 완전히 재구성한 것은 아니지만, 종료 후에만 알 수 있는 수명 전체 파일/네트워크 집계는 모델 입력에서 제외했다. [A1][A3]')

    page('ACME4 전수 학습과 중복 정리')
    T(['부분','배경','공격팀 연관'],[[['train','tune','calibration','official test'][i],num(c[0]),num(c[1])] for i,c in enumerate(acme_meta['counts'])],[180,165,design.WIDTH-345])
    P(f"공식 학습 원본 668,337행을 모두 읽고 날짜에 따라 분리했다. 실제 학습 구간 {num(acme_meta['training_rows'])}행을 전부 사용하며 tune/보정도 전수다. 기존의 학습 배경 10% 표집은 제거했다.")
    P(f"공식 테스트 원본 {num(acme_meta['raw_official_test_rows'])}행 중 같은 PID_HASH와 동일한 입력·정답을 가진 중복 {acme_meta['identical_duplicate_test_rows_removed']}행을 정리했다. 고유 프로세스 {num(acme_meta['test_rows'])}개를 평가했다. 라벨 충돌과 선택 입력의 차이가 없는지 확인한 뒤 한 번만 남겼다.")
    P('train/test 프로세스 식별자 교집합은 0개다. 중복 제거는 임의 표집이나 테스트 행 수 제한과 다르다. 원본 행 수, 정리 후 행 수, 양성 수를 구분해 기록했다.')
    P(f"tune 양성 {acme_meta['tune_positive_support']}개, 보정 양성 {acme_meta['calibration_positive_support']}개로 적다. 적은 양성의 선택 변동과 라벨 의미 차이를 한계로 함께 읽어야 한다.")

    page('ACME4 전수 테스트: 실제 결과')
    T(['모델','정확도','재현율','정밀도','FPR','AP'],[[name,pct(r.accuracy),pct(r.recall),pct(r.precision),pct(r.FPR),f'{r.AP:.3f}'] for name,r in atest.iterrows()],
      [160,70,70,70,70,design.WIDTH-440])
    ar=atest.loc['ACME_struct_text']
    box(f"정형+텍스트 모델은 보정 FPR 1%에서 실제 테스트 FPR {pct(ar.FPR)}였다. 같은 임계값이 다른 분포에서 같은 오탐 조건을 유지하지 못했다. 정확도 {pct(ar.accuracy)}나 재현율 {pct(ar.recall)}만 보고 운영 가능하다고 판단하지 않는다.")
    P('전수 학습으로 바꿔도 분포 전이가 자동으로 해결되는 것은 아니다. 정답 의미, 프로그램·계정 구성, 시점과 실행 환경의 차이를 추가로 검증해야 한다. 테스트 정답을 보고 경보 임계값을 다시 내려 좋은 결과로 바꾸지 않았다.')
    P('ACME는 별도 단위·별도 모델의 추가 실험이다. DEDALE 신경망의 무학습 전이 성능이나 새 환경 성공률을 직접 측정한 결과가 아니다.')

    page('ACME4 오탐이 집중된 곳')
    figure('acme_false_positives.png')
    process=pd.read_csv(OUT/'acme_process_error_analysis.csv')
    aggregate=process.groupby('seen_in_training')[['test_rows','positive','FP','TP']].sum().reset_index()
    T(['학습에 등장한 프로그램명','테스트 행','FP','FPR'],[[str(r.seen_in_training),num(r.test_rows),num(r.FP),pct(r.FP/max(1,r.test_rows-r.positive))] for r in aggregate.itertuples()],
      [230,110,90,design.WIDTH-430])
    P('이 분해는 어느 프로그램에서 오탐이 발생했는지 보여주는 진단이다. 프로그램 이름이 알려져 있어도 인수·행동·환경의 분포는 달라질 수 있다. 표만으로 오탐의 원인을 인과적으로 확정하지 않는다.')

    page('저장 모델로 경보를 생성하는 방법')
    P('FullLogGuardDetector는 저장한 전처리기·선형/신경망 가중치·예산별 임계값을 읽는다. 기본 mode=complement_union은 재보정한 보완 경보이며 deep_full, structured_baseline 모드로 개별 점수도 볼 수 있다.')
    T(['동작','정책'],[['입력','시각 순의 Winlogbeat JSON 이벤트 목록 또는 JSONL 파일'],['표집','없음. 모든 입력 이벤트 점수화'],
      ['상태','이전 5개 관측과 과거 GUID·부모 메타데이터 유지'],['시간 역전','오류로 중단해 잘못된 미래 문맥을 만들지 않음'],
      ['출력','위험 원점수·임계값·경보 여부·관측 텍스트·문맥 존재 여부'],['명령 실행','없음. 로그 명령을 실행/삭제/차단하지 않음']],[127,design.WIDTH-127])
    box('실행 예:\n.venv/Scripts/python.exe tools/full_predict.py --input logs.jsonl --output outputs/alerts.jsonl --budget 0.001\n--alerts-only를 붙이면 모든 이벤트를 계산한 뒤 경보 행만 기록한다.')
    P('원점수는 감염 확률이 아니다. 경보는 실행 주체와 명령 목적을 확인하고 필요하면 보안 담당자에게 원본을 전달하도록 돕는다. 실제 Windows 수집기/EDR/자동 차단 연결은 추가 배포 단계다.')

    page('구현 검증: 실제 통과 기록')
    T(['검증 항목','결과'],[[k,v] for k,v in validate['checks'].items()],[365,design.WIDTH-365])
    P('저장 모델의 라벨 없는 실제 테스트 리플레이 최대 원점수 차이: '+str(validate['replay_max_absolute_error']),'small')
    P('소규모 실제 로그 fixture 검사는 구현 기능 확인용이며 프로젝트 성능 결과로 쓰지 않았다. 최종 데이터에서도 전체 문맥 연결과 학습 행 수, 원본 범위, FPR 예산, 호출 경계, JSONL 전수 점수화를 다시 검증했다.')

    page('실행과 재현')
    T(['순서','방법'],[['1','원본 4개와 메인 노트북을 같은 폴더에 둔다. 원본은 수정하지 않는다.'],
      ['2','setup.ps1로 CPU 공통 환경을 준비한다. 이 PC의 GPU는 setup_gpu.ps1로 별도 CUDA 패키지를 사용한다.'],
      ['3','새 .venv 커널에서 LogGuard_AI.ipynb를 위에서 아래로 실행한다. 핵심 처리 코드는 모두 셀에 들어 있다.'],
      ['4','같은 원본·설정의 완료 체크포인트는 재사용한다. force=True로 모델을 명시적으로 재학습할 수 있다.'],
      ['5','outputs/full의 지표·모델·오류·감사 기록과 output/pdf의 설명서를 확인한다.']],[45,design.WIDTH-45])
    P('편집기 없이 실행: .venv/Scripts/python.exe tools/execute_notebook.py. PDF만 재생성: .venv/Scripts/python.exe tools/build_full_report.py. 코호트·전처리·입력 버전이 바뀌면 캐시를 구분하고 모든 하위 학습·보정·평가를 다시 실행해야 한다.')
    T(['실행 정보','기록'],[['GPU/CPU',device.get('device_name','CPU')],['학습 PyTorch',device.get('torch_version','')],
      ['주 시드','42'],['저장/연산','float16 저장, float32 연산, float64 임계값 비교'],['원본 무결성','27GB 전체 SHA-256 및 ZIP 멤버 CRC, ACME 파일 SHA-256']],[160,design.WIDTH-160])

    page('결과 파일 찾아보기')
    T(['경로','내용'],[['LogGuard_AI.ipynb','핵심 코드·한국어 설명·실제 실행 출력'],
      ['outputs/full/archive_coverage.json','전체 672개 시간대, 원본/대상 행 수'],['outputs/full/dedale_metrics.csv','모델·예산·분할별 실제 지표'],
      ['outputs/full/training_audit.json','모든 모델의 원본 학습 행/epoch·재노출·설정'],['outputs/full/dedale_complement_analysis.json','추가/상실 탐지, 불확실성, 기존 파일럿 노출'],
      ['outputs/full/error_cases.json','실제 TP/FP/FN 관측 사례'],['outputs/full/acme_metrics.csv','ACME 전수 지표'],
      ['outputs/full/acme_process_error_analysis.csv','프로그램별 오탐 분해'],['outputs/full/validation_checks.json','최종 구현 검증'],
      ['outputs/full/models/','저장 모델·전처리기·임계값'],['work/full/','재시작용 원본/정규화/특징 캐시'],['work/pilot_archive/','기존 20% 파일럿의 보존본']],[273,design.WIDTH-273])
    P('메인 노트북은 외부 학습 스크립트를 호출하는 래퍼가 아니다. tools/full_*.py는 같은 셀 코드의 유지보수용 원본과 CLI이며 PDF 스크립트만 결과 파일을 읽어 서식을 만든다.')

    page('결론: 확인한 것과 남는 한계')
    delta=100*(main.recall-b.recall)
    fair=100*(main.retrospective_recall_at_budget-b.retrospective_recall_at_budget)
    box(f"고정 보정 기준에서 주 AI-정형 기준의 재현율 차이는 {delta:+.2f}% 포인트, 테스트 ROC 동일 1% 예산의 사후 차이는 {fair:+.2f}% 포인트다. 실제 FPR·정밀도·제거 실험을 함께 읽어야 한다.")
    P(f"보완 경보는 기준 대비 양성 {comparison['union_additional_TP']}개를 추가로 찾고 {comparison['union_lost_TP']}개를 잃었다. 이는 공격 이벤트 기준의 증거이며 독립 공격 횟수나 상용 보안 제품의 미탐률과 같지 않다.")
    P('전체 범위 처리, 전수 학습·평가, 정답 연결, 누출 통제, 저장 모델 경보 추론과 검증은 구현했다. NLP가 같은 문맥의 무텍스트 모델보다 일관되게 낫다는 결론은 실제 제거 실험이 뒷받침하는 범위에서만 가능하다.')
    P(f"ACME4 정형+텍스트 모델의 실제 FPR {pct(atest.loc['ACME_struct_text','FPR'])}는 분포 변화에서 오탐 조건을 유지하지 못한 결과다. 더 큰 데이터만으로 일반화를 해결했다고 말할 수 없다.")
    P('라벨이 있는 두 장치, 단일 캠페인의 반복, 텍스트 길이 제한·해시 충돌·무작위 투영 손실, 적은 독립 공격, 원본 라벨 누락 가능성이 한계다. 다른 조직·캠페인·실제 경보와 관측 지연을 포함한 운영 검증이 다음 연구다.')

    release=ROOT/'outputs/release'
    if (release/'research_complete.json').exists() and (release/'operational_summary.json').exists():
        RJ=lambda name:json.loads((release/name).read_text(encoding='utf-8'))
        host=pd.read_csv(release/'host_holdout_metrics.csv')
        novelty=pd.read_csv(release/'nlp_novelty_metrics.csv')
        operation=RJ('operational_summary.json')
        page('추가 검증: 호스트를 학습에서 완전히 제외')
        P('기존 테스트 결과를 확인한 뒤 추가한 탐색적 실험이다. 새로운 블라인드 테스트라고 부르지 않는다. 각 fold는 한 호스트를 전처리 fit·모델 학습·임계값 보정에서 완전히 제외한다. 기존 UTC 날짜 경계는 유지한다.')
        T(['항목','고정 조건'],[['학습','학습 호스트 train의 모든 이진 행, 3 epoch, seed 42'],
            ['비교','동일 GRU·시간·부모 구조에서 텍스트 유무만 변경'],
            ['전처리','학습 호스트의 train에서 IDF·범주·스케일 재계산'],
            ['보정','학습 호스트의 calibration 배경에서만 임계값 계산'],
            ['평가','학습에서 제외한 호스트의 전체 test 이진 행'],
            ['과거 문맥','같은 호스트·같은 분할·엄격한 과거. 평가 호스트 로그는 관측 입력만 허용'],
            ['선택','최종 3 epoch 고정. 평가 호스트 tune/test로 epoch 선택하지 않음']],[95,design.WIDTH-95])
        P('CLIENT2 학습→CLIENT1 평가에는 공격 이벤트 703개가 있다. 역방향 CLIENT1 학습→CLIENT2 평가에는 공격 라벨이 0개다. 역방향 재현율은 0%가 아니라 미정이다. 두 호스트는 같은 캠페인의 자료이므로 다른 조직의 성능 증명으로 해석하지 않는다.')

        page('미학습 호스트에서의 NLP 비교 결과')
        selected=host[host.budget==.0001]
        T(['평가 호스트','텍스트','공격 TP/전체','배경 FP','재현율','AP'],[[
            row.held_out_host.split('.')[0], '사용' if row.model=='text_context' else '제외',
            f'{int(row.TP)}/{int(row.positive)}',num(row.FP),
            '미정' if pd.isna(row.recall) else pct(row.recall),
            '미정' if pd.isna(row.AP) else f'{row.AP:.3f}'] for row in selected.itertuples()],
            [90,50,100,85,80,design.WIDTH-405])
        P('위 표의 공통 보정 오탐 예산은 0.01%다. 실제 테스트 오탐률은 서로 다를 수 있으므로 TP 차이만으로 동일 오탐에서 더 우수하다고 결론 내리지 않는다.')
        positive_host=host[(host.held_out_host=='client1.breach.local')&(host.budget==.0001)].set_index('model')
        a0=positive_host.loc['structured_context'];a1=positive_host.loc['text_context']
        box(f"CLIENT1 평가: 텍스트 사용 TP {int(a1.TP)}, 제외 TP {int(a0.TP)}. 실제 FPR은 각각 {pct(a1.FPR,4)}, {pct(a0.FPR,4)}. AP는 {a1.AP:.3f} 대 {a0.AP:.3f}.")
        T(['모델','테스트 ROC의 동일 0.01% FPR 재현율'],[[name,pct(positive_host.loc[name,'retrospective_recall_at_budget'])] for name in ['structured_context','text_context']],[170,design.WIDTH-170])
        P('ROC 값은 테스트 라벨을 사용한 사후 순위 비교다. 운영 임계값을 결정하는 값이 아니다. NLP가 일부 순위 지표나 엄격한 설정에서 기여할 수 있다는 제한된 증거와 실제 오탐 비용을 함께 제시한다.')

        page('미학습 텍스트와 실행 파일: 무엇을 검증했나')
        selected=novelty[(novelty.budget==.0001)&(novelty.model=='deep_full')]
        T(['범위','평가 행','공격 라벨','TP','FP'],[[
            {'all_test':'전체 테스트','unseen_executable_name':'미학습 실행 파일명','unseen_normalized_text':'미학습 정규화 텍스트'}[row.subset],
            num(row.n),num(row.positive),num(row.TP),num(row.FP)] for row in selected.itertuples()],
            [180,100,90,70,design.WIDTH-440])
        P('미학습 실행 파일명은 train에 등장하지 않은 process_name이다. 이 구간에 공격 라벨이 없으면 미학습 공격 도구 탐지를 입증할 수 없다. 미학습 텍스트는 정규화 문자열이 train에 없다는 뜻이며 새 공격 계열과 같지 않다.')
        T(['같은 문맥의 기존 모델','공격 TP','배경 FP','실제 FPR'],[[name,num(test_row.TP),num(test_row.FP),pct(test_row.FPR,4)] for name,test_row in
            [(name,data[(data.model==name)&(data.split=='test')&(data.budget==.0001)].iloc[0]) for name in ['deep_struct_context','deep_full']]],
            [195,90,100,design.WIDTH-385])
        P('기존 전수 실험에서는 무텍스트 문맥 모델의 AP가 더 높았다. 호스트 제외 평가의 일부 지표에서 텍스트가 기여해도 모든 환경·모든 설정에서 우수하다는 뜻은 아니다. 데이터 범위와 실패 결과를 포함하는 것이 최종 연구 결론이다.')

        page('운영 경보 개선: 합의와 엄격한 보정')
        P('deep_full과 deep_struct_context의 원점수를 보정 배경에서 표준화하고 최소값을 합의 점수로 사용한다. 두 모델이 함께 높은 점수를 줄 때 경보한다. 새 합의 점수의 임계값도 보정 배경에서 다시 계산한 뒤 테스트를 읽는다.')
        op=pd.read_csv(release/'operational_metrics.csv').query("split == 'test'")
        T(['보정 예산','TP','FP','FN','정밀도','실제 FPR'],[[pct(row.budget,2),num(row.TP),num(row.FP),num(row.FN),pct(row.precision),pct(row.FPR,4)] for row in op.itertuples()],
            [80,65,95,60,95,design.WIDTH-395])
        box(f"기본 0.01% 설정: TP {operation['TP']}, FP {operation['FP']}, 재현율 {pct(operation['recall'])}, 정밀도 {pct(operation['precision'])}. 기존 주 모델의 1% 설정 FP {operation['original_FP']} 대비 {pct(operation['FP_reduction_vs_original_1pct'])} 감소, 추가 누락 {operation['additional_missed_events_vs_original']}개.")
        P('이 감소는 서로 다른 보정 예산의 운영 설정 비교다. 동일 오탐 조건에서 NLP가 98% 개선됐다는 의미가 아니다. 같은 예산의 정형·문맥·텍스트·합의 결과는 operational_comparison.csv에서 비교한다.')
        P('경보는 호스트·프로세스·정규화 텍스트가 같은 5분 이내의 반복 관측을 한 사건으로 묶는다. 원본과 이벤트별 예측은 모두 SQLite에 남긴다. 사건 수 감소를 이벤트 오탐률 감소로 바꾸어 발표하지 않는다.')

        page('실제 사용: 로컬 로그 모니터')
        preview=ROOT/'work/release/dashboard-desktop.png'
        if preview.exists():
            from reportlab.platypus import Image as ReportImage
            from PIL import Image as PILImage
            with PILImage.open(preview) as im: ratio=im.height/im.width
            design.story.append(ReportImage(str(preview),width=design.WIDTH,height=design.WIDTH*ratio))
        P('127.0.0.1에서 실행하는 대시보드다. 샘플 분석, JSONL 가져오기, Windows 수집 시작·중지, 사건의 실행 문맥 확인, 확인 완료 저장과 연구 결과 다운로드를 제공한다. 화면의 공개자료 재생은 내 PC의 실제 침해와 구분한다.')
        P('데스크톱 및 모바일 화면, 실제 공개 기록 재생·사건 확인·탭 이동은 설치된 Edge에서 검증했다. 시연 입력은 공개 로그 메타데이터를 재구성한 것이며 기록 안의 명령은 실행하지 않는다.')

        page('Windows 수집과 전달 방법')
        P('실행: powershell -NoProfile -ExecutionPolicy Bypass -File .\\start.ps1. 브라우저에서 http://127.0.0.1:8765를 연다. 샘플 분석 또는 연구 결과의 공개 공격 기록 재생으로 흐름을 확인하고, 실시간 수집을 시작한다.')
        T(['항목','동작'],[['채널','Sysmon/Operational, Security, PowerShell/Operational의 읽기 가능 여부 표시'],
            ['변환','Event XML의 이벤트·프로세스·명령줄·GUID·부모 메타데이터를 Winlogbeat 형태로 변환'],
            ['복원','SQLite 원본·예측·확인 상태 및 채널별 record cursor 보존'],
            ['순서','5초 watermark, backlog 이어 읽기, 늦은 이벤트 별도 문맥 분석·표시'],
            ['경보','텍스트·문맥 합의, 반복 이벤트 묶기, 원본은 모두 로컬 보존'],
            ['입력','화면 JSONL 19MB 이하, 대용량은 full_predict.py CLI 사용']],[85,design.WIDTH-85])
        if (release/'live_collection_validation.json').exists():
            live=RJ('live_collection_validation.json')
            P(f"이 PC 실제 검증: PowerShell 기록 {live['first_poll_rows']+live['second_poll_rows']}개를 읽고 재시작 cursor를 확인했다. 재시작 뒤 중복 record 수는 {live['repeated_records_after_restart']}개다. Sysmon 채널은 없고 Security는 현재 실행 권한으로 읽을 수 없었다.")
        P('프로세스 생성과 전체 명령줄·GUID 정보는 Sysmon의 적절한 수집 설정이 필요하다. 이 앱은 감사 정책을 변경하거나 Sysmon을 설치하지 않는다. 수집이 가능한 채널이 있어도 충분한 프로세스 문맥이 수집된다는 보장은 아니다. Microsoft 공식 안내 [W1][W2]를 참고한다.')
        P('새 PC에는 코드·모델·운영 정책·환경을 함께 전달한다. 예전 transfer/Release는 학습 중단 시점 스냅샷이며 새 결과가 자동으로 포함되지 않는다. README와 HANDOFF의 최신 전달 절차를 따른다.')

        page('추가 구현 검증과 완료 범위')
        extra=RJ('release_validation.json') if (release/'release_validation.json').exists() else {}
        browser=RJ('browser_validation.json') if (release/'browser_validation.json').exists() else {}
        T(['검증','실제 결과'],[['회귀 검사',f"{extra.get('tests_run','미실행')}개 / 오류 {extra.get('errors','미확인')} / 실패 {extra.get('failures','미확인')}"],
            ['저장 합의 추론','전수 평가 캐시와 실제 로그 재생 점수 일치, 라벨 열 무관'],
            ['서비스','중복 제거, 사건 묶기, 확인 상태·재시작 복원, 지연 원본 보존'],
            ['수집','실제 Windows 채널 읽기 및 cursor 복원; Sysmon·권한 부족은 공개'],
            ['브라우저',f"{len(browser.get('checks',[]))}개 흐름 검증 / JavaScript 오류 {len(browser.get('javascript_errors',[]))}"],
            ['HTTP','로컬 bind, Host·Origin·token 검증, 입력 상한, 경로 제한'],
            ['학습 재현','호스트별 fit 분리, 두 모델 쌍의 고정 학습 조건, 전체 원본 학습 행 사용']],[105,design.WIDTH-105])
        P('완료 범위는 재현 가능한 연구 실험, NLP 기여 검증, 보정된 보완 경보와 로컬 사용 흐름이다. 새로운 조직에서의 보안 효과, 미학습 공격 계열, 상용 EDR의 실제 미탐 보완, 장기간 운영 안정성은 별도 현장 평가가 필요하다.')

    page('핵심 용어와 발표용 설명')
    T(['용어','쉽게 이해할 뜻'],[['전수/표집','전수는 정한 정답 범위의 모든 행 사용, 표집은 일부만 선택. 이번 원본 학습·평가는 표집하지 않음'],
      ['TF-IDF','한 로그에서 자주 나오되 전체 학습 로그에 흔하지 않은 특징의 가중치를 높이는 통계 표현'],
      ['해시/투영','큰 토큰 공간을 고정 크기에 넣고 더 작은 연속 벡터로 변환. 계산을 줄이지만 정보 손실 가능'],
      ['GRU','과거 표현을 유지/갱신하는 게이트를 학습하는 순환 신경망'],['epoch/batch','원본 학습 행 한 번 순회/한 번 업데이트하는 묶음'],
      ['보정/확률','여기서 보정은 경보 임계값 설정. 감염 확률을 맞추는 확률 보정과 다름'],
      ['TP/FP/FN','공격 경보/배경 오탐/공격 누락'],['오탐 예산','정상 보정 자료에서 허용할 경보 비율. 다른 환경의 같은 FPR 보장은 아님'],
      ['bootstrap','호스트-날짜 묶음을 중복 허용해 재표집하여 모델 차이의 불확실성을 살피는 방법']],[110,design.WIDTH-110])
    P('발표에서는 데이터의 단위와 정답 범위, 날짜 분할, 학습 원본 행 수, 기준 대비 추가·상실 탐지, 실제 테스트 FPR과 정밀도, NLP 제거 결과, ACME 분포 전이 실패를 먼저 설명한다. 99%라는 정확도 하나를 성공 근거로 제시하지 않는다.')

    page('근거 자료와 출처')
    sources=[('[D1] DEDALE 공식 다운로드·라벨·이용 조건','https://dedale.inria.fr/download.html'),
      ('[D2] DEDALE 배포 DOI','https://doi.org/10.57745/Y5JLDG'),
      ('[A1] LLNL Wintap 데이터 소개','https://gdo-wintap.llnl.gov/'),
      ('[A2] ACME4 Gold 파일','https://gdo168.llnl.gov/data/ACME4/gold/'),
      ('[A3] Wintap 라벨 정의','https://github.com/llnl/Wintap-PyUtil/blob/main/README-Labels.md'),
      ('[S1] HashingVectorizer','https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.HashingVectorizer.html'),
      ('[S2] SparseRandomProjection','https://scikit-learn.org/stable/modules/generated/sklearn.random_projection.SparseRandomProjection.html'),
      ('[S3] SGDClassifier','https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.SGDClassifier.html'),
      ('[W1] Microsoft Sysmon','https://learn.microsoft.com/en-us/sysinternals/downloads/sysmon'),
      ('[W2] Microsoft Get-WinEvent','https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.diagnostics/get-winevent')]
    for label,url in sources: H(label); P(url,'small')
    P('[C1] 카운트기반의단어표현_추가.pdf: 총 8쪽, DTM 1~2쪽, TF-IDF 3~8쪽. [C2] NLP.pdf: 총 198쪽, RNN 실제 PDF 11~14쪽, 토큰화 30~37쪽 등. 데이터 위치에는 LogGuard_AI_Dataset_Download_Guide.pdf를 참고했다. 첨부 자료는 사용자 요청과 구분하여 참고자료로 읽었다.','small')
    P('행 수·라벨 수·시각·지표·연결률·검증 결과는 로컬 원본과 outputs/full의 실제 계산값이다. 출처와 실측을 구분했다. DEDALE 이용·재배포에는 공식 출처·링크를 포함한다.','small')

    dest=ROOT/'output'/'pdf'; dest.mkdir(parents=True,exist_ok=True)
    path=dest/'LogGuard_AI_설명서.pdf'
    document=SimpleDocTemplate(str(path),pagesize=A4,leftMargin=42,rightMargin=42,topMargin=54,bottomMargin=54,
       title='LogGuard AI - 전체 데이터 프로젝트 설명서',author='LogGuard AI',subject='전수 로그 NLP 탐지 연구·구현·실험')
    document.build(design.story,onFirstPage=full_footer,onLaterPages=full_footer)
    print('Full-data report created:',path)
    return path

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8'); build_full_report()
