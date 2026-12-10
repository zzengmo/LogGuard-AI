"""Build the 20-minute talk from saved evidence; never train or change app models."""
from copy import deepcopy
import hashlib
import html
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'work/ppt_overview/vendor'))
import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_MARKER_STYLE
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt
import build_overview_ppt as ui
from talk_content import SLIDES, OWNERSHIP

OUT = ROOT / 'output/ppt'
WORK = ROOT / 'work/ppt_talk'
FONT = 'Pretendard'
RAW_TEXT = ui.text


def T(*args, **kwargs):
    kwargs['font'] = FONT
    return RAW_TEXT(*args, **kwargs)


ui.text = T
from build_overview_ppt import shape as R, line as L, icon as I, rgb, U, C, PP_ALIGN


def J(path): return json.loads((ROOT / path).read_text(encoding='utf-8-sig'))
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def card(slide, x, y, w, h, title, body, color='teal', fill='white', size=25):
    R(slide, x, y, w, h, fill, 'line' if fill == 'white' else None, True)
    short=h<=145
    T(slide, x+25, y+(15 if short else 22), w-50, 44, title, 26 if short else 28, color, True)
    if body:T(slide, x+25, y+(62 if short else 82), w-50, h-(66 if short else 98), body, size, 'ink')


def tag(slide, x, y, w, value, color='teal', fill='soft'):
    R(slide, x, y, w, 35, fill, None, True)
    T(slide, x+10, y+5, w-20, 26, value, 18, color, True)


def base(slide, info, appendix=False):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb('bg')
    label = '부록 · 발표 시간 제외' if appendix else info['section']
    T(slide, 100, 34, 1395, 29, label, 18, 'teal', True)
    T(slide, 100, 79, 1400, 61, info['title'], 39, 'ink', True)
    L(slide, 100, 153, 250, 153, 'teal', 3)
    T(slide, 100, 178, 1400, 62, info['subtitle'], 26, 'muted')
    T(slide, 100, 850, 850, 26, 'LogGuard AI  ·  Windows 로그 기반 침해 징후 검토', 16, 'muted')
    right = f"부록 {info['id']-17:02}" if appendix else f"발표자 {info['speaker']}  ·  {info['time']}  ·  {info['id']:02} / 17"
    T(slide, 950, 850, 550, 26, right, 16, 'muted', align=PP_ALIGN.RIGHT)


def source(slide, paths):
    T(slide, 101, 818, 1398, 23, '근거: ' + ' · '.join(paths), 13, 'muted')


def table(slide, x, y, widths, heads, rows, row_h=64, size=23):
    xx=x
    for w, value in zip(widths, heads):
        R(slide, xx, y, w, 49, 'soft')
        T(slide, xx+14, y+12, w-28, 30, value, 20, 'teal', True)
        xx += w
    for i, row in enumerate(rows):
        yy=y+49+i*row_h
        if i % 2 == 0: R(slide, x, yy, sum(widths), row_h, 'white')
        xx=x
        for w, value in zip(widths, row):
            T(slide, xx+14, yy+15, w-28, row_h-20, str(value), size)
            xx += w
        L(slide, x, yy+row_h, x+sum(widths), yy+row_h, 'line', 1)


def cover(slide, info):
    slide.shapes.add_picture(str(ROOT/'work/ppt_overview/image.png'), 0, 0, U(1600), U(900))
    # Preserve the supplied cover's editable light gradient, if available.
    reference=ROOT/'output/ppt/LogGuard_AI_개요_발표자료.pptx'
    old=Presentation(str(reference))
    for item in old.slides[0].shapes:
        if item.name == 'Background brightness':
            slide.shapes._spTree.insert_element_before(deepcopy(item._element), 'p:extLst')
    T(slide, 115, 198, 980, 43, 'WINDOWS LOG  /  NLP & CONTEXT', 23, 'teal', True)
    T(slide, 109, 290, 1100, 135, 'LogGuard AI', 104, 'ink', True)
    T(slide, 115, 451, 1070, 142, '실시간 로그 읽기로 발견하는\nPC 침해 징후', 49, 'ink', True)
    T(slide, 119, 643, 1030, 52, '텍스트와 실행 이력으로 의심 기록을 찾는 보완형 시스템', 26, 'muted')
    L(slide, 119, 742, 340, 742, 'teal', 3)
    T(slide, 119, 768, 1000, 40, '최종 프로젝트 발표  ·  4인 / 20분  ·  2026.12', 23, 'muted')


