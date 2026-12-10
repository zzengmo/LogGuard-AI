"""Build EDA review slides using measured, full-cache read-only audit results."""
import hashlib
import json
from pathlib import Path
import sys
import re

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'work/ppt_overview/vendor'))
import pandas as pd
import pyarrow.parquet as pq
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE,XL_MARKER_STYLE
from pptx.util import Pt
from pptx.oxml.xmlchemy import OxmlElement
import build_overview_ppt as ui
from build_visual_detail_ppt import T,L,R,dot,circle,put_notes,font_chart,BG,INK,TEAL,BLUE,AMBER,GRAY,PALE,FONT
from v2_input import clean,message_fields

OUT=ROOT/'output/ppt';WORK=ROOT/'work/ppt_eda';DATA=ROOT/'outputs/presentation_eda'
N=17


def J(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def n(v):return f'{int(v):,}'
def pct(v):return f'{v:.2%}'


COLS=[
('uid','이벤트를 구분하는 키','중복·기록 연결','키 일부'),
('timestamp','이벤트 발생 시각(UTC)','시간 분할·순서','UTC 시각'),
('host','기록이 발생한 컴퓨터','동일 호스트 문맥','Host A'),
('channel','Windows 로그 채널','v2 범주 입력','Sysmon/Operational'),
('provider','이벤트를 남긴 제공자','v2 범주 입력','Microsoft-Windows-Sysmon'),
('event_code','제공자 안의 이벤트 번호','v2 범주 입력','1'),
('level','로그의 심각도 수준','v2 범주 입력','information'),
('process_name','현재 실행 프로그램 이름','실행 이미지 보조 관측','svchost.exe'),
('parent_name','현재 프로그램을 실행한 부모','부모 텍스트 관측','services.exe'),
('command','현재 프로그램의 실행 명령','명령 텍스트의 출처','실제 예시에서 발췌'),
('message','이벤트의 원문 메시지','v2 필드 재추출의 원문','최대 6,000자 저장'),
('parent_command','부모 프로그램의 실행 명령','부모 텍스트 관측','관측값 / 빈 문자열'),
('entity','현재 프로세스의 식별자','프로세스 관계 연결','<guid>'),
('parent_entity','부모 프로세스의 식별자','부모 관계 연결','<guid>'),
('pid_present','프로세스 ID의 관측 여부','캐시 보조 값(0/1)','1'),
('args_count','실행 명령의 인자 수','캐시 보조 수치','4.0'),
('label','제공 목록으로 연결한 표시','학습 목표·입력과 분리','0 / 1 / 2'),
]


def base(sl,i,title,sub,source,appendix=False):
    sl.background.fill.solid();sl.background.fill.fore_color.rgb=ui.rgb(BG)
    T(sl,100,34,1400,29,'DATA AUDIT  /  '+('상세 부록' if appendix else '데이터 구조와 EDA'),18,TEAL,True)
    T(sl,100,86,1400,64,title,39,INK,True)
    T(sl,100,173,1400,64,sub,25,GRAY)
    L(sl,100,248,1500,248,PALE,1)
    T(sl,100,820,1400,24,'근거: '+source,13,GRAY)
    T(sl,100,855,1120,26,'LogGuard AI · 공개 DEDALE 두 호스트 · 추출 캐시 전수 EDA',15,GRAY)
    T(sl,1280,855,220,26,f'EDA {i:02} / {N:02}',15,GRAY,align=ui.PP_ALIGN.RIGHT)


def foot(sl,value,y=772,size=22):T(sl,100,y,1400,47,value,size,GRAY)
def note(sl,body):put_notes(sl,body)


def table(sl,y,heads,rows,widths,rh=70,size=23):
    x=100
    for w,h in zip(widths,heads):T(sl,x+8,y,w-16,39,h,21,TEAL,True);x+=w
    L(sl,100,y+46,1500,y+46,PALE,2)
    for i,row in enumerate(rows):
        yy=y+59+i*rh;x=100
        for w,value in zip(widths,row):T(sl,x+8,yy,w-16,rh-10,str(value),size);x+=w
        L(sl,100,yy+rh-8,1500,yy+rh-8,PALE,1)


def label(sl,x,y,num,title,sub):
    T(sl,x,y,440,98,num,68,TEAL,True)
    T(sl,x,y+110,440,44,title,29,INK,True)
    T(sl,x,y+172,440,71,sub,23,GRAY)


def compact_event(row):
    p=row.provider
    if p=='Microsoft-Windows-Sysmon':name='Sysmon'
    elif p=='Microsoft-Windows-Security-Auditing':name='Security'
    elif 'PowerShell' in p:name='PowerShell'
    else:name=p.replace('Microsoft-Windows-','')
    return f'{name} · ID {row.event_code}'


def p01(sl,c):
    s=c['summary']
    base(sl,1,'이벤트 1,464만 행을 17개 컬럼으로 확인했습니다','분석 대상: DEDALE 라벨 제공 두 호스트의 추출 직후 캐시','summary.json · full/archive_coverage.json')
    label(sl,100,294,n(s['rows']),'행 = 이벤트 한 건','독립 공격 횟수와 다름')
    label(sl,660,294,'17','컬럼 = 기록의 속성','14개 문자열 + 3개 숫자형')
    T(sl,1130,294,369,98,'672',68,BLUE,True);T(sl,1131,404,369,44,'시간 단위 파일',29,INK,True)
    T(sl,1131,466,369,75,'관측 있음 308개\n빈 파일 364개',23,GRAY)
    L(sl,100,604,1500,604,PALE,2)
    T(sl,100,654,1400,70,'실제 관측: 2024.12.23 08:04 ~ 2025.01.19 18:06 UTC',31,TEAL,True)
    foot(sl,'새 학습·모델 추론·원본 재추출 없이 저장 캐시 전 행을 읽어 집계했습니다.')
    note(sl,'672개 Parquet 파일의 14,640,624행을 표집 없이 확인했습니다. 빈 364개 파일은 실제 행이 0인 캐시 파일이며, 기존 추출 감사에서도 원본 scanned_lines가 0인 파일 수가 동일합니다. 빈 파일을 손상이나 수집기 장애로 단정하지 않습니다. 분석 단위는 원본에서 평탄화한 17컬럼이며 v2의 최종 입력 행렬이 아닙니다.')


def p02(sl,c):
    base(sl,2,'실제 행을 펼쳐 보면, 값과 빈 문자열이 함께 있습니다','동일 프로그램의 반복 기록도 시각과 UID가 다르면 별개 이벤트입니다','public_safe_display_examples.json')
    rows=[]
    for r in c['examples']:
        rows.append([r['timestamp'].replace('T','\n').replace('Z',''),r['host'],r['event_code'],r['process_name'],r['parent_name'] or '빈 문자열',r['command_display'],str(r['label'])])
    table(sl,292,['timestamp (UTC)','host','event_code','process_name','parent_name','command','label'],rows,[230,120,155,230,230,335,100],rh=112,size=22)
    T(sl,100,730,1390,65,'실제 캐시 17컬럼 중 7개 발췌 · 호스트 별칭 · 명령 일부·식별자 마스킹 · 원문 전체는 표시하지 않음',22,GRAY)
    note(sl,'실제 공개 DEDALE 캐시에서 가져온 안전한 관측 예시입니다. 호스트는 Host A/B로 바꾸고 UID는 일부만 표시하며, 명령은 표시용으로 정규화·발췌했습니다. 표의 빈 문자열은 없거나 빈 관측을 의미하며 숫자 0과 구분합니다. label 0은 제공 공격 목록에 없는 배경 표시로, 해당 프로그램의 무해성을 별도로 판정한 값이 아닙니다.')


def dictionary(sl,c,index,subset,title):
    base(sl,index,title,'컬럼의 의미와 사용 위치를 구분합니다. 저장된 17개 컬럼을 모두 모델에 넣지는 않습니다.','column_dictionary.csv · tools/full_extract.py · tools/v2_input.py')
    y0=292
    for x,w,v in [(100,270,'컬럼 · 저장 타입'),(390,380,'무슨 값인가'),(800,340,'사용 위치'),(1170,330,'예시 / 표시 방식')]:T(sl,x,y0,w,40,v,22,TEAL,True)
    L(sl,100,340,1500,340,PALE,2)
    for i,item in enumerate(subset):
        name,meaning,role,example=item;yy=359+i*68
        T(sl,100,yy,265,32,name,23,INK,True)
        T(sl,101,yy+34,260,24,c['q'].loc[name,'dtype'],15,GRAY)
        T(sl,390,yy,380,61,meaning,23)
        T(sl,800,yy,340,61,role,22,TEAL)
        if name=='timestamp':example=c['examples'][0]['timestamp'].replace('T','\n')
        if name=='uid':example=c['examples'][0]['uid']
        if name=='command':example='svchost.exe … / 빈 문자열'
        T(sl,1170,yy,330,61,example,21,GRAY)
        L(sl,100,yy+63,1500,yy+63,PALE,1)
    foot(sl,'타입은 Parquet 저장 타입 · 예시는 축약·마스킹 또는 허용값 범위를 표시',y=778,size=20)
    note(sl,'전체 컬럼 사전의 일부입니다. '+ '; '.join(f'{r[0]}: {r[1]} / {r[2]}' for r in subset)+'. pid_present와 args_count는 이 캐시의 보조 컬럼이며 v2의 9개 수치 입력과 같은 목록이 아닙니다. timestamp는 저장상 문자열이고 이번 EDA에서 UTC 시각 파싱을 별도로 확인했습니다.')


def p06(sl,c):
    base(sl,6,'중복은 추출 당시와 현재 캐시를 나눠 확인했습니다','명령이 같다는 이유만으로 서로 다른 이벤트를 삭제하지 않습니다.','summary.json · full/dedale_extraction_audit.csv')
    label(sl,100,296,'89,246','기존 추출 중 제외한 중복','같은 시간 파일 안의 이벤트 키 기준')
    label(sl,830,296,'0','현재 캐시의 추가 UID 중복','14,640,624개 UID를 전체 비교')
    L(sl,100,607,1500,607,PALE,2)
    T(sl,100,649,1400,61,'키: host + channel + provider + record ID + timestamp + EventID',27,TEAL,True)
    foot(sl,'모든 UID가 유일하므로 UID를 포함한 17컬럼 전체가 같은 중복 행도 0건입니다.',y=751)
    note(sl,'과거 감사 CSV의 duplicates 합계는 89,246건입니다. 이는 입력 시간 파일 안에서 동일 이벤트 키로 제거한 횟수입니다. 이번에는 남은 전체 캐시의 UID 64자리 hex를 손실 없이 32바이트로 디코딩하고 전체 정렬 후 인접 동일 값을 비교했습니다. 추가 중복 초과 행 0건, 중복 그룹 0개였습니다. record ID가 없는 경우 키 생성에 message를 추가합니다. 서로 다른 시각의 같은 명령은 행위 순서를 구성하므로 중복으로 취급하지 않습니다.')


def p07(sl,c):
    base(sl,7,'NULL이 0이어도, 빈 관측은 많이 남아 있습니다','빈값 = NULL + 빈 문자열 + 공백만 있는 문자열 · 숫자 0은 유효한 값','column_quality.csv · summary.json')
    total_null=int(c['q']['null'].sum());blank=int(c['q']['empty_string'].sum());space=int(c['q']['whitespace_only'].sum())
    for x,value,title,desc,col in [(100,n(total_null),'NULL 셀','저장된 NULL 개수',TEAL),(590,n(blank),'빈 문자열 셀','여러 컬럼을 합친 셀 수',AMBER),(1080,n(space),'공백만 있는 셀','문자열 trim 후 확인',BLUE)]:
        T(sl,x,298,420,91,value,61,col,True);T(sl,x,414,420,45,title,30,col,True);T(sl,x,481,420,82,desc,24,GRAY)
    L(sl,100,614,1500,614,PALE,2)
    T(sl,100,654,1400,70,'필수 관측 검사: 시각 파싱 실패 0 · 시간 파일 불일치 0 · UID 형식 오류 0',29,TEAL,True)
    foot(sl,'원본의 필드 누락과 NULL은 추출 시 빈 문자열로 합쳐질 수 있습니다. 원본 NULL 개수와 다릅니다.',size=20)
    note(sl,'빈 문자열 합계는 셀 개수이며 빈 행 수가 아닙니다. 한 행에서 여러 컬럼이 비면 여러 번 집계됩니다. literal none/null/nan은 별도로 세었고 모두 0건입니다. 숫자형 pid_present 0, args_count 0, label 0은 결측 처리하지 않았습니다. 타입별 NULL·빈 문자열·공백만 있는 값의 전수 집계는 CSV와 부록에 있습니다. 정답의 진실성이나 모든 로그의 안전성을 검사한 결과는 아닙니다.')


def p08(sl,c):
    base(sl,8,'17개 컬럼의 빈값 비율을 직접 확인했습니다','분모: 14,640,624행 · 추출 캐시 컬럼 기준','column_quality.csv')
    for i,(col,_,_,_) in enumerate(COLS):
        row=c['q'].loc[col];yy=285+i*28
        T(sl,100,yy,300,28,col,18,INK,col in ['command','parent_name','message'])
        R(sl,440,yy+5,820,16,'E4EBEE')
        if row.missing_rate>0:R(sl,440,yy+5,820*row.missing_rate,16,AMBER if row.missing_rate>.9 else TEAL)
        T(sl,1310,yy-1,190,30,pct(row.missing_rate),20,AMBER if row.missing_rate>.9 else GRAY,True,ui.PP_ALIGN.RIGHT)
    foot(sl,'캐시의 command가 비어도 message에서 명령을 다시 읽을 수 있음 · 모델 최종 결측률과는 구분',y=780,size=20)
    note(sl,'parent_name, parent_command, parent_entity는 99.51%, command는 99.36%, process_name은 22.49%, entity는 22.35%가 비어 있습니다. 나머지 11개 컬럼은 이번 정의로 빈값이 없습니다. raw cache의 직접 부모 컬럼 결측을 모델에 결합된 부모 문맥 부재율로 해석하지 않습니다. v2는 메시지에서 관측 필드를 다시 읽고 과거 관계도 연결합니다. 이번 EDA는 v2 입력을 전수 재생성하지 않았습니다.')


def p09(sl,c):
    base(sl,9,'같은 빈값도 이벤트 종류에 따라 의미가 다릅니다','셀 값: 해당 이벤트 종류 안의 빈값 비율 · 전체 비율과 구분','event_distribution.csv')
    choices=[('Microsoft-Windows-Sysmon',1),('Microsoft-Windows-Sysmon',7),('Microsoft-Windows-Sysmon',26),('Microsoft-Windows-Security-Auditing',4624),('Microsoft-Windows-PowerShell',4104)]
    cols=['command','message','entity','parent_entity']
    for j,col in enumerate(cols):T(sl,570+j*232,282,220,41,col,21,TEAL,True,ui.PP_ALIGN.CENTER)
    for i,(provider,code) in enumerate(choices):
        row=c['events'].loc[(c['events'].provider==provider)&(c['events'].event_code==code)].iloc[0];yy=353+i*77
        T(sl,100,yy,460,39,compact_event(row),25,INK,True);T(sl,101,yy+37,450,29,'n = '+n(row.rows),18,GRAY)
        for j,col in enumerate(cols):
            value=row[col+'_missing']/row.rows;fill='F3E6D4' if value>.5 else 'DCEEF0'
            R(sl,572+j*232,yy,214,62,fill);T(sl,578+j*232,yy+14,202,40,pct(value),25,AMBER if value>.5 else TEAL,True,ui.PP_ALIGN.CENTER)
    foot(sl,'필드 부재 자체를 악성 또는 손상으로 판정하지 않음 · provider/채널이 다르면 같은 ID도 다른 종류',size=20)
    note(sl,'그림은 원본에서 평탄화한 캐시의 컬럼별 관측 여부입니다. Sysmon ID 1에는 명령과 직접 부모 필드가 있는 반면, 다른 이벤트는 일부 필드가 채워지지 않을 수 있습니다. PowerShell 4104에서 command/entity가 빈다고 스크립트 자체가 없다는 뜻은 아닙니다. 스크립트 내용은 message에 있을 수 있습니다. 실제 결합 모델의 문맥 보유 상태나 원본 스키마 오류율로 바꾸어 표현하지 않습니다.')


def p10(sl,c):
    base(sl,10,'이벤트 종류의 양도 균등하지 않습니다','channel + provider + event_code를 묶어 집계한 상위 7종류','event_distribution.csv')
    rows=c['events'].head(7);maxn=float(rows.rows.max());total=c['summary']['rows']
    for i,(_,row) in enumerate(rows.iterrows()):
        yy=295+i*60;T(sl,100,yy,325,43,compact_event(row),25,INK,True)
        R(sl,450,yy+5,760*row.rows/maxn,29,TEAL if i<3 else BLUE)
        T(sl,1240,yy,260,42,f'{n(row.rows)} · {row.rows/total:.1%}',22,GRAY,align=ui.PP_ALIGN.RIGHT)
    foot(sl,f'총 {len(c["events"])}개 종류 · 상위 7종류가 전체의 {rows.rows.sum()/total:.2%} · 나머지 {n(total-rows.rows.sum())}건',size=22)
    note(sl,'같은 이벤트 ID를 제공자와 채널 구분 없이 합치지 않았습니다. 상위 종류가 특정 로그 제공자에 집중돼 있어 전체 로그가 많아도 다양한 관측·공격 사례를 배웠다고 주장할 수 없습니다. 이 그래프는 전체 라벨 범위 이벤트의 빈도이고, 앞선 상세판의 공격 표시 학습 이벤트 ID 그룹 구성비와는 다른 분모입니다.')


def p11(sl,c):
    base(sl,11,'호스트별 로그량과 공격 표시의 비중이 다릅니다','Host A/B는 공개 실험 호스트를 표시한 별칭입니다.','host_label_counts.csv')
    host=c['host'];totals=host.groupby('host').rows.sum();positives=host[host.label==1].set_index('host').rows
    keys=sorted(totals.index)
    for x,title,values in [(100,'전체 관측 이벤트',totals),(850,'공격 표시 class 1',positives)]:
        T(sl,x,290,650,46,title,31,TEAL,True)
        for i,key in enumerate(keys):
            yy=390+i*155;v=int(values[key]);share=v/values.sum()
            T(sl,x,yy,180,43,'Host '+('A' if i==0 else 'B'),26,INK,True)
            R(sl,x+170,yy+3,420*share,32,TEAL if i==0 else AMBER)
            T(sl,x+170,yy+61,470,50,f'{n(v)}건  ({share:.2%})',29,TEAL if i==0 else AMBER,True)
    foot(sl,'두 호스트만의 제공 라벨 범위 · 다른 PC의 정상 라벨을 임의로 만들지 않았습니다.',size=22)
    note(sl,'호스트별 전체 행 수와 class 1 행 수를 서로 다른 분모로 표시했습니다. 공격 표시가 특정 호스트에 더 많이 모여 있으며 호스트 분포 차이를 고려해야 합니다. 이 그림만으로 새 호스트 일반화나 학습/시험 호스트 제외 성능을 증명하지 않습니다. 원래 UTC 분할은 유지합니다.')


def p12(sl,c):
    base(sl,12,'날짜별로도 관측량을 확인했습니다','28일의 일별 이벤트 수 · 단위: 만 건 · UTC 날짜 기준','daily_counts.csv · summary.json')
    daily=c['daily'].groupby('date').rows.sum().sort_index();ds=CategoryChartData();ds.categories=[str(d)[5:].replace('-','/') for d in daily.index]
    ds.add_series('일별 이벤트 수 (만 건)',[int(v)/10000 for v in daily])
    chart=sl.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS,ui.U(100),ui.U(292),ui.U(1395),ui.U(421),ds).chart
    chart.has_legend=False;chart.has_title=False;chart.value_axis.minimum_scale=0;chart.value_axis.maximum_scale=80;chart.value_axis.major_unit=20
    chart.series[0].format.line.color.rgb=ui.rgb(TEAL);chart.series[0].format.line.width=Pt(2.8);chart.series[0].marker.style=XL_MARKER_STYLE.CIRCLE;chart.series[0].marker.size=4
    for a in [chart.category_axis,chart.value_axis]:a.tick_labels.font.name=FONT;a.tick_labels.font.size=Pt(17)
    ca=chart._chartSpace.xpath('.//c:catAx')[0];skip=OxmlElement('c:tickLblSkip');skip.set('val','4');ca.append(skip);font_chart(chart)
    T(sl,105,731,1388,60,f'일별 최소 {n(daily.min())}건 · 최대 {n(daily.max())}건 · 672개 시간 파일 중 행이 있는 파일 308개',24,TEAL,True)
    note(sl,'날짜별 모든 라벨을 합한 행 수입니다. 시각 파싱 실패와 파일 시간대 불일치는 각각 0건입니다. 672개 시간 파일 중 364개는 행이 없는 파일로, 하루 종일 관측된 자료라는 뜻은 아닙니다. 빈 파일을 Windows 실시간 수집기의 장애로 해석하지 않습니다. 시각은 저장상 문자열이며 그래프를 만들 때 UTC 날짜로 그룹화했습니다.')


