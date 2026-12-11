"""Build 18 editable replacement slides from saved evidence; never import ML executors."""
from pathlib import Path
import csv
import hashlib
import json
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'work/ppt_overview/vendor'))
from pptx import Presentation
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE as S
from pptx.enum.text import PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
import build_overview_ppt as ui

WORK = ROOT/'work/ppt_section_16_33'
OUT = ROOT/'output/ppt'
SOURCE = Path('C:/Users/kdt66/Downloads/LogGuard_AI_개요 (1).pdf')
INFO = []


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def J(p): return json.loads((ROOT/p).read_text(encoding='utf-8-sig'))
def rows(p):
    with (ROOT/p).open(encoding='utf-8-sig', newline='') as f: return list(csv.DictReader(f))


def T(sl, x, y, w, h, text, size=26, color='ink', bold=False, align=PP_ALIGN.LEFT):
    sh = ui.text(sl, x, y, w, h, str(text), size, color, bold, align, font='Calibri')
    # Match the actual PDF's existing Korean/Latin font pair, including East Asian runs.
    for para in sh.text_frame.paragraphs:
        for run in para.runs:
            rp = run._r.get_or_add_rPr()
            for tag in ('ea', 'cs'):
                node = rp.find('{http://schemas.openxmlformats.org/drawingml/2006/main}'+tag)
                if node is None: node = OxmlElement('a:'+tag); rp.append(node)
                node.set('typeface', '맑은 고딕')
    return sh


def L(sl, x1, y1, x2, y2, color='line', width=1.4, arrow=False):
    return ui.line(sl, x1, y1, x2, y2, color, width, arrow)


def R(sl, x, y, w, h, fill='soft', kind=None):
    return ui.shape(sl, x, y, w, h, fill, None, kind=kind)


def title(prs, page, text, section, subtitle, source, note):
    sl = prs.slides.add_slide(prs.slide_layouts[6])
    sl.background.fill.solid(); sl.background.fill.fore_color.rgb = ui.rgb('bg')
    T(sl, 100, 62, 1120, 65, text, 43, 'ink', True)
    T(sl, 1240, 70, 260, 34, section, 18, 'teal', align=PP_ALIGN.RIGHT)
    L(sl, 100, 137, 245, 137, 'teal', 3)
    T(sl, 100, 176, 1400, 70, subtitle, 26, 'muted')
    L(sl, 0, 814, 1600, 814, '7DA4BC', 1)
    T(sl, 100, 779, 1400, 26, '근거: '+source, 12.5, 'muted')
    T(sl, 100, 844, 1130, 29, 'LogGuard AI  ·  자연어처리 기반 Windows 침해 징후 탐지', 16, 'muted')
    T(sl, 1350, 844, 150, 29, f'{page:02} / 43', 16, 'muted', align=PP_ALIGN.RIGHT)
    sl.notes_slide.notes_text_frame.text = note+'\n\n근거: '+source
    INFO.append({'original_page':page, 'title':text, 'source':source, 'notes':note})
    return sl


def end(sl, value, size=25):
    L(sl, 100, 700, 1500, 700)
    T(sl, 100, 716, 1400, 60, value, size, 'teal', True)


def lane(sl, x, y, w, heading, body, color='teal', body_size=25):
    L(sl, x, y, x+w, y, color, 2.5)
    T(sl, x, y+18, w, 50, heading, 31, color, True)
    T(sl, x, y+86, w, 130, body, body_size, 'ink')


def stat(sl, x, y, w, number, label, detail='', color='teal', size=65):
    T(sl, x, y, w, 96, number, size, color, True)
    T(sl, x, y+107, w, 50, label, 29, 'ink', True)
    if detail: T(sl, x, y+175, w, 75, detail, 23, 'muted')


def table(sl, y, headings, body, widths, row_h=88, font=27):
    x=100
    for text, w in zip(headings, widths):
        T(sl, x+8, y, w-16, 44, text, 21, 'teal', True); x+=w
    L(sl, 100, y+50, 1500, y+50, 'teal', 1.7)
    for i, row in enumerate(body):
        yy=y+68+i*row_h; x=100
        for j, (text, w) in enumerate(zip(row, widths)):
            T(sl, x+8, yy, w-16, row_h-12, text, font, 'teal' if j==0 else 'ink', j==0); x+=w
        L(sl, 100, yy+row_h-12, 1500, yy+row_h-12, 'line', .9)


def bar(sl, x, y, w, label, value, maximum, color='teal', suffix='%'):
    T(sl, x, y, w, 38, label, 24, 'ink', True)
    R(sl, x, y+52, w, 38, 'soft')
    R(sl, x, y+52, max(2, w*value/maximum), 38, color)
    T(sl, x+w+18, y+48, 185, 50, f'{value:.2f}{suffix}', 29, color, True)


def select(values, **fields):
    found=[x for x in values if all((abs(float(x[k])-v)<1e-12 if isinstance(v,float) else x[k]==v) for k,v in fields.items())]
    assert len(found)==1,fields
    return found[0]