def contents(slide, info, ctx):
    sections=[('01','프로젝트 개요','인지하지 못한 침해와 로그의 역할'),
              ('02','프로젝트 목표','사용자가 확인할 근거를 제공'),
              ('03','데이터 설명','자료의 역할·라벨·분할'),
              ('04','EDA 및 전처리','분포 점검과 공통 입력 구성'),
              ('05','모델 실행','텍스트·시간·부모 문맥의 결합'),
              ('06','결과 해석·사용 시연','탐지·오탐·실제 화면·한계')]
    for i,(num,title,body) in enumerate(sections):
        y=269+i*82
        T(slide, 104, y, 72, 39, num, 28, 'teal', True)
        T(slide, 190, y, 650, 38, title, 28, 'ink', True)
        T(slide, 192, y+40, 650, 30, body, 21, 'muted')
        if i<5:L(slide,190,y+76,815,y+76,'line',1)
    L(slide,875,274,875,782,'line',2)
    T(slide, 930, 265, 550, 42, '4명 × 5분의 연결된 이야기', 29, 'ink', True)
    for i,(name,parts,q) in enumerate([
        ('발표자 1','01 개요 · 02 목표','왜 필요한가?'),('발표자 2','03 데이터 · 04 전처리','무엇을 어떻게 배우는가?'),
        ('발표자 3','05 모델 실행','어떻게 판단하는가?'),('발표자 4','06 결과 · 시연','얼마나 찾고, 어떻게 쓰는가?')]):
        y=332+i*112
        R(slide,930,y,570,99,'white','line',True)
        T(slide,947,y+14,175,32,name,23,'teal',True)
        T(slide,1120,y+14,355,32,f'{i*5:02}:00–{(i+1)*5:02}:00',22,'muted',align=PP_ALIGN.RIGHT)
        T(slide,947,y+54,530,31,parts+'  /  '+q,20)


def motivation(slide, info, ctx):
    items=[('windows','01 일상적인 사용','게임·브라우저·업무 도구가\n평소처럼 동작할 수 있음'),
           ('eye','02 보이지 않는 실행','사용자가 인지하지 못한\n접근·실행이 발생할 수 있음'),
           ('log','03 기록에서 단서 찾기','실행 명령·프로세스·접근\n이력을 검토할 필요'),
           ('shield','04 인지 후 대응 판단','안전한 다른 기기에서 계정\n보호와 세션·다중인증 점검')]
    for i,(ic,title,body) in enumerate(items):
        x=100+i*358
        R(slide,x,294,326,353,'white','line',True)
        I(slide,ic,x+25,322,75)
        T(slide,x+25,428,280,48,title,27,'teal',True)
        T(slide,x+25,509,280,100,body,24)
        if i<3:L(slide,x+331,470,x+351,470,'teal',2,True)
    R(slide,100,688,1400,100,'soft',None,True)
    T(slide,127,710,1340,64,'해결할 문제: 방대한 기록과 복잡한 실행 문맥 때문에 생기는 사용자의 인지 공백',29,'teal',True)


def incident(slide, info, ctx):
    card(slide,100,273,535,355,'니케 PC 런처 침해 · 2026.11',
         '공개 분석·보도: 런처가 불러오는\n배포 스크립트가 변조된 사례\n\n익숙한 프로그램 사용 중에도\n원격제어 에이전트 유입 가능',size=25)
    R(slide,673,273,827,355,'dark',None,True)
    T(slide,705,299,750,39,'공개 분석이 제시한 앱 로그의 실행 흔적',24,'cyan',True)
    T(slide,705,369,750,45,r'Launcher\intl_service\debug.log',28,'white',True)
    L(slide,705,434,1465,434,'446272',1)
    T(slide,705,469,745,59,'k2f_chan registered',43,'white',True)
    T(slide,707,557,740,39,'관찰한 문자열 → 관련 실행 여부를 조사할 단서',24,'dark_muted')
    card(slide,100,663,1400,122,'사례의 의미와 적용 범위',
         '앱 자체 로그 사례입니다. 우리 모델의 사건 탐지 실험이 아니며, 문자열 하나로 모든 피해를 확정하지 않습니다.',size=22,fill='amber_bg',color='amber')
    for x,w,i in [(100,400,0),(555,420,1),(1030,470,2)]:
        item=T(slide,x,797,w,25,ui.CASE_SOURCES[i]['label'].split(' · ')[0]+' · 출처 열기 ↗',15,'teal')
        item.text_frame.paragraphs[0].runs[0].hyperlink.address=ui.CASE_SOURCES[i]['url']


def goals(slide, info, ctx):
    items=[('log','로그 수집','읽기 전용으로 기록을 수집\n관측 불가·권한 부족 표시','구현'),
           ('chip','의심 기록 선별','저장 모델로 점수를 계산\n원본·점수·기준을 보존','구현'),
           ('browser','근거 확인','대시보드에서 실행 정보와\n관련 프로세스 기록 검토','구현'),
           ('bell','사용자 알림 강화','실행 즉시 자동 감시\nWindows 기본 알림\n경로·위험 설명 강화','추가 목표')]
    for i,(ic,title,body,status) in enumerate(items):
        x=100+i*358
        R(slide,x,284,326,357,'white','line',True)
        I(slide,ic,x+24,310,60)
        tag(slide,x+145,323,155,status,'amber' if i==3 else 'teal','amber_bg' if i==3 else 'soft')
        T(slide,x+24,401,280,47,title,29,'ink',True)
        T(slide,x+24,478,280,125,body,23)
        if i<3:L(slide,x+331,460,x+351,460,'teal',2,True)
    card(slide,100,677,1400,114,'화면에서 확인할 정보',
         '관측 시각 · 프로그램/경로 · 명령·로그 원문 · 경보 근거   /   관측되지 않은 경로는 만들어내지 않습니다.',size=23,fill='soft')
    source(slide,['tools/full_dashboard.py','tools/full_service.py','outputs/final/completion.json'])