def p13(sl,c):
    base(sl,13,'라벨 분포를 세 클래스로 나눠 확인했습니다','원본 캐시의 class 0·1·2 모두 포함 · 분모 14,640,624행','host_label_counts.csv · full/dedale_join_audit.json')
    labels=c['host'].groupby('label').rows.sum();total=int(labels.sum());rare=int(labels[1]+labels[2])
    T(sl,100,290,1390,44,'전체 구성비',29,TEAL,True)
    x=100
    for k,col in [(0,TEAL),(1,AMBER),(2,BLUE)]:
        w=1400*labels[k]/total;R(sl,x,359,w,52,col);x+=w
    for i,(k,title,col) in enumerate([(0,'배경',TEAL),(1,'공격 표시',AMBER),(2,'수반 표시',BLUE)]):
        x=100+i*477;T(sl,x,446,430,43,f'class {k} · {title}',27,col,True);T(sl,x,508,430,66,n(labels[k]),44,col,True)
    L(sl,100,612,1500,612,PALE,1)
    T(sl,100,650,1400,65,f'확대: class 1·2 합계 {n(rare)}건 중 1은 {labels[1]/rare:.2%}, 2는 {labels[2]/rare:.2%}',28,INK,True)
    R(sl,100,724,1400*labels[1]/rare,27,AMBER)
    R(sl,100+1400*labels[1]/rare,724,1400*labels[2]/rare,27,BLUE)
    foot(sl,'class 0은 제공 공격 목록 밖의 배경 · class 2는 이진 목표에서 제외하고 문맥에는 허용',size=22)
    note(sl,'이번 EDA는 class 2를 포함한 추출 캐시 전체 14,640,624행입니다. 배경 14,630,031건, class 1 9,566건, class 2만 있는 1,027건입니다. 전부 배경으로 분류해도 높은 정확도가 나오는 불균형 상태이므로 실제 탐지 평가에는 재현율과 FPR을 함께 봅니다. 모델 학습의 이진 목표에서는 class 2를 제외한 14,639,597행을 사용하므로 분모가 다릅니다. 공격 이벤트 수를 독립 공격 수로 부르지 않습니다.')


