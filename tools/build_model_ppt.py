"""Model-only slides following the supplied Lens section's explanatory order.

All numeric content comes from saved artifacts. No model import, inference or training.
"""
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'work/ppt_overview/vendor'))
import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_MARKER_STYLE
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt
from build_overview_ppt import text,shape,line,pill,icon,rgb,U,C,note,PP_ALIGN

OUT=ROOT/'output/ppt'
PPT=OUT/'LogGuard_AI_모델_발표자료.pptx'
REFERENCE=Path('C:/Users/kdt66/Downloads/3조.pdf')
OVERVIEW=OUT/'LogGuard_AI_개요_발표자료.pptx'
N=10


def J(name):return json.loads((ROOT/name).read_text(encoding='utf-8'))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def base(slide,title,subtitle,index):
    slide.background.fill.solid();slide.background.fill.fore_color.rgb=rgb('bg')
    text(slide,100,60,1130,62,title,44,'ink',True)
    text(slide,1265,71,235,35,f'02 모델  /  2.{index}',18,'teal',align=PP_ALIGN.RIGHT)
    line(slide,100,137,245,137,'teal',3)
    text(slide,100,164,1400,61,subtitle,27,'muted')
    text(slide,100,845,1110,27,'LogGuard AI  ·  모델 설계와 검증  ·  기본 v2',16,'muted')
    text(slide,1305,845,195,27,f'MODEL {index:02} / {N:02}',16,'muted',align=PP_ALIGN.RIGHT,font='Segoe UI')


def evidence(slide,paths,y=813):
    text(slide,101,y,1400,25,'근거: '+' · '.join(paths),13,'muted')


def notes(slide,body,paths):note(slide,body+'\n\n로컬 근거:\n'+'\n'.join(paths))


def data_table(slide,x,y,width,headers,rows,widths=None,rh=57,size=21):
    widths=widths or [1/len(headers)]*len(headers)
    current=x
    for value,prop in zip(headers,widths):
        w=width*prop;shape(slide,current,y,w,48,'soft')
        text(slide,current+13,y+12,w-26,31,value,20,'teal',True)
        current+=w
    for i,row in enumerate(rows):
        yy=y+48+i*rh
        if i%2==0:shape(slide,x,yy,width,rh,'white')
        current=x
        for value,prop in zip(row,widths):
            w=width*prop
            text(slide,current+13,yy+14,w-26,rh-18,str(value),size,'ink')
            current+=w
        line(slide,x,yy+rh,x+width,yy+rh,'line',1)


def callout(slide,x,y,w,h,title,body,fill='soft',color='teal',body_size=23):
    shape(slide,x,y,w,h,fill,None,True)
    text(slide,x+23,y+18,w-46,38,title,26,color,True)
    text(slide,x+23,y+65,w-46,h-74,body,body_size,'ink')


def dataset(slide,ctx):
    base(slide,'데이터 소개','Windows 원본 이벤트와 제공 라벨로 학습·검증 대상을 구성했습니다',1)
    shape(slide,100,258,590,412,'dark',None,True)
    text(slide,128,279,530,32,'OBSERVED EVENT  /  구조 설명용 가상 로그',19,'cyan',True)
    line(slide,128,331,660,331,'446272',1)
    lines=['EventID: 1','CommandLine: notepad.exe sample.txt',
           'ParentImage: ...\\explorer.exe','ProcessGuid: <guid>','UtcTime: <timestamp>']
    for i,value in enumerate(lines):text(slide,129,354+i*50,533,39,value,22,'white',font='Consolas')
    text(slide,130,617,520,38,'명령 텍스트 + 발생 시각 + 프로세스 관계',22,'dark_muted')
    text(slide,746,256,750,42,'주 학습 자료: DEDALE',32,'ink',True)
    text(slide,746,316,749,86,'14,640,624',65,'teal',True,font='Segoe UI')
    text(slide,749,409,745,38,'라벨이 제공되는 두 호스트의 관측 이벤트',25,'ink')
    for x,value,label in [(748,'9,566','공격 표시 class 1 이벤트'),(1138,'672','처리한 시간 단위 파티션')]:
        text(slide,x,478,355,73,value,49,'teal',True,font='Segoe UI')
        text(slide,x,563,355,62,label,23,'muted')
    data_table(slide,100,702,1400,['추가 자료','현재 역할'],[
        ['RulePilot','v2 개발 자료 · 8개 train / 2개 tune / 3개 보정 시나리오'],
        ['Cerberus Trace','저장 모델의 외부 비교 · 유일 정답 연결 64,538이벤트']],widths=[.23,.77],rh=40,size=19)
    # The short table occupies the bottom content region; keep sources in notes.
    notes(slide,'주 학습 자료 DEDALE의 라벨 제공 두 호스트에서 14,640,624개 원본 관측을 보존했습니다. 제공 class 1 정답은 총 9,566개이며 이벤트 개수이지 독립 공격 횟수가 아닙니다. class 2만 있는 1,027개는 이진 목표에서 제외하고 관측 문맥에 둘 수 있습니다. 라벨에 연결되지 않은 배경을 모두 사람이 정상으로 재검수한 것은 아닙니다. 가상 로그는 입력 항목 설명용이며 성능 시연이 아닙니다. 이미 관찰한 RulePilot은 v2 개발 자료입니다. Cerberus는 당시 고정 외부 비교에 사용했으며 현재는 결과를 관찰한 개발·회귀 자료입니다.',
          ['outputs/full/dedale_join_audit.json','outputs/full/archive_coverage.json','outputs/v2/data_plan.json','outputs/posttrain/external_data_audit.json'])


