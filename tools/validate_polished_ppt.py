"""Validate text/font retention, footer consistency and all 38 exported PDF pages."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import shutil
import unicodedata
import zipfile
import pymupdf

from polish_full_presentation import SOURCE,TARGET,WORK,OUT,Presentation,paragraphs,font_assignments,U


def normalized(value):return ''.join(c for c in unicodedata.normalize('NFKC',value) if not c.isspace())


def main():
    a=Presentation(SOURCE);b=Presentation(TARGET);n=len(a.slides)
    manifest=json.loads((WORK/'build_manifest.json').read_text(encoding='utf-8'))
    assert n==len(b.slides)==38
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==manifest['source_sha256']
    per_slide=[]
    for number,(old,new) in enumerate(zip(a.slides,b.slides),1):
        assert not (paragraphs(old)-paragraphs(new)),number
        assert not (font_assignments(old)-font_assignments(new)),number
        pages=[sh for sh in new.shapes if sh.name=='Unified page number']
        assert len(pages)==1 and pages[0].text==f'{number:02d} / 38'
        assert (pages[0].left,pages[0].top,pages[0].width)==(U(17.25),U(10.67),U(1.5))
        rules=[sh for sh in new.shapes if sh.name=='Visual connector' and sh.top==U(10.4) and sh.left==U(1.25) and sh.width==U(17.5)]
        assert len(rules)==1,number
        assert old._element.get('show')==new._element.get('show'),number
        per_slide.append({'slide':number,'original_body_paragraphs':sum(paragraphs(old).values()),'body_text_retained':True,'latin_and_east_asian_font_faces_retained':True,'uniform_footer':True})
    with zipfile.ZipFile(SOURCE) as z1,zipfile.ZipFile(TARGET) as z2:
        others=[name for name in z1.namelist() if not re.match(r'ppt/slides/slide\d+\.xml$',name)]
        assert z1.namelist()==z2.namelist()
        assert all(z1.read(name)==z2.read(name) for name in others)
        assert z2.testzip() is None
    native=json.loads((WORK/'after/native_validation.json').read_text(encoding='utf-8-sig'))
    assert native['native_text_overflows']==[]
    pdf=WORK/'after/preview.pdf';doc=pymupdf.open(pdf);assert len(doc)==38
    rendered_missing={};faces=set()
    for i,page in enumerate(doc,1):
        text=page.get_text()
        assert re.search(rf'\b{i:02d}\s*/\s*38\b',text),i
        need=Counter()
        for paragraph,count in paragraphs(a.slides[i-1]).items():need.update(normalized(paragraph)*count)
        missing=need-Counter(normalized(text))
        if missing:rendered_missing[i]=dict(missing)
        for block in page.get_text('dict')['blocks']:
            for line in block.get('lines',[]):
                for span in line.get('spans',[]):
                    if span['text'].strip():faces.add(span['font'])
    # XML identity is the primary text audit. PDF character coverage checks rendering as well.
    assert not rendered_missing,rendered_missing
    assert all('Pretendard' in face for face in faces),faces
    dest=TARGET.with_suffix('.pdf');shutil.copy2(pdf,dest)
    report={'all_passed':True,'slide_count':38,'pdf_pages':38,'source_file_unchanged':True,
        'body_paragraphs_preserved':sum(r['original_body_paragraphs'] for r in per_slide),
        'all_original_body_text_preserved':True,'all_original_latin_east_asian_complex_font_bindings_preserved':True,
        'original_master_layout_theme_media_chart_workbook_and_notes_bytes_preserved':True,
        'uniform_rules_and_page_numbers_all_slides':True,'native_text_overflows':0,
        'pdf_character_coverage_complete':True,'pdf_fonts':sorted(faces),'visually_reviewed':False,
        'pptx':str(TARGET.relative_to(TARGET.parents[2])),'pptx_sha256':hashlib.sha256(TARGET.read_bytes()).hexdigest(),
        'pdf':str(dest.relative_to(dest.parents[2])),'pdf_sha256':hashlib.sha256(dest.read_bytes()).hexdigest(),
        'training_performed':False,'per_slide':per_slide}
    (OUT/'presentation_polish_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    (OUT/'presentation_polish_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='per_slide'},ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':main()
