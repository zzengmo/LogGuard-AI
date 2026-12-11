"""Layout-only edits to the attached 38-slide deck, with exact body-text/font audits."""
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'work/ppt_overview/vendor'))
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE as S,MSO_CONNECTOR
from pptx.enum.text import MSO_AUTO_SIZE,MSO_ANCHOR,PP_ALIGN
from pptx.oxml.xmlchemy import OxmlElement
from pptx.oxml.ns import qn
from pptx.util import Inches,Pt

WORK=ROOT/'work/ppt_polish_20261211'
SOURCE=Path(json.loads((WORK/'inventory.json').read_text(encoding='utf-8'))['source'])
OUT=ROOT/'output/ppt'
TARGET=OUT/'LogGuard_AI_전체_디자인정리.pptx'
C={'ink':'172635','muted':'5F7483','teal':'126D87','line':'D6E4EC','soft':'E4F0F5','white':'FFFFFF',
    'gray':'9CAEBB','blue':'3767A2','pale':'ECF3F7','cyan':'72D5E8','amber':'9B6A22','amber_bg':'F5EBD9','green':'22846B'}
U=Inches
PAGE=re.compile(r'^\s*\d+\s*/\s*\d+\s*$')
SPEAKER_PAGE=re.compile(r'\s*·\s*\d+\s*/\s*\d+\s*$')


def rgb(c):return RGBColor.from_string(C.get(c,c))
def pos(sh,x,y,w,h):sh.left=U(x);sh.top=U(y);sh.width=U(w);sh.height=U(h);return sh
def delete(sh):sh._element.getparent().remove(sh._element)
def byid(slide,number):return next(sh for sh in slide.shapes if sh.shape_id==number)


def style(sh,size=None,color=None,bold=None,align=None):
    if not sh.has_text_frame:return sh
    sh.text_frame.word_wrap=True;sh.text_frame.auto_size=MSO_AUTO_SIZE.NONE
    sh.text_frame.margin_left=sh.text_frame.margin_right=sh.text_frame.margin_top=sh.text_frame.margin_bottom=0
    for p in sh.text_frame.paragraphs:
        p._p.get_or_add_pPr().set('latinLnBrk','0')
        if align is not None:p.alignment=align
        for r in p.runs:
            if size is not None:r.font.size=Pt(size)
            if color is not None:r.font.color.rgb=rgb(color)
            if bold is not None:r.font.bold=bold
    return sh


def label(slide,x,y,w,h,value,size=18,color='muted',bold=False,align=PP_ALIGN.LEFT,name='Visual axis'):
    sh=slide.shapes.add_textbox(U(x),U(y),U(w),U(h));sh.name=name
    sh.text_frame.text=str(value);sh.text_frame.vertical_anchor=MSO_ANCHOR.TOP
    for p in sh.text_frame.paragraphs:
        for r in p.runs:
            r.font.name='Pretendard'
            for tag in ['a:ea','a:cs']:
                f=OxmlElement(tag);f.set('typeface','Pretendard');r._r.get_or_add_rPr().append(f)
    return style(sh,size,color,bold,align)


def rect(slide,x,y,w,h,fill='soft',stroke=None,kind=S.RECTANGLE,alpha=None):
    sh=slide.shapes.add_shape(kind,U(x),U(y),U(w),U(h));sh.name='Visual / '+str(kind)
    if fill is None:sh.fill.background()
    else:
        sh.fill.solid();sh.fill.fore_color.rgb=rgb(fill)
        if alpha is not None:
            color=sh._element.spPr.find('.//{http://schemas.openxmlformats.org/drawingml/2006/main}srgbClr')
            el=OxmlElement('a:alpha');el.set('val',str(int(alpha*1000)));color.append(el)
    if stroke:sh.line.color.rgb=rgb(stroke);sh.line.width=Pt(1.4)
    else:sh.line.fill.background()
    return sh


def line(slide,x,y,x2,y2,color='line',width=1.4,arrow=False,dash=False):
    sh=slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,U(x),U(y),U(x2),U(y2));sh.name='Visual connector';sh.line.color.rgb=rgb(color);sh.line.width=Pt(width)
    ln=sh._element.spPr.get_or_add_ln()
    if arrow:
        node=OxmlElement('a:tailEnd');node.set('type','triangle');node.set('w','sm');node.set('len','sm');ln.append(node)
    if dash:
        node=OxmlElement('a:prstDash');node.set('val','dash');ln.append(node)
    return sh


