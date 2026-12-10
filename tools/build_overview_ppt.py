"""Create only cover, contents and overview slides; never trains or runs models.

python-pptx is isolated in work/ppt_overview/vendor; the ML environment is unchanged.
"""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'work/ppt_overview/vendor'))
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE as S, MSO_CONNECTOR
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt

DEST=ROOT/'output/ppt'
DEST.mkdir(parents=True,exist_ok=True)
PPT=DEST/'LogGuard_AI_개요_발표자료.pptx'
TEMPLATE=Path('C:/Users/kdt66/Documents/카카오톡 받은 파일/LogGuard AI 보안 IT 디자인.pptx')

C={'bg':'F4F8FB','ink':'172635','muted':'5F7483','teal':'126D87','line':'D6E4EC',
   'soft':'E4F0F5','white':'FFFFFF','green':'22846B','blue':'3767A2','amber':'9B6A22',
   'amber_bg':'FBF2E3','dark':'122734','dark_muted':'B4CEDB','cyan':'72D5E8'}
CASE_SOURCES=[
    {'label':'MotherSphere · NIKKE PC launcher compromise',
     'url':'https://gist.github.com/MotherSphere/d6c049a09ba8ac3085c51ee9df24a4e5',
     'scope':'Launcher debug.log indicator; independent researcher analysis; November 2026.'},
    {'label':'BleepingComputer · 2026.11.04',
     'url':'https://www.bleepingcomputer.com/news/security/nikke-pc-game-launcher-hacked-to-spread-remote-access-data-stealing-malware/',
     'scope':'Corroborating reporting and distinction between agent execution and DLL loading.'},
    {'label':'Malwarebytes · 2026.11.05',
     'url':'https://www.malwarebytes.com/blog/news/2026/11/nikke-pc-launcher-compromise-put-players-passwords-and-personal-files-at-risk',
     'scope':'Supply-chain context and securing accounts from a clean device.'}]


def rgb(value):return RGBColor.from_string(C.get(value,value))
def U(value):return int(value*11430)  # 1600 × 900 design grid, original 20 × 11.25 inch deck


def text(slide,x,y,w,h,value,size=26,color='ink',bold=False,align=PP_ALIGN.LEFT,
         font='맑은 고딕',name=None):
    shape=slide.shapes.add_textbox(U(x),U(y),U(w),U(h))
    shape.name=name or value.replace('\n',' ')[:60]
    frame=shape.text_frame;frame.clear();frame.word_wrap=True
    frame.margin_left=frame.margin_right=frame.margin_top=frame.margin_bottom=0
    frame.auto_size=MSO_AUTO_SIZE.NONE;frame.vertical_anchor=MSO_ANCHOR.TOP
    for i,line in enumerate(str(value).split('\n')):
        p=frame.paragraphs[0] if i==0 else frame.add_paragraph()
        p.alignment=align;p.space_before=Pt(0);p.space_after=Pt(0);p.line_spacing=1.14
        r=p.add_run();r.text=line;r.font.name=font;r.font.size=Pt(size*.9)
        r.font.bold=bold;r.font.color.rgb=rgb(color)
        props=r._r.get_or_add_rPr()
        for key in ['ea','cs']:
            tag=OxmlElement('a:'+key);tag.set('typeface',font);props.append(tag)
    return shape


def shape(slide,x,y,w,h,fill='white',stroke=None,radius=False,kind=None,line_width=1):
    item=slide.shapes.add_shape(kind or (S.ROUNDED_RECTANGLE if radius else S.RECTANGLE),U(x),U(y),U(w),U(h))
    if radius:
        try:item.adjustments[0]=.09
        except (IndexError,AttributeError):pass
    if fill is None:item.fill.background()
    else:item.fill.solid();item.fill.fore_color.rgb=rgb(fill)
    if stroke is None:item.line.fill.background()
    else:item.line.color.rgb=rgb(stroke);item.line.width=Pt(line_width*.9)
    return item


def line(slide,x1,y1,x2,y2,color='teal',width=2,arrow=False,dash=False):
    item=slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,U(x1),U(y1),U(x2),U(y2))
    item.line.color.rgb=rgb(color);item.line.width=Pt(width*.9)
    ln=item._element.spPr.get_or_add_ln()
    if arrow:
        end=OxmlElement('a:tailEnd');end.set('type','triangle');end.set('w','sm');end.set('len','sm');ln.append(end)
    if dash:
        d=OxmlElement('a:prstDash');d.set('val','dash');ln.append(d)
    return item