def p14(sl,c):
    base(sl,14,'원문 메시지의 길이는 일정하지 않습니다','message의 문자 수 분포 · 모델 입력의 바이트 수와 단위가 다릅니다.','text_length_histogram.csv · column_quality.csv')
    rows=c['hist'][(c['hist'].column=='message')&(c['hist'].low>=1)&(c['hist'].low<=6000)].copy();maxn=rows.rows.max()
    for i,(_,r) in enumerate(rows.iterrows()):
        yy=285+i*49;label_=f'{int(r.low):,}–{int(r.high_exclusive)-1:,}' if r.low!=6000 else '6,000 (저장 상한)'
        T(sl,100,yy,320,38,label_,23,INK,True);R(sl,446,yy+4,820*r.rows/maxn,25,TEAL if r.low<6000 else AMBER)
        T(sl,1285,yy-1,215,38,n(r.rows),22,GRAY,align=ui.PP_ALIGN.RIGHT)
    foot(sl,'평균 607.8자 · 상한 길이 6,000자인 메시지 298건 · 실제 잘리기 전 길이는 캐시로 복구할 수 없음',size=20)
    note(sl,'원문 message는 14,640,624행 모두 비어 있지 않지만 길이가 크게 다릅니다. 평균은 약 607.8자이며 최대는 저장 상한인 6,000자입니다. 길이 6,000인 298행이 실제로 모두 잘렸다고 확정하지 않고 잘림 가능 표지로 취급합니다. 원래 입력 전처리는 message를 최대 6,000자로 캐시합니다. 이 문자 수를 UTF-8 512바이트와 같은 단위로 비교하지 않습니다. 히스토그램은 표본이 아닌 전수 집계입니다.')