def split(slide,ctx):
    base(slide,'데이터 분할','가중치 학습·모델 선택·경보 기준 설정·최종 비교를 시간순으로 분리했습니다',2)
    colors=['teal','blue','green','muted'];names=['train','tune','calibration','test']
    counts=ctx['split'];total=sum(int(counts.loc[n].sum()) for n in names)
    x=100
    for name,color in zip(names,colors):
        w=1400*int(counts.loc[name].sum())/total
        shape(slide,x,264,w-2,49,color);x+=w
    for i,(name,color) in enumerate(zip(names,colors)):
        xx=100+i*357
        shape(slide,xx,335,18,18,color)
        text(slide,xx+30,328,310,38,name,23,color,True,font='Segoe UI')
    dates=['2025-01-09 이전','2025-01-09','2025-01-10','2025-01-11 이후']
    roles=['가중치 학습','epoch 가중치 선택','정상 점수로 기준 설정','고정 모델의 내부 평가']
    rows=[[n,dates[i],f'{int(counts.loc[n].sum()):,}',f'{int(counts.loc[n,1]):,}',roles[i]] for i,n in enumerate(names)]
    data_table(slide,100,393,1400,['분할','UTC 기준','이진 목표 행','공격 라벨','용도'],rows,
               [.15,.23,.20,.15,.27],rh=68,size=24)
    callout(slide,100,745,1400,74,'입력에서 정답을 분리하고, 미래 이벤트를 과거 문맥으로 사용하지 않습니다.',
            '',body_size=21)
    notes(slide,'표는 DEDALE class 0과 class 1을 합친 이진 목표 행 수입니다. train 9,016,736, tune 647,334, calibration 645,789, test 4,329,738행입니다. class 2는 표의 이진 목표 수에서 빠집니다. v2는 별도로 RulePilot train 191,170행을 추가하므로 v2의 실제 학습 목표 행은 9,207,906개/epoch입니다. RulePilot 역할은 시나리오 단위로 나눕니다. 모델은 같은 호스트의 현재보다 엄격히 이전 600초 문맥만 사용합니다. test는 epoch 선택이나 임계값 적합에 사용하지 않았습니다.',
          ['outputs/full/dedale_split_counts.csv','configs/v2.json','outputs/v2/training_weights.json','tools/v2_pipeline.py'])