def pill(slide,x,y,w,value,color='teal',fill='soft',size=17):
    shape(slide,x,y,w,34,fill,None,True)
    text(slide,x+10,y+5,w-20,25,value,size,color,True)


def base(slide,title,subtitle,index,subsection):
    for item in list(slide.shapes):item._element.getparent().remove(item._element)
    slide.background.fill.solid();slide.background.fill.fore_color.rgb=rgb('bg')
    text(slide,100,62,1080,58,title,44,bold=True)
    text(slide,1300,70,200,34,'01 개요  /  '+subsection,18,'teal',align=PP_ALIGN.RIGHT)
    line(slide,100,137,245,137,'teal',3)
    text(slide,100,163,1400,55,subtitle,27,'muted')
    text(slide,100,844,1000,26,'LogGuard AI  ·  자연어처리 기반 Windows 침해 징후 탐지',16,'muted')
    text(slide,1360,844,140,26,f'{index:02} / 08',16,'muted',align=PP_ALIGN.RIGHT)


def note(slide,value):slide.notes_slide.notes_text_frame.text=value


def icon(slide,kind,x,y,s=72,color='teal'):
    # Original editable pictograms; these are role illustrations, not vendor logos.
    scale=s/72
    def L(a,b,c,d,w=2):line(slide,x+a*scale,y+b*scale,x+c*scale,y+d*scale,color,w)
    def R(a,b,c,d,fill=None,typ=None):return shape(slide,x+a*scale,y+b*scale,c*scale,d*scale,fill,color,kind=typ,line_width=2)
    if kind=='windows':
        for a,b in [(7,7),(39,7),(7,39),(39,39)]:R(a,b,26,26,'soft')
    elif kind=='data':
        for pts in [[(21,9),(15,9),(15,28),(8,36),(15,44),(15,63),(21,63)],
                    [(51,9),(57,9),(57,28),(64,36),(57,44),(57,63),(51,63)]]:
            for a,b in zip(pts,pts[1:]):L(*a,*b)
        for j in range(3):L(28,27+j*9,44,27+j*9)
    elif kind=='chip':
        R(17,17,38,38,'soft');R(26,26,20,20,None)
        for j in [25,36,47]:
            L(j,7,j,17);L(j,55,j,65);L(7,j,17,j);L(55,j,65,j)
    elif kind=='chart':
        L(10,10,10,62);L(10,62,65,62)
        for a,b,h in [(19,41,17),(35,30,28),(51,15,43)]:R(a,b,9,h,'soft')
    elif kind=='database':
        R(9,9,54,54,'soft',S.CAN)
        L(10,29,62,29);L(10,45,62,45)
    elif kind=='browser':
        R(5,9,62,50,None);L(5,23,67,23)
        for a in [13,21,29]:shape(slide,x+a*scale,y+15*scale,3*scale,3*scale,color,kind=S.OVAL)
        text(slide,x+8*scale,y+29*scale,56*scale,30*scale,'</>',23*scale,color,True,PP_ALIGN.CENTER,font='Consolas')
    elif kind=='log':
        R(15,5,43,62,None)
        for j in range(4):L(24,22+j*10,49,22+j*10)
    elif kind=='eye':
        R(5,21,62,30,None,S.OVAL);R(28,28,16,16,'soft',S.OVAL);L(10,63,63,8,3)
    elif kind=='bell':
        pts=[(17,53),(22,45),(22,28),(25,18),(31,12),(36,10),(41,12),(47,18),(50,28),(50,45),(55,53),(17,53)]
        for a,b in zip(pts,pts[1:]):L(*a,*b)
        R(31,57,10,9,'soft',S.OVAL);R(33,3,6,7,'soft',S.OVAL)
    elif kind=='shield':
        item=R(13,5,47,60,'soft',S.PENTAGON);item.rotation=180
        L(24,34,33,43,3);L(33,43,52,23,3)