def p15(sl,c):
    base(sl,15,'EDA 결과를 현재 전처리·평가 기준으로 연결했습니다','발견한 사실 → 해석 → 현재 적용한 처리','column_quality.csv · summary.json · frozen v2 code')
    rows=[['중복 89,246건 제외','같은 이벤트의 재수집','이벤트 키로 중복 확인'],
        ['캐시 command 빈값 99.36%','종류별 필드 차이·재추출 가능','message 관측 재추출 + 유무 수치'],
        ['공격 표시·호스트 분포 편중','정확도만으로 판단 어려움','가중 학습 + 고정 외부 비교'],
        ['메시지 길이 다양·저장 상한','길이 제한에 따른 정보 손실','입력 예산·잘림 한계 공개']]
    table(sl,294,['확인한 사실','해석','현재 처리·검증'],rows,[445,425,530],rh=98,size=25)
    foot(sl,'이번 작업은 EDA와 발표자료 보강입니다. 기존 입력·가중치·임계값·성능 수치는 유지했습니다.',size=21)
    note(sl,'이번에 새 결측 대체나 새 모델 학습을 수행한 것이 아닙니다. 전체 캐시를 읽어 사실을 점검한 뒤 기존 추출·v2 입력 설계·학습/평가 기준과 연결했습니다. 직접 부모 컬럼이 비었다고 모델의 연결 문맥도 모두 없다고 단정하지 않습니다. 모든 빈값을 삭제하거나 평균으로 채우지 않았습니다. 모델 변경이나 재학습이 필요하면 별도 연구 단계에서 수행해야 합니다.')