def preprocess(slide,ctx):
    base(slide,'EDA 및 전처리','수집 형식의 차이를 줄이고, 관측 필드에서 학습할 정보를 정리했습니다',3)
    names=[('log','원본 형식','Winlogbeat JSON\nWindows XML·기존 캐시'),
           ('data','공통 관측 추출','CommandLine · ScriptBlock\nImage · 부모 · 시각'),
           ('shield','정규화·마스킹','소문자·공백 정리\nGUID·IP·계정 경로 일부 마스킹'),
           ('chip','모델 입력 분리','명령·스크립트·기타 텍스트\n범주·수치·과거 관계')]
    for i,(symbol,title,desc) in enumerate(names):
        x=100+i*358
        shape(slide,x,265,326,245,'white','line',True);icon(slide,symbol,x+25,286,55)
        text(slide,x+24,360,278,42,title,27,'teal',True)
        text(slide,x+24,427,280,70,desc,20,'ink')
        if i<3:line(slide,x+331,389,x+351,389,'teal',2,True)
    text(slide,101,551,1390,39,'예시: 환경 이름을 외우는 효과를 줄이기 위한 사용자 경로 마스킹',25,'ink',True)
    shape(slide,100,611,674,84,'white','line',True)
    shape(slide,825,611,675,84,'soft',None,True)
    text(slide,120,637,637,40,'C:\\Users\\demo\\Desktop\\sample.ps1',23,'ink',font='Consolas')
    line(slide,784,652,815,652,'teal',3,True)
    text(slide,845,637,635,40,'c:\\users\\<account>\\desktop\\sample.ps1',21,'teal',font='Consolas')
    text(slide,103,741,1394,58,'정답·RuleName 등은 입력 대상에서 제외하도록 설계합니다. 원본은 보존하며, 마스킹이 완전한 비식별화를 보장하지는 않습니다.',22,'muted')
    evidence(slide,['tools/v2_input.py','outputs/v2/implementation_checks.json'])
    notes(slide,'v1은 Winlogbeat message와 외부 XML 재구성 텍스트의 차이를 겪었습니다. v2는 공통 관측 필드 계약으로 형식 차이를 줄이는 설계입니다. 알려진 이벤트 필드에서 명령과 스크립트, 이미지 및 접근 대상을 뽑고 소문자·공백을 정리하며 일부 식별 패턴을 마스킹합니다. GUID와 호스트는 관계 연결용 메타데이터로 유지하되 정답과 호스트명을 학습 텍스트에 넣는 것은 피합니다. fallback 관측 문자열과 마스킹에는 한계가 있어 모든 입력에 대한 비식별화나 누출 부재의 수학적 보증으로 표현하지 않습니다. 그림은 변환 설명용 가상 경로이며 로그의 명령은 실행하지 않습니다.',
          ['tools/v2_input.py','tools/full_windows.py','outputs/v2/implementation_checks.json'])


def inputs(slide,ctx):
    base(slide,'NLP 입력 구성','텍스트를 512바이트로 표현하고, 범주·관측 수치를 함께 사용합니다',4)
    text(slide,100,253,1398,55,'명령·스크립트의 표현을 학습하는 바이트 기반 NLP',37,'ink',True)
    areas=[('명령',160,'teal'),('스크립트',224,'blue'),('기타 관측',128,'green')]
    x=100
    for label,n,color in areas:
        w=1400*n/512;shape(slide,x,348,w-3,120,color)
        text(slide,x+20,365,w-40,40,label,27,'white',True)
        text(slide,x+20,413,w-40,37,f'{n} bytes',24,'white',True,font='Segoe UI')
        x+=w
    text(slide,103,491,1390,46,'짧으면 0으로 채움  ·  길면 앞 약 2/3 + 뒤 약 1/3 선택  ·  512는 단어 수가 아닌 UTF-8 바이트 수',22,'muted')
    callout(slide,100,572,442,174,'텍스트 표현','바이트 임베딩·CNN·Transformer\n→ 텍스트 벡터 96차원',body_size=22)
    callout(slide,579,572,442,174,'범주 표현','채널·provider·EventID·level\n4개 임베딩 × 8 = 32차원',body_size=22)
    callout(slide,1058,572,442,174,'관측 수치','명령·부모 정보 유무와 길이 등\n관측 특징 9개',body_size=22)
    text(slide,102,771,1390,40,'96 + 32 + 9 = 137차원  →  현재 이벤트 노드 96차원',28,'teal',True)
    evidence(slide,['tools/v2_input.py','tools/v2_model.py'])
    notes(slide,'실제 byte_tokens는 command 접두사를 포함한 160바이트, script 접두사를 포함한 224바이트, 기타 128바이트로 총 512바이트입니다. 단어 사전이 없어 새로운 실행 파일 이름도 바이트로 표현할 수 있지만, 새로운 공격 의미를 이해한다는 보증은 아닙니다. 길이 초과 시 가운데를 줄이므로 중요 내용이 빠질 수 있습니다. 기존 DEDALE 캐시의 최대 6,000자 원문 제한도 되돌릴 수 없습니다. 범주는 네 해시 범주 임베딩으로 32차원, 관측 수치는 9개입니다. 텍스트 96과 결합한 137차원을 96차원 노드로 만듭니다.',
          ['tools/v2_input.py','tools/v2_model.py','configs/v2.json'])