def cover(slide):
    # Reuse the supplied shield picture and editable brightness gradient.
    for item in list(slide.shapes):
        if item.shape_type==13 or item.name=='Background brightness':continue
        item._element.getparent().remove(item._element)
    text(slide,115,200,840,50,'LOGGUARD AI  /  PROJECT OVERVIEW',21,'teal',True,font='Segoe UI')
    text(slide,110,283,900,143,'LogGuard AI',104,'ink',True,font='Segoe UI')
    text(slide,116,442,930,150,'실시간 로그 읽기로 발견하는\nPC 침해 징후',49,'ink',True)
    text(slide,118,638,860,54,'자연어처리 기반 Windows 보완 탐지 시스템',26,'muted')
    line(slide,118,733,335,733,'teal',3)
    text(slide,118,763,850,36,'프로젝트 개요  ·  2026.12.04 – 12.14',22,'muted')
    note(slide,'표지. LogGuard AI는 Windows 로그의 명령·메시지 텍스트와 과거 실행 문맥에서 침해 징후를 찾는 보완 탐지 프로젝트입니다. 이번 자료는 표지, 목차와 01 개요의 여섯 소주제까지만 구성했습니다. 모든 해킹을 탐지하거나 기존 보안 제품보다 우수하다고 검증한 모델은 아닙니다.')


def contents(slide):
    base(slide,'목차','01 개요의 여섯 가지 질문으로 프로젝트를 소개합니다',2,'CONTENTS')
    text(slide,112,286,335,120,'01',88,'teal',True,font='Segoe UI')
    text(slide,115,399,340,83,'프로젝트 개요',48,'ink',True)
    text(slide,119,507,342,130,'왜 시작했고,\n무엇을 만들며,\n어떻게 완성할 것인가',28,'muted')
    line(slide,520,277,520,769,'line',2)
    items=[('01','주제 선정','인지하지 못한 침해에서, 사용자가 알아차리는 보안으로'),
           ('02','실제 사례','니케 런처 로그에 남은 원격제어 에이전트 실행 흔적'),
           ('03','프로젝트 설명','텍스트·문맥 분석과 사용자 경보를 연결하는 LogGuard AI'),
           ('04','일정표','12월 4일부터 14일까지, 단계별 개발·검증 계획'),
           ('05','개발 프로세스','단계별 설계와 검증 피드백으로 완성하는 개발 흐름'),
           ('06','사용 기술','수집·AI 분석·저장·화면을 구성하는 기술과 역할')]
    for i,(num,title,sub) in enumerate(items):
        y=269+i*85
        text(slide,581,y+2,73,39,'1.'+str(i+1),22,'teal',True,font='Segoe UI')
        text(slide,670,y,810,36,title,29,'ink',True)
        text(slide,671,y+40,810,32,sub,21,'muted')
        if i<5:line(slide,670,y+77,1480,y+77,'line',1)
    note(slide,'목차 01은 프로젝트 개요입니다. 주제 선정, 실제 사례, 프로젝트 설명, 일정표, 개발 프로세스, 사용 기술을 차례로 설명합니다. 이 여섯 항목은 모두 01 개요의 하위 주제이며 데이터·모델·실험 결과의 상세 발표 자료는 이번 요청에 포함하지 않았습니다.')


def motivation(slide):
    base(slide,'주제 선정','침해를 알아차리는 순간, 계정과 개인정보를 보호할 기회가 생깁니다',3,'1.1')
    text(slide,100,254,1410,116,'PC가 평소처럼 작동해도,\n사용자는 침해를 알아차리지 못할 수 있습니다.',43,'ink',True)
    cols=[('windows','겉으로는 정상','게임·브라우저·업무 도구는\n눈에 띄는 변화 없이 동작'),
          ('log','기록에 남는 흔적','명령·프로세스·접근 이력에\n의심 행동이 남을 수 있음'),
          ('shield','사용자의 대응','근거를 확인하고 안전한 기기에서\n비밀번호 변경·세션 종료·다중인증')]
    for i,(symbol,title,body) in enumerate(cols):
        x=100+i*478
        shape(slide,x,407,444,244,'white','line',True)
        icon(slide,symbol,x+25,432,64)
        text(slide,x+110,435,310,42,title,28,'teal',True)
        text(slide,x+28,527,390,90,body,25,'ink')
        if i<2:line(slide,x+450,529,x+472,529,'teal',3,True)
    shape(slide,100,693,1400,105,'soft',None,True)
    text(slide,129,711,1330,84,'“로그를 대신 읽고 의심 징후를 알려준다면,\n사용자의 대응을 앞당겨 2차 피해를 줄이는 데 도움이 되지 않을까?”',28,'teal',True)
    note(slide,'주제 선정 이유: 컴퓨터에 침해가 발생하더라도 사용자가 즉시 인지하지 못할 수 있다는 문제에서 시작했습니다. 보안 시스템이 모든 공격을 알아차리지 못한다는 일반적인 가능성에 초점을 둡니다. LogGuard AI가 기록을 읽고 근거를 제공하면 사용자는 상황을 검토한 뒤 안전한 다른 기기에서 비밀번호를 바꾸고 세션을 종료하거나 다중인증을 설정하는 대응을 할 수 있습니다. 비밀번호 변경만으로 이미 감염된 PC가 복구된다는 뜻은 아닙니다. 대응 맥락 출처: '+CASE_SOURCES[2]['url'])