def p16(sl,c):
    base(sl,16,'컬럼별 빈값 집계 원표','빈값은 셀 단위 집계 · 숫자 0은 결측으로 세지 않음','column_quality.csv',True)
    heads=['컬럼','NULL','빈 문자열','공백만','빈값 비율'];widths=[390,190,350,230,240];x=100
    for w,h in zip(widths,heads):T(sl,x,280,w-10,33,h,20,TEAL,True);x+=w
    L(sl,100,322,1500,322,PALE,1)
    for i,(col,*_) in enumerate(COLS):
        row=c['q'].loc[col];yy=332+i*25;vals=[col,n(row['null']),n(row.empty_string),n(row.whitespace_only),pct(row.missing_rate)];x=100
        for w,v in zip(widths,vals):T(sl,x,yy,w-10,27,v,18,INK);x+=w
    note(sl,'全 컬럼의 NULL, 빈 문자열, 공백만 있는 값, 전체 빈값 비율의 원표입니다. CSV에는 각 컬럼의 문자 길이, literal none/null/nan 개수, 타입 등도 포함돼 있습니다. 숫자형에는 빈 문자열 개념을 적용하지 않고 NULL만 검사했습니다. 한 행의 여러 필드가 비면 각각 별도 셀로 집계했습니다.')