def compare(slide,ctx):
    base(slide,'모델 탐색 및 비교','v1 기준 모델과 텍스트 벡터 제외 비교군으로 NLP의 기여를 점검합니다',5)
    cards=[('v1 고정 합의','TF-IDF·정형·GRU\n보정한 두 모델 점수의 합의','blue'),
           ('v2 텍스트 벡터 제외','텍스트 벡터를 0으로 설정\n범주·수치·시간·부모 문맥 유지','muted'),
           ('v2 NLP·문맥','바이트 임베딩·CNN·Transformer\nGRU·부모 문맥 결합','teal')]
    for i,(title,body,color) in enumerate(cards):
        x=100+i*478
        callout(slide,x,259,444,157,title,body,'white',color,20)
    text(slide,100,451,1395,39,'같은 Cerberus 평가 이벤트에서의 AP  |  점수 순위 지표',28,'ink',True)
    vals=[('v1_consensus','v1 합의','blue'),('v2_no_text_context','v2 텍스트 제외','muted'),('v2_nlp_context','v2 NLP·문맥','teal')]
    x0=463;maxw=875
    for i,(key,label,color) in enumerate(vals):
        yy=517+i*77;value=float(ctx['external_default'].loc[key,'AP_raw_score'])
        text(slide,104,yy+4,329,39,label,25,color,True)
        shape(slide,x0,yy,875,40,'soft')
        shape(slide,x0,yy,maxw*value,40,color)
        text(slide,1360,yy+2,136,41,f'{value:.4f}',26,color,True,font='Segoe UI')
    text(slide,103,757,1396,53,'막대 범위 AP 0~1. 텍스트 모델의 AP가 높았지만, 단일 자료·시드의 결과입니다. 기준별 정탐·오탐은 별도 비교합니다.',22,'muted')
    evidence(slide,['outputs/posttrain/external_metrics.csv','outputs/posttrain/external_summary.json'])
    notes(slide,'비교는 세 사람의 가중치를 합친 모델 비교가 아닙니다. v1 고정 합의 정책, v2 텍스트 벡터 제외, v2 NLP·문맥 모델입니다. no-text는 NLP 벡터를 0으로 두지만 명령 길이 등 관측 수치는 유지합니다. 같은 외부 자료의 raw score AP는 v1 0.2161348, no-text 0.2424183, NLP 0.4834214입니다. v1/v2는 학습 자료·표현·가중치 등도 달라 모든 차이를 순수 NLP 효과로 해석하지 않습니다. v2 두 비교군도 한 시드와 각자 같은 tune 선택 기준으로 저장한 가중치입니다. 현재 앱의 v2 선택은 사전 규칙의 외부 기본 보정 예산 TP/FP 우위에 근거하며 AP만으로 선택한 것이 아닙니다.',
          ['tools/v2_model.py','outputs/posttrain/external_metrics.csv','outputs/posttrain/external_protocol.json'])


def architecture(slide,ctx):
    base(slide,'메인 모델링','현재 이벤트 표현에 엄격한 과거 이력과 관측 가능한 부모 정보를 결합합니다',6)
    top=[('텍스트 입력','명령·스크립트·관측\n512바이트'),('바이트 임베딩·CNN','임베딩 32 → 채널 96\n128 위치로 축소'),
         ('Transformer','1층 · 4 heads · 은닉 96\nCLS 표현 96차원'),('이벤트 노드','텍스트96 + 범주32 + 수치9\n137 → 노드96')]
    for i,(title,body) in enumerate(top):
        x=100+i*358
        callout(slide,x,269,326,150,title,body,'white','teal',20)
        if i<3:line(slide,x+331,345,x+351,345,'teal',2,True)
    text(slide,102,449,1390,38,'현재와 과거의 이벤트는 같은 노드 인코더로 표현합니다.',23,'muted')
    branches=[('현재 이벤트','현재 노드96 → 48 → 점수1','blue'),
              ('과거 이벤트 + 시간 간격','같은 호스트의 과거 최대 5개 / 600초\nGRU 입력97 · 은닉32 → 표현96','teal'),
              ('부모 프로세스','과거 부모 노드 또는 텍스트 힌트\n관측 결측 여부도 함께 반영','green')]
    for i,(title,body,color) in enumerate(branches):
        x=100+i*478
        callout(slide,x,509,444,152,title,body,'white',color,20)
        line(slide,x+222,666,800,706,'line',2)
    shape(slide,100,711,1400,94,'soft',None,True)
    text(slide,128,726,1340,42,'최종 logit = 현재 점수 + gate × 문맥 보정값',31,'teal',True)
    text(slide,130,773,1340,28,'gate는 과거 이력 보유와 부모 정보 유무를 반영하며, 둘 다 없으면 0입니다.',20,'muted')
    evidence(slide,['tools/v2_model.py','tools/v2_pipeline.py','tools/v2_predict.py'])
    notes(slide,'기본 v2는 ByteAttentionEncoder와 LogGuardV2입니다. 임베딩 256×32, Conv1d 32→96 커널7·stride4·padding3, 128 위치와 CLS로 Transformer를 처리합니다. Transformer는 은닉96·head4·FF192·1층이며 사전학습 BERT나 LLM은 아닙니다. 이벤트 노드는 텍스트96·범주32·수치9를 결합한 137→96입니다. 과거 5노드와 정규화 시간 간격을 GRU 입력97·은닉32·투영96으로 처리하고 부모 노드96을 결합합니다. 문맥 헤드는 현재·시간·부모 96×3과 품질2를 입력으로 64→1을 냅니다. gate는 현재96+품질2의 sigmoid이며 문맥이 없으면 0입니다. 같은 시각을 과거 이력으로 넣지 않는 pending 처리를 사용합니다. 최종 검토 화면의 추가 프로세스 근거·5분 구간은 이 점수에 새 입력으로 반영하지 않습니다.',
          ['tools/v2_model.py','tools/v2_pipeline.py','tools/v2_predict.py','tools/full_review.py'])