def incident(slide):
    base(slide,'실제 사례','니케 PC 런처 침해 — 로그 속 문자열로 확인한 실행 흔적',4,'1.2')
    pill(slide,102,244,336,'2026년 11월 공개 분석·보도')
    text(slide,100,305,638,121,'정상 런처를 열었는데,\n외부 코드가 실행됐다면?',42,'ink',True)
    stages=[('01','공식 배포 자원 변조','런처가 불러오는 스크립트에 공격 코드 포함'),
            ('02','원격제어 에이전트 실행','사용자가 인지하지 못한 명령·파일 접근 가능'),
            ('03','로그에서 실행 흔적 확인','debug.log의 알려진 문자열로 관측 확인')]
    for i,(n,title,desc) in enumerate(stages):
        y=451+i*88
        shape(slide,101,y,46,46,'soft',None,True)
        text(slide,109,y+9,34,27,n,19,'teal',True,font='Segoe UI')
        text(slide,168,y-1,540,36,title,27,'ink',True)
        text(slide,168,y+40,545,34,desc,20,'muted')
    shape(slide,781,284,719,369,'dark',None,True)
    text(slide,813,309,655,38,'PUBLIC INDICATOR  /  APP LOG',20,'cyan',True,font='Consolas')
    line(slide,813,360,1468,360,'446272',1)
    text(slide,814,388,641,69,'Launcher\\intl_service\\debug.log',24,'dark_muted',font='Consolas')
    text(slide,814,477,640,68,'k2f_chan registered',36,'cyan',True,font='Consolas')
    text(slide,815,570,641,50,'원격제어 에이전트 실행을 나타내는 공개 지표',22,'white')
    text(slide,785,681,715,84,'이 사례의 핵심은 “로그로 침해 흔적을 알아차림”입니다.\n이 문자열만으로 실제 정보 탈취 범위까지 확정하지는 않습니다.',23,'ink')
    text(slide,101,760,1400,38,'사례는 앱 자체 로그입니다. 현재 Windows 이벤트 모델로 이 사건을 탐지했다고 검증한 결과는 아닙니다.',18,'muted')
    for i,(x,w) in enumerate([(102,650),(786,650)]):
        s=text(slide,x,803,w,28,'출처 '+str(i+1)+': '+CASE_SOURCES[i]['label'],15,'teal')
        s.text_frame.paragraphs[0].runs[0].hyperlink.address=CASE_SOURCES[i]['url']
    note(slide,'실제 사례는 2026년 11월 공개된 승리의 여신: 니케 PC 런처 침해입니다. 연구자의 정적 분석과 보도는 런처가 사용하는 공식 배포 스크립트의 변조 및 원격제어 에이전트 유입을 설명합니다. debug.log의 k2f_chan registered는 에이전트가 실행된 흔적으로 제시됐으며, 이 문자열만으로 별도 DLL 로드나 실제 탈취 피해를 모두 확정할 수 없습니다. 이것은 Windows 이벤트 로그가 아니라 앱 자체 로그이며, 우리 모델의 해당 사건 탐지를 검증한 자료가 아닙니다.\n\n출처:\n'+'\n'.join(s['label']+'\n'+s['url'] for s in CASE_SOURCES[:2]))