def p17(sl,c):
    base(sl,17,'검사 범위와 재현 근거','원본·모델은 보존하고 별도 EDA 결과만 생성했습니다.','outputs/presentation_eda/ · tools/audit_presentation_eda.py',True)
    rows=[['검사 단위','DEDALE 두 호스트 · 추출 캐시 672파일 · 전 행'],['중복 기준','전체 UID 정확 비교 · 이전 추출 감사는 별도'],
        ['빈값 기준','NULL + 빈 문자열 + 공백만 · 원본 NULL과는 구분'],['분포 기준','제공자·채널·ID / 호스트 / UTC 날짜 / 라벨'],
        ['행 예시','공개 관측 발췌 · 호스트 별칭·식별자 마스킹'],['보존 확인','원본 파일 크기·수정시각 / 모델·정책 SHA-256 일치']]
    table(sl,290,['항목','범위·기준'],rows,[310,1090],rh=67,size=25)
    foot(sl,'CSV 원표·전수 집계 코드·검사 요약·컬럼 사전을 전달 ZIP에 포함',size=23)
    note(sl,'이 자료는 v2 학습 전처리 파이프라인을 다시 실행하지 않았습니다. 저장된 원본 캐시의 집계만 수행했으며 학습, 모델 추론, 원본 재추출, 입력 캐시 재구축은 없습니다. 결과 파일 목록은 summary.json, column_quality.csv, column_dictionary.csv, event_distribution.csv, host_label_counts.csv, daily_counts.csv, text_length_histogram.csv입니다. 원본 JSON의 누락과 NULL 구분은 기존 추출 캐시에서 복구할 수 없음을 명시합니다.')