def data(slide, info, ctx):
    for i,(title,status,body) in enumerate([
        ('DEDALE','주 학습 자료','라벨 제공 두 호스트\nWindows 이벤트와 제공 정답'),
        ('RulePilot','추가 개발 자료','이전 평가 이후 관찰한 자료\n시나리오 단위로 역할 분리'),
        ('Cerberus Trace','고정 모델의 외부 비교','학습에 사용하지 않은 외부 자료\n현재는 결과를 관찰한 회귀 자료')]):
        y=278+i*155
        R(slide,100,y,670,136,'white','line',True)
        T(slide,122,y+17,320,37,title,28,'teal',True)
        T(slide,122,y+66,520,64,body,22)
        tag(slide,463,y+21,284,status)
    R(slide,809,278,691,445,'dark',None,True)
    T(slide,839,299,625,38,'이벤트 한 건 · 구조 설명용 가상 예시',23,'cyan',True)
    values=['EventID: 1', 'CommandLine: notepad.exe sample.txt',r'ParentImage: ...\explorer.exe',
            'ProcessGuid: <guid>', 'UtcTime: <timestamp>']
    for i,value in enumerate(values): T(slide,840,366+i*55,625,42,value,23,'white')
    T(slide,840,659,625,39,'라벨은 입력 문자열과 분리해 관리',23,'dark_muted')
    T(slide,103,761,1395,43,'라벨: 제공 정답의 이벤트 표시  ·  공격 이벤트 수 ≠ 독립 공격 횟수  ·  class 2는 이진 목표에서 제외',22,'muted')
    source(slide,['outputs/full/dedale_join_audit.json','outputs/v2/data_plan.json','outputs/posttrain/external_data_audit.json'])


def splits(slide, info, ctx):
    names=['train','tune','calibration','test']; colors=['teal','blue','green','muted']
    x=100
    for name,col in zip(names,colors):
        w=1400*int(ctx['split'].loc[name].sum())/ctx['binary_n']
        R(slide,x,275,w-2,34,col);x+=w
    rows=[]
    for i,(name,date,role) in enumerate(zip(names,['1/9 이전','1/9','1/10','1/11 이후'],
                 ['가중치 학습','학습 중 가중치 선택','정상 점수로 경보 기준 설정','고정 모델의 내부 평가'])):
        rows.append([name,date,f"{int(ctx['split'].loc[name].sum()):,}",f"{int(ctx['split'].loc[name,1]):,}",role])
    table(slide,100,344,[200,190,270,190,550],['분할','2025년 · UTC','이진 목표 이벤트','공격 표시','역할'],rows,73,24)
    card(slide,100,725,1400,84,'별도 자료의 역할도 분리합니다',
         '',size=22,fill='soft')
    T(slide,130,775,1340,30,'RulePilot: 8개 학습 / 2개 선택 / 3개 보정 시나리오   ·   표는 class 0·1 합계이며 class 2 제외',21)
    # Source is recorded in notes here to reserve legible space for the split table.


def eda(slide, info, ctx):
    n=ctx['binary_n']; positive=int(ctx['split'][1].sum()); background=int(ctx['split'][0].sum())
    R(slide,100,280,865,434,'white','line',True)
    T(slide,128,305,800,43,'DEDALE 이진 목표의 라벨 분포',28,'ink',True)
    T(slide,130,376,775,63,f'{n:,} 이벤트',48,'teal',True)
    R(slide,130,467,798,43,'soft')
    # The tiny minority is accurate; do not inflate its plotted width.
    R(slide,130,467,798*background/n,43,'teal')
    R(slide,130+798*background/n,467,798*positive/n,43,'amber')
    T(slide,130,537,795,41,f'배경 class 0     {background:,}  ({background/n:.3%})',26,'teal',True)
    T(slide,130,598,795,41,f'공격 class 1          {positive:,}  ({positive/n:.3%})',26,'amber',True)
    for i,(title,body) in enumerate([
        ('클래스 불균형','배경만 예측해도 정확도가 높아짐\n→ 재현율·오탐을 별도로 평가'),
        ('결측과 자료 차이','명령·부모 정보가 없는 로그도 있음\n→ 누락 자체를 공격으로 단정하지 않음')]):
        card(slide,1002,280+i*227,498,207,title,body,size=24)
    T(slide,104,749,1385,47,'점검 결과 → 가중 학습 · 관측 정보 유무 처리 · 다른 환경에서의 외부 검증으로 연결',27,'teal',True)
    source(slide,['outputs/full/dedale_split_counts.csv','outputs/v2/training_weights.json'])