def project(slide):
    base(slide,'프로젝트 설명','로그를 읽고, 실행 문맥을 연결하고, 사용자의 검토와 대응을 돕습니다',5,'1.3')
    text(slide,100,245,1400,65,'LogGuard AI의 입력부터 사용자 알림까지',41,'ink',True)
    steps=[('windows','로그 수집','Sysmon · Security\nPowerShell 이벤트 로그','구현'),
           ('chip','NLP·문맥 분석','명령·메시지 텍스트\n과거 이력·부모 문맥','구현'),
           ('log','근거 저장·검토','원본·점수·관련 프로세스\n사건·UTC 5분 구간','구현'),
           ('bell','사용자 알림','의심 행동·경로·시각\nWindows 알림·상세 보기','추가 목표')]
    for i,(symbol,title,desc,status) in enumerate(steps):
        x=100+i*358
        shape(slide,x,350,326,309,'white','line',True)
        icon(slide,symbol,x+28,377,65)
        pill(slide,x+207,382,96,status,'amber' if i==3 else 'teal','amber_bg' if i==3 else 'soft',15)
        text(slide,x+28,466,275,46,title,30,'teal',True)
        text(slide,x+28,536,280,92,desc,22,'ink')
        if i<3:line(slide,x+331,503,x+352,503,'teal',3,True)
    shape(slide,100,703,1400,102,'soft',None,True)
    text(slide,126,719,310,39,'사용자에게 전달할 정보',24,'teal',True)
    text(slide,455,719,1015,78,'무엇이 실행됐는가  ·  관측된 파일 경로는 어디인가\n어떤 행동이 기록됐는가  ·  어떤 근거로 경보했는가',25,'ink')
    note(slide,'현재 구현은 읽기 전용 Windows 수집, v1/v2 저장 모델 추론, 로컬 SQLite 저장, 웹 상세 화면, 프로세스 관계 검토 및 UTC 5분 구간입니다. 사용자가 제안한 실행 즉시 자동 감시, Windows 기본 알림, 경로와 설명 표시 강화는 추가 개발 목표입니다. 현재 모델은 의심 점수를 출력하며 모든 공격 유형을 분류하는 모델은 아닙니다. 관측 경로가 없으면 확인 불가로 표시하고 정상 프로그램을 악성 파일로 확정하지 않습니다. 기존 보안 제품과의 우열이나 이 사례의 실제 탐지는 검증하지 않았습니다. 이번 PPT 작성은 모델·가중치·임계값을 바꾸거나 학습하는 작업이 아닙니다. 근거: tools/full_service.py, full_windows.py, v2_model.py, full_review.py, outputs/final/integration_summary.json.')


def schedule(slide):
    base(slide,'일정표','2026.12.04 – 12.14  |  기획부터 검증·시연까지 11일의 진행안',6,'1.4')
    pill(slide,102,243,329,'발표용 계획안 · 실제 진행에 맞춰 조정',size=15)
    x0=548;cw=84;y0=314;rh=67
    text(slide,110,y0,400,34,'단계 / 주요 산출물',23,'teal',True)
    for j in range(11):
        x=x0+j*cw
        shape(slide,x,y0-5,cw-2,46,'soft')
        text(slide,x+4,y0+5,cw-10,30,f'12/{4+j}',18,'teal',True,PP_ALIGN.CENTER,font='Segoe UI')
    tasks=[('기획·문제 정의','주제·사용 시나리오',4,5,'teal'),
           ('데이터·라벨 점검','출처·정답 연결·시간 분할',5,7,'blue'),
           ('NLP·문맥 모델 검증','학습 결과·기준·외부 비교',7,9,'teal'),
           ('실시간 앱·알림 통합','수집·경로·사용자 알림',9,12,'green'),
           ('통합 테스트·오탐 점검','반복 알림·결측·권한 확인',12,13,'blue'),
           ('발표·시연 준비','PPT·실행본·발표 리허설',13,14,'teal')]
    for i,(title,sub,start,end,color) in enumerate(tasks):
        y=y0+62+i*rh
        if i%2==0:shape(slide,100,y-4,1400,rh,'EDF4F8')
        text(slide,111,y+3,404,32,title,24,'ink',True)
        text(slide,112,y+36,411,27,sub,17,'muted')
        for j in range(11):line(slide,x0+j*cw,y-4,x0+j*cw,y+rh-4,'line',.8)
        bx=x0+(start-4)*cw+7;bw=(end-start+1)*cw-16
        shape(slide,bx,y+13,bw,33,color,None,True)
        text(slide,bx+5,y+18,bw-10,24,f'{start:02} – {end:02}',16,'white',True,PP_ALIGN.CENTER,font='Segoe UI')
    line(slide,100,779,1500,779,'line',1)
    text(slide,111,794,1370,35,'중간 점검: 12/09 모델·평가 정리     →     통합 점검: 12/12     →     최종 시연: 12/14',21,'teal',True)
    note(slide,'12월 4일부터 14일까지의 발표용 일정 계획안입니다. 실제 완료 일시를 감사한 작업 이력으로 표현하지 않습니다. 기획과 데이터 정리, 모델 검증, 앱 구현, 테스트, 시연이 부분적으로 겹치도록 배분했습니다. 12월 7~9일 모델 단계는 사용자 학습 결과와 기존 평가를 검증하는 범위입니다. 이번 문서 작성이나 현재 작업에서 새 학습을 수행하지 않았습니다. 12월 9~12일의 Windows 알림 등은 추가 개발 목표이며 이미 완료됐다고 표시하지 않습니다.')