def main():
    WORK.mkdir(exist_ok=True,parents=True);baseline=WORK/'preserved_presentations.json'
    if not baseline.exists():baseline.write_text(json.dumps({str(p.relative_to(ROOT)):sha(p) for p in OUT.iterdir() if p.suffix in {'.pptx','.pdf'}},indent=2),encoding='utf-8')
    s=J(DATA/'summary.json');assert s['state']=='complete' and s['global_uid_duplicate_excess']==0
    q=pd.read_csv(DATA/'column_quality.csv').set_index('column');assert list(q.index)==[r[0] for r in COLS]
    examples=J(DATA/'public_safe_examples.json')['examples']
    # A tiny safe public example lookup; never export entire raw commands or messages.
    pf=ROOT/'work/full/raw'/f"{examples[0]['timestamp'][:13]}.parquet"
    source=pq.read_table(pf,columns=['uid','command','message','entity','parent_entity']).to_pylist()
    by_prefix={str(r['uid'])[:12]:r for r in source}
    for e in examples:
        r=by_prefix[e['uid'][:12]]
        if not r['command']:e['command_display']='빈 문자열'
        else:
            value=clean(r['command']);value=re.sub(r'c:\\windows\\system32\\','',value)
            e['command_display']=value if len(value)<=55 else value[:52]+'…'
        fields=message_fields(r['message']);e['safe_message_excerpt']='; '.join(k+'='+clean(fields[k]) for k in ['image','imageloaded'] if k in fields)[:160]
    (DATA/'public_safe_display_examples.json').write_text(json.dumps({'note':'Public rows; displayed values shortened/masked. Not a performance example.','examples':examples},ensure_ascii=False,indent=2),encoding='utf-8')
    pd.DataFrame([{'column':col,'dtype':q.loc[col,'dtype'],'meaning_ko':meaning,'use_ko':role,'example_or_range':example,
                  'missing_rows':int(q.loc[col,'missing_total']),'missing_rate':float(q.loc[col,'missing_rate'])} for col,meaning,role,example in COLS]).to_csv(DATA/'column_dictionary.csv',index=False,encoding='utf-8-sig')
    c={'summary':s,'q':q,'examples':examples,'host':pd.read_csv(DATA/'host_label_counts.csv'),
        'events':pd.read_csv(DATA/'event_distribution.csv'),'daily':pd.read_csv(DATA/'daily_counts.csv'),'hist':pd.read_csv(DATA/'text_length_histogram.csv')}
    funcs=[p01,p02,lambda sl,c:dictionary(sl,c,3,COLS[:6],'컬럼 01 · 기록을 식별하고 종류를 구분합니다'),
        lambda sl,c:dictionary(sl,c,4,COLS[6:12],'컬럼 02 · 실행 내용과 원문을 담습니다'),
        lambda sl,c:dictionary(sl,c,5,COLS[12:],'컬럼 03 · 관계·관측 보조·정답을 구분합니다'),
        p06,p07,p08,p09,p10,p11,p12,p13,p14,p15,p16,p17]
    prs=Presentation();prs.slide_width=ui.U(1600);prs.slide_height=ui.U(900)
    prs.core_properties.title='LogGuard AI · 데이터 구조와 EDA 전수 검증';prs.core_properties.author='LogGuard AI'
    for fn in funcs:
        slide=prs.slides.add_slide(prs.slide_layouts[6]);fn(slide,c)
        for sh in slide.shapes:
            sppr=sh._element.find('{http://schemas.openxmlformats.org/presentationml/2006/main}spPr')
            if sppr is not None and sppr.find('{http://schemas.openxmlformats.org/drawingml/2006/main}effectLst') is None:sppr.append(OxmlElement('a:effectLst'))
            for e in sh._element.xpath('./p:style/a:effectRef'):e.set('idx','0')
    prs.save(str(WORK/'eda_draft.pptx'))
    assert all(sha(ROOT/p)==h for p,h in J(baseline).items())
    frozen=J(ROOT/'outputs/final/frozen_artifacts.json')['sha256'];assert all(sha(ROOT/p)==h for p,h in frozen.items())
    manifest={'slides':17,'main_slides':15,'appendix_slides':2,'covered_columns':[r[0] for r in COLS],
        'audit_rows':s['rows'],'historical_duplicates_removed':s['historical_extraction_removed_duplicate_rows'],
        'current_uid_duplicates':0,'scope':s['scope'],'font':'Pretendard','training_performed':False,'inference_performed':False,
        'frozen_artifacts_preserved':True,'older_presentations_preserved':True,'visually_reviewed':False,
        'sources':['outputs/presentation_eda/summary.json','outputs/presentation_eda/column_quality.csv','outputs/presentation_eda/column_dictionary.csv'],
        'new_generated_images':False,'design':'Native tables, exact-count bars, conditional missingness heatmap and editable daily chart; open layout.'}
    (OUT/'eda_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Built EDA 15 main + 2 appendix slides, all 17 columns documented; source/models preserved.')


if __name__=='__main__':main()
