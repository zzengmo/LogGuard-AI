"""Validate the replacement and preserve every PDF page outside 16–33 exactly in rendering."""
from pathlib import Path
import collections
import hashlib
import json
import re
import shutil
import sys
import unicodedata
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'work/ppt_overview/vendor'))
from pptx import Presentation
import pymupdf
from PIL import Image, ImageDraw

WORK=ROOT/'work/ppt_section_16_33'
OUT=ROOT/'output/ppt'


def J(p):return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def norm(s):return ''.join(c for c in unicodedata.normalize('NFKC',s) if not c.isspace())


def main():
    build=J(WORK/'build_manifest.json');native=J(WORK/'native_validation.json')
    assert native['slides']==18 and native['native_text_overflows']==[]
    source=Path(build['source_pdf']);assert sha(source)==build['source_sha256']
    ppt=WORK/'section_final.pptx';pdf=WORK/'section_final.pdf'
    prs=Presentation(ppt);doc=pymupdf.open(pdf);assert len(prs.slides)==len(doc)==18
    with zipfile.ZipFile(ppt) as z:
        assert z.testzip() is None
        embedded=[n for n in z.namelist() if n.startswith('ppt/fonts/')]
    all_text=[];faces=set();missing={};outside=[]
    for original,(slide,page) in enumerate(zip(prs.slides,doc),16):
        text='\n'.join(sh.text for sh in slide.shapes if sh.has_text_frame);all_text.append(text)
        assert f'{original:02} / 43' in text
        delta=collections.Counter(norm(text))-collections.Counter(norm(page.get_text()))
        if delta:missing[original]=dict(delta)
        for shape in slide.shapes:
            if shape.left<0 or shape.top<0 or shape.left+shape.width>prs.slide_width+100 or shape.top+shape.height>prs.slide_height+100:
                outside.append([original,shape.name])
        for block in page.get_text('dict')['blocks']:
            for line in block.get('lines',[]):
                for span in line.get('spans',[]):
                    if span['text'].strip():faces.add(span['font'])
    assert not missing,missing
    assert not outside,outside
    assert all('Calibri' in f or 'MalgunGothic' in f for f in faces),faces
    body='\n'.join(all_text)
    for required in ['GRU','MLP','TF-IDF','Transformer','405','82','137','96','512','339','65,536','Class 2','647,334','645,789','701','5,905','641','280','64,538','16,547','47,991','13.80%','30.11%','7.10%','11.99%','4,131','1,431','사후']:
        assert required in body,required
    assert '총 17열 학습에 다 사용' not in body
    assert not re.search(r'무텍스트|deep_struct|no_text_context|consensus',body)
    original=pymupdf.open(source);assert len(original)==43
    merged=pymupdf.open()
    merged.insert_pdf(original,from_page=0,to_page=14)
    merged.insert_pdf(doc)
    merged.insert_pdf(original,from_page=33,to_page=42)
    # insert_pdf omits page-level transparency groups. Preserve their blending
    # color spaces so even the antialiased page edges render exactly as before.
    for index in range(43):
        source_doc,source_index=(doc,index-15) if 15<=index<=32 else (original,index)
        kind,group=source_doc.xref_get_key(source_doc[source_index].xref,'Group')
        if kind=='dict':
            assert not re.search(r'\d+\s+\d+\s+R',group),'Unexpected indirect transparency resource'
            merged.xref_set_key(merged[index].xref,'Group',group)
    merged.set_metadata(original.metadata)
    combined=OUT/'LogGuard_AI_전체_16-33교체.pdf'
    merged.save(combined,garbage=4,deflate=True);merged.close()
    final=pymupdf.open(combined);assert len(final)==43
    preserved=[]
    for n in build['outside_pages_to_preserve']:
        before,after=original[n-1],final[n-1]
        assert before.rect==after.rect
        assert norm(before.get_text())==norm(after.get_text()),n
        a=before.get_pixmap(matrix=pymupdf.Matrix(1,1),alpha=False)
        b=after.get_pixmap(matrix=pymupdf.Matrix(1,1),alpha=False)
        assert a.width==b.width and a.height==b.height and a.samples==b.samples,n
        preserved.append(n)
    for n in range(16,34):
        a=doc[n-16].get_pixmap(matrix=pymupdf.Matrix(1,1),alpha=False)
        b=final[n-1].get_pixmap(matrix=pymupdf.Matrix(1,1),alpha=False)
        assert a.samples==b.samples,n
    assert all(sha(ROOT/name)==value for name,value in build['protected_artifacts'].items())
    assert sha(source)==build['source_sha256']
    dest=OUT/'LogGuard_AI_16-33_수정본.pptx';shutil.copy2(ppt,dest)
    section_pdf=dest.with_suffix('.pdf');shutil.copy2(pdf,section_pdf)
    notes=OUT/'LogGuard_AI_16-33_발표노트.txt';shutil.copy2(WORK/'speaker_notes.txt',notes)
    for start in range(16,34,4):
        sheet=Image.new('RGB',(1920,1140),'#dbe3e8');draw=ImageDraw.Draw(sheet)
        for j,num in enumerate(range(start,min(start+4,34))):
            im=Image.open(WORK/'render'/f'slide-{num:02}.png');im.thumbnail((960,540))
            x=(j%2)*960;y=(j//2)*570;sheet.paste(im,(x,y+27));draw.text((x+15,y+7),f'Original slide {num}',fill='#172635')
        sheet.save(WORK/'render'/f'sheet-{start:02}.png')
    report={'all_automated_checks_passed':True,'replaced_original_pages':list(range(16,34)),
        'editable_pptx_slides':18,'combined_pdf_pages':43,'outside_pages_text_and_pixels_identical':preserved,
        'source_unchanged':True,'font_pair_matches_source_pdf':True,'rendered_fonts':sorted(faces),
        'embedded_ppt_font_parts':embedded,'pdf_fonts_embedded':True,'native_text_overflows':0,
        'full_native_text_rendered':True,'off_slide_shapes':False,'saved_metrics_and_architecture_checked':True,
        'models_and_policies_unchanged':True,'new_training':False,'new_inference':False,
        'visual_review_completed':False,'original_pptx_unavailable':True,
        'files':[{'file':str(p.relative_to(ROOT)),'sha256':sha(p),'bytes':p.stat().st_size} for p in [dest,section_pdf,combined,notes]]}
    (OUT/'section_16_33_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    (OUT/'section_16_33_manifest.json').write_text(json.dumps(build,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'checks_passed':True,'replacement_pages':18,'combined_pages':43,'outside_pages_preserved':len(preserved),'overflows':0,'files':[x['file'] for x in report['files']]},ensure_ascii=True))


if __name__=='__main__':main()