def dot(slide,x,y,r=.08,color='teal'):return rect(slide,x-r,y-r,2*r,2*r,color,kind=S.OVAL)


def glyph(slide,kind,x,y,size=.75,color='teal'):
    def L(a,b,c,d,width=1.7):line(slide,x+a*size,y+b*size,x+c*size,y+d*size,color,width)
    def R(a,b,w,h,fill=None,typ=S.RECTANGLE):return rect(slide,x+a*size,y+b*size,w*size,h*size,fill,color,typ)
    if kind in {'file','logs'}:
        R(.18,.08,.62,.82)
        for b in [.31,.48,.65]:L(.3,b,.67,b)
        if kind=='logs':R(.04,.2,.12,.64,'soft')
    elif kind=='clock':
        R(.08,.08,.84,.84,None,S.OVAL);L(.5,.5,.5,.24);L(.5,.5,.73,.63)
    elif kind=='process':
        R(.35,.07,.3,.22,'soft');R(.04,.69,.29,.23,'soft');R(.67,.69,.29,.23,'soft');L(.5,.29,.5,.49);L(.18,.49,.82,.49);L(.18,.49,.18,.69);L(.82,.49,.82,.69)
    elif kind=='filter':
        L(.07,.1,.93,.1);L(.07,.1,.4,.56);L(.93,.1,.6,.56);L(.4,.56,.4,.92);L(.6,.56,.6,.78);L(.4,.92,.6,.78)
    elif kind=='vector':
        for i in range(4):
            for j in range(4):rect(slide,x+i*size*.24,y+j*size*.24,size*.13,size*.13,color if (i+j)%3 else 'soft')
    elif kind=='cnn':
        for i in range(5):
            for j in range(3):rect(slide,x+i*size*.19,y+j*size*.28,size*.12,size*.2,'soft')
        R(.17,-.04,.59,.9)
    elif kind=='attention':
        points=[(.18,.18),(.82,.18),(.5,.5),(.18,.82),(.82,.82)]
        for a,b in points:
            for c,d in points:
                if a<c:L(a,b,c,d,.8)
        for a,b in points:dot(slide,x+a*size,y+b*size,size*.065,color)
    elif kind=='lock':
        R(.2,.42,.6,.5,'soft');R(.33,.04,.34,.56,None,S.OVAL);L(.5,.58,.5,.78)
    elif kind=='balance':
        L(.5,.08,.5,.88);L(.12,.28,.88,.28);L(.2,.3,.08,.61);L(.2,.3,.32,.61);L(.08,.61,.32,.61);L(.8,.3,.68,.61);L(.8,.3,.92,.61);L(.68,.61,.92,.61);L(.28,.9,.72,.9)
    elif kind=='search':R(.05,.03,.64,.64,None,S.OVAL);L(.59,.62,.95,.98,3)
    elif kind=='bell':
        R(.2,.12,.6,.7,None,S.ARC);L(.16,.78,.84,.78);L(.16,.78,.25,.64);L(.84,.78,.75,.64);dot(slide,x+.5*size,y+.91*size,size*.06,color)
    elif kind=='shield':
        for a,b,c,d in [(.5,.04,.87,.18),(.87,.18,.8,.65),(.8,.65,.5,.95),(.5,.95,.2,.65),(.2,.65,.13,.18),(.13,.18,.5,.04),(.3,.49,.45,.65),(.45,.65,.72,.32)]:L(a,b,c,d)
    elif kind=='comparison':
        L(.06,.93,.96,.93);L(.06,.93,.06,.1);R(.23,.49,.22,.44,'soft');R(.61,.18,.22,.75,'soft')
    elif kind=='database':
        R(.1,.12,.8,.26,'soft',S.OVAL);L(.1,.25,.1,.83);L(.9,.25,.9,.83);R(.1,.7,.8,.25,'soft',S.OVAL)


def cell_text(slide,cell,x,y,w,h,size=None,color=None,bold=None,align=None):
    sh=slide.shapes.add_textbox(U(x),U(y),U(w),U(h));sh.name='Content / '+cell.text[:52].replace('\n',' ')
    frame=sh.text_frame
    for p in list(frame._txBody.p_lst):frame._txBody.remove(p)
    for p in cell.text_frame._txBody.p_lst:frame._txBody.append(deepcopy(p))
    frame.vertical_anchor=MSO_ANCHOR.TOP
    return style(sh,size,color,bold,align)


