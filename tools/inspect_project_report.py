"""Render every report page for human visual review; never auto-approve review."""
import hashlib
import json
from pathlib import Path

import pymupdf as fitz
from PIL import Image, ImageDraw

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs/final'
REVIEW=ROOT/'work/detailed_pdf_review'


def main():
    info=json.loads((OUT/'detailed_report_manifest.json').read_text(encoding='utf-8'))
    path=ROOT/info['report']
    REVIEW.mkdir(parents=True,exist_ok=True)
    issues=[];invalid=[];pages=[]
    with fitz.open(path) as document:
        assert len(document)==info['pages']
        assert len(document.get_toc())==info['chapters']+info['sections']
        for i,page in enumerate(document):
            text=page.get_text()
            for block in page.get_text('dict')['blocks']:
                if block['type']!=0:continue
                for line in block['lines']:
                    for span in line['spans']:
                        x0,y0,x1,y1=span['bbox']
                        if x0<35 or x1>page.rect.width-35 or y0<10 or y1>page.rect.height-10:
                            issues.append({'page':i+1,'text':span['text'],'bbox':span['bbox']})
            if '\ufffd' in text or '\x00' in text:invalid.append(i+1)
            destination=REVIEW/f'page-{i+1:02}.png'
            page.get_pixmap(matrix=fitz.Matrix(1.2,1.2),alpha=False).save(destination)
            pages.append({'page':i+1,'characters':len(text),'image':destination.relative_to(ROOT).as_posix()})
        for start in range(0,len(document),6):
            sheet=Image.new('RGB',(1380,1390),'#dce4e8');draw=ImageDraw.Draw(sheet)
            for k in range(6):
                index=start+k
                if index>=len(document):break
                im=Image.open(REVIEW/f'page-{index+1:02}.png').convert('RGB');im.thumbnail((438,636))
                x=13+(k%3)*460;y=34+(k//3)*689
                sheet.paste(im,(x,y));draw.text((x,y-20),f'Page {index+1}',fill='#153646')
            sheet.save(REVIEW/f'sheet-{start//6+1:02}.png')
        result={'report':info['report'],'pages':len(document),'pdf_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),
                'text_boundary_issues':issues,'invalid_characters':bool(invalid),'invalid_character_pages':invalid,
                'all_pages_rendered':True,'render_directory':REVIEW.relative_to(ROOT).as_posix(),
                'all_pages_rendered_and_reviewed':False,'visually_reviewed':False,'reviewed_pages':[],
                'outline_entries':len(document.get_toc()),'clickable_links':sum(len(p.get_links()) for p in document),
                'page_inventory':pages,'summary_preserved':info['summary_preserved'],
                'training_performed':False}
    (OUT/'pdf_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'pages':result['pages'],'boundary_issues':len(issues),'invalid_pages':invalid,
                      'render_directory':result['render_directory'],'visually_reviewed':False},indent=2),flush=True)


if __name__=='__main__':main()
