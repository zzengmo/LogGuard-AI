"""Create a read-aloud script from the unchanged user PPT; no ML or PPT mutation."""
from pathlib import Path
from html import escape
import hashlib
import json
import re
import sys
import zipfile
from xml.etree import ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'work/ppt_overview/vendor'))
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak,KeepTogether
from full_presentation_script_content import PARTS,SLIDES

WORK=ROOT/'work/full_talk_script'
OUT=ROOT/'output/ppt'
STEM='LogGuard_AI_전체발표대본_20분_4인'
INK='#172635';TEAL='#126D87';MUTED='#5F7483'


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def stamp(n):return f'{n//60:02}:{n%60:02}'


def prepare():
    source=json.loads((WORK/'source_contents.json').read_text(encoding='utf-8'))
    assert source['slide_count']==42
    assert sha(source['source'])==source['source_sha256']
    assert [x['page'] for x in SLIDES]==list(range(1,43))
    assert sum(x['seconds'] for x in SLIDES)==1200
    output=[];clock=0
    for x in SLIDES:
        item=dict(x);s=source['slides'][x['page']-1]
        item['title']=next(t.strip() for t in s['text'].splitlines() if t.strip())
        if x['page']==37:item['title']='의심 행동 경보 확인 · 백그라운드 감시'
        if x['page']==42:item['title']='향후 개선방안'
        part=next(p for p in PARTS if p['first']<=x['page']<=p['last'])
        item.update(speaker=part['speaker'],start=clock,end=clock+x['seconds']);clock+=x['seconds'];output.append(item)
    for p in PARTS:assert sum(s['seconds'] for s in output if s['speaker']==p['speaker'])==p['seconds']
    return source,output


def textfile(slides):
    lines=['LogGuard AI · 전체 발표 대본','현재 PPT 42장 그대로 / 20분·4인 / 실제 시연 1분 포함','',
        '슬라이드 번호는 PPT의 실제 순서입니다. 하단에 남아 있는 /34·/36·/43 표기와 구분하세요.',
        '낭독: 대본과 발표자 연결 멘트. 진행 메모는 읽지 않고 화면 조작·설명 순서를 참고합니다.',
        '시간은 목표 배분입니다. 숫자를 읽는 속도와 화면 전환을 포함해 리허설에서 조정하세요.',
        'PPT의 문구·슬라이드·모델·수치는 수정하지 않았습니다.','', '발표자별 분담']
    clock=0
    for p in PARTS:
        lines.append(f"발표자 {p['speaker']} | {p['first']}~{p['last']}번 | {stamp(clock)}~{stamp(clock+p['seconds'])} | {p['theme']}");clock+=p['seconds']
    for s in slides:
        if s['page'] in [p['first'] for p in PARTS]:lines+=['','='*55,f"발표자 {s['speaker']}",'='*55]
        lines+=['',f"[{s['page']:02}] {s['title']}",f"목표 {stamp(s['start'])}~{stamp(s['end'])} · {s['seconds']}초",'',s['speech']]
        if s['handoff']:lines+=['','[발표자 연결 멘트 · 낭독]',s['handoff']]
        lines+=['','[진행 메모 · 읽지 않음]',s['cue']]
    lines+=['','시연 준비','- 프로그램과 공개 재생 결과를 미리 준비합니다. 시연에서는 로그 안의 명령을 실행하지 않습니다.',
        '- 실시간 수집과 공개 로그 재생을 구분하고, 예시 경보를 실제 침해 탐지로 소개하지 않습니다.',
        '- 시연 화면이 지연되면 34~38번의 캡처로 설명을 이어갑니다.',
        '- 약어 읽기: NLP 엔엘피 / TF-IDF 티에프 아이디에프 / GRU 지알유 / MLP 엠엘피 / FPR 에프피알.',
        '- 탐지율: 공격 라벨 중 탐지 비율. FPR: 배경 라벨 중 경보 비율. 정밀도: 경보 중 공격 라벨 비율.','']
    return '\n'.join(lines)


