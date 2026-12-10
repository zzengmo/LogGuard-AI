"""Validate full-cache audit consistency and exported EDA slides; render PDF review sheets."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'work/ppt_overview/vendor'))
import pandas as pd
from pptx import Presentation
import pymupdf
from PIL import Image,ImageDraw

OUT=ROOT/'output/ppt';WORK=ROOT/'work/ppt_eda';DATA=ROOT/'outputs/presentation_eda';QA=WORK/'qa'


def J(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    QA.mkdir(exist_ok=True)
    s=J(DATA/'summary.json');q=pd.read_csv(DATA/'column_quality.csv')
    events=pd.read_csv(DATA/'event_distribution.csv');daily=pd.read_csv(DATA/'daily_counts.csv');hosts=pd.read_csv(DATA/'host_label_counts.csv');hist=pd.read_csv(DATA/'text_length_histogram.csv')
    for frame in [events,daily,hosts]:assert int(frame.rows.sum())==s['rows']
    assert int(events.rows.sum())==s['global_uid_unique']==s['rows']
    assert int(q['null'].sum())==0
    assert set(q.column)==set(pd.read_csv(DATA/'column_dictionary.csv').column)
    assert (q['missing_total']==q['null']+q.empty_string+q.whitespace_only).all()
    for col in ['command','message','parent_command']:assert int(hist.loc[hist.column==col,'rows'].sum())==s['rows']
    ppt=OUT/'LogGuard_AI_EDA_컬럼_품질_상세.pptx';pdf=OUT/'LogGuard_AI_EDA_컬럼_품질_상세.pdf'
    prs=Presentation(str(ppt));assert len(prs.slides)==17
    text=[];badfaces=[];outside=[]
    for n,slide in enumerate(prs.slides,1):
        assert slide.notes_slide.notes_text_frame and slide.notes_slide.notes_text_frame.text
        values=[]
        for sh in slide.shapes:
            if sh.has_text_frame:
                values.append(sh.text)
                for p in sh.text_frame.paragraphs:
                    for r in p.runs:
                        if r.text and r.font.name!='Pretendard':badfaces.append([n,r.font.name])
            if sh.left<0 or sh.top<0 or sh.left+sh.width>prs.slide_width+100 or sh.top+sh.height>prs.slide_height+100:outside.append([n,sh.name])
        text.append('\n'.join(values))
    assert not badfaces,badfaces
    assert not outside,outside
    dictionaries='\n'.join(text[2:5]);assert all(col in dictionaries for col in q.column)
    assert '89,246' in text[5] and '0' in text[5]
    assert '99.36%' in text[7] and '99.51%' in text[7]
    chart=[sh.chart for sl in prs.slides for sh in sl.shapes if sh.has_chart];assert len(chart)==1
    expected=[float(v)/10000 for v in daily.groupby('date').rows.sum().sort_index()]
    assert all(abs(a-b)<1e-9 for a,b in zip(expected,chart[0].series[0].values))
    with zipfile.ZipFile(ppt) as z:
        fonts=[name for name in z.namelist() if name.startswith('ppt/fonts/')];assert len(fonts)>=2
    doc=pymupdf.open(pdf);assert len(doc)==17
    faces=set();bad_pdf=[]
    for n,page in enumerate(doc,1):
        page.get_pixmap(matrix=pymupdf.Matrix(80/72,80/72),alpha=False).save(QA/f'page-{n:02}.png')
        for b in page.get_text('dict')['blocks']:
            for line in b.get('lines',[]):
                for span in line['spans']:
                    if span['text'].strip():faces.add(span['font'])
                    x0,y0,x1,y1=span['bbox']
                    if x0<-1 or y0<-1 or x1>page.rect.width+1 or y1>page.rect.height+1:bad_pdf.append([n,span['text']])
    assert all('Pretendard' in f for f in faces),faces
    assert not bad_pdf,bad_pdf
    for start in range(1,18,4):
        sheet=Image.new('RGB',(1600,940),'#dce6e9');draw=ImageDraw.Draw(sheet)
        for j,n in enumerate(range(start,min(start+4,18))):
            im=Image.open(QA/f'page-{n:02}.png');im.thumbnail((800,450));x=(j%2)*800;y=(j//2)*470
            sheet.paste(im,(x,y+20));draw.text((x+12,y+3),f'EDA {n:02}',fill='#142c38')
        sheet.save(QA/f'sheet-{start:02}.png')
    frozen=J(ROOT/'outputs/final/frozen_artifacts.json')['sha256']
    assert all(sha(ROOT/p)==h for p,h in frozen.items())
    assert all(sha(ROOT/p)==h for p,h in J(WORK/'preserved_presentations.json').items())
    native=J(OUT/'eda_native_validation.json')
    report={'slides':17,'full_cache_rows_audited':s['rows'],'columns_documented':len(q),
        'count_totals_reconciled':True,'daily_chart_matches_full_audit':True,'pdf_fonts':sorted(faces),
        'embedded_font_parts':fonts,'native_text_overflows':native['native_text_overflows'],
        'offslide_shapes':outside,'out_of_page_pdf_text':bad_pdf,'previous_presentations_preserved':True,
        'frozen_models_and_policies_preserved':True,'training_performed':False,'inference_performed':False,'visually_reviewed':False}
    (OUT/'eda_content_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False))


if __name__=='__main__':main()