def process(slide):
    base(slide,'개발 프로세스','단계별 개발 흐름에 검증 피드백을 반영합니다',7,'1.5')
    text(slide,100,245,1400,56,'폭포수 기반의 단계 구성 + 평가 결과에 따른 보완',36,'ink',True)
    phases=[('요구사항','사용자·경보 정의'),('데이터 설계','라벨·시간 분할'),('모델 개발','텍스트·문맥'),
            ('앱 통합','수집·저장·알림'),('테스트','외부·정상 점검'),('배포·발표','실행본·시연')]
    for i,(title,sub) in enumerate(phases):
        x=100+i*238;y=335+i*24
        shape(slide,x,y,210,104,'white','line',True)
        text(slide,x+15,y+15,182,37,title,26,'teal',True,PP_ALIGN.CENTER)
        text(slide,x+10,y+60,190,29,sub,19,'muted',align=PP_ALIGN.CENTER)
        if i<5:line(slide,x+211,y+53,x+235,y+77,'teal',2,True)
    line(slide,1352,573,1352,604,'blue',1.8,dash=True)
    line(slide,1352,604,672,604,'blue',1.8,True,True)
    text(slide,723,614,773,36,'검증 결과를 입력·모델·사용 흐름의 보완으로 연결',20,'blue')
    shape(slide,100,683,1400,121,'soft',None,True)
    text(slide,124,699,360,32,'기본 v2 모델의 분석 흐름',23,'teal',True)
    text(slide,126,744,1340,42,'명령·로그 텍스트 → 바이트 임베딩·CNN·Transformer  +  과거 이벤트 GRU·부모 문맥 → 의심 점수',25,'ink',True)
    note(slide,'폭포수는 발표에서 단계와 산출물을 설명하기 위한 기본 틀입니다. 실제 모델 개발은 v1 평가, 외부 실패 분석, v2 준비와 사용자 학습, 추가 검증으로 반복했습니다. 순수한 일회성 폭포수만 수행했다고 주장하지 않습니다. 기본 v2 텍스트 경로는 바이트 임베딩, CNN, 1층 Transformer이며 과거 이벤트의 시간 간격은 GRU와 결합하고 관측 부모 문맥을 이용합니다. BERT나 LLM 사전학습 모델은 아닙니다. 검토용 프로세스 관계와 5분 구간은 예측 점수를 변경하지 않습니다. 근거: tools/v2_model.py, outputs/v2/training_protocol.json, outputs/posttrain/external_summary.json, outputs/final/integration_summary.json.')