def native_line_chart(slide,x,y,w,h,series,field,max_value):
    data=CategoryChartData();data.categories=['1','2','3']
    for name,values,color in series:data.add_series(name,values)
    chart=slide.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS,U(x),U(y),U(w),U(h),data).chart
    chart.has_legend=True;chart.legend.position=XL_LEGEND_POSITION.BOTTOM
    chart.legend.include_in_layout=False;chart.legend.font.name='맑은 고딕';chart.legend.font.size=Pt(13)
    chart.font.name='맑은 고딕';chart.font.size=Pt(14)
    va=chart.value_axis;va.minimum_scale=0;va.maximum_scale=max_value;va.major_unit=max_value/4
    va.tick_labels.font.size=Pt(13);va.tick_labels.font.color.rgb=rgb('muted')
    va.has_major_gridlines=True;va.major_gridlines.format.line.color.rgb=rgb('line')
    va.format.line.fill.background();chart.category_axis.format.line.color.rgb=rgb('line')
    chart.category_axis.tick_labels.font.size=Pt(13)
    for entry,(_,_,color) in zip(chart.series,series):
        entry.format.line.color.rgb=rgb(color);entry.format.line.width=Pt(2.4)
        entry.marker.style=XL_MARKER_STYLE.CIRCLE;entry.marker.size=6
        entry.marker.format.fill.solid();entry.marker.format.fill.fore_color.rgb=rgb(color)
        entry.marker.format.line.color.rgb=rgb(color)
    return chart


def learning(slide,ctx):
    base(slide,'학습과 모델 선택','저장된 학습 이력에서 tune 성능으로 최종 epoch 가중치를 선택했습니다',7)
    pill(slide,101,250,1390,'9,207,906 목표 행 / epoch  ·  3 epochs  ·  batch 256  ·  AdamW 0.0003  ·  가중 BCE',size=21)
    text(slide,102,322,661,39,'가중 학습 손실',29,'ink',True)
    text(slide,836,322,661,39,'출처 평균 tune AP',29,'ink',True)
    a,b=ctx['nlp_audit'],ctx['no_text_audit']
    native_line_chart(slide,96,370,678,331,[('NLP·문맥',[r['loss'] for r in a],'teal'),('텍스트 제외',[r['loss'] for r in b],'blue')],'loss',1)
    native_line_chart(slide,830,370,678,331,[('NLP·문맥',[r['macro_source_tune_AP'] for r in a],'teal'),('텍스트 제외',[r['macro_source_tune_AP'] for r in b],'blue')],'AP',1)
    callout(slide,100,731,670,77,'NLP·문맥: 3 epoch 선택', '',body_size=20)
    callout(slide,830,731,670,77,'텍스트 제외: 1 epoch 선택','',body_size=20)
    evidence(slide,['outputs/v2/models/*_audit.json','outputs/v2/training_weights.json'])
    notes(slide,'이번 PPT 제작에서 학습이나 추론을 다시 실행하지 않았습니다. 저장된 사용자 학습은 DEDALE 9,016,736행과 RulePilot 191,170행, 합계 9,207,906개 원본 목표를 매 epoch 사용했습니다. 3 epochs, batch256, AdamW lr0.0003·weight_decay0.001·clip1입니다. 출처·양성 그룹·클래스 가중치와 정상 라벨 신뢰 가중치를 BCE에 적용했습니다. process identity dropout0.3·history0.25·parent0.3을 사용합니다. 선택 기준은 출처별 tune AP 평균이며 NLP는 epoch3, no-text는 epoch1을 보존했습니다. test는 가중치 선택에 쓰지 않았습니다. loss가 감소해도 외부 탐지가 보장되지는 않습니다. 차트의 각 데이터와 원본 값은 PPT 내부의 편집 가능한 차트 데이터에 포함했습니다.',
          ['configs/v2.json','outputs/v2/training_weights.json','outputs/v2/models/nlp_context_audit.json','outputs/v2/models/no_text_context_audit.json'])