def main():
    WORK.mkdir(parents=True, exist_ok=True); OUT.mkdir(exist_ok=True)
    assert SOURCE.is_file()
    audit=J('outputs/v2_dedale_only/dataset_audit.json')
    assert audit['sources']==['dedale'] and audit['rulepilot_rows']==audit['cerberus_rows']==0
    assert audit['all_original_rows']==14640624
    assert [audit['split_counts'][s]['binary_rows'] for s in ['train','tune','calibration','test']]==[9016736,647334,645789,4329738]
    v1_audit=J('outputs/full/models/deep_full_seed42.json')
    assert v1_audit['input_dim']==405 and v1_audit['text_dim']==64 and v1_audit['completed_epochs']==3
    prep=J('work/full/prepared_manifest.json'); assert sum(map(len,prep['categories'].values()))==339
    v1rows=rows('outputs/release/operational_comparison.csv')
    v2rows=rows('outputs/v2_dedale_only/metrics.csv')
    v1=select(v1rows,model='deep_full',split='test',budget=.0001)
    v1loose=select(v1rows,model='deep_full',split='test',budget=.01)
    v2=select(v2rows,model='nlp_context',role='test',source='dedale',budget=.0001)
    extrows=rows('outputs/v2_dedale_only/external/external_metrics.csv')
    ex1=select(extrows,model='v1_nlp_single',budget=.0001)
    ex2=select(extrows,model='v2_dedale_only',budget=.0001)
    assert (int(v1['TP']),int(v1['FP']),int(v2['TP']),int(v2['FP']))==(701,5905,641,280)
    assert (int(ex1['TP']),int(ex1['FP']),int(ex2['TP']),int(ex2['FP']))==(2283,3407,4983,5755)
    ext_audit=J('outputs/v2_dedale_only/external/external_data_audit.json')
    assert (ext_audit['raw_evtx_rows'],ext_audit['unique_evaluation_events'],ext_audit['evaluation_positive'],ext_audit['evaluation_negative'])==(81568,64538,16547,47991)
    paired=J('output/ppt/nlp_presentation_manifest.json')['paired_external_nlp']
    assert (paired['extra_TP'],paired['lost_TP'])==(4131,1431)
    rocs=rows('outputs/v2_dedale_only/external/retrospective_roc.csv')
    protocol=J('outputs/v2_dedale_only/training_complete.json')
    assert protocol['training_sources']==['dedale'] and not protocol['auto_deployed']
    frozen=J('outputs/final/frozen_artifacts.json')['sha256']
    assert all(sha(ROOT/name)==value for name,value in frozen.items())
    weights=ROOT/'outputs/v2_dedale_only/models/nlp_context.pt'
    assert sha(weights)==protocol['models']['nlp_context']
    protected={**frozen,str(weights.relative_to(ROOT)):sha(weights)}
    prs=Presentation();prs.slide_width=ui.U(1600);prs.slide_height=ui.U(900)
    b=lambda n,t,sec,sub,src,note:title(prs,n,t,sec,sub,src,note)

    sl=b(16,'공통 전처리 전체 흐름','03 전처리',
        '28일치 원본을 순서대로 읽고, 라벨 범위에 맞는 두 호스트를 정리했습니다.',
        'full_extract.py · full_prepare.py · presentation_eda/summary.json',
        '672는 학습 시간이 아니라 시간 단위 원본 파일의 개수입니다. 188,115,925줄을 읽고 라벨 제공 두 호스트의 14,640,624행을 보존했습니다. UID 기준 추출 중복 89,246개를 제거했습니다. Class 0·1만 현재 목표 이벤트의 이진 정답으로 사용합니다. Class 2는 이진 손실과 평가에서 제외하지만 조건에 맞는 이전 관측이면 문맥 입력으로 사용합니다. 라벨 값은 입력 특징에 포함하지 않습니다.')
    steps=[('01','원본 순차 읽기','672개 시간 파일\n28일치 저장 로그'),('02','대상·중복 확인','CLIENT1 · CLIENT2\n이벤트 식별키 UID'),('03','제공 정답 연결','Class 0 / 1 / 2\n이벤트 키로 연결'),('04','시간순 분할','학습 → 선택\n→ 보정 → 평가')]
    for i,(num,head,body) in enumerate(steps):
        x=100+i*360;T(sl,x,277,300,47,num,34,'muted',True);lane(sl,x,344,300,head,body,body_size=25)
        if i<3:L(sl,x+306,438,x+343,438,'teal',2,True)
    T(sl,100,620,1400,49,'정답 학습: Class 0·1    /    과거 문맥 입력: Class 0·1·2 가능',27,'ink',True)
    end(sl,'Class 2의 라벨을 입력하지 않습니다. 관측된 로그 내용만 과거 문맥으로 활용합니다.',23)

    sl=b(17,'학습·선택·보정·평가를 시간순으로 분리','03 전처리',
        '2025년 UTC 기준 · 아래 행 수는 Class 2를 제외한 이진 목표 이벤트입니다.',
        'full_prepare.split_codes · v2_dedale_only/dataset_audit.json',
        '학습은 2025-01-09 이전, 모델 선택은 1월 9일, 보정은 1월 10일, 테스트는 1월 11일 이후입니다. Class 2 문맥 행은 이 숫자에서 제외합니다. V1의 IDF·범주·표준화는 학습 구간에서만 계산합니다. 모델 선택은 tune AP, 경보 기준은 calibration 배경으로 결정하며 테스트 정답으로 모델과 임계값을 다시 맞추지 않습니다.')
    for i,(head,date,count,role) in enumerate([('학습','1/9 이전','9,016,736','가중치·전처리 통계'),('모델 선택','1/9','647,334','tune AP로 epoch 선택'),('임계값 보정','1/10','645,789','배경으로 경보 기준 결정'),('테스트','1/11 이후','4,329,738','고정 모델의 성능 확인')]):
        x=100+i*360;R(sl,x,286,300,13,'teal' if i!=3 else 'blue');T(sl,x,331,310,48,head,31,'teal',True)
        T(sl,x,405,310,43,date,26,'muted');T(sl,x,479,330,61,count,39,'ink',True);T(sl,x,571,320,65,role,23,'muted')
    end(sl,'전처리 통계는 학습에서, 경보 기준은 보정에서만 정합니다. 테스트는 별도로 둡니다.',24)

    sl=b(18,'V1 텍스트 정규화','03 전처리','환경 식별값은 줄이고 실행 파일·옵션·경로의 행동 단서는 유지합니다.',
        'full_prepare.normalize_full_text · prepare_hour',
        '표시한 문자열은 변환 규칙을 설명하는 가상 예시입니다. 소문자로 변환하고 사용자 경로의 계정명·IP·GUID·시각 등을 정규화합니다. User/ProcessGuid 같은 식별 행은 현재 텍스트에서 제거합니다. 현재 입력은 command 앞 1,800자와 message 앞 2,200자를 합치고, 부모는 이름과 부모 명령 앞 2,200자를 별도로 정규화합니다. 계정·부모 식별자는 문맥 연결에 필요한 경우 별도로 관리합니다.')
    lane(sl,100,278,610,'변환 전 · 설명용 예시','C:\\Users\\demo\\CHECK.exe -mode read\nDestinationIp: 10.20.30.40\nUser: demo\nProcessGuid: {7e40...a91f}',body_size=24)
    lane(sl,900,278,600,'변환 후','c:\\users\\account\\check.exe -mode read\ndestinationip: ipaddress',body_size=24)
    L(sl,745,444,850,444,'teal',3,True)
    T(sl,900,537,600,63,'User·ProcessGuid 식별 행 제거',25,'amber',True)
    T(sl,100,629,700,42,'현재: 명령 1,800자 + 메시지 2,200자',25,'ink',True)
    T(sl,900,629,600,42,'부모: 이름 + 명령 2,200자',25,'ink',True)
    end(sl,'현재 텍스트와 부모 텍스트는 별도로 준비합니다.',25)

    sl=b(19,'V1 토큰과 TF-IDF 표현','03 전처리','단어와 이웃한 단어쌍의 출현 중요도를 숫자로 표현합니다.',
        'full_prepare.hashing_vectorizer · full_features.hashed_tfidf',
        '실제 구현은 단어 1·2그램을 65,536개 해시 버킷으로 변환하고 sublinear TF, 학습 데이터의 문서 빈도로 계산한 IDF, L2 정규화를 적용합니다. 그림의 셀은 표현 구조를 보여주는 개념도이며 실제 특정 버킷의 값이나 실제 TF-IDF 가중치를 그린 것이 아닙니다. TF-IDF는 신경망 모델 자체가 아니라 입력 표현 방식입니다. 해싱 기반이므로 새로운 문자열을 입력할 수 없다는 설명은 하지 않습니다.')
    T(sl,100,282,1400,51,'check.exe -mode read',34,'ink',True,PP_ALIGN.CENTER)
    T(sl,100,386,390,50,'단어·단어쌍',31,'teal',True)
    for k,value in enumerate(['check.exe   -mode   read','check.exe -mode','-mode read']):T(sl,100,462+k*52,430,44,value,25,'ink')
    L(sl,525,499,605,499,'teal',2.5,True)
    T(sl,650,386,390,50,'65,536개 해시 버킷',30,'teal',True)
    for rr in range(5):
        for cc in range(8):R(sl,650+cc*35,458+rr*28,25,19,'teal' if (rr*8+cc)%11==3 else 'soft')
    T(sl,650,621,360,35,'버킷 일부의 개념도',20,'muted')
    L(sl,1010,499,1090,499,'teal',2.5,True)
    T(sl,1130,386,370,50,'TF-IDF 벡터',31,'teal',True)
    T(sl,1130,467,370,125,'TF × IDF\nL2 정규화',31,'ink',True)
    end(sl,'IDF는 학습 구간에서만 계산합니다. 텍스트 표현 이후에 분류 모델이 판단합니다.',24)

    sl=b(20,'V1 이벤트 입력은 405차원','03 전처리','텍스트 표현에 이벤트 종류와 관측 수치를 결합합니다.',
        'full_features.current · prepared_manifest.json · deep_full_seed42.json',
        'TF-IDF 65,536차원은 고정 시드의 SparseRandomProjection으로 64차원으로 줄이고 학습 통계로 표준화하여 -8~8 범위로 제한합니다. 범주 6개는 채널·제공자·이벤트 코드·수준·프로그램명·부모명으로, 이번 학습 범주의 원-핫 칸 수 합계가 339입니다. 숫자 2개는 인자 수의 로그 변환과 PID 관측 여부입니다. 범주 필드가 339개라는 뜻이 아니며 다른 데이터에서도 반드시 같은 범주 차원이라는 뜻은 아닙니다. 식별키·호스트·정답은 이 405차원 입력에 직접 넣지 않습니다.')
    for x,num,head,body,col in [(100,'64','텍스트','TF-IDF 65,536\n→ 고정 랜덤 투영·표준화','teal'),(600,'339','범주 원-핫','6개 필드의 학습 범주\n채널·제공자·ID·수준·현재·부모명','blue'),(1100,'2','관측 수치','실행 인자 수 변환\nPID 관측 여부','amber')]:
        T(sl,x,281,380,98,num,76,col,True);T(sl,x,394,400,49,head,30,'ink',True);T(sl,x,468,400,130,body,24,'muted')
    T(sl,100,621,1400,70,'64  +  339  +  2  =  405차원',39,'teal',True,PP_ALIGN.CENTER)
    end(sl,'339는 범주 필드 수가 아니라, 6개 필드를 원-핫으로 펼친 전체 칸 수입니다.',24)

    sl=b(21,'V1 과거·부모 로그 연결','03 전처리','같은 호스트·같은 분할에서 현재보다 엄격히 이전인 관측만 연결합니다.',
        'full_features.create_feature_store · FullFeatureStore.batch',
        '과거 문맥은 같은 호스트의 이전 600초 내 최대 5개 이벤트입니다. 같은 시각은 제외하고 분할이 바뀌면 상태를 초기화합니다. 과거 이력은 같은 프로세스만의 이력이 아니며 같은 호스트의 최근 기록입니다. 부모는 관측된 GUID 관계를 바탕으로 과거 노드를 연결하고 직접 부모 노드가 없으면 기록된 부모 텍스트 힌트를 사용할 수 있습니다. 힌트도 없으면 0벡터와 마스크로 부재를 표시합니다. 아래 시간 점은 규칙 설명용입니다.')
    T(sl,100,277,1400,50,'과거 문맥: 이전 10분 안의 최대 5개 이벤트',30,'teal',True)
    L(sl,140,413,1445,413,'muted',2)
    for x,label in [(230,'-9분'),(460,'-7분'),(690,'-5분'),(920,'-3분'),(1150,'-1분')]:
        R(sl,x-14,399,28,28,'teal',S.OVAL);T(sl,x-65,454,130,40,label,24,'teal',True,PP_ALIGN.CENTER)
    R(sl,1411,396,34,34,'ink',S.OVAL);T(sl,1355,454,150,42,'현재',27,'ink',True,PP_ALIGN.CENTER)
    T(sl,1170,344,330,42,'동일 시각은 제외',24,'amber',True)
    T(sl,100,550,350,48,'부모 문맥',30,'teal',True)
    for x,text in [(430,'관측된 과거 부모 노드'),(850,'없으면 부모 텍스트 힌트'),(1270,'없으면 부재 표시')]:
        T(sl,x,557,390 if x<1200 else 230,85,text,24,'ink')
        if x<1200:L(sl,x+355,580,x+395,580,'teal',1.7,True)
    end(sl,'Class 2도 조건에 맞는 과거 입력이면 참고합니다. 라벨 값은 입력하지 않습니다.',24)

    sl=b(22,'V1 모델: TF-IDF·GRU·MLP','04 NLP 모델','텍스트 특징과 현재·과거·부모 표현을 하나의 신경망에서 결합합니다.',
        'full_train.FullContextNet · full_features.FullFeatureStore',
        '발표의 V1은 deep_full seed42 하나이며 합의 모델이 아닙니다. 현재 이벤트 405차원을 공유 인코더에서 32차원으로 만듭니다. 과거 이벤트도 같은 인코더를 사용하고 시간 간격 1개를 붙여 33차원씩 GRU에 넣어 16차원 문맥을 얻습니다. 부모 표현은 32차원이고, 과거 보유 비율과 부모 유무 2개를 더해 82차원입니다. MLP 분류기는 82→32→1이며 출력은 확률이 아닌 logit입니다. 인코더·GRU·분류기를 함께 지도학습했습니다.')
    for yy,label,detail,out in [(295,'현재 이벤트','405차원 → 공유 인코더','32차원'),(423,'과거 최대 5개','공유 인코더 32 + 시간 간격 1 → GRU','16차원'),(551,'부모 이벤트','405차원 또는 텍스트 힌트 → 공유 인코더','32차원')]:
        T(sl,100,yy,350,44,label,30,'teal',True);T(sl,100,yy+50,760,52,detail,23,'muted')
        L(sl,780,yy+25,870,yy+25,'teal',2,True);T(sl,900,yy+4,180,48,out,30,'ink',True)
        L(sl,1080,yy+25,1130,yy+25,'line',1.5)
    L(sl,1130,320,1130,576,'teal',2);L(sl,1130,448,1185,448,'teal',2,True)
    T(sl,1210,316,290,50,'82차원 결합',33,'teal',True)
    T(sl,1210,411,290,120,'MLP 분류기\n82 → 32 → 1',29,'ink',True)
    T(sl,1210,576,290,54,'현재 이벤트 점수',27,'ink',True)
    end(sl,'32 + 16 + 32 + 관측 상태 2 = 82차원  /  TF-IDF는 입력 표현, GRU·MLP는 학습 모델',22)

    sl=b(23,'V1 내부 평가: 탐지율과 오탐을 함께 보기','04 NLP 모델','DEDALE 테스트 4,329,738행 · 공격 라벨 703개 · 이벤트 단위 평가',
        'release/operational_comparison.csv · deep_full',
        '보정 예산은 calibration 배경에서 정한 허용 FPR 상한이며 실제 test FPR과 다릅니다. 저장 결과에서 1% 예산은 TP 703·FP 60,154·정밀도 1.16%입니다. 주 비교의 0.01% 보정 예산에서는 TP 701·FN 2·FP 5,905·정밀도 10.61%·실제 FPR 0.1364%입니다. 이벤트 703개는 서로 독립적인 공격 실행 703회라는 뜻이 아닙니다.')
    table(sl,280,['보정 예산','탐지 / 공격 라벨','놓친 이벤트','배경 경보','정밀도'],[
        ['1%',f"{int(v1loose['TP']):,} / 703",v1loose['FN'],f"{int(v1loose['FP']):,}",f"{float(v1loose['precision'])*100:.2f}%"],
        ['0.01% · 기준','701 / 703','2','5,905','10.61%']],[265,345,230,300,260],row_h=100,font=28)
    T(sl,100,599,580,80,'99.72%',57,'teal',True);T(sl,100,672,580,39,'기준 설정의 공격 탐지율',26,'ink',True)
    T(sl,850,608,650,89,'실제 테스트 FPR 0.1364%\n보정 예산 0.01%와는 다릅니다.',28,'muted')

    sl=b(24,'외부 평가 데이터와 비교 조건','04 NLP 모델','Cerberus Trace의 원본 EVTX와 제공 CSV 정답을 연결했습니다.',
        'v2_dedale_only/external/external_data_audit.json · external_protocol.json',
        '공개 출처는 github.com/bazz-066/cerberus-trace입니다. 원본 이벤트 81,568개를 전수 추론했고 정답이 유일하게 연결된 64,538개를 평가했습니다. 공격 라벨 16,547개, 배경 라벨 47,991개입니다. 제공 CSV 71,017행 중 모호한 연결 6,479행은 평가에서 제외했습니다. 정답을 유일하게 연결하지 못한 원본 이벤트 17,030개는 정답 평가에는 쓰지 않고 조건에 맞는 관측 문맥으로만 허용했습니다. 제공 라벨을 독립 재주석하지 않았습니다. 두 모델의 학습·선택·보정에는 이 자료를 사용하지 않았지만 이미 관찰한 벤치마크이므로 새로운 블라인드 평가라고 부르지 않습니다.')
    stat(sl,100,277,600,'81,568','원본 이벤트 전수 추론','원본 EVTX 관측 기록',size=66)
    L(sl,700,373,800,373,'teal',3,True)
    stat(sl,900,277,600,'64,538','유일 정답 연결 이벤트','공격 16,547  ·  배경 47,991',size=66)
    for x,head,body in [(100,'정답 연결 점검','모호한 CSV 연결 6,479행 제외'),(610,'동일한 외부 자료','V1·V2를 같은 정답 이벤트로 비교'),(1120,'가중치·기준 고정','외부 정답으로 재학습·보정하지 않음')]:
        L(sl,x,575,x+380,575,'teal',2);T(sl,x,593,390,42,head,27,'teal',True);T(sl,x,645,390,50,body,22,'muted')
    end(sl,'제공 라벨을 이용한 이벤트 단위 평가입니다. 이미 관찰한 자료의 탐색적 평가로 해석합니다.',23)

    sl=b(25,'V1 외부 결과와 V2의 개선 목표','04 NLP 모델','같은 V1 가중치와 보정 기준을 외부 로그에 적용했습니다.',
        'external/external_metrics.csv · v1_nlp_single · v2_input.py · v2_model.py',
        '외부 공격 라벨 16,547개 중 V1은 2,283개를 탐지했습니다. 배경 47,991개 중 3,407개에 경보했습니다. 내부와 외부의 모집단이 다르므로 단순한 동일 시험 전후 변화는 아닙니다. 아래 세 항목은 V2에서 시도한 설계 대응입니다. 입력 형식 차이·텍스트 표현·문맥 부족이 각각 성능 하락을 얼마나 일으켰는지 원인 효과를 분리 검증한 결과는 아닙니다. V2가 반드시 개선된다는 가정으로 결과를 만들지 않았습니다.')
    stat(sl,100,272,650,'13.80%','외부 공격 탐지율','2,283 / 16,547개',size=65)
    stat(sl,900,272,600,'7.10%','실제 외부 오탐률','3,407 / 47,991개','amber',65)
    for x,head,body in [(100,'입력 표현 정리','수집 형식이 달라도 같은 관측 필드'),(610,'텍스트 인코더 변경','문자열 배열 패턴을 학습'),(1120,'문맥 반영 조절','문맥 가림·관측 상태·게이트')]:
        L(sl,x,562,x+380,562,'teal',2);T(sl,x,580,390,45,head,28,'teal',True);T(sl,x,636,390,55,body,22,'muted')
    end(sl,'V2의 변경 이유는 설계 가설입니다. 효과는 이후의 탐지·오탐 비교로 확인합니다.',24)

    sl=b(26,'V2에서 바꾼 전처리','04 NLP 모델','원문을 그대로 합치는 방식에서, 관측 필드를 다시 추출하는 방식으로 바꿨습니다.',
        'v2_input.canonical_event · clean · byte_tokens',
        'V1은 현재 command와 message의 제한된 앞부분을 정규화해 합쳤습니다. V2는 기존 캐시·Winlogbeat·XML 입력에서 명령줄, ScriptBlockText, Image/SourceImage/TargetImage 등 허용한 관측 필드를 공통 구조로 정리합니다. 부모 텍스트는 별도로 준비하며 GUID·IP·계정 경로 등 변동값을 정규화합니다. 정답·UID·호스트 식별값은 학습 텍스트에 넣지 않습니다. UID·호스트·프로세스 식별자는 중복 확인과 관계 연결용으로 따로 사용합니다. 없는 관측을 만들어내지 않으며 기존 캐시에서 잘린 원문은 복구하지 않습니다.')
    lane(sl,100,278,600,'V1','command + message\n현재 문자열과 부모 텍스트를 정규화',color='blue',body_size=28)
    lane(sl,900,278,600,'V2','명령 / 스크립트 / 추가 관측\n필드 재추출 → 공통 형식 → 정규화',body_size=28)
    L(sl,750,431,850,431,'teal',3,True)
    for x,n,head,body in [(100,'01','필드 통일','수집 형식별 관측을 같은 항목으로'),(610,'02','변동값 정리','GUID·시각·IP·사용자 경로'),(1120,'03','누락 상태 표시','존재 여부·길이·잘림을 별도 입력')]:
        T(sl,x,551,80,48,n,31,'muted',True);T(sl,x+86,553,310,48,head,27,'teal',True);T(sl,x,622,390,66,body,23,'ink')
    end(sl,'식별·연결용 정보와 모델이 학습할 관측 특징, 정답을 분리합니다.',25)

    sl=b(27,'V2 텍스트 인코더','04 NLP 모델','바이트 임베딩·CNN·Transformer를 데이터셋에서 학습합니다.',
        'v2_input.byte_tokens · v2_model.ByteAttentionEncoder',
        'V2 입력은 UTF-8 바이트 512개로 명령 160·스크립트 224·추가 관측 128바이트를 배정합니다. 길면 각 구간의 앞부분과 뒷부분을 보존하고 짧으면 0으로 채웁니다. 바이트 임베딩은 32차원입니다. Conv1d는 32→96채널, 커널7·stride4·padding3으로 128위치를 만들고, CLS와 학습 위치 표현을 추가해 129위치를 1층 4-head Transformer에서 처리합니다. CLS 출력을 LayerNorm한 96차원이 텍스트 표현입니다. 사전학습 BERT/LLM 가중치는 사용하지 않았습니다. 이 구조의 도입만으로 외부 성능 우위를 보장하지 않습니다.')
    xx=100
    for w,label,n,col in [(437.5,'명령',160,'teal'),(612.5,'스크립트',224,'blue'),(350,'추가 관측',128,'muted')]:
        R(sl,xx,278,w-8,71,'soft');T(sl,xx+14,295,w-32,42,f'{label}  {n} bytes',27,col,True);xx+=w
    for i,(head,sub) in enumerate([('512바이트','긴 입력은 앞·뒤 보존'),('임베딩','바이트별 32차원'),('CNN','근접 문자열 패턴'),('Transformer','위치 관계 → 텍스트 96차원')]):
        x=100+i*365;ui.icon(sl,['log','data','chip','chart'][i],x,413,64,'teal')
        T(sl,x,505,325,48,head,32,'teal',True);T(sl,x,578,325,94,sub,24,'ink')
        if i<3:L(sl,x+266,449,x+331,449,'teal',2,True)
    end(sl,'입력 512바이트 → 임베딩·CNN·Transformer → 텍스트 표현 96차원',25)

    sl=b(28,'V2 이벤트 표현 구성','04 NLP 모델','필요한 특징을 변환해 결합합니다. 저장 컬럼 17개를 그대로 넣는 방식은 아닙니다.',
        'v2_input.numeric · categorical_ids · v2_model.LogGuardV2.node',
        '텍스트 인코더 출력은 96차원입니다. 범주형 4개는 채널·제공자·이벤트 코드·수준이며 각각 8차원 임베딩으로 총32차원입니다. 9개 관측 수치는 명령·스크립트·프로그램·부모·추가정보·프로세스 식별자의 존재6개, 명령·스크립트 길이의 제한 비율2개, 원문 캐시 메시지가6000자 제한에 닿았는지 표시1개입니다. 96+32+9=137차원을 Linear·LayerNorm·GELU·Dropout으로96차원 이벤트 노드로 변환합니다. 프로세스 ID의 실제 값이나 정답을 숫자로 학습시키는 것이 아닙니다. 정답은 지도 신호로 분리하며 식별자는 관계 연결용입니다.')
    for x,num,head,body,col in [(100,'96','텍스트 표현','명령·스크립트·추가 관측\n인코더가 만든 벡터','teal'),(610,'32','범주 임베딩','채널·제공자·ID·수준\n4개 필드 × 8차원','blue'),(1120,'9','관측 수치','존재 여부 6 · 길이 비율 2\n캐시 메시지 잘림 신호 1','amber')]:
        T(sl,x,278,380,95,num,74,col,True);T(sl,x,394,390,50,head,30,'ink',True);T(sl,x,466,390,110,body,24,'muted')
    T(sl,100,621,1400,65,'137차원 결합 → 신경망 변환 → 이벤트 표현 96차원',37,'teal',True,PP_ALIGN.CENTER)
    end(sl,'정답은 별도의 지도 신호이며, 식별자는 연결용입니다. 특징 입력과 구분합니다.',24)

    sl=b(29,'V2 문맥 결합과 최종 점수','04 NLP 모델','V1도 문맥을 사용했습니다. V2는 텍스트 표현과 문맥 결합 방식을 변경했습니다.',
        'v2_model.LogGuardV2.forward · context_gate · context_head',
        '현재 이벤트 노드96은 현재 점수 분기로 들어갑니다. 과거 노드96에 시간 간격1을 더한 입력을 GRU가32차원으로 요약하고96차원으로 투영합니다. 현재·과거 요약·부모·관측 상태2를 문맥 헤드에 넣어 보정값을 얻습니다. 반영 계수는 현재 노드와 과거 보유 비율·부모 유무로 학습한 sigmoid값입니다. 과거와 부모가 모두 없으면 계수를 강제로0으로 만듭니다. 보정값은 양수와 음수 모두 가능하며 높은 gate가 실제 문맥 신뢰도를 검증했다는 뜻은 아닙니다. 이 결합 방식이 다른 결합 방식보다 최적이라는 별도 비교는 수행하지 않았습니다. 최종 점수는 logit입니다.')
    lane(sl,100,278,390,'현재 로그','이벤트 표현 96차원\n→ 기본 점수',body_size=26)
    lane(sl,610,278,390,'과거·부모','과거 GRU + 부모 표현\n→ 문맥 보정값',body_size=26)
    lane(sl,1120,278,380,'문맥 보유 상태','현재 표현 + 관측 상태\n→ 반영 계수 0~1',body_size=26)
    T(sl,100,563,1400,74,'최종 점수 = 현재 점수 + 반영 계수 × 문맥 보정값',38,'teal',True,PP_ALIGN.CENTER)
    T(sl,100,643,1400,45,'보정값은 + / − 가능    ·    과거와 부모가 모두 없으면 반영 계수 0',25,'muted',align=PP_ALIGN.CENTER)
    end(sl,'현재보다 이전의 관측만 사용합니다. 최종 점수는 감염 확률이 아닙니다.',25)

    sl=b(30,'V2 학습과 공정한 비교 조건','04 NLP 모델','두 모델은 같은 DEDALE 이진 학습 행과 UTC 분할을 사용했습니다.',
        'deep_full_seed42.json · v2_dedale_only/training_protocol.json · configs/v2_dedale_only.json',
        'V1과 DEDALE전용V2는 원본 이진 학습 행9,016,736개와3epoch를 사용했습니다. V1은 배치별 양성16개를 재노출하므로 두 모델의 양성 노출 횟수가 같다는 뜻은 아닙니다. V2는 행 표집이나 원본 학습 행 제한 없이 가중 손실을 사용하고 일부 프로그램 표현30%, 과거 문맥25%, 부모30%를 확률적으로 가립니다. 두 모델 모두 tune으로 선택하고 calibration배경으로 기준을 정합니다. V2학습·선택·보정에 RulePilot과Cerberus를 사용하지 않았습니다. 전처리·표현·학습 전략을 함께 변경했으므로 구조 하나만의 인과 효과나 NLP 자체의 기여를 분리해 입증한 실험이 아닙니다.')
    T(sl,100,275,1400,74,'9,016,736개 원본 이진 학습 행 × 3 epoch',41,'teal',True)
    lane(sl,100,397,620,'V1','가중 손실 + 배치마다 공격 16개 재노출\nTF-IDF·GRU 기반 모델',color='blue',body_size=26)
    lane(sl,880,397,620,'V2 · DEDALE 전용','행위군·클래스 가중 손실\n프로그램 표현·과거·부모 일부 가림',body_size=26)
    T(sl,100,641,1400,44,'선택: tune AP    /    경보 기준: calibration 배경    /    외부 학습: 없음',25,'ink',True)
    end(sl,'전처리·모델·학습 전략을 함께 바꾼 전체 방식 비교입니다. 구조 하나의 효과로 단정하지 않습니다.',22)

    sl=b(31,'V1·V2 내부 평가 비교','04 NLP 모델','같은 DEDALE 테스트 · 공격 라벨 703개 · 같은 보정 예산 0.01%',
        'operational_comparison.csv / deep_full · v2_dedale_only/metrics.csv',
        'V1 단일 NLP는 TP701·FN2·FP5905이며 V2는 TP641·FN62·FP280입니다. 실제 FPR은0.1364%와0.00647%로 서로 다릅니다. 탐지율은99.72%에서91.18%로 낮아지고 FP는5625개 감소했습니다. TP수 차이는 순감60개이며 같은 공격60개만 추가로 놓쳤다는 짝지은 비교의 주장은 아닙니다. 보정 예산은calibration에서 정한 기준으로 test실제FPR을 같게 맞췄다는 의미가 아닙니다.')
    table(sl,282,['모델','탐지율','탐지 TP','놓침 FN','배경 경보 FP','실제 FPR'],[
        ['V1 NLP','99.72%','701','2','5,905','0.1364%'],['V2 DEDALE','91.18%','641','62','280','0.00647%']],[290,230,220,200,230,230],row_h=105,font=28)
    T(sl,100,603,1400,75,'오탐 5,625개 감소    /    탐지 수는 순감 60개',36,'teal',True)
    end(sl,'오탐 감소와 탐지 손실을 함께 봅니다. 같은 보정 예산이 같은 실제 FPR은 아닙니다.',24)

    sl=b(32,'V1·V2 외부 평가 비교','04 NLP 모델','같은 Cerberus 정답 64,538개 · 공격 16,547개 · 배경 47,991개',
        'external/external_metrics.csv · nlp_presentation_manifest.json / paired_external_nlp',
        '같은 보정 예산0.01%에서 V1단일NLP는TP2283·FP3407·탐지율13.80%·실제FPR7.10%입니다. DEDALE전용V2는TP4983·FP5755·탐지율30.11%·실제FPR11.99%입니다. 공격 중 V2가 새로 잡은 것은4131개, V1이 잡았지만 V2가 놓친 것은1431개여서 TP순증은2700개입니다. 두 모델의 실제외부FPR은다릅니다. V2의 오탐은2348개 증가했습니다. 현재 실시간 앱은 별도로 보존된 기존 검증V2 가중치를 사용하며 이 DEDALE전용V2로 자동 변경하지 않았습니다. 다음 시연은 시스템 기능 시연으로 앞선 평가와 구분합니다.')
    T(sl,100,272,650,46,'공격 라벨 탐지율',30,'teal',True)
    T(sl,900,272,600,46,'실제 배경 오탐률',30,'amber',True)
    bar(sl,100,348,445,'V1 NLP',float(ex1['recall'])*100,40)
    bar(sl,100,478,445,'V2 DEDALE',float(ex2['recall'])*100,40)
    bar(sl,900,348,425,'V1 NLP · FP 3,407',float(ex1['FPR'])*100,15,'amber')
    bar(sl,900,478,425,'V2 DEDALE · FP 5,755',float(ex2['FPR'])*100,15,'amber')
    T(sl,100,624,1400,49,'새로 탐지 4,131개 · 기존 탐지 상실 1,431개  /  오탐 2,348개 증가',28,'ink',True)
    end(sl,'더 많이 탐지했지만 경보 부담도 늘었습니다. 시연 앱의 기존 V2 가중치와는 별도 실험입니다.',23)

    rocbody=[]
    for cap,target in [(4,.0001),(47,.001),(479,.01)]:
        old=select(rocs,model='v1_nlp_single',score_kind='default_policy_margin',target_actual_FPR=target)
        new=select(rocs,model='v2_dedale_only',score_kind='default_policy_margin',target_actual_FPR=target)
        rocbody.append([f'{cap}개',f"{int(old['TP'])} / {int(old['FP'])}",f"{int(new['TP'])} / {int(new['FP'])}",'V1이 약간 높음' if cap==4 else 'V2 탐지가 많음'])
    assert rocbody==[['4개','22 / 4','20 / 4','V1이 약간 높음'],['47개','90 / 47','147 / 45','V2 탐지가 많음'],['479개','428 / 478','769 / 479','V2 탐지가 많음']]
    sl=b(33,'같은 오탐 상한에서 비교하면?','04 NLP 모델','외부 정답을 본 뒤 계산한 사후 순위 평가입니다. 앱 경보 기준에는 적용하지 않았습니다.',
        'external/retrospective_roc.csv · default_policy_margin',
        '같은외부배경47991개에서 FP상한4·47·479개로 제한한 저장 순위진단입니다. 실제FP는 이산점수와동점때문에 상한보다작을수있습니다. FP상한4에서는V1 TP22/FP4, V2 TP20/FP4로V1이약간높습니다. 상한47에서는90/47대147/45, 상한479에서는428/478대769/479입니다. 이는 외부 정답을 보고 사후 계산한 비교이지 사전에 보장한 운영 성능이 아닙니다. 이 외부자료를 이용해 학습·보정 임계값을 변경하지 않았습니다. NLP를쓴 두전체방식을 비교한결과이며 모든환경·모든오탐조건의우위를 주장하지않습니다.')
    table(sl,282,['같은 FP 상한','V1 탐지 / 실제 FP','V2 탐지 / 실제 FP','해석'],rocbody,[270,370,370,390],row_h=101,font=28)
    T(sl,100,660,1400,40,'실제 FP가 상한보다 적을 수 있습니다. 표의 실제 FP를 함께 읽습니다.',23,'muted')
    end(sl,'오탐 조건에 따라 순위가 달라집니다. V2가 항상 우수하다는 결론은 아닙니다.',24)

    assert len(prs.slides)==18 and [x['original_page'] for x in INFO]==list(range(16,34))
    # The source template is flat. Remove Office theme effects from native shapes.
    for slide in prs.slides:
        for shape in slide.shapes:
            for effect in shape._element.findall('.//{http://schemas.openxmlformats.org/drawingml/2006/main}effectRef'):
                effect.set('idx','0')
            sp=shape._element.find('{http://schemas.openxmlformats.org/presentationml/2006/main}spPr')
            if sp is not None and sp.find('{http://schemas.openxmlformats.org/drawingml/2006/main}effectLst') is None:
                sp.append(OxmlElement('a:effectLst'))
    draft=WORK/'section_draft.pptx'; prs.save(draft)
    manifest={'source_pdf':str(SOURCE),'source_sha256':sha(SOURCE),'replacement_pages':list(range(16,34)),
        'editable_replacement_slide_count':18,'original_full_page_count':43,
        'source_pptx_available':False,'font_pair':{'latin':'Calibri','east_asian':'맑은 고딕'},
        'source_template_colors':ui.C,'slides':INFO,'facts_validated_against_saved_results':True,
        'comparison_models':['v1_nlp_single / deep_full','v2_dedale_only / nlp_context'],
        'new_training':False,'new_inference':False,'source_pdf_modified':False,'protected_artifacts':protected,
        'draft_sha256':sha(draft),'outside_pages_to_preserve':list(range(1,16))+list(range(34,44))}
    (WORK/'build_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    notes=['LogGuard AI · 16~33쪽 교체용 발표 노트','현재 PDF 기준 한글·영문 글꼴 체계와 색상을 유지했습니다.','']
    for item in INFO:notes.extend([f"[{item['original_page']:02}] {item['title']}",item['notes'],'근거: '+item['source'],''])
    (WORK/'speaker_notes.txt').write_text('\n'.join(notes),encoding='utf-8-sig')
    print(json.dumps({'slides':len(prs.slides),'draft':str(draft),'source_unchanged':sha(SOURCE)==manifest['source_sha256'],'training':False,'inference':False},ensure_ascii=True))


if __name__=='__main__': main()