def prep(slide, info, ctx):
    for i,(title,body) in enumerate([
        ('01 공통 관측 추출','Winlogbeat JSON / Windows XML\n명령 · 스크립트 · 실행 이미지 등'),
        ('02 정규화·일부 마스킹','소문자·공백 정리 / GUID·IP 등 대체\n예: 사용자 경로 일부 → <user>'),
        ('03 모델 입력 분리','텍스트 + 이벤트 범주 + 관측 수치\n관계 연결용 식별자는 별도 관리')]):
        x=100+i*477
        card(slide,x,274,446,183,title,body,size=22)
        if i<2:L(slide,x+450,365,x+472,365,'teal',2,True)
    T(slide,100,497,1390,45,'NLP 텍스트의 저장 단위: 총 512 UTF-8 바이트',29,'ink',True)
    x=100
    for title,count,color in [('명령',160,'teal'),('스크립트',224,'blue'),('기타 관측',128,'green')]:
        w=1400*count/512
        R(slide,x,565,w-3,111,color)
        T(slide,x+22,580,w-44,40,title,28,'white',True)
        T(slide,x+22,627,w-44,34,f'{count} bytes',24,'white',True)
        x+=w
    T(slide,103,699,1390,64,'짧으면 0으로 채움 · 길면 앞 약 2/3와 뒤 약 1/3 선택\n512단어·512글자가 아닙니다. 잘린 입력의 정보 손실과 마스킹의 한계가 남습니다.',23,'muted')
    source(slide,['tools/v2_input.py','configs/v2.json'])


def comparisons(slide, info, ctx):
    values=[('기존 v1','TF-IDF 텍스트 표현\n정형 특징 + GRU\n고정 합의 경보 정책','운영 기준 비교'),
            ('v2 · 텍스트 벡터 제외','텍스트 벡터를 0으로 고정\n범주·관측 수치 유지\n시간·부모 문맥 유지','NLP 기여 확인용'),
            ('v2 · 텍스트 + 문맥','학습 가능한 텍스트 인코더\n범주·관측 수치\n시간·부모 문맥 결합','기본 앱 연결 모델')]
    for i,(title,body,status) in enumerate(values):
        x=100+i*477
        R(slide,x,292,446,418,'white','line',True)
        T(slide,x+25,317,395,48,title,29,'teal',True)
        L(slide,x+25,387,x+419,387,'line',1)
        T(slide,x+25,425,395,160,body,26)
        tag(slide,x+25,646,395,status)
    T(slide,103,751,1390,47,'텍스트 벡터 제외 비교군에도 길이·정보 유무 등의 관측 수치가 남습니다.',25,'muted')
    source(slide,['tools/v2_model.py','outputs/v2/deployment.json','outputs/release/operational_policy.json'])


def encoder(slide, info, ctx):
    stages=[('바이트 임베딩','문자열을 계산할 수 있는\n숫자 벡터로 변환'),
            ('CNN','가까운 문자열·옵션의\n국소 패턴 추출'),
            ('Transformer','입력 안의 떨어진 위치를\n함께 참고해 표현 결합')]
    for i,(title,body) in enumerate(stages):
        x=100+i*477
        card(slide,x,286,446,214,title,body,size=25)
        if i<2:L(slide,x+451,393,x+471,393,'teal',2,True)
    R(slide,100,546,1400,112,'soft',None,True)
    T(slide,129,563,1330,39,'텍스트 표현 96차원 + 범주 표현 32차원 + 관측 수치 9개 → 현재 이벤트 노드',27,'teal',True)
    T(slide,129,611,1330,34,'범주: 채널·provider·EventID·level   /   수치: 정보 유무·길이 등',22)
    card(slide,100,696,1400,106,'자체 학습한 경량 텍스트 인코더',
         'Transformer 1층·4개 head · 사전학습 BERT/LLM 아님 · 새 문자열 표현 가능성과 새 공격 이해는 다릅니다.',size=22,fill='white')
    source(slide,['tools/v2_model.py','configs/v2.json'])


def context(slide, info, ctx):
    R(slide,100,278,850,338,'white','line',True)
    T(slide,125,300,800,41,'시간 문맥 · 같은 호스트의 과거 실행 흐름',28,'teal',True)
    for i,value in enumerate(['이전 기록','이전 기록','현재 기록']):
        x=132+i*268
        R(slide,x,388,226,80,'soft' if i<2 else 'teal',None,True)
        T(slide,x+16,411,194,40,value,27,'ink' if i<2 else 'white',True,PP_ALIGN.CENTER)
        if i<2:L(slide,x+231,428,x+260,428,'teal',2,True)
    T(slide,131,505,780,80,'현재보다 이전 600초 · 최대 5개 이력\nGRU가 이벤트 표현과 시간 간격을 누적',26)
    card(slide,989,278,511,338,'부모 문맥 · 누가 실행했는가',
         '부모 프로세스 = 현재 프로그램을\n실행시킨 프로그램\n\n관측된 과거 부모 노드 또는\n부모 텍스트 힌트 참고',size=25)
    R(slide,100,661,1400,137,'dark',None,True)
    T(slide,132,681,1327,46,'최종 점수 = 현재 점수 + gate × 문맥 보정값',34,'white',True)
    T(slide,133,747,1320,37,'gate는 문맥 반영 비중을 조절 · 이력과 부모 정보가 모두 없으면 문맥 보정은 0',24,'dark_muted')
    source(slide,['tools/v2_pipeline.py','tools/v2_model.py'])