def technology(slide):
    base(slide,'사용 기술','수집부터 AI 분석·저장·화면까지, 기술을 역할별로 연결했습니다',8,'1.6')
    cards=[('windows','로그 수집','Windows · PowerShell','이벤트 채널 읽기·XML 변환'),
           ('data','데이터 처리','Python · pandas · NumPy','전처리·정답 연결·수치 계산'),
           ('chip','NLP·문맥 모델','PyTorch','바이트 임베딩·CNN·Transformer·GRU'),
           ('chart','비교 실험','scikit-learn','TF-IDF·선형 기준 모델'),
           ('database','로컬 저장','SQLite','원본·점수·경보·확인 상태 보존'),
           ('browser','사용자 화면','HTML · CSS · JavaScript','실시간 상태·사건·프로세스 근거')]
    for i,(symbol,title,tech,role) in enumerate(cards):
        x=100+(i%3)*478;y=258+(i//3)*245
        shape(slide,x,y,444,217,'white','line',True)
        icon(slide,symbol,x+25,y+24,70)
        text(slide,x+119,y+32,299,36,title,25,'teal',True)
        text(slide,x+26,y+116,397,39,tech,27,'ink',True,font='Segoe UI' if symbol!='windows' else '맑은 고딕')
        text(slide,x+26,y+165,397,37,role,20,'muted')
    text(slide,110,780,1384,40,'개발·기록   Jupyter Notebook     /     버전 관리   Git · GitHub',23,'teal',True)
    note(slide,'사용 기술을 표 대신 편집 가능한 아이콘 카드로 구성했습니다. 아이콘은 역할을 설명하는 자체 도형이며 기업 공식 로고라고 표시하지 않습니다. Windows·PowerShell은 읽기 전용 수집, Python·pandas·NumPy는 데이터 처리, PyTorch는 기본 v2 신경망, scikit-learn은 v1과 비교 기준, SQLite는 로컬 저장, HTML·CSS·JavaScript는 현재 웹 화면에 사용합니다. Jupyter Notebook과 Git/GitHub는 개발 기록과 버전 관리입니다. Windows 알림 라이브러리는 아직 선정·검증하지 않았으므로 사용 완료 기술로 넣지 않았습니다. 근거: requirements.txt, tools/v2_model.py, tools/full_windows.py, tools/full_service.py, dashboard/app.js.')


def main():
    assert TEMPLATE.exists(),TEMPLATE
    template_before=hashlib.sha256(TEMPLATE.read_bytes()).hexdigest()
    frozen=json.loads((ROOT/'outputs/final/frozen_artifacts.json').read_text(encoding='utf-8'))['sha256']
    def verify():
        for path,digest in frozen.items():assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==digest,path
    verify()
    deck=Presentation(TEMPLATE);assert len(deck.slides)==8
    assert deck.slide_width==18288000 and deck.slide_height==10287000
    functions=[cover,contents,motivation,incident,project,schedule,process,technology]
    for slide,build in zip(deck.slides,functions):build(slide)
    deck.core_properties.title='LogGuard AI — 실시간 로그 읽기로 발견하는 PC 침해 징후'
    deck.core_properties.subject='표지·목차·01 개요: 주제 선정, 실제 사례, 프로젝트, 일정, 프로세스, 기술'
    deck.core_properties.author='LogGuard AI 프로젝트팀'
    deck.core_properties.keywords='LogGuard AI, Windows, NLP, 개요, 침해 징후, 로그'
    deck.save(PPT)
    assert hashlib.sha256(TEMPLATE.read_bytes()).hexdigest()==template_before
    verify()
    manifest={'presentation':PPT.relative_to(ROOT).as_posix(),'slides':8,'scope':'cover, contents, overview only',
              'source_template_sha256':template_before,'source_template_unchanged':True,
              'training_performed':False,'models_and_thresholds_unchanged':True,
              'windows_notifications_status':'proposed, not yet implemented',
              'schedule':'2026-12-04 to 2026-12-14; proposed presentation plan, not audited actual history',
              'case':'NIKKE launcher compromise; application debug.log; not an evaluated Windows-model test',
              'sources':CASE_SOURCES,
              'editable_text_and_diagrams':True,'technology_icons':'original editable role pictograms, not vendor logos',
              'slide_titles':['표지','목차','주제 선정','실제 사례','프로젝트 설명','일정표','개발 프로세스','사용 기술'],
              'pptx_sha256':hashlib.sha256(PPT.read_bytes()).hexdigest(),
              'validation':'PowerPoint rendering and visual review pending'}
    (DEST/'overview_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'presentation':manifest['presentation'],'slides':8,'bytes':PPT.stat().st_size,'source_template_unchanged':True},ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':main()