def table_data(slide):
    sh=next(sh for sh in slide.shapes if sh.has_table)
    # Keep the existing cells alive while their XML paragraphs are copied into editable shapes.
    return sh,[[cell for cell in row.cells] for row in sh.table.rows]


def clean_visuals(slide):
    for sh in list(slide.shapes):
        if sh.top<U(2.4) or sh.top>U(9.75):continue
        if sh.has_text_frame and sh.text.strip():continue
        if sh.has_table or sh.has_chart or sh.shape_type==13:continue
        if sh.width>U(19) and sh.height>U(10):continue
        delete(sh)


def cells_overview(slide,mode='lanes'):
    """Replace a three-column explanatory table with open process lanes."""
    table,rows=table_data(slide);count=len(rows)-1;clean_visuals(slide);delete(table)
    if mode=='columns':
        left=1.25;labelw=2.65;start=4.3;gap=.28;w=(18.75-start-gap*(count-1))/count
        for row_i,y in enumerate([3.42,4.72,6.45]):cell_text(slide,rows[0][row_i],left,y,labelw,.8,19,'muted',True)
        for i,row in enumerate(rows[1:]):
            x=start+i*(w+gap);line(slide,x,3.08,x+w,3.08,'teal' if i%2==0 else 'blue',3)
            cell_text(slide,row[0],x,3.42,w,.78,25,'teal',True)
            cell_text(slide,row[1],x,4.72,w+.15,1.53,19,'ink')
            cell_text(slide,row[2],x,6.45,w,.93,30,'ink',True)
            glyph(slide,['file','clock','process','vector'][i%4],x+w-.55,7.1,.35)
    else:
        xs=[1.25,5.1,13.2];ws=[3.4,7.6,5.55]
        for cell,x,w in zip(rows[0],xs,ws):cell_text(slide,cell,x,3.15,w,.55,18,'muted',True)
        spacing=min(1.7,5.05/count);base=4.03
        for i,row in enumerate(rows[1:]):
            y=base+i*spacing;glyph(slide,['file','clock','process'][i%3],xs[0],y,.62)
            cell_text(slide,row[0],xs[0]+.86,y,2.6,.8,23,'teal',True)
            cell_text(slide,row[1],xs[1],y,ws[1],1.2,20,'ink')
            line(slide,12.86,y+.42,13.1,y+.42,'teal',1.5,True)
            cell_text(slide,row[2],xs[2],y,ws[2],1.2,20,'ink')
            if i<count-1:line(slide,1.25,y+spacing-.3,18.75,y+spacing-.3,'line',.8)


def timeline_split(slide):
    table,rows=table_data(slide);delete(table)
    colors=['teal','cyan','blue','gray'];x=1.25
    for days,color in zip([17,1,1,9],colors):
        width=17.5*days/28;rect(slide,x,3.88,width-.025,.35,color);x+=width
    headers=rows[0];ys=[4.72,5.52,6.2,6.88,7.66]
    for cell,y in zip(headers,ys):cell_text(slide,cell,1.25,y,2.45,.56,18,'muted',True)
    for i,row in enumerate(rows[1:]):
        x=4.15+i*3.66;dot(slide,x+.12,4.52,.06,colors[i])
        for j,(cell,y) in enumerate(zip(row,ys)):
            cell_text(slide,cell,x,y,3.5,.86 if j==4 else .55,25 if j==0 else 21.75,('blue' if i==2 else 'teal' if i in {0,1} else 'ink') if j==0 else 'ink',j==0)
        if i<3:line(slide,x+3.52,4.63,x+3.52,8.35,'line',.8)


def normalization(slide):
    for header,body,x,kind in [(8,9,1.25,'filter'),(10,11,7.292,'vector'),(12,13,13.333,'shield')]:
        glyph(slide,kind,x,3.25,.7);pos(byid(slide,header),x+1.0,3.4,4.2,.67)
        pos(byid(slide,body),x,4.65,5.2,1.3)
    line(slide,6.62,5.1,7.0,5.1,'teal',1.5,True);line(slide,12.67,5.1,13.06,5.1,'teal',1.5,True)


