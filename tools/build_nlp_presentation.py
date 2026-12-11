"""Preserve user slides 1–7 and rebuild the remaining talk from saved NLP-only evidence."""
from copy import deepcopy
from pathlib import Path
import collections
import hashlib
import json
import posixpath
import re
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'work/ppt_nlp_revision'
OUT=ROOT/'output/ppt'
sys.path.insert(0,str(ROOT/'work/ppt_overview/vendor'))
import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE as S
from pptx.enum.text import PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt
from lxml import etree
import build_overview_ppt as ui

FONT='Pretendard'
TOTAL=34
NS={'p':'http://schemas.openxmlformats.org/presentationml/2006/main',
    'r':'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
SOURCE=WORK/'source.pptx'
FINAL=OUT/'LogGuard_AI_NLP_최종발표.pptx'
SLIDE_INFO=[]

def J(path):return json.loads((ROOT/path).read_text(encoding='utf-8-sig'))
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def U(v):return ui.U(v)
def T(sl,x,y,w,h,v,size=25,color='ink',bold=False,align=PP_ALIGN.LEFT):
    return ui.text(sl,x,y,w,h,str(v),size,color,bold,align,font=FONT)
def L(sl,x1,y1,x2,y2,color='line',width=1.3,arrow=False):return ui.line(sl,x1,y1,x2,y2,color,width,arrow)
def R(sl,x,y,w,h,fill='soft',stroke=None,kind=None):return ui.shape(sl,x,y,w,h,fill,stroke,False,kind)
def icon(sl,name,x,y,size=60):return ui.icon(sl,name,x,y,size,'teal')
def count(value):return f'{int(value):,}'


def pill(sl,x,y,w,text):
    L(sl,x,y+34,x+w,y+34,'teal',2)
    T(sl,x,y,w,32,text,19,'teal',True)


def base(prs,idx,title,section,subtitle,source,note):
    sl=prs.slides.add_slide(prs.slide_layouts[6])
    for sh in list(sl.shapes):sl.shapes._spTree.remove(sh._element)
    sl.background.fill.solid();sl.background.fill.fore_color.rgb=ui.rgb('bg')
    T(sl,100,62,1120,58,title,44,'ink',True)
    T(sl,1240,70,260,34,section,18,'teal',align=PP_ALIGN.RIGHT)
    L(sl,100,137,245,137,'teal',3)
    T(sl,100,176,1400,62,subtitle,27,'muted')
    # The exact footer rule of source slide 7, without changing source slides.
    footer=deepcopy(prs.slides[6].shapes[0]._element)
    footer_nv=footer.find('.//p:cNvPr',NS)
    footer_nv.set('id',str(sl.shapes._next_shape_id));footer_nv.set('name','Template footer rule')
    sl.shapes._spTree.insert_element_before(footer,'p:extLst')
    T(sl,100,779,1400,26,'근거: '+source,13,'muted')
    T(sl,100,844,1100,28,'LogGuard AI  ·  자연어처리 기반 Windows 침해 징후 탐지',16,'muted')
    T(sl,1350,844,150,28,f'{idx:02} / {TOTAL}',16,'muted',align=PP_ALIGN.RIGHT)
    speaker=2 if idx<=18 else 3 if idx<=27 else 4
    sl.notes_slide.notes_text_frame.text=f'[발표자 {speaker}]\n{note}\n\n근거: {source}'
    SLIDE_INFO.append({'slide':idx,'title':title,'section':section,'speaker':speaker,'notes':note,'source':source})
    return sl


def takeaway(sl,text,y=716,size=26):
    L(sl,100,y-17,1500,y-17,'line',1.5)
    T(sl,100,y,1400,53,text,size,'teal',True)


def stat(sl,x,y,w,value,title,body='',color='teal',size=64):
    T(sl,x,y,w,100,value,size,color,True)
    T(sl,x,y+101,w,45,title,28,'ink',True)
    if body:T(sl,x,y+161,w,80,body,23,'muted')


def table(sl,y,heads,rows,widths,row_h=53,size=23):
    x=100
    for w,value in zip(widths,heads):T(sl,x+8,y,w-16,35,value,20,'teal',True);x+=w
    L(sl,100,y+42,1500,y+42,'teal',1.7)
    for i,row in enumerate(rows):
        yy=y+57+i*row_h;x=100
        for j,(w,value) in enumerate(zip(widths,row)):
            T(sl,x+8,yy,w-16,row_h-8,value,size,'teal' if j==0 else 'ink',j==0);x+=w
        L(sl,100,yy+row_h-8,1500,yy+row_h-8,'line',.8)


def step(sl,x,y,w,n,title,body):
    R(sl,x,y+2,42,42,'soft',kind=S.OVAL)
    T(sl,x,y+7,42,29,str(n),22,'teal',True,PP_ALIGN.CENTER)
    T(sl,x+58,y,w-58,40,title,29,'ink',True)
    T(sl,x+58,y+59,w-58,93,body,23,'muted')


def lane(sl,x,y,w,title,detail,color='teal'):
    L(sl,x,y,x+w,y,color,3)
    T(sl,x,y+18,w,44,title,30,color,True)
    T(sl,x,y+81,w,118,detail,25,'ink')


def compare_bars(sl,x,y,w,values,labels,maximum,color='teal',unit='%',height=45,gap=98):
    for i,(value,label) in enumerate(zip(values,labels)):
        yy=y+i*gap
        T(sl,x,yy,w,33,label,23,'ink',True)
        R(sl,x,yy+43,w,height,'soft')
        R(sl,x,yy+43,max(2,w*value/maximum),height,color)
        T(sl,x+w+19,yy+41,180,50,f'{value:,.2f}{unit}' if unit=='%' else f'{int(value):,}{unit}',25,color,True)


def chart_style(chart):
    chart.has_legend=False
    chart.chart_style=10
    chart.category_axis.tick_labels.font.name=FONT;chart.category_axis.tick_labels.font.size=Pt(15)
    chart.value_axis.tick_labels.font.name=FONT;chart.value_axis.tick_labels.font.size=Pt(14)
    chart.value_axis.has_major_gridlines=True
    chart.value_axis.major_gridlines.format.line.color.rgb=ui.rgb('line')
    for series,color in zip(chart.series,['teal','blue']):
        series.format.line.color.rgb=ui.rgb(color);series.format.line.width=Pt(2.4)


def dependencies(z,starts):
    found=set();pending=list(starts)
    while pending:
        name=pending.pop()
        if name in found:continue
        if name not in z.namelist():raise ValueError('Missing source dependency: '+name)
        found.add(name)
        rel=posixpath.join(posixpath.dirname(name),'_rels',posixpath.basename(name)+'.rels')
        if rel in z.namelist():
            found.add(rel)
            for child in etree.fromstring(z.read(rel)):
                if child.get('TargetMode')=='External':continue
                target=child.get('Target')
                resolved=target.lstrip('/') if target.startswith('/') else posixpath.normpath(posixpath.join(posixpath.dirname(name),target))
                if resolved not in found:pending.append(resolved)
    return found


def load_context():
    s=J('outputs/presentation_eda/summary.json')
    current=[{'path':str(p.relative_to(ROOT)),'size':p.stat().st_size,'mtime_ns':p.stat().st_mtime_ns}
             for p in sorted((ROOT/'work/full/raw').glob('*.parquet'))]
    assert hashlib.sha256(json.dumps(current,sort_keys=True).encode()).hexdigest()==s['input_fingerprint']
    c={'summary':s,'q':pd.read_csv(ROOT/'outputs/presentation_eda/column_quality.csv').set_index('column'),
       'examples':J('outputs/presentation_eda/public_safe_display_examples.json')['examples'],
       'events':pd.read_csv(ROOT/'outputs/presentation_eda/event_distribution.csv'),
       'daily':pd.read_csv(ROOT/'outputs/presentation_eda/daily_counts.csv'),
       'v1':pd.read_csv(ROOT/'outputs/release/operational_comparison.csv'),
       'v2':pd.read_csv(ROOT/'outputs/v2_dedale_only/metrics.csv'),
       'external':pd.read_csv(ROOT/'outputs/v2_dedale_only/external/external_metrics.csv'),
       'roc':pd.read_csv(ROOT/'outputs/v2_dedale_only/external/retrospective_roc.csv')}
    a=pd.read_parquet(ROOT/'work/v2_dedale_external/v1_consensus_predictions.parquet').set_index('uid')
    b=pd.read_parquet(ROOT/'work/v2_dedale_external/v2_dedale_only_predictions.parquet').set_index('uid')
    labels=J('work/posttrain_sources/labels.json');ids=sorted(labels)
    a=a.loc[ids];b=b.loc[ids];y=pd.Series([labels[i] for i in ids],index=ids).eq(1)
    threshold=J('outputs/v2_dedale_only/external/external_protocol.json')['v1_component_thresholds']['deep_full']['0.0001']
    old=a.deep_score>=threshold;new=b.risk_score>=b['threshold_0.0001']
    c['paired_nlp']={'extra_TP':int((y&~old&new).sum()),'lost_TP':int((y&old&~new).sum()),
                     'removed_FP':int((~y&old&~new).sum()),'added_FP':int((~y&~old&new).sum())}
    return c


def build():
    WORK.mkdir(exist_ok=True);OUT.mkdir(exist_ok=True)
    c=load_context();prs=Presentation(str(SOURCE))
    for entry in list(prs.slides._sldIdLst)[7:]:
        prs.part.drop_rel(entry.rId);prs.slides._sldIdLst.remove(entry)
    b=lambda idx,title,sec,sub,source,note:base(prs,idx,title,sec,sub,source,note)

    sl=b(8,'DEDALE: 무엇을 학습했는가','02 데이터 EDA','공개 Windows 로그와 제공 정답을 연결했습니다. 1행은 이벤트 1건입니다.','presentation_eda/summary.json · full/archive_coverage.json',
         '원본 188,115,925줄을 확인하고, 정답을 제공하는 CLIENT1/CLIENT2의 14,640,624행을 분석했습니다. 데이터 양과 독립 공격 횟수는 다릅니다. 672시간 파일 중 실제 관측이 있는 파일은 308개이며 빈 파일도 누락 없이 확인했습니다.')
    icon(sl,'database',100,285,70);stat(sl,210,275,700,'14,640,624','분석 대상 이벤트','라벨 제공 두 Windows 호스트')
    stat(sl,1000,275,500,'17','저장 컬럼','문자열 14개 · 숫자형 3개',size=76)
    L(sl,100,560,1500,560)
    for x,num,title in [(100,'672','시간 단위 파일'),(610,'28일','2024.12.23–2025.01.19 UTC'),(1120,'2대','CLIENT1 · CLIENT2')]:
        T(sl,x,590,420,60,num,44,'teal',True);T(sl,x,657,430,45,title,23,'muted')
    takeaway(sl,'전체 원본 188,115,925줄 → 라벨 범위에 맞는 두 호스트를 선택')

    sl=b(9,'데이터 한 행을 펼쳐 보면','02 데이터 EDA','실제 공개 캐시의 일부입니다. 전체 컬럼 중 6개를 발췌했습니다.','public_safe_display_examples.json',
         '표는 실제 DEDALE의 안전한 배경 기록을 축약한 예시입니다. 호스트는 Host A로, UID와 명령은 표시용으로 줄였습니다. 빈 문자열은 이벤트에 해당 관측이 없다는 뜻이며 정상이라는 뜻이 아닙니다. 프로그램 이름이 같아도 시각과 UID가 다르면 별도 기록입니다.')
    rows=[[r['timestamp'][11:23],r['host'],r['event_code'],r['process_name'],r['command_display'],str(r['label'])] for r in c['examples']]
    table(sl,284,['시각 (UTC)','호스트','이벤트 ID','프로그램','명령줄','라벨'],rows,[210,140,150,290,480,130],row_h=90,size=23)
    T(sl,100,652,1400,44,'원문 message에는 Image·파일 경로·이벤트 세부 내용 등이 기록됩니다.',26,'teal',True)
    takeaway(sl,'빈 명령줄이 있어도, 원문 메시지와 실행 관계는 별도로 확인합니다.',size=25)

    for idx,title,rows in [
      (10,'17개 컬럼 ① 시각·출처·정답',[
       ['uid','이벤트 식별 키','중복 확인·정답 연결','문자열'],['timestamp','발생 시각 (UTC)','시간 분할·순서','문자열'],
       ['host','발생한 컴퓨터','동일 호스트 문맥 연결','문자열'],['channel','Windows 로그 채널','기록 종류 구분','문자열'],
       ['provider','이벤트 제공자','로그 의미 구분','문자열'],['event_code','이벤트 번호','행동 종류의 단서','문자열'],
       ['level','로그 수준','이벤트 특성','문자열'],['label','제공 정답 0 / 1 / 2','정답으로만 사용','정수']]),
      (11,'17개 컬럼 ② 텍스트·프로세스',[
       ['process_name','현재 프로그램 이름','실행 대상의 단서','문자열'],['parent_name','부모 프로그램 이름','누가 실행했는가','문자열'],
       ['command','현재 실행 명령줄','NLP 입력의 원천','문자열'],['message','원문 이벤트 메시지','NLP 입력·필드 재추출','문자열'],
       ['parent_command','부모 실행 명령','부모 텍스트 문맥','문자열'],['entity','현재 프로세스 식별자','현재 실행 관계 연결','문자열'],
       ['parent_entity','부모 프로세스 식별자','부모 관계 연결','문자열'],['pid_present','프로세스 ID 관측 여부','캐시 보조 값 0/1','정수'],
       ['args_count','실행 인자 수','캐시 보조 수치','실수']])]:
        sl=b(idx,title,'02 데이터 EDA','저장 컬럼을 모두 그대로 학습하지 않고, 역할에 따라 나눠 사용합니다.','column_dictionary.csv · full_extract.py · v2_input.py',
             '전체 17컬럼을 빠짐없이 소개합니다. UID와 호스트는 식별과 문맥 연결용이며 정답 label은 입력에서 분리합니다. v1의 범주에는 프로그램/부모 이름도 포함하지만 v2 범주는 채널/제공자/이벤트 번호/수준 4개입니다. 시각은 UTC로 파싱합니다. pid_present와 args_count는 저장 컬럼이며 v2의 9개 수치 특징 목록과는 다릅니다.')
        table(sl,264,['컬럼','뜻','사용 이유','저장 타입'],rows,[280,400,500,220],row_h=45 if idx==11 else 49,size=22)
        takeaway(sl,'식별·연결 정보와 학습할 관측 정보, 정답을 구분합니다.',y=731,size=25)

    sl=b(12,'중복·NULL·시각 오류를 확인했습니다','02 데이터 EDA','전체 캐시 14,640,624행을 확인한 저장 감사 결과입니다.','presentation_eda/summary.json',
         '추출 당시 동일 시간 파일 안에서 이벤트 키가 같은 89,246건을 제거했습니다. 현재 남은 캐시의 전체 UID를 비교한 추가 중복은 0건이며 NULL과 시각 파싱 실패도 0건입니다. NULL이 없다는 것은 원본에서 필드가 모두 수집됐다는 뜻이 아닙니다. 누락 필드는 평탄화하면서 빈 문자열이 되므로 다음 장에서 따로 봅니다.')
    for x,value,title,body in [(100,'89,246','추출 당시 중복 제거','이벤트 식별 키 기준'),(590,'0','현재 UID 추가 중복','전체 14,640,624개 비교'),(1080,'0','NULL · 시각 파싱 오류','저장 NULL과 시각을 점검')]:stat(sl,x,290,420,value,title,body,size=62)
    T(sl,100,618,1400,65,'UID 기준: 호스트 + 채널 + 제공자 + RecordID + 시각 + 이벤트 ID',24,'muted')
    takeaway(sl,'같은 명령이라도 다른 시각의 이벤트는 문맥이므로 지우지 않았습니다.',size=24)

    sl=b(13,'NULL 0건 ≠ 빈 관측 0건','02 데이터 EDA','NULL·빈 문자열·공백만 있는 문자열을 구분했습니다. 숫자 0은 결측이 아닙니다.','column_quality.csv · event_distribution.csv',
         '현재 캐시는 명령줄이 99.36%, 부모 명령줄과 부모 식별자가 99.51% 비어 있습니다. 많은 로그가 프로세스 생성 이벤트가 아니라 DLL 로드·파일 생성 등 다른 종류이기 때문입니다. 같은 데이터라도 모든 행에서 모든 필드가 관측되지는 않습니다. 없는 명령을 복원하거나 배경 정답으로 바꾸지 않습니다. message는 모든 행에 남아 있습니다.')
    rows=[('command','명령줄'),('parent_command','부모 명령'),('parent_entity','부모 식별자'),('process_name','프로그램 이름'),('message','원문 메시지')]
    for i,(col,label) in enumerate(rows):
        y=276+i*73;rate=float(c['q'].loc[col,'missing_rate'])*100
        T(sl,100,y,240,36,label,25,'ink',True);R(sl,360,y+4,900,30,'soft')
        if rate:R(sl,360,y+4,900*rate/100,30,'amber')
        T(sl,1290,y,200,40,f'{rate:.2f}% 빈값',24,'amber' if rate else 'teal',True)
    takeaway(sl,'부족한 관측은 표시하고 보존합니다. 빈 명령줄을 ‘정상’으로 간주하지 않습니다.',size=24)

    sl=b(14,'라벨은 세 종류, 정답 학습은 두 종류','02 데이터 EDA','제공된 Class 1과 Class 1+2 목록을 이벤트 키로 연결했습니다.','presentation_eda/summary.json · full_extract.label_sets',
         'Class 0은 공격 목록에 없는 배경 기록이며 전부 수작업 정상 확인된 것은 아닙니다. Class 1은 악성 행동과 명확히 연결된 제공 정답입니다. Class 2는 공격 결과나 수행 방식에 따른 수반 기록입니다. 정답 학습은 0과 1만 하며 Class 2는 앞선 행동 문맥으로만 남깁니다. 이 숫자를 모델 입력으로 주지는 않습니다. 이진 기준 배경:공격은 약 1529 대 1이며 전체 이벤트 중 Class 1은 0.0653%입니다.')
    for x,label,value,body,col in [(100,'Class 0','14,630,031','배경 기록\n정답 0으로 학습','muted'),(590,'Class 1','9,566','직접 공격 표시\n정답 1로 학습','teal'),(1080,'Class 2','1,027','공격 수반 기록\n이전 문맥으로만 보존','amber')]:
        T(sl,x,280,420,44,label,30,col,True);T(sl,x,351,420,78,value,55,col,True);T(sl,x,454,420,96,body,28,'ink')
    T(sl,100,618,1400,59,'전체의 Class 1은 0.0653%  ·  약 1,530건 중 1건',36,'teal',True)
    takeaway(sl,'모두 배경으로 예측해도 정확도는 높습니다. 탐지율·오탐을 함께 봐야 합니다.',size=24)

    sl=b(15,'분포를 보면 데이터의 편중이 보입니다','02 데이터 EDA','호스트·시간과 이벤트 종류를 함께 점검했습니다.','daily_counts.csv · host_label_counts.csv · event_distribution.csv',
         '왼쪽은 전체 관측을 날짜와 호스트로 집계한 그래프입니다. 오른쪽은 전체 이벤트 종류의 상위 분포입니다. 같은 호스트와 캠페인에서 파일/DLL 관련 로그가 많이 발생해 전체 행 수가 공격 다양성을 뜻하지 않습니다. 제공 공격 Class 1도 파일 생성과 이미지 로드에 편중되어 있다는 이전 감사 결과를 한계로 유지합니다.')
    daily=c['daily'].groupby(['date','host'])['rows'].sum().unstack(fill_value=0)
    cd=CategoryChartData();cd.categories=[str(x)[5:] for x in daily.index]
    for name,label in [('client1.breach.local','Host A'),('client2.breach.local','Host B')]:cd.add_series(label,(daily[name]/10000).tolist())
    chart=sl.shapes.add_chart(XL_CHART_TYPE.LINE,U(90),U(302),U(785),U(340),cd).chart
    chart_style(chart);chart.has_legend=False
    cat_axis=chart._chartSpace.find('.//{http://schemas.openxmlformats.org/drawingml/2006/chart}catAx')
    tick_skip=OxmlElement('c:tickLblSkip');tick_skip.set('val','3');cat_axis.append(tick_skip)
    T(sl,100,260,760,40,'일자별 이벤트 수 (만 건)',25,'teal',True)
    L(sl,585,278,620,278,'teal',3);T(sl,633,262,110,32,'Host A',18,'teal',True)
    L(sl,748,278,783,278,'blue',3);T(sl,796,262,110,32,'Host B',18,'blue',True)
    names={'7':'이미지 로드','11':'파일 생성','26':'파일 삭제','10':'프로세스 접근'}
    top=c['events'].head(4)
    for i,row in enumerate(top.itertuples()):
        y=282+i*85;v=int(row.rows)
        T(sl,960,y,520,35,f'ID {row.event_code} · '+names.get(str(row.event_code),str(row.event_code)),23,'ink',True)
        R(sl,960,y+42,410,20,'soft');R(sl,960,y+42,410*v/int(top.rows.max()),20,'teal')
        T(sl,1380,y+29,130,44,f'{v/10000:.0f}만',23,'teal',True)
    takeaway(sl,'행 수가 많아도 특정 호스트·행동 유형에 편중되면 새 환경에서 어려워집니다.',size=24)

    sl=b(16,'공통 전처리: 원본에서 학습 사례까지','03 전처리','DEDALE 전체를 읽고, 식별·정답·관측 문맥을 순서대로 정리했습니다.','full_extract.py · full_prepare.py · full_features.py',
         '원본은 시간 단위 스트리밍으로 읽어 두 호스트를 선별하고, UID 중복을 제거한 뒤 제공 정답을 연결했습니다. 17컬럼 Parquet 캐시를 만들고 UTC 시간으로 train/tune/calibration/test를 분리했습니다. 정규화와 특징 통계는 학습에서만 구합니다. 미래 기록이나 다른 호스트의 이력을 현재의 과거 문맥으로 쓰지 않습니다.')
    steps=[('원본 읽기','672시간 스트리밍'),('대상·중복 확인','두 호스트 · UID'),('정답 연결','Class 1 / Class 1+2'),('시간순 분할','학습 / 선택 / 보정 / 평가')]
    for i,(title,body) in enumerate(steps):
        x=100+i*360;icon(sl,['log','eye','data','clock'][i],x,282,63)
        T(sl,x,378,320,50,title,31,'teal',True);T(sl,x,451,320,73,body,25,'ink')
        if i<3:L(sl,x+285,323,x+345,323,'teal',2,True)
    T(sl,100,600,1400,55,'그 다음: 텍스트 정규화 → 특징 벡터 → 같은 호스트의 과거·부모 연결',29,'ink',True)
    takeaway(sl,'정답 label은 모델 입력과 분리하고, Class 2는 문맥으로만 남깁니다.',size=25)

    sl=b(17,'시간순으로 학습·선택·보정·평가를 분리','03 전처리','V1과 새 V2가 같은 DEDALE 시간 분할과 같은 이진 대상 행을 사용합니다.','work/full/prepared_manifest.json · v2_dedale_only/dataset_audit.json',
         '학습은 1월 9일 이전 9,016,736행, 모델 선택은 1월 9일 647,334행, 임계값 보정은 1월 10일 645,789행, 테스트는 1월 11일 이후 4,329,738행입니다. 이진 기준 숫자이며 별도 Class 2 문맥 행은 제외한 수입니다. 테스트 라벨은 epoch 선택이나 경보 임계값 보정에 사용하지 않습니다. 두 호스트의 같은 캠페인 기반 내부 테스트이므로 새로운 외부 환경과 구분합니다.')
    parts=[('학습','1/9 이전','9,016,736','모델·전처리 통계'),('모델 선택','1/9','647,334','최적 epoch 선택'),('임계값 보정','1/10','645,789','배경으로 경보 기준'),('테스트','1/11 이후','4,329,738','최종 성능 확인')]
    for i,(title,date,n,body) in enumerate(parts):
        x=100+i*360;R(sl,x,305,325,16,'teal' if i==0 else 'blue' if i==3 else 'soft')
        T(sl,x,352,325,46,title,32,'teal',True);T(sl,x,417,325,40,date,25,'muted')
        T(sl,x,486,325,60,n,37,'ink',True);T(sl,x,571,325,70,body,24,'muted')
    takeaway(sl,'IDF·범주·표준화는 학습에서만 계산하고, 경보 기준은 보정 구간에서만 정합니다.',size=24)

    sl=b(18,'V1 텍스트 전처리: 변동값은 줄이고 행동은 남기기','03 전처리','현재 명령+메시지와 부모 텍스트를 나눠 정규화합니다.','full_prepare.normalize_full_text · full_features.hashed_tfidf',
         '현재 텍스트는 명령 앞 1800자와 메시지 앞 2200자를 합쳐 정규화했습니다. 부모 이름/명령은 별도 경로로 처리합니다. 소문자·공백을 정리하고 GUID·시각·IP·계정 경로·긴 해시·긴 숫자 등 변동값을 치환합니다. 앞에 보이는 명령은 설명용 무해한 예시입니다. 원문 캐시는 이미 6000자 제한으로 저장되었으므로 원본에서 잘린 내용은 복구할 수 없습니다.')
    pill(sl,100,277,290,'변환 전 · 설명용 예시')
    T(sl,100,340,1400,70,r'C:\Users\demo\check.exe -mode read',37,'ink',True)
    L(sl,780,430,780,485,'teal',3,True)
    pill(sl,100,498,290,'정규화 이후')
    T(sl,100,559,1400,70,r'c:\users\account\check.exe -mode read',37,'teal',True)
    takeaway(sl,'계정명 같은 환경 단서는 줄이고, 실행 파일·옵션·경로의 행동 단서는 유지합니다.',size=24)

    sl=b(19,'V1: 로그 문자열을 숫자 특징으로 표현','04 NLP 모델','발표의 V1은 텍스트·과거·부모를 쓰는 단일 NLP 모델입니다.','full_features.py · models/deep_full_seed42.json',
         '여기부터 V1은 deep_full 단일 NLP 모델입니다. 해시 TF-IDF는 65,536개 차원에서 학습 문서 빈도를 반영하고, 고정 시드의 랜덤 투영으로 텍스트를 64차원으로 줄입니다. 범주 6개(채널/제공자/이벤트ID/수준/현재이름/부모이름)와 숫자 2개(인자수/프로세스ID관측)를 함께 사용한 최종 이벤트 벡터는 405차원입니다. 단어 중요도 기반 표현이며 문장 의미를 사전학습한 언어모델은 아닙니다.')
    lane(sl,100,290,390,'로그 텍스트','명령·원문 메시지\n부모 텍스트는 별도 경로')
    lane(sl,610,290,390,'TF-IDF → 64차원','출현 단어의 중요도\n해시 표현 + 랜덤 투영')
    lane(sl,1120,290,380,'이벤트 405차원','텍스트 64\n범주·숫자 특징 341')
    L(sl,510,395,575,395,'teal',2,True);L(sl,1020,395,1085,395,'teal',2,True)
    T(sl,100,624,1400,52,'문자열의 단어·옵션 패턴을 수치화해, 실행 행동을 비교할 수 있게 만듭니다.',28,'teal',True)
    takeaway(sl,'범주 정보는 이벤트 종류를, NLP 특징은 명령·메시지의 표현을 제공합니다.',size=25)

    sl=b(20,'V1: 현재·과거·부모를 합쳐 점수 하나 계산','04 NLP 모델','같은 호스트·같은 분할의 이전 10분, 최대 5개 이벤트를 연결합니다.','FullContextNet · full_features.py',
         '현재 405차원은 공유 인코더로 32차원, 과거 5개는 같은 인코더 뒤 GRU로 16차원, 부모는 32차원으로 표현합니다. 부모/과거 관측 여부 2개와 합친 82차원을 분류기에 넣어 현재 이벤트 점수 하나를 계산합니다. 부모 로그가 없으면 부모 텍스트 힌트를 쓸 수 있습니다. 현재와 같은 시각의 기록은 과거로 쓰지 않으며, Class 2도 조건에 맞는 이전 관측이면 참고할 수 있지만 그 행의 정답 손실을 계산하지는 않습니다.')
    for y,title,detail,out in [(278,'현재 로그','텍스트 + 구조화 정보','인코더 32'),(408,'과거 로그','이전 최대 5개 + 시간 간격','GRU 16'),(538,'부모 로그','실행 주체 · 부모 텍스트 힌트','인코더 32')]:
        T(sl,100,y,260,45,title,30,'teal',True);T(sl,100,y+49,520,56,detail,24,'muted')
        L(sl,590,y+35,690,y+35,'teal',2,True);T(sl,725,y+12,240,50,out,31,'ink',True)
        L(sl,1000,y+35,1100,y+35,'line',1.5)
    L(sl,1100,313,1100,573,'teal',2);L(sl,1100,443,1170,443,'teal',2,True)
    T(sl,1200,350,300,55,'현재 이벤트 점수',32,'teal',True);T(sl,1200,442,290,85,'82차원 결합\n→ 분류기 → 점수 1개',26,'ink')
    takeaway(sl,'학습: 원본 전수 × 3 epoch · 공격 16개/배치 재노출 · tune AP로 모델 선택',size=25)

    sl=b(21,'V1 결과: 내부에서는 높게 탐지했습니다','04 NLP 모델','같은 DEDALE 테스트 4,329,738행 · 공격 표시 703개 · 단일 NLP 모델','operational_comparison.csv / deep_full',
         '보정 예산 1%에서는 공격 703개를 모두 잡지만 FP가 60,154개입니다. 사전에 정한 엄격한 보정 예산 0.01%에서는 TP 701, FN 2, FP 5,905로 재현율 99.72%, 정밀도 10.61%, 실제 FPR 0.1364%입니다. 높은 재현율만 보고 완성된 보안 시스템이라고 말할 수 없습니다. 서로 다른 보정 예산 간 변화이며 동일 실제 오탐률 개선으로 설명하지 않습니다.')
    table(sl,283,['보정 예산','탐지 / 공격 표시','놓친 이벤트','배경 오탐','정밀도'],[
        ['1%','703 / 703','0','60,154','1.16%'],['0.01% · 기준','701 / 703','2','5,905','10.61%']],[270,330,230,290,280],row_h=100,size=28)
    stat(sl,100,600,560,'99.72%','기준 설정의 탐지율',size=56)
    T(sl,820,614,680,75,'실제 FPR 0.1364%\n보정 예산 0.01%와는 다릅니다.',28,'muted')

    sl=b(22,'V1 외부 테스트: 같은 패턴이 통하지 않았습니다','04 NLP 모델','Cerberus 원본 81,568개 전수 추론 · 유일 정답 64,538개 평가','v2_dedale_only/external/external_metrics.csv / v1_nlp_single',
         'v1 단일 NLP 모델을 고정 가중치/고정 임계값으로 외부에 적용했습니다. 공격 정답 16,547개 중 2,283개를 잡고 14,264개를 놓쳤습니다. 배경 47,991개 중 3,407개에 경보하여 실제 FPR 7.10%입니다. 제공자 라벨을 썼으며 정답이 모호하게 연결된 CSV 6,479개는 평가에서 제외했습니다. 이 자료는 이미 관찰한 알려진 벤치마크이며 새 블라인드 테스트가 아닙니다. 내부와 외부 모집단이 다르므로 수치 하락을 같은 시험의 전후 변화로 해석하지 않습니다.')
    stat(sl,100,283,650,'13.80%','외부 공격 탐지율','2,283 / 16,547개')
    stat(sl,900,283,600,'7.10%','실제 외부 오탐률','3,407 / 47,991개',color='amber')
    T(sl,100,602,1400,66,'학습 공격 편중 · 처음 보는 실행 표현 · 부족한 부모 문맥 · 입력 형식 차이',29,'ink',True)
    takeaway(sl,'내부 성능만으로 새 컴퓨터·새 공격 환경의 탐지를 보장할 수 없습니다.',size=25)

    sl=b(23,'V2 추가 전처리 ① 관측 필드를 공통 형식으로','04 NLP 모델','원문 전체를 한 문자열로 쓰던 방식에서, 의미 있는 필드를 다시 분리했습니다.','v2_input.canonical_event · byte_tokens',
         'v2는 기존 raw 캐시와 실시간 XML을 같은 관측 계약으로 변환합니다. 명령줄, PowerShell 스크립트, 이미지/대상 경로/레지스트리 등 허용한 세부 필드를 추출합니다. 출처마다 다르게 재조합한 문자열을 그대로 넣는 차이를 줄이려는 설계입니다. UID/호스트/정답/계정/규칙·MITRE 주석을 학습 텍스트에 넣지 않습니다. 이미 수집되지 않았거나 캐시에서 잘린 원문을 복구하지는 못합니다.')
    lane(sl,100,282,580,'V1','현재 command + message\n정규화한 문자열 → TF-IDF','blue')
    lane(sl,870,282,630,'V2','명령 / 스크립트 / 세부 관측\n공통 필드 → 정규화 → 바이트 표현')
    L(sl,720,407,820,407,'teal',3,True)
    for x,num,title,body in [(100,1,'관측 필드만','명령 · 스크립트 · 실행 경로'),(600,2,'변동값 치환','GUID · 시각 · IP · 사용자 경로'),(1100,3,'누락 표시','존재 여부·길이·잘림을 별도 입력')]:step(sl,x,572,400,num,title,body)

    sl=b(24,'V2 추가 전처리 ② 입력 길이와 누락을 명시','04 NLP 모델','단어 사전 대신 UTF-8 바이트 값으로 변환하고, 명령의 앞·뒤를 함께 보존합니다.','v2_input.byte_tokens · numeric · categorical_ids',
         '입력 512바이트는 명령 160, 스크립트 224, 추가 관측 128로 나눕니다. 각 구간이 길면 앞부분 약 2/3와 뒤 1/3을 보존하고 짧으면 0으로 채웁니다. 범주 4개는 채널/제공자/이벤트ID/수준이며 각각 해시 버킷으로 인덱스화합니다. 9개 수치는 명령/스크립트/이미지/부모/추가정보/프로세스ID 존재 6개, 명령/스크립트 길이 2개, 기존 메시지 잘림 1개입니다. 실제 관측이 없는 필드를 정상으로 채우지 않습니다.')
    widths=[437.5,612.5,350];x=100
    for w,title,n,color in zip(widths,['명령줄','스크립트','추가 관측'],[160,224,128],['teal','blue','muted']):
        R(sl,x,296,w-8,112,'soft');T(sl,x+18,312,w-44,37,title,28,color,True);T(sl,x+18,361,w-44,39,f'{n} bytes',30,color,True);x+=w
    T(sl,100,455,1400,55,'합계 512바이트  +  범주 4개  +  관측 수치 9개',37,'teal',True)
    T(sl,100,550,650,104,'긴 텍스트: 앞·뒤 보존\n새 프로그램명: 바이트로 표현',27,'ink')
    T(sl,870,550,630,104,'없는 문맥: 존재 여부 표시\n원문 잘림: 한계 신호로 보존',27,'ink')
    takeaway(sl,'V2도 전처리만으로 수집되지 않은 명령이나 스크립트를 만들어내지는 못합니다.',size=24)

    sl=b(25,'V2 NLP: 문자열 패턴과 관계를 학습','04 NLP 모델','학습 가능한 바이트 임베딩·CNN·Transformer로 텍스트를 표현합니다.','v2_model.ByteAttentionEncoder · LogGuardV2',
         '바이트 0~255를 32차원으로 임베딩합니다. CNN은 커널 7, stride 4로 근접 문자열 패턴을 처리해 96채널의 128개 위치를 만듭니다. CLS와 위치 표현을 더한 길이 129를 1층 4-head Transformer에서 처리하고 CLS 96차원 텍스트 표현을 얻습니다. 사전학습 BERT/GPT를 쓴 모델은 아니며 DEDALE 데이터로 이 작은 인코더를 학습했습니다. 범주 임베딩 32와 수치 9를 더해 137에서 이벤트 표현 96차원으로 변환합니다.')
    blocks=[('512바이트','관측 텍스트'),('임베딩','각 바이트 → 32차원'),('CNN','근접 문자열 패턴'),('Transformer','위치 간 관계 반영')]
    for i,(title,desc) in enumerate(blocks):
        x=100+i*365
        if i<3:icon(sl,['log','data','chip'][i],x,285,60)
        else:
            points=[(x+8,298),(x+60,293),(x+13,337),(x+62,338)]
            for a1 in range(4):
                for a2 in range(a1+1,4):L(sl,*points[a1],*points[a2],'line',1.3)
            for xx,yy in points:R(sl,xx-5,yy-5,10,10,'teal',kind=S.OVAL)
        T(sl,x,384,315,48,title,33,'teal',True);T(sl,x,451,315,70,desc,25,'ink')
        if i<3:L(sl,x+275,322,x+335,322,'teal',2,True)
    T(sl,100,607,1400,60,'텍스트 96 + 범주 임베딩 32 + 수치 9 → 이벤트 표현 96차원',33,'ink',True)
    takeaway(sl,'기존 단어 중요도 표현을, 학습 가능한 문자열 인코더로 바꿨습니다.',size=26)

    sl=b(26,'V2 문맥: 현재 점수에 과거 상황을 반영','04 NLP 모델','현재 이벤트는 기본 점수를 내고, 관측 가능한 과거·부모가 점수를 조정합니다.','v2_model.LogGuardV2.forward',
         '과거 이벤트 96차원에 시간 간격 1개를 더해 GRU 32차원을 만들고 다시 96차원으로 투영합니다. 현재/과거/부모 표현과 관측 상태 2개로 문맥 보정값을 만듭니다. gate는 현재 표현과 관측 상태를 보고 반영 강도를 정합니다. 과거와 부모가 모두 없으면 gate가 0이 되어 현재 점수를 사용합니다. 문맥이 항상 위험을 올리는 것은 아니며 보정값에 따라 낮출 수도 있습니다. 최종 점수는 감염 확률이 아닙니다.')
    for y,title,body in [(281,'현재 이벤트','명령·스크립트·관측 표현'),(412,'과거 + 부모','이전 최대 5개 · 부모 관계'),(543,'문맥 관측 상태','존재 여부에 따라 반영 강도 조정')]:
        T(sl,100,y,490,45,title,30,'teal',True);T(sl,100,y+54,490,60,body,24,'muted')
    L(sl,620,335,760,335,'teal',2,True);L(sl,620,466,760,466,'teal',2,True)
    T(sl,800,302,700,67,'최종 점수',45,'teal',True)
    T(sl,800,414,700,97,'현재 점수\n+ 반영 계수 × 문맥 보정값',33,'ink',True)
    T(sl,800,584,700,64,'문맥이 없으면 현재 점수로 판단',27,'muted')
    takeaway(sl,'정보가 부족한 로그도 처리하되, 없는 부모·과거를 만들어 넣지는 않습니다.',size=25)

    sl=b(27,'V2 학습: 데이터는 같게, 학습 방식은 구분','04 NLP 모델','이번 비교의 두 모델은 DEDALE만 사용했습니다. RulePilot 학습은 제외했습니다.','v2_dedale_only/training_protocol.json · models/nlp_context_audit.json',
         'v2는 사용자 실행으로 9,016,736개 원본 이진 학습 행을 3 epoch 학습했습니다. 모델 선택은 DEDALE tune AP로, 행위군별 임계값은 DEDALE calibration 배경으로만 정합니다. 학습 중 프로그램 이름을 일부 마스킹하고 과거와 부모 문맥 일부를 가립니다. v1의 공격 16개 재노출과 달리 v2는 행을 재표집하지 않고 학습 행위군/클래스 가중치를 씁니다. 이 때문에 데이터 범위는 같아도 구조만 하나 바꾼 순수 비교가 아니며 전체 방식 비교로 설명합니다.')
    for i,(title,body) in enumerate([('학습 데이터 동일','9,016,736행 × 3 epoch\n같은 UTC 분할·같은 정답'),('과도한 의존 완화','프로그램 이름 일부 마스킹\n과거·부모 문맥 일부 가림'),('학습 행 유지','원본 이진 행 전수 사용\n행위군·클래스 손실 가중치')]):
        lane(sl,100+i*490,290,420,title,body,'teal' if i!=1 else 'blue')
    T(sl,100,613,1400,60,'모델 선택 → tune만 사용    /    경보 기준 → calibration 배경만 사용',29,'ink',True)
    takeaway(sl,'전처리·표현·학습 방식도 달라졌으므로, Transformer 하나만의 효과로 단정하지 않습니다.',size=23)

    sl=b(28,'내부 비교: V2는 오탐을 줄이고 탐지를 일부 잃음','04 NLP 모델','같은 DEDALE 테스트 · 공격 703개 · 같은 보정 예산 0.01% · NLP 모델끼리','operational_comparison.csv / deep_full · v2_dedale_only/metrics.csv',
         'v1 단일 NLP는 TP 701, FP 5905, FN 2입니다. 새 v2는 TP 641, FP 280, FN 62입니다. 탐지율은 99.72%에서 91.18%로 낮아지고, 오탐 수는 감소했습니다. 같은 실제 FPR로 맞춘 비교는 아니며 오탐 감소와 탐지 손실을 함께 공개합니다. 구조가 복잡해져 내부 성능이 무조건 좋아졌다고 말할 수 없습니다.')
    table(sl,279,['NLP 모델','탐지율','TP / 703','FN','FP','실제 FPR'],[
        ['V1','99.72%','701','2','5,905','0.1364%'],['V2 · DEDALE','91.18%','641','62','280','0.00647%']],[310,230,230,170,220,240],row_h=99,size=29)
    T(sl,100,603,1400,72,'오탐 수 5,625개 감소    /    탐지 수는 순감 60개',36,'teal',True)
    takeaway(sl,'V2가 모든 지표를 개선한 결과는 아닙니다. 내부에서는 탐지율이 낮아졌습니다.',size=25)

    sl=b(29,'외부 비교: 더 많이 탐지했지만 오탐도 증가','04 NLP 모델','Cerberus 동일 정답 64,538개 · 공격 16,547개 · 배경 47,991개 · 보정 예산 0.01%','external/external_metrics.csv / v1_nlp_single · v2_dedale_only',
         '발표에서 비교하는 v1 단일 NLP는 TP 2283, FP 3407, 탐지율 13.80%, 실제 FPR 7.10%, 정밀도 40.12%입니다. 새 DEDALE 전용 v2는 TP 4983, FP 5755, 탐지율 30.11%, 실제 FPR 11.99%, 정밀도 46.41%입니다. v2의 공격 탐지율과 정밀도는 높지만 배경 오탐 수와 비율도 높습니다. 단일 NLP 기준을 끝까지 사용합니다. 외부 정답으로 학습하거나 임계값을 다시 맞추지 않았습니다.')
    T(sl,100,266,600,40,'공격 탐지율',29,'teal',True)
    compare_bars(sl,100,328,470,[13.7971,30.1142],['V1 NLP','V2 DEDALE'],40,gap=110)
    T(sl,900,266,600,40,'실제 배경 오탐률',29,'amber',True)
    compare_bars(sl,900,328,405,[7.09925,11.99183],['V1 NLP · FP 3,407','V2 · FP 5,755'],16,'amber',gap=110)
    T(sl,100,607,1400,55,f"새로 탐지 {count(c['paired_nlp']['extra_TP'])}개 · 기존 탐지 상실 {count(c['paired_nlp']['lost_TP'])}개",28,'ink',True)
    takeaway(sl,'TP 2,283 → 4,983  ·  FP 3,407 → 5,755  /  더 탐지하는 만큼 경보 부담도 늘었습니다.',size=23)

    sl=b(30,'오탐을 같은 수준으로 제한하면?','04 NLP 모델','동일한 오탐 상한에서 비교한 사후 순위 평가입니다. 운영 임계값에는 적용하지 않았습니다.','external/retrospective_roc.csv / default_policy_margin',
         '고정된 기본 정책의 점수, 즉 원점수에서 기본 임계값을 뺀 값을 기준으로 외부 정답의 사후 ROC를 계산했습니다. 허용 FP 상한 4개에서는 v1 TP 22/FP 4, v2 TP 20/FP 4입니다. 상한 47개에서는 v1 TP 90/FP 47, v2 TP 147/FP 45이며, 상한 479개에서는 v1 TP 428/FP 478, v2 TP 769/FP 479입니다. 동점으로 실제 FP가 상한보다 적을 수 있으므로 정확히 같은 FP 수라고 말하지 않습니다. 엄격한 조건에서 v1이 앞서는 부정적 결과도 공개합니다. 어떤 경우에도 테스트 라벨로 배포 임계값을 다시 정한 것이 아닙니다.')
    table(sl,281,['같은 FP 상한','V1 탐지 / 실제 FP','V2 탐지 / 실제 FP','해석'],[
        ['4개','22 / 4','20 / 4','V1이 약간 높음'],['47개','90 / 47','147 / 45','V2 탐지가 많음'],['479개','428 / 478','769 / 479','V2 탐지가 많음']],[270,390,390,350],row_h=92,size=27)
    takeaway(sl,'오탐 조건에 따라 순위가 바뀝니다. “V2가 항상 우수하다”는 결론은 아닙니다.',size=25)

    sl=b(31,'실시간 시스템 시연: 수집 → 경보 → 근거','05 시연','CMD 감시 화면에서 새 이벤트·경보·채널 상태를 확인합니다.','monitor_console.py · run_monitor.ps1 · realtime/completion.json',
         '실제 시연은 LogGuard_AI_실시간감시.cmd를 실행해 감시 채널 상태를 먼저 확인하고 R로 공개 기록 재생, A로 경보, Enter로 상세를 열어 진행합니다. 이 PPT의 화면은 설명용 표시 예시이며 실제 침해 사건 화면이나 추가 성능 평가가 아닙니다. 현재 앱은 기존 검증 v2 가중치로 작동합니다. 이번 DEDALE 전용 실험 가중치가 자동 적용된 것은 아니라는 점을 명확히 말합니다. 감사 정책 변경·명령 실행·차단은 하지 않습니다.')
    R(sl,100,275,935,404,'dark')
    T(sl,127,294,880,38,'LOGGUARD AI  /  CMD MONITOR',27,'cyan',True)
    T(sl,127,348,880,40,'PUBLIC REPLAY · 공개 기록 재생 예시',22,'dark_muted')
    L(sl,127,402,1007,402,'muted',1)
    for y,text,col in [(424,'[관측] 프로그램 실행 기록','white'),(474,'[추가 확인] 경보 기준을 넘은 이벤트','cyan'),(524,'[Enter] 프로그램 · 경로 · 근거 보기','white'),(589,'[R] 공개 재생   [A] 경보   [L] 실시간','dark_muted')]:T(sl,127,y,880,40,text,25,col)
    for i,(title,body) in enumerate([('① 채널 상태','읽기 가능·권한·미설치 구분'),('② 공개 재생','실제 공격 실행 없이 화면 시연'),('③ 경보 상세','경로·관측 행동·시각 확인')]):
        y=279+i*133;T(sl,1100,y,400,43,title,30,'teal',True);T(sl,1100,y+59,400,63,body,24,'muted')
    takeaway(sl,'시연 앱은 기존 검증 가중치 사용 · 이번 DEDALE 전용 가중치는 자동 적용하지 않음',size=22)

    sl=b(32,'경보에는 사용자가 확인할 근거를 담습니다','05 시연','“위험” 한마디 대신, 로그에서 관측한 사실을 함께 보여줍니다.','monitor_explain.py · monitor_console.Terminal.detail_lines',
         '시연에서 Enter를 눌러 상세의 시각/채널/이벤트ID, 프로그램 경로, 관측 명령, 과거/부모 관계를 순서대로 확인합니다. 그림의 경로는 설명용입니다. 전체 경로가 수집되지 않으면 미기록으로 표시하고 추측하지 않습니다. 경로 자체가 파일의 악성을 입증하는 것은 아닙니다. 사용자는 의심 상황을 확인한 뒤 담당자 문의, 안전한 기기에서 계정 점검 등 후속 대응을 판단할 수 있습니다. 자동 삭제·차단 기능은 제공하지 않습니다.')
    for x,y,num,title,body in [(100,281,1,'무엇이 실행됐나','프로그램 · 시각 · 이벤트 종류'),(870,281,2,'어디에 있나','로그에 기록된 전체 경로'),(100,486,3,'무슨 행동인가','명령·스크립트·행동 요약'),(870,486,4,'왜 확인이 필요한가','모델 점수 · 고정 기준 · 과거 관계')]:step(sl,x,y,630,num,title,body)
    takeaway(sl,'경보는 추가 확인 요청입니다. 경로를 보여줘도 감염을 확정하는 표시는 아닙니다.',size=24)

    sl=b(33,'결과 해석: NLP 개선의 성과와 한계를 함께','06 결과 해석','내부와 외부, 탐지와 오탐을 함께 읽어야 합니다.','v2_dedale_only/metrics.csv · external/external_metrics.csv',
         '단일 NLP끼리 비교했을 때 내부에서는 v2가 오탐을 줄이지만 탐지를 일부 잃었고, 외부에서는 탐지율과 정밀도를 높이는 동시에 오탐 수도 늘었습니다. 외부 v2가 여전히 11,564개의 공격 표시 이벤트를 놓치고 실제 FPR이 11.99%이므로 실사용 가능한 최종 탐지 성능을 달성했다고 말할 수 없습니다. 데이터 분할은 같지만 입력·전처리·학습 방식도 달라졌으므로 Transformer만의 효과를 증명한 순수 실험은 아닙니다.')
    lane(sl,100,285,640,'내부 DEDALE','V2: 오탐 감소\n탐지율은 99.72% → 91.18%','blue')
    lane(sl,870,285,630,'외부 Cerberus','V2: 탐지율 13.80% → 30.11%\n실제 FPR 7.10% → 11.99%')
    T(sl,100,603,1400,65,'새 V2도 공격 표시 11,564개를 놓쳤습니다. 배경 오탐 부담도 큽니다.',31,'amber',True)
    takeaway(sl,'“모델을 더 복잡하게 하면 해결된다”보다, 어떤 조건에서 좋아지고 나빠졌는지를 설명합니다.',size=23)

    sl=b(34,'개선방안: 관측·NLP·평가를 함께 보강','06 결과 해석','아래 항목은 다음 개발 단계의 계획이며, 이번에 검증 완료한 기능과 구분합니다.','외부 평가 오류·관측 한계 · 프로젝트 후속 연구 계획',
         '첫째 관측과 데이터 다양성을 개선합니다. 프로세스 생성/PowerShell 공격과 다양한 정상 관리 명령을 늘리고, 호스트·도구 단위로 분리한 독립 평가를 설계합니다. 둘째 명령/스크립트 특화 사전학습 표현을 검토하고 동일 데이터·학습 조건에서 표현만 바꾸는 비교를 합니다. 셋째 충분한 정상 보정 구간과 실제 경보 운영 기록으로 오탐 예산을 관리합니다. 테스트 라벨을 보고 임계값을 맞추는 것은 개선으로 포장하지 않습니다. 모델 입력과 학습을 바꾸려면 새 사용자 학습이 필요하며 이번 PPT 작업에서 학습하거나 앱 모델을 교체하지 않았습니다. 마지막 문장은 프로젝트 목표로 마무리합니다.')
    for i,(title,body,kind) in enumerate([('관측·데이터','다양한 정상·공격 로그\n명령·스크립트·부모 관측 보강','log'),('NLP 표현','명령·스크립트 특화 표현 검토\n표현만 바꾼 조건 통제 비교','chip'),('평가·운영','새 호스트·도구의 독립 평가\n실제 오탐 예산·경보 부담 관리','chart')]):
        x=100+i*490;icon(sl,kind,x,281,70);T(sl,x,382,420,49,title,34,'teal',True);T(sl,x,461,420,110,body,26,'ink')
    takeaway(sl,'목표: 사용자가 몰랐던 침해 징후를 발견하고, 근거를 보고 대응할 수 있도록 지원',size=25)

    assert len(prs.slides)==TOTAL
    draft=WORK/'nlp_draft.pptx';prs.save(str(draft))
    with zipfile.ZipFile(SOURCE) as z:
        protected=sorted(dependencies(z,[f'ppt/slides/slide{i}.xml' for i in range(1,8)]))
        protected_hashes={name:hashlib.sha256(z.read(name)).hexdigest() for name in protected}
    notes=['LogGuard AI · NLP 최종 발표 흐름','1~7장: 사용자 원본 보존 / 발표자 1 · 0:00~4:00',
           '8~18장: 데이터 EDA·전처리 / 발표자 2 · 4:00~10:00',
           '19~27장: V1·한계·V2 모델 / 발표자 3 · 10:00~15:20',
           '28~34장: 비교·시연·결과·개선 / 발표자 4 · 15:20~20:00','']
    for info in SLIDE_INFO:notes += [f"[{info['slide']:02}] {info['title']}",info['notes'],'']
    (OUT/'LogGuard_AI_NLP_발표노트.txt').write_text('\n'.join(notes),encoding='utf-8-sig')
    manifest={'source':str(Path((WORK/'source_path.txt').read_text(encoding='utf-8'))),
        'source_sha256':sha(SOURCE),'slides':TOTAL,'preserved_slides':list(range(1,8)),
        'font':FONT,'source_template_colors':ui.C,'new_slide_info':SLIDE_INFO,
        'protected_parts':protected_hashes,'comparison_models':['v1_nlp_single / deep_full','v2_dedale_only / nlp_context'],
        'paired_external_nlp':c['paired_nlp'],'models_or_policies_changed':False,
        'new_training':False,'new_inference':False,'eda_reuses_verified_full_audit':True,
        'draft_sha256':sha(draft),'first_seven_byte_preservation_pending_native_export':True}
    (WORK/'build_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'slides':TOTAL,'draft':str(draft),'protected_parts':len(protected),
                      'paired_external_nlp':c['paired_nlp'],'training':False,'inference':False},ensure_ascii=False))


def finalize():
    manifest=json.loads((WORK/'build_manifest.json').read_text(encoding='utf-8'))
    native=WORK/'embedded_draft.pptx'
    with zipfile.ZipFile(SOURCE) as source,zipfile.ZipFile(native) as generated:
        overrides={name:source.read(name) for name in manifest['protected_parts']}
        missing=set(overrides)-set(generated.namelist())
        if missing:raise ValueError('Native export changed protected dependency names: '+repr(missing))
        with zipfile.ZipFile(FINAL,'w',zipfile.ZIP_DEFLATED) as dest:
            for info in generated.infolist():dest.writestr(info,overrides.get(info.filename,generated.read(info.filename)))
    manifest.update(final_pptx=str(FINAL.relative_to(ROOT)),final_sha256=sha(FINAL),
                    source_slides_and_dependencies_byte_preserved=True)
    (WORK/'build_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Finalized',str(FINAL))


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if '--finalize' in sys.argv:finalize()
    else:build()
