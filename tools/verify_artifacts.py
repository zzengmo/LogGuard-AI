"""최종 ipynb/PDF의 실행 오류, 한글, 페이지 경계를 검사하고 검토용 PNG를 만든다."""
from pathlib import Path
import json,sys
import nbformat
import pymupdf
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'work'/'pdf_review'; OUT.mkdir(parents=True,exist_ok=True)
notebook=nbformat.read(ROOT/'LogGuard_AI.ipynb',as_version=4)
code_cells=[c for c in notebook.cells if c.cell_type=='code']
errors=[o for c in code_cells for o in c.outputs if o.get('output_type')=='error']
assert not errors, '노트북 오류 출력이 남아 있습니다.'
assert all(c.execution_count is not None for c in code_cells),'실행하지 않은 코드 셀이 있습니다.'
for i,c in enumerate(notebook.cells):
    if c.cell_type=='code': compile(c.source,f'cell-{i+1}','exec')

pdf=ROOT/'output'/'pdf'/'LogGuard_AI_설명서.pdf'
document=pymupdf.open(pdf)
pages=[]; boundary_errors=[]
for i,page in enumerate(document):
    text=page.get_text()
    assert '\ufffd' not in text and '\u25a0' not in text, f'한글 렌더링 의심: {i+1}'
    for block in page.get_text('dict')['blocks']:
        for line in block.get('lines',[]):
            for span in line['spans']:
                x0,y0,x1,y1=span['bbox']
                if x0<30 or x1>page.rect.width-29 or y0<10 or y1>page.rect.height-10:
                    boundary_errors.append({'page':i+1,'text':span['text'],'bbox':list(span['bbox'])})
    pix=page.get_pixmap(matrix=pymupdf.Matrix(1.2,1.2))
    pix.save(OUT/f'page_{i+1:02}.png')
    body=[b[4] for b in page.get_text('blocks') if b[1]>45 and b[3]<page.rect.height-45 and len(b)>4]
    pages.append({'page':i+1,'text_characters':len(text),'body_start':' '.join(body)[:160]})
assert not boundary_errors, boundary_errors
font=ImageFont.truetype(r'C:\Windows\Fonts\malgun.ttf',18)
for start in range(0,len(document),9):
    sheet=Image.new('RGB',(1080,1584),'#dae3e9'); draw=ImageDraw.Draw(sheet)
    for k,index in enumerate(range(start,min(start+9,len(document)))):
        im=Image.open(OUT/f'page_{index+1:02}.png').convert('RGB')
        im.thumbnail((338,478))
        x=12+(k%3)*360; y=12+(k//3)*528
        sheet.paste(im,(x,y)); draw.text((x+5,y+482),f'Page {index+1:02}',font=font,fill='#142b42')
    sheet.save(OUT/f'contact_{start//9+1:02}.png')
report={'notebook_code_cells':len(code_cells),'notebook_errors':len(errors),'pdf_pages':len(document),
        'pdf_boundary_errors':boundary_errors,'pages':pages}
if notebook.metadata.get('logguard',{}).get('full_archive'):
    result_dir=ROOT/'outputs'/'full'
    acme=pd.read_csv(result_dir/'acme_metrics.csv')
    audit=json.loads((result_dir/'acme_complete.json').read_text(encoding='utf-8'))
    assert (acme.loc[acme.split=='official_test','n']==audit['test_rows']).all()
    assert audit['test_rows']==1092559-audit['identical_duplicate_test_rows_removed']-audit['id_overlap']
    calibration=acme[acme.split=='calibration']; assert (calibration.FPR<=calibration.budget+1e-12).all()
    report['acme_official_test_rows_verified']=audit['test_rows']
    scope=json.loads((result_dir/'archive_coverage.json').read_text(encoding='utf-8'))
    assert scope['processed_members']==scope['archive_members']==672 and scope['sampling_probability']==1.0
    report['dedale_all_archive_hours_verified']=672
    report['dedale_target_host_rows']=scope['target_host_rows']
    checks=json.loads((result_dir/'validation_checks.json').read_text(encoding='utf-8'))
    assert all(v=='PASS' for v in checks['checks'].values())
else:
    acme=pd.read_csv(ROOT/'outputs'/'acme_metrics.csv')
    audit=json.loads((ROOT/'outputs'/'acme_overlap_audit.json').read_text(encoding='utf-8'))
    assert (acme.loc[acme.split=='official_test','n']==audit['test_rows_evaluated']).all()
    assert audit['test_rows_evaluated']==1092559-audit['official_test_rows_removed_for_train_id_overlap']
    assert (acme.loc[acme.split=='calibration','FPR']<=.01).all()
    report['acme_official_test_rows_verified']=audit['test_rows_evaluated']
(OUT/'artifact_qa.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'notebook_code_cells':len(code_cells),'pdf_pages':len(document),'boundary_errors':len(boundary_errors)},indent=2))