def contexts(slide):
    clean_visuals(slide);pos(byid(slide,8),1.25,3.12,8.25,.6);pos(byid(slide,9),1.25,4.1,8.25,.75)
    for i in range(5):
        dot(slide,1.65+i*1.35,5.34,.13,'teal')
        if i<4:line(slide,1.9+i*1.35,5.34,2.75+i*1.35,5.34,'teal',1.5,True)
    glyph(slide,'clock',8.15,4.99,.66)
    for number,y in [(10,5.97),(11,6.94),(12,7.88)]:pos(byid(slide,number),1.25,y,8.25,.67)
    line(slide,10.0,3.17,10.0,8.65)
    glyph(slide,'balance',17.8,3.45,.78)
    for number,y in [(13,3.12),(14,4.1),(15,5.57),(16,6.61),(17,7.64)]:pos(byid(slide,number),10.83,y,7.92,.81)


def log_example(slide):
    table,rows=table_data(slide);clean_visuals(slide);delete(table)
    ys=[3.57,4.72,5.72,6.78,7.66]
    for cell,y in zip(rows[0],ys):cell_text(slide,cell,1.25,y,2.7,.65,18,'muted',True)
    for i,row in enumerate(rows[1:]):
        x=4.2+i*4.88;col='amber' if i==2 else 'teal'
        dot(slide,x+.3,3.3,.12,col)
        if i<2:line(slide,x+.55,3.3,x+4.9,3.3,'line',2,True)
        for j,(cell,y) in enumerate(zip(row,ys)):
            cell_text(slide,cell,x,y,4.45,.82,33 if j==0 else 22,'amber' if i==2 and j in {0,4} else 'ink',j in {0,4})
        glyph(slide,'file' if i!=1 else 'vector',x+3.35,3.53,.66,col)
        if i<2:line(slide,x+4.6,4.4,x+4.6,8.0,'line',.8)


def loss_example(slide):
    table,rows=table_data(slide);clean_visuals(slide);delete(table)
    for cell,x,w in zip(rows[0],[1.25,8.2,10.4],[6.3,1.65,8.3]):cell_text(slide,cell,x,5.03,w,.6,20,'muted',True)
    for i,row in enumerate(rows[1:]):
        value=float(re.sub(r'[^0-9.\-]','',row[2].text))
        y=6.05+i*1.28;col='amber' if i==0 else 'teal'
        cell_text(slide,row[0],1.25,y,6.35,.7,25,'ink',True);cell_text(slide,row[1],8.2,y,1.5,.7,25,'ink')
        rect(slide,10.4,y+.13,6.55,.22,'soft');rect(slide,10.4,y+.13,6.55*value/1.8,.22,col)
        cell_text(slide,row[2],17.12,y,1.63,.65,23,col,True)


def consensus(slide):
    table,rows=table_data(slide);clean_visuals(slide);delete(table)
    xs=[1.25,4.55,7.23,10.1,13.5,16.45];ws=[3.0,2.35,2.38,2.9,2.45,2.3]
    for cell,x,w in zip(rows[0],xs,ws):cell_text(slide,cell,x,4.75,w,.7,19,'muted',True)
    for i,row in enumerate(rows[1:]):
        y=5.96+i*1.32;line(slide,4.15,y+.34,16.14,y+.34,'line',1)
        for j,(cell,x,w) in enumerate(zip(row,xs,ws)):
            if j in {1,2,3,4}:rect(slide,x-.05,y-.03,w+.1,.77,'pale')
            cell_text(slide,cell,x,y,w,.82,24 if j in {3,5} else 21.15,'teal' if j in {3,5} else 'ink',j in {3,5})
        dot(slide,10.0,y+.34,.065,'teal')


def bytes_input(slide):
    table,rows=table_data(slide);clean_visuals(slide);delete(table)
    xs=[1.25,6.9,14.65];ws=[5.45,7.55,4.1]
    cell_text(slide,rows[0][0],1.25,3.12,5.0,.5,19,'muted',True)
    cell_text(slide,rows[0][1],1.25,5.2,17.5,.5,19,'muted',True)
    cell_text(slide,rows[0][2],1.25,7.19,17.5,.5,19,'muted',True)
    for i,(row,x,w,col) in enumerate(zip(rows[1:],xs,ws,['teal','blue','gray'])):
        rect(slide,x,4.36,w,.25,col)
        cell_text(slide,row[0],x,3.75,w,.55,26,'teal',True)
        cell_text(slide,row[1],x,5.95,w,1.13,23,'ink')
        cell_text(slide,row[2],x,7.75,w,.56,29,'ink',True)