def training(slide, info, ctx):
    R(slide,100,274,780,482,'white','line',True)
    T(slide,128,297,720,41,'저장 학습 이력 · v2 텍스트+문맥',28,'teal',True)
    T(slide,130,349,720,31,'가중 학습 손실: 낮을수록 학습 오차가 작음',21,'muted')
    d=CategoryChartData();d.categories=['1회','2회','3회']
    d.add_series('가중 학습 손실',ctx['loss'])
    chart=slide.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS,U(138),U(400),U(690),U(300),d).chart
    chart.has_legend=False;chart.has_title=False
    chart.font.name=FONT;chart.font.size=Pt(19)
    va=chart.value_axis;va.minimum_scale=0;va.maximum_scale=1;va.major_unit=.2
    va.tick_labels.font.name=FONT;va.tick_labels.font.size=Pt(17)
    chart.category_axis.tick_labels.font.name=FONT;chart.category_axis.tick_labels.font.size=Pt(18)
    for a in [chart.value_axis,chart.category_axis]:a.tick_labels.font.color.rgb=rgb('muted')
    ser=chart.series[0];ser.format.line.color.rgb=rgb('teal');ser.format.line.width=Pt(3)
    ser.marker.style=XL_MARKER_STYLE.CIRCLE;ser.marker.size=9
    ser.marker.format.fill.solid();ser.marker.format.fill.fore_color.rgb=rgb('teal')
    plot=chart.plots[0];plot.has_data_labels=True
    plot.data_labels.font.name=FONT;plot.data_labels.font.size=Pt(17)
    plot.data_labels.number_format='0.000'
    # Chart Font.name writes Latin only; set East Asian/complex script explicitly.
    for props in chart._chartSpace.xpath('.//a:defRPr | .//a:rPr | .//a:endParaRPr'):
        for key in ['latin','ea','cs']:
            for old in list(props):
                if old.tag.endswith('}'+key):props.remove(old)
            face=OxmlElement('a:'+key);face.set('typeface',FONT);props.append(face)
    T(slide,132,714,710,31,'epoch: 전체 학습 자료를 한 번 순회하는 단위',20,'muted')
    card(slide,920,274,580,209,'1. 가중치 학습과 선택',
         '오차를 줄여 3 epoch 학습\ntune 기준으로 최종 가중치 선택\n손실 감소만으로 외부 탐지 보장 불가',size=24)
    card(slide,920,515,580,241,'2. 고정 기준과 점수 비교',
         '정상 보정 점수로 경보 기준 설정\n모델 점수(logit) ≥ 기준이면 경보\n\n점수는 감염 확률(%)이 아닙니다.',size=24)
    source(slide,['outputs/v2/models/nlp_context_audit.json','outputs/v2/deployment.json'])


def matrix(slide,x,y,w,name,row):
    T(slide,x,y,w,37,name,26,'teal',True)
    table(slide,x,y+52,[w*.35,w*.325,w*.325],['제공 라벨','경보','경보 없음'],[
        ['공격 표시',f"TP {int(row.TP):,}",f"FN {int(row.FN):,}"],
        ['배경/정상',f"FP {int(row.FP):,}",f"TN {int(row.TN):,}"]],63,24)


def results(slide,info,ctx):
    v1=ctx['v1'];v2=ctx['v2']
    for x,title,sub,old,new,color in [
        (100,'재현율 · 공격 표시 중 경보',f"분모: 공격 표시 {int(v2.positive):,} 이벤트",v1.recall,v2.recall,'teal'),
        (816,'실제 FPR · 배경/정상 중 경보',f"분모: 배경/정상 {int(v2.negative):,} 이벤트",v1.FPR,v2.FPR,'amber')]:
        R(slide,x,271,684,198,'white','line',True)
        T(slide,x+24,291,635,42,title,27,color,True)
        T(slide,x+24,342,635,31,sub,20,'muted')
        T(slide,x+25,396,632,55,f'v1 {old:.2%}  →  v2 {new:.2%}',40,color,True)
    matrix(slide,100,507,670,'기존 v1',v1)
    matrix(slide,830,507,670,'v2 · 텍스트 + 문맥',v2)
    T(slide,103,750,1390,63,'평가 64,538이벤트 · 고정 보정 예산 0.01% · 외부 정답으로 임계값 미조정\n같은 보정 예산의 비교이며, 같은 실제 FPR에서의 비교는 아닙니다.',21,'muted')
    source(slide,['outputs/posttrain/external_metrics.csv','outputs/posttrain/external_data_audit.json'])