def calibration(slide,ctx):
    base(slide,'경보 판정 및 평가','모델 점수와 경보 기준을 분리하고, 보정 자료에서 기준을 고정합니다',8)
    items=[('01','모델이 logit 출력','텍스트·수치·과거 문맥을 결합한 실수 점수'),
           ('02','정상 보정 점수로 기준 계산','자료 출처·행위군별 기준 중 보수적인 값 사용'),
           ('03','점수 ≥ 기준이면 경보','외부 정답으로 임계값을 다시 맞추지 않음')]
    for i,(num,title,body) in enumerate(items):
        y=270+i*125
        pill(slide,100,y+2,61,num,size=21)
        text(slide,190,y,545,41,title,28,'teal',True)
        text(slide,191,y+54,548,57,body,22,'ink')
    shape(slide,802,265,698,386,'dark',None,True)
    text(slide,832,287,638,44,'저장된 무해 샘플의 오탐 예시',26,'cyan',True)
    text(slide,832,365,638,80,'−0.1198 ≥ −0.5516',45,'white',True,font='Segoe UI')
    text(slide,833,470,636,65,'모델 점수          경보 기준   →   경보',24,'dark_muted')
    text(slide,833,563,635,62,'음수 점수도 기준을 넘으면 경보합니다.\n감염 확률 70%처럼 해석하지 않습니다.',23,'white')
    shape(slide,100,702,1400,104,'soft',None,True)
    text(slide,127,722,1340,41,'보정 예산 0.01%와 외부에서 관측한 실제 FPR은 서로 다른 값입니다.',29,'teal',True)
    text(slide,129,769,1335,31,'보정 표본이 적거나 환경이 달라지면 경보 부담이 커질 수 있습니다.',21,'muted')
    evidence(slide,['tools/v2_pipeline.py','outputs/posttrain/benign_context_probe.csv'])
    notes(slide,'risk_score는 감염 확률이 아닌 logit입니다. 정상 calibration 점수에서 FPR 예산을 기준으로 꼬리 분위수를 선택하고 동점 경보를 피하기 위해 float64 nextafter를 사용합니다. v2는 DEDALE·RulePilot별 정상 기준의 최대값을 행위군별로 사용합니다. 행위군은 EventID1, 스크립트4100·4103·4104·800, 기타입니다. 예시는 저장된 무해한 메모장 샘플의 둘째 행 점수 약 -0.1198과 기준 약 -0.5516이며 실제 오탐 사례입니다. 이런 단일 사례를 전체 FPR 추정치로 쓰지 않습니다. 소수 정상 보정 표본은 아주 낮은 예산의 안정성을 충분히 보장하지 못하고 현재 low_support는 모든 DEDALE test 행에 있어 선택적 오탐 제거 규칙으로 쓰지 않았습니다.',
          ['tools/full_evaluate.py','tools/v2_pipeline.py','outputs/v2/models/nlp_context_calibration.json','outputs/posttrain/benign_context_probe.csv'])


def matrix(slide,x,y,w,row,title):
    text(slide,x,y,w,39,title,26,'ink',True)
    label_w=137;cell=(w-label_w)/2
    for j,word in enumerate(['경보 없음','경보']):text(slide,x+label_w+j*cell,y+48,cell,30,word,21,'muted',align=PP_ALIGN.CENTER)
    for i,word in enumerate(['배경 라벨','공격 라벨']):text(slide,x,y+97+i*65,label_w-10,33,word,21,'muted')
    values=[[int(row.TN),int(row.FP)],[int(row.FN),int(row.TP)]]
    for i in range(2):
        for j in range(2):
            xx=x+label_w+j*cell;yy=y+84+i*65
            fill='teal' if (i,j)==(1,1) else ('amber_bg' if i!=j else 'soft')
            shape(slide,xx,yy,cell-3,61,fill)
            text(slide,xx+5,yy+14,cell-13,43,f'{values[i][j]:,}',29,'white' if fill=='teal' else 'ink',True,PP_ALIGN.CENTER,font='Segoe UI')