def encoder(slide):
    clean_visuals(slide)
    for number,kind,x in [(4,'vector',1.25),(6,'vector',5.78),(8,'cnn',10.3),(10,'attention',14.83)]:
        sh=byid(slide,number);pos(sh,x,4.07,3.92,1.0);style(sh,24.75,'ink',True,PP_ALIGN.CENTER);glyph(slide,kind,x+1.47,3.0,.75)
    for number in [5,7,9]:pos(byid(slide,number),byid(slide,number).left/914400,4.05,.606,.7)
    for number,count,x,w in [(11,96,1.25,5.208),(13,32,7.245,5.359),(15,9,13.255,5.495)]:
        for i in range(count):rect(slide,x+(i%24)*.17,5.0+(i//24)*.17,.105,.105,'teal' if number==11 else 'blue' if number==13 else 'gray')
        pos(byid(slide,number),x,5.95,w,.52);pos(byid(slide,number+1),x,6.7,w,1.26)


def context_gate(slide):
    table,rows=table_data(slide);clean_visuals(slide);delete(table)
    ys=[3.35,4.62,6.68];xs=[1.25,7.3,13.35];ws=[5.4,5.4,5.4]
    for header,y in zip(rows[0],ys):cell_text(slide,header,1.25,y-.2,17.5,.3,16.2,'muted',True)
    for i,(row,x,w) in enumerate(zip(rows[1:],xs,ws)):
        line(slide,x,3.92,x+w,3.92,'teal' if i!=2 else 'blue',3)
        cell_text(slide,row[0],x,3.5,w,.6,27,'teal',True)
        cell_text(slide,row[1],x,4.98,w,1.55,20,'ink')
        cell_text(slide,row[2],x,6.98,w,.75,38,'ink',True)


def training_factors(slide):
    table,rows=table_data(slide);clean_visuals(slide);delete(table)
    cell_text(slide,rows[0][0],1.25,4.47,17.5,.55,19,'muted',True)
    cell_text(slide,rows[0][1],1.25,6.25,17.5,.55,19,'muted',True)
    for i,(row,kind) in enumerate(zip(rows[1:],['database','balance','filter'])):
        x=1.25+i*6.05;glyph(slide,kind,x,5.2,.64)
        cell_text(slide,row[0],x+1,5.26,4.4,.7,27,'teal',True)
        cell_text(slide,row[1],x,6.98,5.55,1.37,20 if i==0 else 22,'ink')


def scored_output(slide):
    table,rows=table_data(slide);clean_visuals(slide);delete(table)
    xs=[1.25,7.05,11.4,16.25];ws=[5.3,3.8,3.7,2.5]
    for cell,x,w in zip(rows[0],xs,ws):cell_text(slide,cell,x,4.55,w,.6,19,'muted',True)
    # Shared, zero-inclusive logit axis. A score is not a probability.
    x0,x1,lo,hi=7.05,15.7,-.75,0.0
    for i,row in enumerate(rows[1:]):
        y=5.83+i*1.42;score=float(row[1].text.replace('−','-'));threshold=float(row[2].text.replace('−','-'))
        line(slide,x0,y+.7,x1,y+.7,'line',2)
        tx=x0+(threshold-lo)/(hi-lo)*(x1-x0);px=x0+(score-lo)/(hi-lo)*(x1-x0)
        line(slide,tx,y+.37,tx,y+1.03,'amber',1.4,False,True);dot(slide,px,y+.7,.1,'teal' if i==0 else 'amber')
        cell_text(slide,row[0],1.25,y,5.3,.87,23,'ink',i==1)
        cell_text(slide,row[1],px-.7,y-.02,1.55,.6,22,'teal' if i==0 else 'amber',True,PP_ALIGN.CENTER)
        cell_text(slide,row[2],tx-.85,y+.92,1.7,.43,17,'amber',False,PP_ALIGN.CENTER)
        cell_text(slide,row[3],16.25,y,2.5,.95,26,'teal' if i==0 else 'amber',True)
    label(slide,7.05,8.77,8.65,.25,'공통 점수 축  −0.75 → 0',14.4,'muted')
    pos(byid(slide,12),1.25,9.22,17.5,.67)


def version_comparison(slide):
    table,rows=table_data(slide);clean_visuals(slide);delete(table)
    cell_text(slide,rows[0][0],8.2,3.14,3.6,.6,18,'muted',True,PP_ALIGN.CENTER)
    cell_text(slide,rows[0][1],1.25,3.12,6.55,.6,32,'blue',True)
    cell_text(slide,rows[0][2],12.15,3.12,6.6,.6,32,'teal',True)
    for i,row in enumerate(rows[1:]):
        y=4.2+i*1.35
        if i<3:
            line(slide,1.55,y+.5,1.55,y+1.23,'blue',1,True);line(slide,12.45,y+.5,12.45,y+1.23,'teal',1,True)
        dot(slide,1.55,y+.2,.07,'blue');dot(slide,12.45,y+.2,.07,'teal')
        cell_text(slide,row[0],8.2,y,3.6,.95,20,'muted',True,PP_ALIGN.CENTER)
        cell_text(slide,row[1],2.0,y,5.8,1.1,21,'ink')
        cell_text(slide,row[2],12.7,y,6.05,1.1,20.25,'ink')


def results_graph(slide,external=False):
    table,rows=table_data(slide);clean_visuals(slide);delete(table)
    cell_text(slide,rows[0][0],1.25,3.13,1.25,.5,17,'muted',True)
    for i,x in enumerate([3.0,7.65]):
        dot(slide,x,3.35,.08,'gray' if i==0 else 'teal');cell_text(slide,rows[i+1][0],x+.25,3.13,4.25,.55,20,'muted' if i==0 else 'teal',True)
    for metric,x,max_value,ticks in [(4,1.25,100,[0,50,100]),(5,10.6,20 if external else .02,[0,10,20] if external else [0,.01,.02])]:
        width=6.5;cell_text(slide,rows[0][metric],x,3.88,8.15,.6,24,'teal',True,PP_ALIGN.LEFT)
        for value in ticks:
            xx=x+width*value/max_value;line(slide,xx,4.65,xx,6.07,'line',.7)
            label(slide,xx-.4,6.12,.85,.35,(f'{value:g}%'),13.5,'muted',align=PP_ALIGN.CENTER)
        for i,row in enumerate(rows[1:]):
            val=float(row[metric].text.strip('%'));y=4.8+i*.73;col='gray' if i==0 else 'teal'
            rect(slide,x,y,width*val/max_value,.26,col)
            cell_text(slide,row[metric],x+6.65,y-.16,1.5,.72,20,'muted' if i==0 else 'teal',True,PP_ALIGN.RIGHT)
    for j,(metric,x) in enumerate([(1,1.25),(2,7.3),(3,13.35)]):
        cell_text(slide,rows[0][metric],x,6.75,5.4,.5,20,'muted',True,PP_ALIGN.CENTER)
        cell_text(slide,rows[1][metric],x,7.42,2.5,.66,29,'muted',True,PP_ALIGN.CENTER)
        cell_text(slide,rows[2][metric],x+2.9,7.42,2.5,.66,29,'teal',True,PP_ALIGN.CENTER)
        line(slide,x,8.2,x+5.4,8.2,'line',.9)
    if external:
        pos(byid(slide,4),1.25,8.5,17.5,.64);style(byid(slide,4),24,'ink',True)
        pos(byid(slide,5),1.25,9.32,17.5,.55)
    else:
        for head,body,x in [(4,5,1.25),(6,7,10.303)]:
            pos(byid(slide,head),x,8.55,8.44,.46);style(byid(slide,head),21,'teal',True)
            pos(byid(slide,body),x,9.14,8.44,.7);style(byid(slide,body),20,'ink')


def summary(slide):
    clean_visuals(slide)
    for x,ids,kind in [(1.25,[110,111,112,113],'comparison'),(10.3,[115,116,117,118],'balance')]:
        glyph(slide,kind,x,3.22,.83)
        pos(byid(slide,ids[0]),x+1.15,3.36,7.25,.7)
        for number,y in zip(ids[1:],[4.75,5.91,7.1]):pos(byid(slide,number),x,y,8.35,.9)
    line(slide,9.85,3.3,9.85,8.05)


def limits(slide):
    clean_visuals(slide)
    for i,(ids,kind) in enumerate([([110,111,112,113],'search'),([116,117,118,119],'logs'),([122,123,124,125],'bell')]):
        x=1.25+i*6.05;glyph(slide,kind,x,3.22,1.0)
        for number,y,h in zip(ids,[4.7,5.43,6.7,7.32],[.5,1.0,.55,.65]):pos(byid(slide,number),x,y,5.4,h)
        line(slide,x,8.24,x+5.4,8.24,'line',1.1)


def error_analysis(slide):
    clean_visuals(slide)
    for x,ids,kind in [(1.25,[111,112,113,114],'search'),(10.3,[117,118,119,120],'process')]:
        glyph(slide,kind,x,3.43,1.0,'amber' if x<2 else 'teal')
        for number,y,h in zip(ids,[4.85,5.55,6.8,7.45],[.5,.8,.65,.65]):pos(byid(slide,number),x,y,8.35,h)
    line(slide,9.85,3.4,9.85,8.15)


def roadmap(slide):
    clean_visuals(slide)
    for i,(ids,kind) in enumerate([([109,110,111],'filter'),([113,114,115],'database'),([117,118,119],'comparison')]):
        x=1.25+i*6.05;glyph(slide,kind,x,3.35,.95)
        pos(byid(slide,ids[0]),x+1.27,3.47,1.0,.65)
        pos(byid(slide,ids[1]),x,4.88,5.4,1.52)
        pos(byid(slide,ids[2]),x,6.77,5.4,1.5)
        if i<2:line(slide,x+4.55,3.83,x+5.65,3.83,'teal',1.6,True)


def protocol(slide):
    clean_visuals(slide)
    for x,ids,kind in [(1.25,[109,110],'process'),(7.3,[113,114],'lock'),(13.35,[117,118],'comparison')]:
        glyph(slide,kind,x+1.95,3.15,1.0)
        pos(byid(slide,ids[0]),x,4.67,5.4,.8);style(byid(slide,ids[0]),28,'ink',True,PP_ALIGN.CENTER)
        pos(byid(slide,ids[1]),x,5.77,5.4,.85);style(byid(slide,ids[1]),21.6,'muted',False,PP_ALIGN.CENTER)
    pos(byid(slide,111),6.62,4.78,.69,.7);pos(byid(slide,115),12.69,4.78,.69,.7)
    pos(byid(slide,120),1.61,7.6,16.77,1.05)


def is_footer_text(sh):
    return sh.has_text_frame and sh.top>U(10.25) and (PAGE.match(sh.text) or '발표자' in sh.text)


def footer(slide,index,total):
    for sh in list(slide.shapes):
        if is_footer_text(sh):
            if '발표자' in sh.text:
                original_props=deepcopy(sh.text_frame.paragraphs[0].runs[0]._r.get_or_add_rPr())
                sh.text=SPEAKER_PAGE.sub('',sh.text)
                for p in sh.text_frame.paragraphs:
                    for r in p.runs:
                        if r._r.rPr is not None:r._r.remove(r._r.rPr)
                        r._r.insert(0,deepcopy(original_props))
                pos(sh,12.5,10.67,4.6,.34);style(sh,14.4,'muted')
            else:delete(sh)
        elif sh.shape_type==9 and sh.top>U(9.95) and sh.width>U(15):delete(sh)
        elif sh.has_text_frame and sh.text.strip() and sh.top>U(10.25):
            if sh.text.startswith(('출처:','원 분석:')):pos(sh,sh.left/914400,10.67,min(sh.width/914400,7.4),.34)
            elif sh.text.startswith('LogGuard'):pos(sh,1.25,10.67,min(sh.width/914400,10.5),.34)
    line(slide,1.25,10.4,18.75,10.4,'teal',.85)
    label(slide,17.25,10.67,1.5,.34,f'{index:02d} / {total:02d}',14.4,'white' if index==1 else 'muted',align=PP_ALIGN.RIGHT,name='Unified page number')


def prepare_cover_and_comic(prs):
    byid(prs.slides[0],7).height=U(2.6)
    s=prs.slides[2]
    for sh in s.shapes:
        if sh.top<U(1.7):continue
        if sh.shape_type==13:
            factor=.882;sh.width=int(sh.width*factor);sh.height=int(sh.height*factor)
        else:
            sh.top=U(1.9+(sh.top/914400-1.9)*.86)
            if sh.left>U(13):
                sh.left-=U(.85)
                if sh.width>U(1):sh.width+=U(.85)


def paragraphs(slide):
    records=[]
    def get(sh):
        if sh.shape_type==6:
            for child in sh.shapes:get(child)
        if sh.has_table:
            for row in sh.table.rows:
                for cell in row.cells:
                    for p in cell.text_frame.paragraphs:
                        if p.text.strip():records.append(' '.join(p.text.split()))
        if sh.has_text_frame and not is_footer_text(sh) and sh.name!='Unified page number':
            for p in sh.text_frame.paragraphs:
                if p.text.strip():records.append(' '.join(p.text.split()))
    for sh in slide.shapes:get(sh)
    return Counter(records)


def font_assignments(slide):
    out=[]
    def get(sh):
        if sh.shape_type==6:
            for ch in sh.shapes:get(ch)
        frames=[sh.text_frame] if sh.has_text_frame and not is_footer_text(sh) else []
        if sh.has_table:frames.extend(cell.text_frame for row in sh.table.rows for cell in row.cells)
        for frame in frames:
            for p in frame.paragraphs:
                for r in p.runs:
                    if r.text.strip():
                        props=r._r.get_or_add_rPr()
                        bindings=tuple((tag,props.find(qn('a:'+tag)).get('typeface') if props.find(qn('a:'+tag)) is not None else None) for tag in ['latin','ea','cs'])
                        out.append((' '.join(r.text.split()),r.font.name,bindings))
    for sh in slide.shapes:get(sh)
    return Counter(out)


def main():
    original=Presentation(SOURCE);prs=Presentation(SOURCE);total=len(prs.slides);before_source=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    prepare_cover_and_comic(prs)
    timeline_split(prs.slides[15]);normalization(prs.slides[16]);contexts(prs.slides[17])
    # Slide 19 is intentionally a lookup table; the precise column definitions remain intact.
    log_example(prs.slides[19]);cells_overview(prs.slides[20]);cells_overview(prs.slides[21]);cells_overview(prs.slides[22],'columns')
    for number in [24,25,27,29,30]:clean_visuals(prs.slides[number-1])
    loss_example(prs.slides[23]);consensus(prs.slides[24]);bytes_input(prs.slides[25]);encoder(prs.slides[26]);context_gate(prs.slides[27]);training_factors(prs.slides[28]);scored_output(prs.slides[29]);version_comparison(prs.slides[30])
    results_graph(prs.slides[31]);results_graph(prs.slides[32],True)
    summary(prs.slides[33]);limits(prs.slides[34]);error_analysis(prs.slides[35]);roadmap(prs.slides[36]);protocol(prs.slides[37])
    for i,s in enumerate(prs.slides,1):
        # Cite lines sit above the unified footer unless they are the case's existing footer citations.
        for sh in s.shapes:
            if sh.has_text_frame and sh.text.strip() and sh.top<U(1.6) and sh.width>U(10):
                sh.height=max(sh.height,U(.86))
            if sh.has_text_frame and sh.text.startswith(('자료:','자료  ','근거:')) and sh.top>U(9.9):pos(sh,sh.left/914400,9.99,sh.width/914400,.34)
        footer(s,i,total)
    missing={};font_changes={}
    for n,(old,new) in enumerate(zip(original.slides,prs.slides),1):
        lost=paragraphs(old)-paragraphs(new)
        if lost:missing[n]=dict(lost)
        lost_fonts=font_assignments(old)-font_assignments(new)
        if lost_fonts:font_changes[n]={str(k):v for k,v in lost_fonts.items()}
    assert not missing,missing
    assert not font_changes,font_changes
    changed={str(slide.part.partname).lstrip('/'):slide.part.blob for slide in prs.slides}
    with zipfile.ZipFile(SOURCE) as src,zipfile.ZipFile(TARGET,'w') as dest:
        for item in src.infolist():dest.writestr(item,changed.get(item.filename,src.read(item.filename)))
    with zipfile.ZipFile(SOURCE) as src,zipfile.ZipFile(TARGET) as dest:
        assert not dest.testzip()
        assert src.namelist()==dest.namelist()
        untouched=[n for n in src.namelist() if n not in changed]
        assert all(src.read(n)==dest.read(n) for n in untouched)
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==before_source
    report={'source':str(SOURCE),'source_sha256':before_source,'result':str(TARGET.relative_to(ROOT)),
        'result_sha256':hashlib.sha256(TARGET.read_bytes()).hexdigest(),'slide_count':total,'all_original_body_paragraphs_preserved':True,
        'all_original_body_run_font_families_preserved':True,'source_file_unchanged':True,'all_media_themes_masters_charts_workbooks_notes_unchanged':True,
        'uniform_footer_line_y_inches':10.4,'uniform_page_numbers':True,'new_graphs_use_only_original_slide_values':True,
        'new_text_limited_to_page_numbers_and_chart_axes':True,'changed_body_slides':[3,16,17,18]+list(range(20,39)),
        'lookup_table_preserved_slide':19,'missing_text':missing,'font_changes':font_changes,'training_performed':False}
    (WORK/'build_manifest.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'result':str(TARGET),'slides':total,'all_body_text_and_fonts_preserved':True},ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':
    OUT.mkdir(exist_ok=True,parents=True)
    main()