def nlp_result(slide,info,ctx):
    R(slide,100,278,853,459,'white','line',True)
    T(slide,126,300,800,42,'같은 v2 구조에서 텍스트 벡터 유무 비교',27,'teal',True)
    x0=155;plotw=712
    for i in range(5):
        xx=x0+plotw*i/4
        L(slide,xx,379,xx,653,'line',1)
        T(slide,xx-24,674,53,30,f'{i/4:g}',19,'muted',align=PP_ALIGN.CENTER)
    for yy,label,value,col in [(411,'텍스트 벡터 제외',float(ctx['no_text'].AP_raw_score),'muted'),
                               (548,'텍스트 + 문맥',float(ctx['v2'].AP_raw_score),'teal')]:
        T(slide,x0,yy-37,712,32,label,24,col,True)
        R(slide,x0,yy+7,plotw*value,50,col)
        T(slide,x0+plotw*value+18,yy+14,160,35,f'{value:.4f}',27,col,True)
    T(slide,127,758,808,40,'AP: 0–1 · 높을수록 좋음 · 탐지율(%)과 다른 지표',22,'muted')
    card(slide,992,278,508,235,'관찰한 근거',
         '이 외부 자료에서는 텍스트 표현을\n포함한 모델의 AP가 높았습니다.\nAP는 공격 표시 기록을 앞에\n정렬하는 성능을 요약합니다.',size=24)
    card(slide,992,532,508,260,'결론을 적용할 범위',
         '단일 자료·시드의 비교 결과\n\n매우 낮은 실제 FPR의 사후 진단은\nv1이 높은 점도 존재\n→ 모든 조건의 우수성은 미확인',size=23,fill='amber_bg',color='amber')
    source(slide,['outputs/posttrain/external_metrics.csv','outputs/posttrain/external_summary.json'])


def demo(slide,info,ctx):
    # Native picture cropping enlarges a genuine, unmodified app detail region.
    T(slide,100,274,850,40,'실제 앱의 경보 상세 · 공개 기록 재생',27,'teal',True)
    pic=slide.shapes.add_picture(str(WORK/'demo/public-detail.png'),U(100),U(329),width=U(850),height=U(309.09))
    pic.crop_left=375/1440;pic.crop_right=405/1440
    pic.crop_top=300/900;pic.crop_bottom=360/900
    card(slide,100,664,850,126,'관측된 실행 경로',
         'C:\\Windows\\System32\\sihclient.exe\n원문에 있는 경로이며, 해당 파일의 악성을 확정하는 표시는 아닙니다.',size=22,fill='soft')
    for i,(title,body) in enumerate([
        ('01 공개 기록 재생','실제 명령 실행 없이 기능 흐름 확인'),
        ('02 경보 상세 열기','시각·프로그램·관측된 경로·원문 검토'),
        ('03 관련 기록 확인','같은 호스트의 과거 프로세스 근거 확인')]):
        card(slide,1000,272+i*160,500,138,title,body,size=23)
    T(slide,1003,762,490,55,'이 화면은 사용 흐름 시연이며,\n독립 성능 평가가 아닙니다.',20,'muted')
    source(slide,['work/ppt_talk/demo/capture_manifest.json','tools/full_review.py'])


def conclusion(slide,info,ctx):
    for i,(title,body,fill,col) in enumerate([
        ('현재 연결한 기능','읽기 전용 로그 수집과 저장 모델 분석\n원본·점수·경보 보존\n관련 프로세스·시간 구간 검토','white','teal'),
        ('남아 있는 한계','미탐과 배경 경보가 존재\n채널 설치·읽기 권한에 따라 관측 차이\n경보가 없다는 것이 안전을 뜻하지 않음','amber_bg','amber'),
        ('다음 개선','다양한 정상·공격 자료와 독립 검증\n실행 즉시 감시·Windows 알림\n관측 경로와 위험 설명 강화','white','teal')]):
        x=100+i*477
        card(slide,x,294,446,349,title,body,size=25,fill=fill,color=col)
    R(slide,100,690,1400,107,'dark',None,True)
    T(slide,129,717,1340,55,'사용자가 침해 징후를 알아차리고, 근거를 확인할 기회를 제공합니다.',34,'white',True)
    source(slide,['outputs/final/completion.json','outputs/posttrain/external_summary.json'])


def appendix_schedule(slide,info,ctx):
    rows=[['12/4–12/5','문제·범위·평가 기준 정의','라벨과 자료 역할 확인'],
          ['12/6–12/7','데이터 점검·전처리 설계','입력 형식·누출·결측 확인'],
          ['12/8–12/9','모델 학습·고정 평가','텍스트 기여·외부 오탐 비교'],
          ['12/10–12/11','대시보드·검토 기능 통합','원본·가중치·정책 보존'],
          ['12/12–12/14','문서·시연·발표 정리','실행 점검·리허설·한계 공개']]
    table(slide,100,285,[265,650,485],['기간','개발 단계','검토 기준'],rows,80,25)
    T(slide,104,772,1390,37,'발표용 12/4–12/14 배분 계획입니다. 실제 작업 완료 이력을 입증하는 일정표가 아닙니다.',22,'muted')


