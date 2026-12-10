"""Read-only content and render checks for the new visual presentation."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'work/ppt_overview/vendor'))
from pptx import Presentation
from PIL import Image,ImageDraw
import pymupdf
OUT=ROOT/'output/ppt';WORK=ROOT/'work/ppt_visual';QA=WORK/'qa'
STEMS={'detail':'LogGuard_AI_데이터_전처리_모델_상세','full':'LogGuard_AI_20분_시각화강화_전체'}


def J(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    QA.mkdir(exist_ok=True);report={}
    for mode,stem in STEMS.items():
        ppt=OUT/(stem+'.pptx');pdf=OUT/(stem+'.pdf')
        if not ppt.exists() or not pdf.exists():continue
        prs=Presentation(str(ppt));assert len(prs.slides)==(20 if mode=='detail' else 31)
        badfaces=[];outside=[];empty_notes=[]
        for n,slide in enumerate(prs.slides,1):
            if not slide.notes_slide.notes_text_frame or not slide.notes_slide.notes_text_frame.text:empty_notes.append(n)
            for sh in slide.shapes:
                if sh.has_text_frame:
                    for p in sh.text_frame.paragraphs:
                        for r in p.runs:
                            if r.text and r.font.name!='Pretendard':badfaces.append([n,r.font.name])
                if sh.left<0 or sh.top<0 or sh.left+sh.width>prs.slide_width+100 or sh.top+sh.height>prs.slide_height+100:outside.append([n,sh.name])
        assert not badfaces,badfaces
        assert not outside,outside
        assert not empty_notes,empty_notes
        with zipfile.ZipFile(ppt) as z:
            fonts=[name for name in z.namelist() if name.startswith('ppt/fonts/')]
            assert len(fonts)>=2
        doc=pymupdf.open(pdf);assert len(doc)==len(prs.slides)
        pdf_faces=set();bad_pdf_boxes=[]
        for n,page in enumerate(doc,1):
            page.get_pixmap(matrix=pymupdf.Matrix(80/72,80/72),alpha=False).save(QA/f'{mode}-{n:02}.png')
            for b in page.get_text('dict')['blocks']:
                for line in b.get('lines',[]):
                    for s in line['spans']:
                        if s['text'].strip():pdf_faces.add(s['font'])
                        x0,y0,x1,y1=s['bbox']
                        if x0<-1 or y0<-1 or x1>page.rect.width+1 or y1>page.rect.height+1:bad_pdf_boxes.append([n,s['text']])
        assert all('Pretendard' in f for f in pdf_faces),pdf_faces
        assert not bad_pdf_boxes,bad_pdf_boxes
        for start in range(1,len(doc)+1,4):
            sheet=Image.new('RGB',(1600,940),'#dce6e9');draw=ImageDraw.Draw(sheet)
            for j,n in enumerate(range(start,min(start+4,len(doc)+1))):
                im=Image.open(QA/f'{mode}-{n:02}.png');im.thumbnail((800,450))
                x=(j%2)*800;y=(j//2)*470
                sheet.paste(im,(x,y+20));draw.text((x+12,y+3),f'{mode.upper()} {n:02}',fill='#142c38')
            sheet.save(QA/f'{mode}-sheet-{start:02}.png')
        native=J(OUT/f'visual_{mode}_native_validation.json')
        report[mode]={'slides':len(doc),'pdf_fonts':sorted(pdf_faces),'embedded_font_parts':fonts,
            'native_text_overflows':native['native_text_overflows'],'offslide_shapes':outside,'empty_notes':empty_notes,'pdf_outside_text':bad_pdf_boxes}
    frozen=J(ROOT/'outputs/final/frozen_artifacts.json')['sha256']
    assert all(sha(ROOT/p)==v for p,v in frozen.items())
    assert all(sha(ROOT/p)==v for p,v in J(WORK/'preserved_artifacts.json').items())
    report['frozen_artifacts_preserved']=True;report['older_presentations_preserved']=True;report['visually_reviewed']=False
    (OUT/'visual_content_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':main()