def make_pdf(slides,dest):
    pdfmetrics.registerFont(TTFont('TalkRegular','C:/Windows/Fonts/malgun.ttf'))
    pdfmetrics.registerFont(TTFont('TalkBold','C:/Windows/Fonts/malgunbd.ttf'))
    pdfmetrics.registerFontFamily('Talk',normal='TalkRegular',bold='TalkBold')
    c=lambda x:colors.HexColor(x)
    styles={
        'cover':ParagraphStyle('cover',fontName='TalkBold',fontSize=24,leading=33,textColor=c(INK),spaceAfter=18),
        'part':ParagraphStyle('part',fontName='TalkBold',fontSize=17,leading=24,textColor=c(TEAL),spaceAfter=15),
        'title':ParagraphStyle('title',fontName='TalkBold',fontSize=13,leading=19,textColor=c(INK),spaceAfter=5,keepWithNext=True),
        'time':ParagraphStyle('time',fontName='TalkRegular',fontSize=9,leading=13,textColor=c(TEAL),spaceAfter=8,keepWithNext=True),
        'body':ParagraphStyle('body',fontName='TalkRegular',fontSize=11,leading=18,textColor=c(INK),wordWrap='CJK',spaceAfter=9),
        'cue':ParagraphStyle('cue',fontName='TalkRegular',fontSize=8.8,leading=14,textColor=c(MUTED),wordWrap='CJK',spaceAfter=12),
        'handoff':ParagraphStyle('handoff',fontName='TalkBold',fontSize=10.5,leading=17,textColor=c(TEAL),wordWrap='CJK',spaceAfter=9),
    }
    P=lambda value,style='body':Paragraph(escape(value).replace('\n','<br/>'),styles[style])
    story=[P('LogGuard AI\n전체 발표 대본','cover'),P('현재 PPT 42장 기준 · 20분 · 4인 · 실제 시연 1분 포함','part')]
    tabledata=[[P('발표자','time'),P('슬라이드','time'),P('목표 시간','time'),P('담당 내용','time')]]
    clock=0
    for p in PARTS:
        tabledata.append([P(str(p['speaker']),'cue'),P(f"{p['first']}~{p['last']}번",'cue'),P(f"{stamp(clock)}~{stamp(clock+p['seconds'])}",'cue'),P(p['theme'],'cue')]);clock+=p['seconds']
    table=Table(tabledata,colWidths=[51,66,99,283],hAlign='LEFT')
    table.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,0),1,c(TEAL)),('LINEBELOW',(0,1),(-1,-1),.4,c('#D6E4EC')),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),4)]))
    story.extend([table,Spacer(1,20),P('대본 사용법','title'),P('번호는 PPT의 실제 순서입니다. 하단 쪽수 표기와 다를 수 있습니다. 대본과 연결 멘트만 낭독하고, 회색 진행 메모는 화면을 짚거나 조작할 때 참고하세요.'),P('첫 발표자의 기존 1~15번·약 7분 배정을 유지했습니다. 시간은 리허설 목표이며, 실제 발화 속도·숫자 읽기·시연 대기 시간에 따라 달라집니다.'),P('PPT 내용과 슬라이드는 변경하지 않았습니다. 평가 수치, 예시 데이터, 현재 앱의 시연 범위를 구분해 작성했습니다.'),PageBreak()])
    for part_index,p in enumerate(PARTS):
        if part_index:story.append(PageBreak())
        values=[s for s in slides if s['speaker']==p['speaker']]
        story.append(P(f"발표자 {p['speaker']} · {p['theme']}",'part'))
        story.append(P(f"{p['first']}~{p['last']}번 / {stamp(values[0]['start'])}~{stamp(values[-1]['end'])}",'time'))
        for s in values:
            block=[P(f"{s['page']:02}. {s['title']}",'title'),P(f"목표 {stamp(s['start'])}~{stamp(s['end'])} · {s['seconds']}초",'time'),P(s['speech'])]
            if s['handoff']:block.append(P('연결 멘트: '+s['handoff'],'handoff'))
            block.append(P('진행 메모 · '+s['cue'],'cue'))
            story.append(KeepTogether(block));story.append(Spacer(1,8))
    def footer(canvas,doc):
        canvas.saveState();canvas.setStrokeColor(c('#D6E4EC'));canvas.line(48,43,A4[0]-48,43)
        canvas.setFont('TalkRegular',8);canvas.setFillColor(c(MUTED));canvas.drawString(48,29,'LogGuard AI · 전체 발표 대본 / PPT 원본 유지')
        canvas.drawRightString(A4[0]-48,29,str(doc.page));canvas.restoreState()
    doc=SimpleDocTemplate(str(dest),pagesize=A4,rightMargin=48,leftMargin=48,topMargin=45,bottomMargin=58,
        title='LogGuard AI 전체 발표 대본 · 20분 4인',author='LogGuard AI 프로젝트')
    doc.build(story,onFirstPage=footer,onLaterPages=footer)