def appendix_tech(slide,info,ctx):
    items=[('windows','Windows · PowerShell','로그 읽기·실행 스크립트'),
           ('data','Python · pandas · NumPy','데이터 처리·입력 구성'),
           ('chip','PyTorch','텍스트·문맥 모델 학습과 추론'),
           ('chart','scikit-learn','기존 특징·기준 모델·평가'),
           ('database','SQLite','원본·점수·경보·확인 상태 저장'),
           ('browser','HTML · CSS · JavaScript','로컬 대시보드와 근거 조회')]
    for i,(ic,title,body) in enumerate(items):
        x=100+(i%3)*477;y=284+(i//3)*260
        R(slide,x,y,446,222,'white','line',True)
        I(slide,ic,x+25,y+24,62)
        T(slide,x+25,y+110,395,43,title,27,'teal',True)
        T(slide,x+25,y+169,395,36,body,23)
    source(slide,['requirements.txt','tools/full_windows.py','tools/full_dashboard.py','tools/full_service.py'])


def set_theme_and_effects(prs):
    from lxml import etree
    ns={'a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
    for rel in prs.part.rels.values():
        if 'theme' in rel.reltype:
            tree=etree.fromstring(rel.target_part.blob)
            for e in tree.xpath('//a:fontScheme//a:latin | //a:fontScheme//a:ea | //a:fontScheme//a:cs',namespaces=ns):e.set('typeface',FONT)
            rel.target_part._blob=etree.tostring(tree,xml_declaration=True,encoding='UTF-8',standalone=True)
    for slide in prs.slides:
        for item in slide.shapes:
            el=item._element
            sppr=el.find('{http://schemas.openxmlformats.org/presentationml/2006/main}spPr')
            if sppr is not None and sppr.find('{'+ns['a']+'}effectLst') is None:sppr.append(OxmlElement('a:effectLst'))
            for ref in el.xpath('./p:style/a:effectRef'):ref.set('idx','0')


def build_script():
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, KeepTogether
    pdfmetrics.registerFont(TTFont('Pretendard',str(WORK/'fonts/Pretendard-Regular.ttf')))
    pdfmetrics.registerFont(TTFont('Pretendard-Bold',str(WORK/'fonts/Pretendard-Bold.ttf')))
    pdfmetrics.registerFontFamily('Pretendard',normal='Pretendard',bold='Pretendard-Bold')
    title=ParagraphStyle('title',fontName='Pretendard-Bold',fontSize=22,leading=30,textColor=colors.HexColor('#126D87'),spaceAfter=16,wordWrap='CJK')
    h=ParagraphStyle('h',fontName='Pretendard-Bold',fontSize=13,leading=19,spaceBefore=13,spaceAfter=8,wordWrap='CJK')
    body=ParagraphStyle('body',fontName='Pretendard',fontSize=11,leading=18,spaceAfter=9,wordWrap='CJK',alignment=TA_LEFT)
    cue=ParagraphStyle('cue',parent=body,fontSize=9,leading=14,textColor=colors.HexColor('#5F7483'),spaceAfter=14)
    pdf=OUT/'LogGuard_AI_20분_발표대본.pdf'
    doc=SimpleDocTemplate(str(pdf),pagesize=A4,rightMargin=45,leftMargin=45,topMargin=44,bottomMargin=43,
                          title='LogGuard AI · 4인 20분 발표 대본',author='LogGuard AI')
    story=[];plain=['LogGuard AI · 4인 20분 발표 대본','본편 17장 / 1인 5분 / 부록 2장은 발표 시간 제외',
       '권장 시간은 대본 낭독에만 쓰는 시간이 아니라 화면 설명·전환·인계를 포함한 리허설 기준입니다.']
    for speaker in range(1,5):
        if speaker>1:story.append(PageBreak())
        story.append(Paragraph(f'발표자 {speaker}  |  {(speaker-1)*5:02}:00–{speaker*5:02}:00',title))
        if speaker==1:story.append(Paragraph(html.escape(plain[-1]),cue))
        group=[s for s in SLIDES if s['speaker']==speaker]
        second_page_id=4 if speaker==1 else {2:8,3:12,4:16}[speaker]
        for s in group:
            if s['id']==second_page_id:
                story.append(PageBreak())
                story.append(Paragraph(f'발표자 {speaker}  |  계속',title))
            heading=f"{s['id']:02}장 · {s['time']} · {s['seconds']}초 | {s['title']}"
            story.append(Paragraph(html.escape(heading),h))
            for p in s['speech'].split('\n\n'):story.append(Paragraph(html.escape(p),body))
            story.append(Paragraph('화면·전환: '+html.escape(s['cue']),cue))
            plain += ['',heading,s['speech'],'화면·전환: '+s['cue']]
        if speaker==4:
            story.append(Paragraph('시연 준비',h))
            story.append(Paragraph('시작 전 start.ps1로 앱을 열고 브라우저를 준비합니다. 발표에서는 공개 기록 재생 → 경보 상세 → 관련 근거를 보여줍니다. 실제 수집 버튼을 누르거나 로그의 명령을 실행하지 않습니다. 환경 문제가 있으면 16장의 실제 캡처로 같은 순서를 설명합니다. 공개 기록의 경보 개수는 성능 지표로 제시하지 않습니다.',body))
    def footer(canvas,doc):
        canvas.setFont('Pretendard',8);canvas.setFillColor(colors.HexColor('#5F7483'))
        canvas.drawString(45,24,'LogGuard AI · 발표자용 대본 · 대본과 화면 설명을 함께 리허설')
        canvas.drawRightString(A4[0]-45,24,str(doc.page))
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    (OUT/'LogGuard_AI_20분_발표대본.txt').write_text('\n'.join(plain),encoding='utf-8-sig')
    return pdf


def main():
    OUT.mkdir(parents=True,exist_ok=True);WORK.mkdir(parents=True,exist_ok=True)
    baseline_path=WORK/'preserved_artifacts.json'
    if not baseline_path.exists():
        old=[p for p in OUT.iterdir() if p.is_file() and p.suffix in {'.pptx','.pdf'}]
        baseline_path.write_text(json.dumps({str(p.relative_to(ROOT)):sha(p) for p in old},ensure_ascii=False,indent=2),encoding='utf-8')
    frozen=J('outputs/final/frozen_artifacts.json')['sha256']
    assert all(sha(ROOT/p)==v for p,v in frozen.items()),'Frozen artifact changed before presentation build'
    df=pd.read_csv(ROOT/'outputs/posttrain/external_metrics.csv');df=df[df.budget==.0001].set_index('model')
    counts=pd.read_csv(ROOT/'outputs/full/dedale_split_counts.csv')
    counts=counts[counts.label.isin([0,1])].pivot_table(index='split',columns='label',values='rows',aggfunc='sum')
    ctx={'split':counts,'binary_n':int(counts.to_numpy().sum()),'v1':df.loc['v1_consensus'],
         'v2':df.loc['v2_nlp_context'],'no_text':df.loc['v2_no_text_context'],
         'loss':[r['loss'] for r in J('outputs/v2/models/nlp_context_audit.json')['history']]}
    assert (int(ctx['v2'].TP),int(ctx['v2'].FP))==(4516,2034)
    prs=Presentation();prs.slide_width=U(1600);prs.slide_height=U(900)
    prs.core_properties.title='LogGuard AI — 4인 20분 최종 발표'
    prs.core_properties.subject='개요·데이터·전처리·모델·평가·사용 시연'
    prs.core_properties.author='LogGuard AI'
    funcs=[None,contents,motivation,incident,goals,data,splits,eda,prep,comparisons,encoder,context,training,results,nlp_result,demo,conclusion]
    for info,fn in zip(SLIDES,funcs):
        slide=prs.slides.add_slide(prs.slide_layouts[6])
        if info['id']==1:cover(slide,info)
        else:base(slide,info);fn(slide,info,ctx)
        slide.notes_slide.notes_text_frame.text=(f"발표자 {info['speaker']} | {info['time']} | 권장 {info['seconds']}초\n\n"
              +info['speech']+'\n\n화면·전환 메모: '+info['cue'])
        if info['id']==4:slide.notes_slide.notes_text_frame.text+='\n\n출처:\n'+'\n'.join(s['url'] for s in ui.CASE_SOURCES)
    for info,fn in [
        ({'id':18,'title':'일정과 단계별 검토 기준','subtitle':'12/4–12/14 개발·검증·전달 계획을 단계별 산출물과 연결합니다'},appendix_schedule),
        ({'id':19,'title':'수집부터 화면까지, 기술별 역할','subtitle':'각 기술이 맡는 역할을 구분해 전체 실행 구성을 이해합니다'},appendix_tech)]:
        slide=prs.slides.add_slide(prs.slide_layouts[6]);base(slide,info,True);fn(slide,info,ctx)
        slide.notes_slide.notes_text_frame.text='부록: 본편 20분에서 제외. 일정은 발표용 배분 계획이며 실제 완료 날짜를 입증하는 이력이 아닙니다.' if info['id']==18 else '부록: 기술을 처음 소개하는 질문에 대응할 때 사용합니다. 본편과 같은 모델 구조·성능 수치를 반복하지 않습니다.'
    set_theme_and_effects(prs)
    draft=WORK/'LogGuard_AI_talk_draft.pptx';prs.save(str(draft))
    script=build_script()
    assert all(sha(ROOT/p)==v for p,v in frozen.items())
    previous=J('work/ppt_talk/preserved_artifacts.json')
    assert all(sha(ROOT/p)==v for p,v in previous.items()),'Previous presentation changed'
    manifest={'main_slides':17,'appendix_slides':2,'main_seconds':1200,
       'speaker_seconds':{str(n):sum(s['seconds'] for s in SLIDES if s['speaker']==n) for n in range(1,5)},
       'font':'Pretendard','ownership':OWNERSHIP,'slides':[{k:v for k,v in s.items() if k not in {'speech'}} for s in SLIDES],
       'draft':str(draft.relative_to(ROOT)),'script_pdf':str(script.relative_to(ROOT)),
       'editable_native_chart':'slide 13: original saved training losses',
       'training_performed':False,'large_preprocessing_performed':False,
       'public_demo_inference_only':True,'model_and_policy_hashes_match':True,'previous_presentations_preserved':True,
       'font_embedding_pending_native_export':True,'visually_reviewed':False,
       'evidence':['outputs/full/dedale_split_counts.csv','outputs/v2/models/nlp_context_audit.json',
          'outputs/posttrain/external_metrics.csv','outputs/posttrain/external_summary.json',
          'outputs/final/completion.json','work/ppt_talk/demo/capture_manifest.json'],
       'case_sources':ui.CASE_SOURCES,'font_source':J('work/ppt_talk/fonts/font_source.json')}
    (OUT/'talk_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Built 17 main + 2 appendix slides; 4 x 300 seconds. Frozen artifacts and older presentations preserved.')


if __name__=='__main__':main()