def effect(slide,ctx):
    base(slide,'모델 사용 효과','같은 Cerberus 자료·고정 보정 예산에서 v1과 v2를 비교했습니다',9)
    a=ctx['external_default'].loc['v1_consensus'];b=ctx['external_default'].loc['v2_nlp_context']
    for x,label,values,desc in [(100,'공격 표시 이벤트 재현율',f'{a.recall*100:.2f}% → {b.recall*100:.2f}%',f'TP {int(a.TP):,} → {int(b.TP):,} / 양성 16,547개'),
                              (830,'배경 이벤트의 실제 FPR',f'{a.FPR*100:.2f}% → {b.FPR*100:.2f}%',f'FP {int(a.FP):,} → {int(b.FP):,} / 음성 47,991개')]:
        shape(slide,x,261,670,193,'white','line',True)
        text(slide,x+24,278,622,38,label,25,'muted',True)
        text(slide,x+24,328,622,70,values,47,'teal',True,font='Segoe UI')
        text(slide,x+25,406,620,33,desc,21,'ink')
    matrix(slide,100,499,670,a,'v1 고정 합의')
    matrix(slide,830,499,670,b,'v2 NLP·문맥')
    text(slide,102,759,1396,43,'평가 64,538이벤트  ·  보정 예산 0.01%  ·  실제 test FPR은 서로 다름  ·  외부 임계값 재적합 없음',21,'muted')
    evidence(slide,['outputs/posttrain/external_metrics.csv','outputs/posttrain/external_data_audit.json'])
    notes(slide,'Cerberus 원본 81,568이벤트 모두를 세 모델로 점수화한 저장 결과입니다. 제공 CSV와 유일하게 연결된 64,538이벤트만 이진 지표에 사용했고 모호한 CSV 연결 6,479개를 제외했습니다. 평가 양성16,547, 음성47,991입니다. 고정 보정 예산0.01%에서 v1 TP1288·FP7285·FN15259·TN40706, v2 TP4516·FP2034·FN12031·TN45957입니다. 추가 양성 탐지3542와 상실314를 나눠 보면 순 증가3228입니다. v2 정밀도는68.95%입니다. 제공자의 프로세스 연관 라벨이며 각 이벤트를 독립적으로 재주석하지 않았습니다. 같은 보정 예산을 같은 실제 test FPR로 표현하지 않습니다. 과거 RulePilot 20.7%와 이번27.29%는 자료가 달라 직접 개선 수치로 연결하지 않습니다.',
          ['outputs/posttrain/external_metrics.csv','outputs/posttrain/external_summary.json','outputs/posttrain/external_data_audit.json','outputs/posttrain/external_protocol.json'])


def limits(slide,ctx):
    base(slide,'기대효과와 한계','의심 기록의 검토를 돕는 보완형 모델로, 실제 성능의 절충을 함께 공개합니다',10)
    callout(slide,100,266,674,224,'활용할 수 있는 결과','의심 이벤트를 우선 검토\n원본·관련 프로세스 근거 확인\n사용자가 대응 여부를 판단하도록 지원','white','teal',25)
    callout(slide,826,266,674,224,'현재 외부 평가의 한계','양성 12,031 / 16,547개 미탐\n배경 2,034 / 47,991개에 경보\n다른 조직·미래 공격 성능은 미보장','white','amber',25)
    text(slide,101,528,1392,43,'기존 DEDALE 내부 시험에서도 정탐과 오탐의 교환이 있었습니다.',28,'ink',True)
    data_table(slide,100,591,1400,['같은 내부 test / 보정 0.01%','TP / 703','FP','FN'],[
        ['v1 기본 합의','703','648','0'],['v2 NLP·문맥','601','295','102']],widths=[.49,.18,.18,.15],rh=52,size=23)
    text(slide,103,761,1395,51,'후속 과제: 정상 작업 다양성·입력 길이·문맥 결측·독립 외부 평가 보강. 검토용 구간 묶기는 모델의 FP 감소가 아닙니다.',21,'muted')
    evidence(slide,['outputs/release/operational_summary.json','outputs/posttrain/false_positive_summary.json'])
    notes(slide,'연구용·시연용 보완 모델의 활용 범위입니다. 업무 시간 절감률이나 기존 보안 제품 대비 추가 탐지율을 실측한 실험은 없습니다. 외부 v2의 재현율27.29%·실제FPR4.24%를 보존합니다. 내부 DEDALE에서는 v1이703TP/648FP, v2가601TP/295FP로 양성을 일부 잃었습니다. v1 무텍스트 문맥 모델도 과거 특정 조건에서703개 양성을 모두 잡았기 때문에 NLP가 항상 이긴다고 할 수 없습니다. 같은 실제FPR0.01%의 Cerberus 사후 ROC에서는 v1 약0.157%와 v2 약0.091%로 순위가 반대인 점도 있습니다. 이를 앱 임계값으로 사용하지 않았습니다. 이번 모델 발표자료 제작에서는 추가 학습·추론·가중치·보정 변경이 없습니다. 모델을 개선한다면 이미 관찰한 RulePilot·Cerberus와 다른 독립 자료가 필요합니다. 앱의 추가 프로세스 근거와 5분 요약은 검토 기능이며 새 탐지율 향상을 주장하지 않습니다.',
          ['outputs/release/operational_summary.json','outputs/posttrain/false_positive_summary.json','outputs/posttrain/external_retrospective_roc.csv','outputs/final/integration_summary.json'])


