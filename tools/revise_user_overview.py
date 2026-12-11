"""Edit only slides 3-6 of the user's deck; retain its masters, media and other slides."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'work/ppt_overview/vendor'))
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE,MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN,MSO_AUTO_SIZE,MSO_ANCHOR
from pptx.oxml.xmlchemy import OxmlElement
from pptx.oxml.ns import qn
from pptx.util import Inches,Pt

WORK=ROOT/'work/ppt_user_overview'
SOURCE=Path(json.loads((WORK/'source_inventory.json').read_text(encoding='utf-8'))['source'])
OUT=ROOT/'output/ppt'
TARGET=OUT/'LogGuard_AI_개요_수정본.pptx'
C={'ink':'172635','muted':'5F7483','teal':'126D87','line':'D6E4EC','soft':'E4F0F5','white':'FFFFFF',
    'dark':'122734','dark_muted':'B4CEDB','cyan':'72D5E8','amber':'9B6A22'}
BC='https://www.bleepingcomputer.com/news/security/nikke-pc-game-launcher-hacked-to-spread-remote-access-data-stealing-malware/'
RESEARCH='https://gist.github.com/MotherSphere/d6c049a09ba8ac3085c51ee9df24a4e5'
YTN='https://www.ytn.co.kr/_ln/0103_202304182215507976'
ADVISORY='https://www.ic3.gov/CSA/2023/230524.pdf'


def rgb(value):return RGBColor.from_string(C.get(value,value))


def text(slide,x,y,w,h,value,size=24,color='ink',bold=False,align=PP_ALIGN.LEFT,url=None,name=None):
    sh=slide.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h));sh.name=name or value.replace('\n',' ')[:72]
    frame=sh.text_frame;frame.clear();frame.word_wrap=True;frame.auto_size=MSO_AUTO_SIZE.NONE
    frame.margin_left=frame.margin_right=frame.margin_top=frame.margin_bottom=0;frame.vertical_anchor=MSO_ANCHOR.TOP
    for index,line in enumerate(value.split('\n')):
        p=frame.paragraphs[0] if index==0 else frame.add_paragraph();p.alignment=align;p.line_spacing=1.12;p.space_after=Pt(0);p.space_before=Pt(0)
        r=p.add_run();r.text=line;r.font.name='Pretendard';r.font.size=Pt(size);r.font.color.rgb=rgb(color);r.font.bold=bold
        for tag in ['a:ea','a:cs']:
            font=OxmlElement(tag);font.set('typeface','Pretendard');r._r.get_or_add_rPr().append(font)
        if url:r.hyperlink.address=url
    return sh


def line(slide,x,y,x2,y2,color='line',width=1.1):
    sh=slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Inches(x),Inches(y),Inches(x2),Inches(y2));sh.line.color.rgb=rgb(color);sh.line.width=Pt(width);return sh


def rect(slide,x,y,w,h,color='dark',rounded=False):
    sh=slide.shapes.add_shape(MSO_AUTO_SHAPE_TYPE.ROUNDED_RECTANGLE if rounded else MSO_AUTO_SHAPE_TYPE.RECTANGLE,Inches(x),Inches(y),Inches(w),Inches(h))
    sh.fill.solid();sh.fill.fore_color.rgb=rgb(color);sh.line.fill.background()
    if rounded:sh.adjustments[0]=.09
    return sh


def clear_except(slide,ids):
    for sh in list(slide.shapes):
        if sh.shape_id not in ids:sh._element.getparent().remove(sh._element)


def normalize_header(slide,section='01 개요'):
    for sh in slide.shapes:
        if sh.has_text_frame and sh.top<Inches(1.6):
            if sh.left>Inches(15):
                sh.text=section
                for p in sh.text_frame.paragraphs:
                    p.alignment=PP_ALIGN.RIGHT
                    for r in p.runs:r.font.size=Pt(16.2);r.font.color.rgb=rgb('teal');r.font.bold=False
            for p in sh.text_frame.paragraphs:
                for r in p.runs:
                    r.font.name='Pretendard'
                    for tag in ['a:ea','a:cs']:
                        for previous in list(r._r.get_or_add_rPr().findall(qn(tag))):r._r.get_or_add_rPr().remove(previous)
                        f=OxmlElement(tag);f.set('typeface','Pretendard');r._r.get_or_add_rPr().append(f)


def step(slide,number,x,y,title,body,w=7.5):
    text(slide,x,y,.65,.36,number,18,'teal',True)
    text(slide,x+.78,y-.02,w-.78,.48,title,24,'ink',True)
    text(slide,x+.78,y+.53,w-.78,.63,body,19,'muted')


def revise():
    before=hashlib.sha256(SOURCE.read_bytes()).hexdigest();prs=Presentation(SOURCE)
    original_comic=deepcopy(next(sh for sh in prs.slides[2].shapes if sh.shape_id==6)._element)
    s=prs.slides[2];clear_except(s,{2,3,4,6});normalize_header(s)
    text(s,14.05,2.02,4.66,.34,'이 프로젝트의 출발점',18,'teal',True)
    text(s,14.05,2.66,4.75,1.84,'침해를 알아야,\n다음 대응이\n시작됩니다.',31,'ink',True)
    line(s,14.05,4.68,18.75,4.68,'line',1.2)
    for number,y,title,body in [
        ('01',5.04,'겉으로는 정상','사용자는 침해 사실을\n바로 알아차리기 어렵습니다.'),
        ('02',6.69,'기록에는 단서','명령·시각·프로세스 관계를\n함께 살펴봅니다.'),
        ('03',8.34,'인지 이후의 대응','비밀번호 변경·세션 종료 등\n후속 대응을 시작할 수 있습니다.')]:
        text(s,14.05,y,.46,.35,number,17,'teal',True)
        text(s,14.62,y-.03,4.13,.43,title,23,'ink',True)
        text(s,14.62,y+.58,4.13,.94,body,18.3,'muted')
    line(s,14.05,10.15,18.75,10.15,'teal',1.2)
    text(s,14.05,10.39,4.75,.43,'목표  침해 인지와 후속 대응 지원',16.5,'teal',True)
    s.notes_slide.notes_text_frame.text='''[발표 약 45초]
PC가 평소처럼 작동한다고 해서 침해가 없다고 단정할 수는 없습니다. 이 만화는 이미 침해가 진행 중이어도 사용자는 이를 바로 알아차리기 어렵다는 문제를 보여줍니다. 저희는 Windows 로그의 명령과 시간, 프로세스 관계를 분석해 확인이 필요한 기록을 알려주고, 사용자가 비밀번호 변경이나 세션 종료 같은 후속 대응을 시작하도록 돕고자 했습니다.
연구 질문: 로그 텍스트와 시간·프로세스 문맥을 결합하면 구조화 필드 기반 모델보다 동일한 오탐 조건에서 침해 징후를 더 많이 탐지할 수 있는가? 이는 검증 대상이며 성능 향상이 이미 입증되었다는 뜻이 아닙니다. 이 슬라이드의 만화는 설명용 그림입니다.'''
    assert next(sh for sh in s.shapes if sh.shape_id==6)._element.xml==original_comic.xml

    # Domestic incident: keep as a short factual backup, with no invented log discovery claim.
    s=prs.slides[3];clear_except(s,{3,7,8,6});normalize_header(s,'01 개요 / 참고');s._element.set('show','0')
    text(s,1.25,2.12,17.5,.42,'이니세이프 취약점 악용  |  2023.04 공개 보도',22,'teal',True)
    text(s,1.25,3.17,8.25,1.52,'보안 프로그램도\n공격 경로가 될 수 있습니다.',35,'ink',True)
    for number,y,title,body in [
        ('01',5.23,'변조된 웹사이트에 접속','특정 취약 버전이 설치된 PC를 공격'),
        ('02',6.58,'악성코드 설치와 권한 탈취','사용자 의도와 다른 동작이 진행'),
        ('03',7.93,'수사로 침해 범위 확인','피해 확인 규모와 설치 규모를 구분')]:step(s,number,1.25,y,title,body,8.0)
    line(s,10.18,3.25,10.18,8.95)
    text(s,10.83,3.33,7.8,.4,'수사로 확인된 침해 규모',21,'teal',True)
    text(s,10.83,4.3,3.1,1.15,'61',65,'ink',True);text(s,10.83,5.53,3.4,.45,'개 기관',25,'muted')
    text(s,15.15,4.3,3.6,1.15,'207',65,'ink',True);text(s,15.15,5.53,3.6,.45,'대 PC',25,'muted')
    line(s,10.83,6.47,18.75,6.47)
    text(s,10.83,6.93,7.92,1.25,'언론·의료·공공기관 등이 포함된\n국내 실제 침해 사례',25,'ink',True)
    text(s,10.83,8.55,7.92,.75,'설치된 PC 수와 실제 침해 PC 수는 다릅니다.\n보도 당시 자료 유출 등 직접 피해는 확인되지 않았습니다.',17,'muted')
    text(s,1.25,10.52,17.5,.33,'출처: YTN · 2023.04.18  |  국내 침해 사례 참고',14,'muted',url=YTN)
    s.notes_slide.notes_text_frame.text=f'''[숨김 참고 슬라이드: 본 발표에서는 생략]
국내 사례가 필요한 질의응답에서만 사용합니다. YTN은 특정 버전 이니세이프의 취약점을 악용한 워터링홀 공격과 61개 기관/207대 PC 침해를 보도했습니다. 1천만 대는 프로그램 설치 규모이지 감염 규모가 아닙니다. 보도 당시 자료 유출 등 직접 피해가 확인되지 않았다는 제한을 함께 설명합니다. 해당 보도가 Windows 로그 분석만으로 사건을 발견했다고 주장하지 않습니다.
출처 확인일: 2026-12-11
{YTN}'''

    # Main case: keep the template's dark log panel and use a restrained evidence-first layout.
    s=prs.slides[4];clear_except(s,{2,4,6,7});normalize_header(s);s._element.attrib.pop('show',None)
    text(s,1.25,2.13,17.5,.43,'니케 PC 런처 침해  |  2026.11 공개 분석·보도',22,'teal',True)
    text(s,1.25,3.13,8.25,1.4,'게임을 켰을 뿐인데,\n외부 코드가 실행됐다면?',33,'ink',True)
    for number,y,title,body in [
        ('01',5.06,'정상 배포 경로에 악성 코드','런처가 불러오는 스크립트가 변조됨'),
        ('02',6.42,'런처 안에서 외부 코드 실행','원격제어 에이전트가 동작한 사례'),
        ('03',7.78,'실행 흔적은 로그에 기록','공개된 문자열을 통해 흔적을 점검')]:step(s,number,1.25,y,title,body,8.15)
    rect(s,10.0,3.22,8.75,4.85,'dark',True)
    text(s,10.43,3.64,7.9,.43,'앱 로그에 남은 실행 지표',21,'cyan',True)
    line(s,10.43,4.36,18.32,4.36,'486573',1)
    text(s,10.43,4.81,7.9,.46,r'Launcher\intl_service\debug.log',21,'dark_muted')
    text(s,10.43,5.65,7.9,.75,'k2f_chan registered',33,'cyan',True)
    text(s,10.43,6.76,7.9,.59,'공개 분석에서 확인한 에이전트 실행 흔적',20,'white')
    text(s,10.43,7.43,7.9,.34,'이 문자열만으로 정보 유출 범위를 확정할 수는 없습니다.',15.5,'dark_muted')
    text(s,10.02,8.49,8.73,.83,'이 사례는 앱 자체 로그입니다.\n우리 Windows 로그 모델의 탐지 실적과는 구분합니다.',18,'muted')
    line(s,1.25,9.55,18.75,9.55,'line',1.1)
    text(s,1.25,9.72,17.5,.43,'눈에 띄는 증상보다, 실행 기록이 침해를 알아차리는 단서가 될 수 있습니다.',24,'ink',True)
    text(s,1.25,10.52,8.6,.3,'출처: BleepingComputer · 2026.11.04',14,'muted',url=BC)
    text(s,10.0,10.52,8.75,.3,'원 분석: MotherSphere · NIKKE PC 런처 침해 분석',14,'muted',url=RESEARCH)
    s.notes_slide.notes_text_frame.text=f'''[메인 사례 / 발표 약 50초]
이 장에서는 니케 PC 런처 침해 사례를 소개합니다. 공식 배포 경로의 스크립트가 변조돼 런처를 실행한 일부 환경에서 외부 원격제어 에이전트가 동작할 수 있었고, 공개 분석은 debug.log의 k2f_chan registered 문자열을 실행 흔적으로 제시했습니다. 겉으로 보이는 실행 화면만으로는 알기 어려운 일을 기록으로 점검할 수 있다는 점이 저희 주제와 연결됩니다.
중요한 구분: 이 사례의 debug.log는 앱 자체 로그입니다. 저희 모델이 이 사건을 탐지했다거나 이 문자열을 학습했다는 주장이 아닙니다. 문자열만으로 추가 DLL 실행이나 실제 정보 유출 범위를 확정하지 않습니다. 이 사례는 동기 설명용이며 학습·성능 검증 데이터가 아닙니다.
공식 사건 확인과 연구자 상세 분석을 구분합니다. 공식 공지 링크는 기사에 연결돼 있지만 본문 추출이 되지 않아 세부 문자열 근거는 직접 확인한 연구자 분석과 보도에 둡니다.
출처 확인일: 2026-12-11
{BC}
{RESEARCH}'''

    # Technical motivation backup: summarize the advisory; never claim this project detected the actor.
    s=prs.slides[5];clear_except(s,{2,4,6});normalize_header(s);s._element.set('show','0')
    text(s,16.25,.875,2.5,.425,'01 개요 / 참고',16.2,'teal',align=PP_ALIGN.RIGHT)
    text(s,1.25,2.13,17.5,.43,'Volt Typhoon  |  정상 Windows 도구를 악용한 침투',22,'teal',True)
    text(s,1.25,3.16,8.2,1.5,'프로그램 이름만으로는\n의도를 알기 어렵습니다.',35,'ink',True)
    text(s,1.25,5.08,8.05,.69,'PowerShell · WMIC · netsh',25,'teal',True)
    text(s,1.25,6.13,7.95,1.4,'관리 작업에 쓰이는 도구도\n침해 과정에서 악용될 수 있습니다.',25,'ink')
    text(s,1.25,8.12,7.95,1.08,'이름·이벤트 ID와 함께\n명령 인자와 실행 흐름을 살펴볼 이유',23,'teal',True)
    line(s,10.18,3.28,10.18,9.14)
    text(s,10.85,3.4,7.9,.42,'문맥을 함께 보는 관점',22,'teal',True)
    for number,y,title,body in [
        ('01',4.44,'무슨 명령을 실행했는가','명령과 인자의 표현'),
        ('02',5.99,'어떤 흐름에서 실행됐는가','시간 순서와 과거 이벤트'),
        ('03',7.54,'무엇과 연결된 실행인가','부모 프로세스와 관련 기록')]:step(s,number,10.85,y,title,body,7.9)
    text(s,1.25,9.62,17.5,.45,'정상 관리 작업과 악성 행동은 추가 근거 없이 단정할 수 없습니다.',22,'ink',True)
    text(s,1.25,10.52,17.5,.33,'출처: NSA·CISA·FBI 등 공동 권고 · 2023  |  정상 도구 악용과 로그 조사 지침',14,'muted',url=ADVISORY)
    s.notes_slide.notes_text_frame.text=f'''[숨김 참고 슬라이드: NLP와 문맥을 왜 쓰는지 질문받을 때]
Volt Typhoon 관련 공동 권고는 Windows 내장 관리 도구를 악용해 정상 활동과 섞이는 행위를 설명하고, 명령과 인자·기본 행위를 함께 검토하도록 안내합니다. 정상적인 관리 명령과 겹칠 수 있어 단일 프로그램 이름이나 관측 한 건만으로 악성을 확정하지 말아야 합니다. 이 사실은 텍스트와 실행 문맥을 함께 살펴볼 연구 동기를 뒷받침하지만 NLP만이 유일한 해법이거나 저희 모델이 해당 조직을 탐지했다는 근거는 아닙니다.
출처 확인일: 2026-12-11
{ADVISORY}'''

    updates={}
    for number in [3,4,5,6]:
        slide=prs.slides[number-1];updates[str(slide.part.partname).lstrip('/')]=slide.part.blob
        updates[str(slide.notes_slide.part.partname).lstrip('/')]=slide.notes_slide.part.blob
        rel_path=f'ppt/slides/_rels/slide{number}.xml.rels';updates[rel_path]=slide.part.rels.xml
    # Patch the original OPC archive: all untouched members retain exactly their original payload.
    with zipfile.ZipFile(SOURCE) as original,zipfile.ZipFile(TARGET,'w') as dest:
        for item in original.infolist():dest.writestr(item,updates.get(item.filename,original.read(item.filename)))
    with zipfile.ZipFile(SOURCE) as original,zipfile.ZipFile(TARGET) as dest:
        changed=[n for n in original.namelist() if original.read(n)!=dest.read(n)]
        assert set(changed)<=set(updates)
        for n in [1,2,7,8,9,10]:assert original.read(f'ppt/slides/slide{n}.xml')==dest.read(f'ppt/slides/slide{n}.xml')
        assert not dest.testzip()
    check=Presentation(TARGET)
    assert len(check.slides)==10
    assert check.slides[3]._element.get('show')=='0' and check.slides[5]._element.get('show')=='0'
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==before
    manifest={'source':str(SOURCE),'source_sha256':before,'result':str(TARGET.relative_to(ROOT)),
        'result_sha256':hashlib.sha256(TARGET.read_bytes()).hexdigest(),'source_preserved':True,'slide_count':10,
        'edited_slides':[3,4,5,6],'main_case_slide':5,'hidden_reference_slides':[4,6],
        'unchanged_slide_xml':[1,2,7,8,9,10],'all_original_media_preserved':True,'all_original_masters_layouts_and_theme_preserved':True,
        'comic_xml_unchanged':True,'modified_zip_members':changed,'training_performed':False,'sources_verified_date_kst':'2026-12-11',
        'sources':[{'slide':4,'url':YTN},{'slide':5,'url':BC},{'slide':5,'url':RESEARCH},{'slide':6,'url':ADVISORY}]}
    (WORK/'revision_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'output':str(TARGET),'edited_slides':[3,4,5,6],'hidden_reference_slides':[4,6],'untouched_slide_xml_preserved':True},ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':
    OUT.mkdir(parents=True,exist_ok=True)
    revise()
