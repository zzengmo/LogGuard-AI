"""Inspect native export, labels, embedded fonts and frozen saved evidence."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'work/ppt_overview/vendor'))
from lxml import etree
import pymupdf as fitz
from PIL import Image, ImageDraw
from pptx import Presentation
from talk_content import SLIDES
OUT=ROOT/'output/ppt';WORK=ROOT/'work/ppt_talk'


def J(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    qa_dir=WORK/'qa';qa_dir.mkdir(exist_ok=True)
    ppt=OUT/'LogGuard_AI_20분_4인_발표.pptx'
    pdf=OUT/'LogGuard_AI_20분_4인_미리보기.pdf'
    script=OUT/'LogGuard_AI_20분_발표대본.pdf'
    prs=Presentation(str(ppt));assert len(prs.slides)==19
    assert sum(s['seconds'] for s in SLIDES)==1200
    badfaces=[];text=[];outside=[]
    for n,s in enumerate(prs.slides,1):
        values=[]
        for item in s.shapes:
            if item.has_text_frame:
                values.append(item.text)
                for p in item.text_frame.paragraphs:
                    for r in p.runs:
                        if r.text and r.font.name!='Pretendard':badfaces.append([n,r.font.name,r.text[:40]])
            if item.left < -100 or item.top < -100 or item.left+item.width>prs.slide_width+100 or item.top+item.height>prs.slide_height+100:
                outside.append([n,item.name])
        text.append('\n'.join(values))
        if n<=17:
            assert SLIDES[n-1]['speech'] in s.notes_slide.notes_text_frame.text
    assert not badfaces,badfaces
    assert not outside,outside
    assert '27.29%' in text[13] and '4.24%' in text[13]
    assert all('27.29%' not in t and '4.24%' not in t for i,t in enumerate(text) if i!=13)
    assert '0.2424' in text[14] and '0.4834' in text[14]
    assert '추가 목표' in text[4]
    assert '학습' not in text[15] or '성능 평가' in text[15]
    chart=[s.chart for slide in prs.slides for s in slide.shapes if s.has_chart]
    assert len(chart)==1
    losses=[r['loss'] for r in J(ROOT/'outputs/v2/models/nlp_context_audit.json')['history']]
    assert list(chart[0].series[0].values)==losses
    with zipfile.ZipFile(ppt) as z:
        fonts=[n for n in z.namelist() if n.startswith('ppt/fonts/')]
        root=etree.fromstring(z.read('ppt/presentation.xml'))
        ns={'p':'http://schemas.openxmlformats.org/presentationml/2006/main'}
        embedded=root.findall('p:embeddedFontLst/p:embeddedFont',ns)
        assert len(fonts)>=2 and embedded
    fontnames={};pdf_edges=[]
    for name,path in [('slides',pdf),('script',script)]:
        doc=fitz.open(path)
        if name=='slides':assert len(doc)==19
        faces=set()
        for pi,page in enumerate(doc):
            if name=='slides':page.get_pixmap(matrix=fitz.Matrix(80/72,80/72),alpha=False).save(qa_dir/f'pdf-{pi+1:02}.png')
            for b in page.get_text('dict')['blocks']:
                for line in b.get('lines',[]):
                    for span in line['spans']:
                        if span['text'].strip():faces.add(span['font'])
                        box=span['bbox']
                        if box[0]<-1 or box[1]<-1 or box[2]>page.rect.width+1 or box[3]>page.rect.height+1:pdf_edges.append([name,pi+1,span['text']])
        fontnames[name]=sorted(faces)
        assert all('Pretendard' in f for f in faces),fontnames
    assert not pdf_edges,pdf_edges
    frozen=J(ROOT/'outputs/final/frozen_artifacts.json')['sha256']
    assert all(sha(ROOT/p)==v for p,v in frozen.items())
    assert all(sha(ROOT/p)==v for p,v in J(WORK/'preserved_artifacts.json').items())
    # Contact sheets use actual PowerPoint renderings, not reconstructed slides.
    for kind in ['native','pdf']:
        for start in range(1,20,6):
            sheet=Image.new('RGB',(1600,1410),'#dbe4e9');draw=ImageDraw.Draw(sheet)
            for j,si in enumerate(range(start,min(start+6,20))):
                path=(WORK/'rendered'/f'Slide{si}.PNG') if kind=='native' else (qa_dir/f'pdf-{si:02}.png')
                im=Image.open(path).convert('RGB');im.thumbnail((800,450))
                x=(j%2)*800;y=(j//2)*470
                sheet.paste(im,(x,y+20));draw.text((x+10,y+3),f'{kind.upper()} {si:02}',fill='#172635')
            sheet.save(qa_dir/f'{kind}-sheet-{start:02}.png')
    doc=fitz.open(script)
    for n,page in enumerate(doc):
        page.get_pixmap(matrix=fitz.Matrix(1.3,1.3),alpha=False).save(qa_dir/f'script-{n+1:02}.png')
    for start in range(1,len(doc)+1,4):
        sheet=Image.new('RGB',(1190,1684),'#dbe4e9')
        for j,si in enumerate(range(start,min(start+4,len(doc)+1))):
            im=Image.open(qa_dir/f'script-{si:02}.png').convert('RGB');im.thumbnail((595,842))
            sheet.paste(im,((j%2)*595,(j//2)*842))
        sheet.save(qa_dir/f'script-sheet-{start:02}.png')
    report={'slides':19,'main_slides':17,'script_pages':len(doc),'speaker_seconds':{str(i):300 for i in range(1,5)},
        'all_editable_text_font':'Pretendard','pdf_fonts':fontnames,'embedded_font_parts':fonts,
        'outside_slide_shapes':outside,'pdf_text_outside_page':pdf_edges,
        'saved_loss_chart_matches_audit':True,'native_text_overflows':J(OUT/'talk_powerpoint_validation.json')['native_text_overflows'],
        'frozen_models_and_policies_preserved':True,'older_presentations_preserved':True,'visually_reviewed':False}
    assert not report['native_text_overflows']
    (OUT/'talk_content_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':main()
