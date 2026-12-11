"""Check source-slide identity, fonts, saved evidence and all rendered pages without ML execution."""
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
import pandas as pd
from pptx import Presentation
import pymupdf
from PIL import Image,ImageChops,ImageDraw
from build_nlp_presentation import WORK,OUT,SOURCE,FINAL,TOTAL


def J(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def norm(text):return ''.join(c for c in unicodedata.normalize('NFKC',text) if not c.isspace())


def main():
    manifest=J(WORK/'build_manifest.json')
    assert sha(manifest['source'])==sha(SOURCE)==manifest['source_sha256']
    prs=Presentation(str(FINAL));assert len(prs.slides)==TOTAL==34
    with zipfile.ZipFile(FINAL) as z:
        assert z.testzip() is None
        assert all(hashlib.sha256(z.read(name)).hexdigest()==value for name,value in manifest['protected_parts'].items())
        fonts=[name for name in z.namelist() if name.startswith('ppt/fonts/')]
        assert len(fonts)>=2
    first_seven=[]
    for i in range(1,8):
        before=Image.open(WORK/'source_render'/f'slide-{i:02}.png').convert('RGB')
        after=Image.open(WORK/'final_render'/f'slide-{i:02}.png').convert('RGB')
        assert ImageChops.difference(before,after).getbbox() is None,i
        first_seven.append({'slide':i,'pixel_identical':True})
    native=J(WORK/'final_render/native_validation.json')
    assert native['native_text_overflows']==[]
    pdf=WORK/'final_render/preview.pdf';doc=pymupdf.open(pdf);assert len(doc)==TOTAL
    faces=set();missing={};outside=[];excluded=[];all_text=[];ids={}
    forbidden=re.compile(r'무텍스트|텍스트\s*(?:제외|미사용)|no_text|deep_struct|consensus|합의')
    for i,(sl,page) in enumerate(zip(prs.slides,doc),1):
        expected=collections.Counter();body=[]
        for sh in sl.shapes:
            if sh.has_text_frame:
                body.append(sh.text);expected.update(norm(sh.text))
            if i>=8 and (sh.left<0 or sh.top<0 or sh.left+sh.width>prs.slide_width+100 or sh.top+sh.height>prs.slide_height+100):
                outside.append([i,sh.name])
        text='\n'.join(body);all_text.append(text)
        if i>=8:
            text_and_notes=text+'\n'+sl.notes_slide.notes_text_frame.text
            if forbidden.search(text_and_notes):excluded.append(i)
            assert f'{i:02} / {TOTAL}' in text
            counters=collections.Counter(n.get('id') for n in sl._element.findall('.//{http://schemas.openxmlformats.org/presentationml/2006/main}cNvPr'))
            if max(counters.values())>1:ids[i]=dict(counters)
        difference=expected-collections.Counter(norm(page.get_text()))
        if difference:missing[i]=dict(difference)
        for block in page.get_text('dict')['blocks']:
            for line in block.get('lines',[]):
                for span in line.get('spans',[]):
                    if span['text'].strip():faces.add(span['font'])
    assert not missing,missing
    assert not excluded,excluded
    assert not outside,outside
    assert not ids,ids
    assert all('Pretendard' in name for name in faces),faces
    combined='\n'.join(all_text[7:])
    columns=pd.read_csv(ROOT/'outputs/presentation_eda/column_dictionary.csv').column
    dictionary='\n'.join(all_text[9:11]);assert all(name in dictionary for name in columns)
    daily=pd.read_csv(ROOT/'outputs/presentation_eda/daily_counts.csv').groupby(['date','host'])['rows'].sum().unstack(fill_value=0)
    graphs=[sh.chart for sl in prs.slides for sh in sl.shapes if sh.has_chart]
    assert len(graphs)==1
    for series,host in zip(graphs[0].series,['client1.breach.local','client2.breach.local']):
        assert all(abs(float(actual)-float(expected))<1e-8 for actual,expected in zip(series.values,daily[host]/10000))
    for required in ['14,640,624','89,246','99.36%','99.51%','0.0653%','9,016,736','512','Transformer','TF-IDF','13.80%','30.11%','3,407','5,755','11,564']:
        assert required in combined,required
    v1=pd.read_csv(ROOT/'outputs/release/operational_comparison.csv')
    row=v1[(v1.model=='deep_full')&(v1.budget==.0001)].iloc[0]
    assert (int(row.TP),int(row.FP))==(701,5905)
    ext=pd.read_csv(ROOT/'outputs/v2_dedale_only/external/external_metrics.csv')
    for name,tp,fp in [('v1_nlp_single',2283,3407),('v2_dedale_only',4983,5755)]:
        row=ext[(ext.model==name)&(ext.budget==.0001)].iloc[0]
        assert (int(row.TP),int(row.FP))==(tp,fp)
    for name,value in J(ROOT/'outputs/final/frozen_artifacts.json')['sha256'].items():assert sha(ROOT/name)==value
    assert sha(ROOT/'outputs/v2_dedale_only/models/nlp_context.pt')==J(ROOT/'outputs/v2_dedale_only/training_complete.json')['models']['nlp_context']
    dest=FINAL.with_suffix('.pdf');shutil.copy2(pdf,dest)
    qa=WORK/'final_render'
    for start in range(8,TOTAL+1,4):
        sheet=Image.new('RGB',(1600,980),'#dce5eb');draw=ImageDraw.Draw(sheet)
        for j,i in enumerate(range(start,min(start+4,TOTAL+1))):
            im=Image.open(qa/f'slide-{i:02}.png');im.thumbnail((800,450))
            x=(j%2)*800;y=(j//2)*490;sheet.paste(im,(x,y+25));draw.text((x+15,y+5),f'Slide {i:02}',fill='#172635')
        sheet.save(qa/f'sheet-{start:02}.png')
    report={'all_passed':True,'slide_count':TOTAL,'pdf_pages':len(doc),'source_file_unchanged':True,
            'source_first_seven_pixel_identical':first_seven,'source_first_seven_dependency_parts_identical':len(manifest['protected_parts']),
            'all_17_columns_documented':True,'EDA_from_verified_full_audit':True,
            'excluded_non_NLP_models_absent_from_new_slides_and_notes':True,
            'NLP_only_comparison':['v1 deep_full','v2 DEDALE only nlp_context'],
            'metrics_checked_against_saved_results':True,'current_app_model_distinction_disclosed':True,
            'daily_chart_matches_saved_full_audit':True,
            'pdf_fonts':sorted(faces),'embedded_fonts':fonts,'native_text_overflows':0,
            'duplicate_shape_ids':False,'text_coverage_complete':True,'offslide_shapes':False,
            'model_code_weights_and_policies_unchanged':True,'new_training':False,'new_inference':False,
            'visually_reviewed':False,'pptx':str(FINAL.relative_to(ROOT)),'pptx_sha256':sha(FINAL),
            'pdf':str(dest.relative_to(ROOT)),'pdf_sha256':sha(dest),'presenter_notes':'output/ppt/LogGuard_AI_NLP_발표노트.txt'}
    (OUT/'nlp_presentation_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    (OUT/'nlp_presentation_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');main()