def make_docx(slides,dest):
    """Minimal standard WordprocessingML with editable text, styles and page numbers."""
    header='<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    wp='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
    rel='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    def para(value,style='Normal',break_before=False):
        props=f'<w:pStyle w:val="{style}"/>' + ('<w:pageBreakBefore/>' if break_before else '')
        runs=''.join('<w:r><w:t xml:space="preserve">'+escape(line)+'</w:t></w:r>'+('<w:r><w:br/></w:r>' if i<len(value.split('\n'))-1 else '') for i,line in enumerate(value.split('\n')))
        return '<w:p><w:pPr>'+props+'</w:pPr>'+runs+'</w:p>'
    body=[para('LogGuard AI\n전체 발표 대본','Title'),para('현재 PPT 42장 기준 · 20분 · 4인 · 실제 시연 1분 포함','Heading1'),
        para('번호는 PPT의 실제 순서입니다. 하단의 쪽수 표기와 다를 수 있습니다. 대본과 연결 멘트만 낭독하고 진행 메모는 읽지 않습니다.'),
        para('시간은 리허설 목표입니다. 숫자 읽기·화면 전환·시연 대기를 포함해 실제 속도에 맞춰 조정하세요. PPT 내용과 순서는 변경하지 않았습니다.')]
    clock=0
    for p in PARTS:
        body.append(para(f"발표자 {p['speaker']} | {p['first']}~{p['last']}번 | {stamp(clock)}~{stamp(clock+p['seconds'])} | {p['theme']}"));clock+=p['seconds']
    for p in PARTS:
        body.append(para(f"발표자 {p['speaker']} · {p['theme']}",'Heading1',True))
        for s in [x for x in slides if x['speaker']==p['speaker']]:
            body.extend([para(f"{s['page']:02}. {s['title']}",'Heading2'),para(f"목표 {stamp(s['start'])}~{stamp(s['end'])} · {s['seconds']}초",'Timing'),para(s['speech'])])
            if s['handoff']:body.append(para('연결 멘트: '+s['handoff'],'Handoff'))
            body.append(para('진행 메모 · '+s['cue'],'Cue'))
    sect='<w:sectPr><w:footerReference w:type="default" r:id="rIdFooter"/><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080" w:header="500" w:footer="500"/></w:sectPr>'
    document=header+f'<w:document xmlns:w="{wp}" xmlns:r="{rel}"><w:body>'+''.join(body)+sect+'</w:body></w:document>'
    defaults='<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="맑은 고딕"/><w:sz w:val="22"/><w:lang w:val="ko-KR" w:eastAsia="ko-KR"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="140" w:line="320" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
    styles=[]
    for sid,size,col,bold in [('Normal',22,INK,False),('Title',44,INK,True),('Heading1',32,TEAL,True),('Heading2',26,INK,True),('Timing',18,TEAL,False),('Handoff',22,TEAL,True),('Cue',18,MUTED,False)]:
        keep='<w:keepNext/>' if sid in ['Title','Heading1','Heading2','Timing'] else ''
        styles.append(f'<w:style w:type="paragraph" w:styleId="{sid}"><w:name w:val="{sid}"/><w:pPr>{keep}<w:spacing w:before="120" w:after="120"/></w:pPr><w:rPr><w:sz w:val="{size}"/><w:color w:val="{col.lstrip(chr(35))}"/>'+('<w:b/>' if bold else '')+'</w:rPr></w:style>')
    stylexml=header+f'<w:styles xmlns:w="{wp}">'+defaults+''.join(styles)+'</w:styles>'
    types=header+'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/><Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/><Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/></Types>'
    def rels(values):return header+'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+''.join(f'<Relationship Id="{rid}" Type="{rel}/{kind}" Target="{target}"/>' for rid,kind,target in values)+'</Relationships>'
    footer=header+f'<w:ftr xmlns:w="{wp}"><w:p><w:pPr><w:jc w:val="right"/></w:pPr><w:r><w:t>LogGuard AI · </w:t></w:r><w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>'
    entries={'[Content_Types].xml':types,'_rels/.rels':rels([('rId1','officeDocument','word/document.xml')]),'word/document.xml':document,
             'word/styles.xml':stylexml,'word/footer1.xml':footer,'word/_rels/document.xml.rels':rels([('rIdStyles','styles','styles.xml'),('rIdFooter','footer','footer1.xml')])}
    with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
        for name,value in entries.items():ET.fromstring(value);z.writestr(name,value.encode('utf-8'))
    with zipfile.ZipFile(dest) as z:assert z.testzip() is None


def main():
    WORK.mkdir(exist_ok=True);OUT.mkdir(exist_ok=True)
    source,slides=prepare()
    txt=OUT/(STEM+'.txt');txt.write_text(textfile(slides),encoding='utf-8-sig')
    pdf=OUT/(STEM+'.pdf');make_pdf(slides,pdf)
    docx=OUT/(STEM+'.docx');make_docx(slides,docx)
    assert sha(source['source'])==source['source_sha256']
    manifest={'source':source['source'],'source_sha256':source['source_sha256'],'source_pptx_unchanged':True,
        'source_slides':42,'script_slides':42,'target_seconds':1200,'demo_seconds':60,'timing_is_rehearsal_target':True,
        'parts':PARTS,'slides':slides,'source_slide_order_preserved':True,'new_training':False,'new_inference':False,
        'spoken_characters_including_spaces':sum(len(s['speech']+s['handoff']) for s in slides),
        'files':[{'path':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'sha256':sha(p)} for p in [docx,pdf,txt]],
        'visual_review_completed':False}
    (OUT/'full_presentation_script_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'slides':42,'target_seconds':1200,'demo_seconds':60,'files':[x['path'] for x in manifest['files']]},ensure_ascii=True))


if __name__=='__main__':main()