def main():
    before_overview=sha(OVERVIEW);before_reference=sha(REFERENCE)
    frozen=J('outputs/final/frozen_artifacts.json')['sha256']
    def verify_frozen():
        for path,digest in frozen.items():assert sha(ROOT/path)==digest,path
    verify_frozen()
    split_data=pd.read_csv(ROOT/'outputs/full/dedale_split_counts.csv')
    split_data=split_data[split_data.label.isin([0,1])].groupby(['split','label']).rows.sum().unstack()
    ext=pd.read_csv(ROOT/'outputs/posttrain/external_metrics.csv')
    ctx={'split':split_data,'external_default':ext[ext.budget.eq(.0001)].set_index('model'),
         'nlp_audit':J('outputs/v2/models/nlp_context_audit.json')['history'],
         'no_text_audit':J('outputs/v2/models/no_text_context_audit.json')['history']}
    assert int(split_data.sum().sum())==14639597
    assert int(split_data[1].sum())==9566
    assert int(ctx['external_default'].loc['v2_nlp_context','TP'])==4516
    deck=Presentation();deck.slide_width=U(1600);deck.slide_height=U(900)
    builds=[dataset,split,preprocess,inputs,compare,architecture,learning,calibration,effect,limits]
    for build in builds:build(deck.slides.add_slide(deck.slide_layouts[6]),ctx)
    # Match the existing flat overview design instead of the default Office shadow.
    for slide in deck.slides:
        for item in slide.shapes:
            sppr=getattr(item._element,'spPr',None)
            if sppr is not None and not any(e.tag.endswith('effectLst') for e in sppr):
                sppr.append(OxmlElement('a:effectLst'))
            for effect_ref in item._element.xpath('./p:style/a:effectRef'):effect_ref.set('idx','0')
    deck.core_properties.title='LogGuard AI 모델 설계와 검증'
    deck.core_properties.subject='모델 부분만: 데이터·전처리·비교·구조·학습·평가·효과·한계'
    deck.core_properties.author='LogGuard AI 프로젝트팀'
    deck.core_properties.keywords='Windows, NLP, ByteAttentionEncoder, CNN, Transformer, GRU'
    deck.save(PPT)
    assert sha(OVERVIEW)==before_overview and sha(REFERENCE)==before_reference
    verify_frozen()
    paths=['outputs/full/dedale_split_counts.csv','outputs/full/dedale_join_audit.json',
           'outputs/v2/training_weights.json','configs/v2.json','tools/v2_input.py','tools/v2_model.py',
           'tools/v2_pipeline.py','outputs/v2/models/nlp_context_audit.json',
           'outputs/v2/models/no_text_context_audit.json','outputs/posttrain/benign_context_probe.csv',
           'outputs/posttrain/external_metrics.csv','outputs/posttrain/external_data_audit.json',
           'outputs/posttrain/external_summary.json','outputs/posttrain/external_retrospective_roc.csv',
           'outputs/release/operational_summary.json','outputs/final/frozen_artifacts.json']
    manifest={'presentation':PPT.relative_to(ROOT).as_posix(),'slides':N,
              'scope':'model section only; no cover, overview or application demonstration slides',
              'reference_pages_used_for_structure':list(range(7,16)),
              'reference_pdf_sha256':before_reference,'reference_content_reused':False,
              'existing_overview_sha256':before_overview,'existing_overview_unchanged':True,
              'training_performed':False,'inference_performed':False,'frozen_models_and_thresholds_verified':True,
              'slide_titles':['데이터 소개','데이터 분할','EDA 및 전처리','NLP 입력 구성','모델 탐색 및 비교',
                              '메인 모델링','학습과 모델 선택','경보 판정 및 평가','모델 사용 효과','기대효과와 한계'],
              'source_artifacts':[{'path':p,'sha256':sha(ROOT/p)} for p in paths],
              'pptx_sha256':sha(PPT),'visual_review_complete':False,
              'editable_charts':True,'validation':'PowerPoint rendering pending'}
    (OUT/'model_presentation_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'slides':N,'presentation':manifest['presentation'],'bytes':PPT.stat().st_size,
                      'training_performed':False,'overview_preserved':True},ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':main()
