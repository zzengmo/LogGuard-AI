"""Self-contained Korean project report from saved results. No model execution."""
import hashlib
from html import escape
import json
from pathlib import Path

import pymupdf as fitz
import numpy as np
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, Image,
    PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

from project_report_content import ROOT, J, sections

OUT = ROOT / 'outputs/final'
FIG = OUT / 'report_figures'
PDF = ROOT / 'output/pdf/LogGuard_AI_최종통합_설명서.pdf'
SUMMARY = PDF.with_name('LogGuard_AI_최종통합_요약본.pdf')
PAGE_W, PAGE_H = A4
WIDTH = PAGE_W - 96
INK = colors.HexColor('#172f3c')
TEAL = colors.HexColor('#137b79')
PALE = colors.HexColor('#eef5f6')
MUTED = colors.HexColor('#546775')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')


def figures():
    """Plot existing audits/metrics; no fitting, scoring or input reconstruction."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import FancyBboxPatch

    FIG.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({'font.size': 10, 'axes.spines.top': False,
                         'axes.spines.right': False, 'savefig.facecolor': 'white'})
    result = {}

    def save(fig, key, caption, sources):
        path = FIG / (key + '.png')
        fig.savefig(path, dpi=190, bbox_inches='tight', pad_inches=.17)
        plt.close(fig)
        result[key] = {'path': path, 'caption': caption, 'sources': sources}

    fig, ax = plt.subplots(figsize=(10.4, 6.4))
    ax.set(xlim=(0, 10.4), ylim=(0, 7.1)); ax.axis('off')

    def box(x, y, w, h, text, fill='#edf6f5', fontsize=9):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=.045',
                                   facecolor=fill, edgecolor='#41918b', linewidth=1))
        ax.text(x+w/2, y+h/2, text, ha='center', va='center', fontsize=fontsize,
                color='#153a48', linespacing=1.5)

    def arrow(a, b, color='#587282'):
        ax.annotate('', xy=b, xytext=a, arrowprops=dict(arrowstyle='->', color=color, lw=1.3))

    box(.2, 5.85, 3.1, .92, 'Observed command / script / details\n160 + 224 + 128 UTF-8 bytes = 512')
    box(3.75, 5.85, 2.75, .92, 'Byte Embedding 32\nConv1d 32 → 96, k=7, s=4')
    box(7, 5.85, 3.05, .92, 'CLS + 128 positions\nTransformer: 96, 1 layer, 4 heads')
    arrow((3.35,6.3),(3.7,6.3));arrow((6.55,6.3),(6.95,6.3))
    box(.2, 4.2, 3.1, 1, '4 categorical embeddings × 8 = 32\n9 observed numeric features', '#f3f0e8')
    box(4.05, 4.2, 2.8, 1, 'Text 96 + categories 32 + numeric 9\n137 → 96 event node')
    arrow((8.5,5.8),(6.4,5.25));arrow((3.35,4.7),(4,4.7))
    box(.2, 2.4, 3.1, 1.05, 'Strict past, same host\nup to 5 nodes + time gaps\nGRU input 97, hidden 32 → 96')
    box(3.75, 2.4, 2.75, 1.05, 'Past parent node or text hint\n96 + availability flag')
    box(7, 2.4, 3.05, 1.05, 'Current head: 96 → 48 → 1\nContext head: 290 → 64 → 1\nGate: 98 → 1, sigmoid')
    arrow((5.4,4.15),(8.3,3.5));arrow((6.55,2.9),(6.95,2.9))
    ax.plot([1.75,1.75,7.7],[2.35,2.08,2.08],color='#587282',lw=1.3)
    arrow((7.7,2.08),(7.7,2.35))
    box(2.6, .7, 6.4, 1.05, 'Final logit = current logit + gate × context delta\nCompare with frozen family threshold → alert / no alert')
    arrow((8.5,2.35),(7.1,1.8))
    ax.text(.2,.12,'Schematic of frozen v2; arrows show feature dependencies, not extra preprocessing.', fontsize=9,color='#667987')
    save(fig,'architecture','그림 1. 현재 v2의 예측 경로. 512는 글자 수가 아닌 바이트 수이며, 텍스트와 이벤트 순서는 서로 다른 인코더가 처리한다.',
         ['tools/v2_input.py','tools/v2_model.py'])

    fig,ax=plt.subplots(figsize=(10.2,3.3))
    ax.set(xlim=(-630,130),ylim=(-1.2,1.7));ax.axis('off')
    ax.axvspan(-600,0,color='#edf7f5');ax.axvline(0,color='#bc7047',lw=1.4)
    ax.annotate('',xy=(125,0),xytext=(-620,0),arrowprops=dict(arrowstyle='->',color='#7c8c98'))
    for x,y,lab,col in [(-540,.4,'past A','#147c79'),(-270,.4,'past B','#147c79'),
                         (-40,.4,'past C','#147c79'),(0,.9,'target t','#bd7048'),
                         (0,-.7,'same t: exclude','#bd7048'),(85,.4,'future: exclude','#a2aab0')]:
        ax.plot(x,0,'o',ms=8,color=col);ax.text(x,y,lab,ha='center',va='center',fontsize=9,color=col)
    ax.text(-320,1.4,'Use only 0 < t − past_time ≤ 600 seconds',ha='center',color='#147c79',fontsize=12)
    ax.text(-600,-.55,'−600 sec',fontsize=9);ax.text(-310,-1.1,'Equal-time nodes enter history only after the whole timestamp group.',ha='center',fontsize=10)
    save(fig,'causal_timeline','그림 2. 과거 문맥의 시간 경계. 같은 시각 기록을 배치 경계 때문에 먼저 넣으면 처리 방식에 따라 미래 정보가 섞일 수 있다.',
         ['tools/v2_pipeline.py','tools/v2_predict.py'])

    audits={key:J('outputs/v2/models/'+key+'_audit.json')['history'] for key in ['nlp_context','no_text_context']}
    fig,axes=plt.subplots(1,2,figsize=(10.1,3.5))
    for key,col,label in [('nlp_context','#147c79','v2 NLP + context'),('no_text_context','#b87742','v2 without text')]:
        frame=pd.DataFrame(audits[key])
        axes[0].plot(frame.epoch,frame.loss,'o-',color=col,label=label)
        axes[1].plot(frame.epoch,frame.macro_source_tune_AP,'o-',color=col,label=label)
    for ax in axes: ax.set_xlabel('Epoch');ax.set_xticks([1,2,3]);ax.grid(alpha=.16);ax.legend(fontsize=8)
    axes[0].set_title('Weighted training loss');axes[0].set_ylabel('Loss')
    axes[1].set_title('Model selection: macro source tune AP');axes[1].set_ylabel('Average precision');axes[1].set_ylim(0,1)
    fig.tight_layout()
    save(fig,'learning_curves','그림 3. 사용자가 완료한 학습의 저장 이력. 텍스트 모델은 3 epoch, 텍스트 제외 모델은 1 epoch가 선택됐다. 이 그림을 위해 재학습하지 않았다.',
         ['outputs/v2/models/nlp_context_audit.json','outputs/v2/models/no_text_context_audit.json'])

    ext=pd.read_csv(ROOT/'outputs/posttrain/external_metrics.csv')
    default=ext[np.isclose(ext.budget,.0001)]
    fig,axes=plt.subplots(1,2,figsize=(9.7,3.5))
    for ax,key,title in zip(axes,['v1_consensus','v2_nlp_context'],['v1 frozen consensus','v2 NLP + context']):
        row=default[default.model==key].iloc[0]
        matrix=np.array([[row.TN,row.FP],[row.FN,row.TP]],dtype=int)
        ax.imshow(matrix,cmap='Blues',vmin=0,vmax=48000)
        for (i,j),value in np.ndenumerate(matrix): ax.text(j,i,f'{value:,}',ha='center',va='center',fontsize=13,color='white' if value>25000 else '#173c4d')
        ax.set_xticks([0,1],['No alert','Alert']);ax.set_yticks([0,1],['Background','Attack label'])
        ax.set_xlabel('Prediction');ax.set_ylabel('Provided label');ax.set_title(title)
    fig.tight_layout()
    save(fig,'external_confusion','그림 4. 같은 Cerberus 이벤트의 혼동행렬. 고정 보정 예산 0.01%이며 v2도 양성 12,031개를 놓쳤다. 두 모델의 실제 FPR은 서로 다르다.',
         ['outputs/posttrain/external_metrics.csv'])

    roc=pd.read_csv(ROOT/'outputs/posttrain/external_retrospective_roc.csv')
    fig,ax=plt.subplots(figsize=(9.8,3.8))
    for key,col,label in [('v1_consensus','#75899b','v1 consensus'),('v2_nlp_context','#147c79','v2 NLP'),('v2_no_text_context','#b87742','v2 without text')]:
        d=roc[roc.model==key].sort_values('target_actual_FPR')
        ax.plot(d.target_actual_FPR*100,d.max_retrospective_recall*100,'o-',label=label,color=col)
    ax.set_xscale('log');ax.set_xticks([.01,.1,1],['0.01','0.1','1'])
    ax.set_xlabel('Target actual test FPR (%)');ax.set_ylabel('Maximum retrospective recall (%)')
    ax.set_title('Retrospective ranking diagnostic: not app thresholds');ax.grid(alpha=.18);ax.legend()
    fig.tight_layout()
    save(fig,'retrospective','그림 5. 세 실제 FPR 목표에서의 사후 진단. 시험 정답으로 읽은 곡선상의 점이며 앱 기준으로 적용하지 않았다. 아주 낮은 FPR 구간에서는 v1이 더 높은 경우도 있다.',
         ['outputs/posttrain/external_retrospective_roc.csv'])

    d=ext[ext.model=='v2_nlp_context'].sort_values('budget')
    fig,ax=plt.subplots(figsize=(9.8,3.6))
    ax.plot(d.FPR*100,d.recall*100,'o-',color='#147c79',lw=2)
    for row in d.itertuples():ax.annotate(f'cal. budget {row.budget*100:g}%\nTP {row.TP:,}; FP {row.FP:,}',(row.FPR*100,row.recall*100),xytext=(10,-7 if row.budget==.01 else 12),textcoords='offset points',fontsize=9)
    ax.set(xlabel='Observed external FPR (%)',ylabel='Observed recall (%)',xlim=(3.4,11.8),ylim=(23,43))
    ax.grid(alpha=.18);ax.set_title('Three saved operating points; not a complete ROC curve')
    fig.tight_layout()
    save(fig,'operating_points','그림 6. 보정 예산을 완화하면 정탐과 배경 경보가 함께 늘어난다. 0.01% 보정 예산의 실제 외부 FPR도 4.24%이므로 예산과 실측을 구분한다.',
         ['outputs/posttrain/external_metrics.csv'])

    fig,ax=plt.subplots(figsize=(10.2,5.5));ax.set(xlim=(0,10.2),ylim=(0,6));ax.axis('off')
    box(.2,4.6,2.3,1,'File / readonly collector\nObserved event',fontsize=10)
    box(3.1,4.6,2.9,1,'Frozen predictor (v1 / v2)\nFixed input, weights, threshold',fontsize=10)
    box(6.65,4.6,3.2,1,'Original event + prediction\nSQLite events; retained alerts',fontsize=10)
    arrow((2.55,5.1),(3.05,5.1));arrow((6.05,5.1),(6.6,5.1))
    box(3.1,2.4,2.9,1.15,'Review index\nProcess GUID / parent GUID\nPast relations; no name fallback','#f3f0e8',10)
    box(6.65,2.4,3.2,1.15,'UTC 5-minute summary\nsource + host + fixed bucket\nAll normal / alert event counts','#f3f0e8',10)
    arrow((7.9,4.55),(5,3.6));arrow((8.3,4.55),(8.3,3.6))
    box(3.1,.45,6.75,1,'Local dashboard: raw details / related records / time windows\nReview-only features do not feed back into prediction scores', '#edf1f7',10)
    arrow((4.55,2.35),(5.4,1.5));arrow((8.25,2.35),(7.8,1.5))
    save(fig,'runtime_architecture','그림 7. 예측과 검토 계층의 경계. 아래 두 검토 기능은 원래 경보를 보존하며 모델 점수로 되돌아가지 않는다.',
         ['tools/full_service.py','tools/full_review.py'])

    screenshots={
        'process_screenshot':('process-evidence.png','그림 8. 합성 테스트 DB의 프로세스 근거 화면. 실시간 개인 로그나 실제 해킹 성공을 보여주는 화면이 아니다.'),
        'window_screenshot':('window-desktop.png','그림 9. 호스트·출처별 UTC 5분 구간 화면. 묶음 수와 원래 경보 수가 모두 표시된다.'),
        'research_screenshot':('research-desktop.png','그림 10. 고정 평가 결과 화면. 현재 PDF는 문서를 확장한 것이며 화면의 고정 탐지 지표는 유지된다.')}
    for key,(name,caption) in screenshots.items():
        src=ROOT/'work/final_browser'/name
        dest=FIG/name
        if src.exists():dest.write_bytes(src.read_bytes())
        assert dest.exists(),dest
        result[key]={'path':dest,'caption':caption,'sources':['outputs/final/browser_validation.json']}
    return result


class ProjectDoc(BaseDocTemplate):
    def __init__(self,filename,**kwargs):
        super().__init__(filename,pagesize=A4,leftMargin=48,rightMargin=48,topMargin=57,
                         bottomMargin=48,title='LogGuard AI 프로젝트 종합 설명서',author='LogGuard AI Team',**kwargs)
        frame=Frame(48,48,WIDTH,PAGE_H-105,id='body',leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)
        self.addPageTemplates(PageTemplate(id='main',frames=frame,onPage=self.page_decoration))
        self.chapter='프로젝트 종합 설명서'
        self.headings=[]

    def beforeDocument(self):
        self.chapter='프로젝트 종합 설명서';self.headings=[]

    def page_decoration(self,canvas,doc):
        if doc.page==1:return
        canvas.saveState();canvas.setStrokeColor(TEAL);canvas.setLineWidth(.8)
        canvas.line(48,PAGE_H-39,PAGE_W-48,PAGE_H-39)
        canvas.setFont('KR',8);canvas.setFillColor(MUTED)
        canvas.drawString(48,PAGE_H-28,'LogGuard AI  |  프로젝트 종합 설명서')
        canvas.drawRightString(PAGE_W-48,PAGE_H-28,'2026-12-10 · 추가 학습 없음')
        canvas.setFont('KR',7.4);canvas.drawString(48,27,'고정 모델 · 저장 결과의 설명 · 검토 기능과 탐지 성능 구분')
        canvas.drawRightString(PAGE_W-48,27,str(doc.page));canvas.restoreState()

    def afterFlowable(self,flowable):
        level=getattr(flowable,'toc_level',None)
        if level is not None:
            title=flowable.getPlainText();key=flowable.bookmark_key
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(title,key,level=level,closed=level==0)
            self.notify('TOCEntry',(level,title,self.page,key))
            self.headings.append({'level':level,'title':title,'page':self.page,'anchor':key})


def styles():
    pdfmetrics.registerFont(TTFont('KR','C:/Windows/Fonts/malgun.ttf'))
    pdfmetrics.registerFont(TTFont('KR-B','C:/Windows/Fonts/malgunbd.ttf'))
    pdfmetrics.registerFontFamily('KR',normal='KR',bold='KR-B',italic='KR',boldItalic='KR-B')
    pdfmetrics.registerFont(TTFont('Code','C:/Windows/Fonts/consola.ttf'))
    base=dict(fontName='KR',fontSize=10.3,leading=16.6,textColor=INK,wordWrap='CJK',spaceAfter=8,
              allowWidows=0,allowOrphans=0)
    return {
        'body':ParagraphStyle('body',**base),
        'chapter':ParagraphStyle('chapter',parent=ParagraphStyle('base',**base),fontName='KR-B',fontSize=21,leading=30,spaceBefore=1,spaceAfter=18,keepWithNext=True),
        'section':ParagraphStyle('section',parent=ParagraphStyle('base2',**base),fontName='KR-B',fontSize=13.5,leading=21,textColor=TEAL,spaceBefore=13,spaceAfter=10,keepWithNext=True),
        'small':ParagraphStyle('small',fontName='KR',fontSize=8.1,leading=12.4,textColor=MUTED,wordWrap='CJK',spaceAfter=6),
        'cell':ParagraphStyle('cell',fontName='KR',fontSize=8.4,leading=12.8,textColor=INK,wordWrap='CJK'),
        'headcell':ParagraphStyle('headcell',fontName='KR-B',fontSize=8.5,leading=13.2,textColor=colors.white,wordWrap='CJK'),
        'code':ParagraphStyle('code',fontName='Code',fontSize=7.7,leading=11.8,textColor=INK,wordWrap='CJK',leftIndent=8,rightIndent=8),
        'coverlabel':ParagraphStyle('coverlabel',fontName='KR-B',fontSize=12,leading=20,textColor=TEAL,spaceAfter=20),
        'covertitle':ParagraphStyle('covertitle',fontName='KR-B',fontSize=35,leading=47,textColor=INK,spaceAfter=16),
        'coversub':ParagraphStyle('coversub',fontName='KR',fontSize=17,leading=29,textColor=INK,spaceAfter=16),
        'toc0':ParagraphStyle('toc0',fontName='KR-B',fontSize=10.5,leading=17,textColor=INK,spaceBefore=9,wordWrap='CJK'),
        'toc1':ParagraphStyle('toc1',fontName='KR',fontSize=9.1,leading=15.3,textColor=MUTED,leftIndent=14,firstLineIndent=0,wordWrap='CJK'),
    }


def para(value,style):
    return Paragraph(escape(str(value)).replace('\n','<br/>'),style)


def table(rows,sty):
    cols=len(rows[0])
    weights={2:[.31,.69],3:[.27,.37,.36],4:[.36,.2,.2,.24],5:[.34,.16,.16,.17,.17],6:[.29,.12,.12,.16,.16,.15]}.get(cols,[1/cols]*cols)
    if cols==2 and len(rows)>12:weights=[.29,.71]
    rendered=[[para(cell,sty['headcell' if i==0 else 'cell']) for cell in row] for i,row in enumerate(rows)]
    value=Table(rendered,colWidths=[WIDTH*x for x in weights],repeatRows=1,hAlign='LEFT',spaceBefore=8,spaceAfter=12,splitByRow=0)
    value.setStyle(TableStyle([
        ('BACKGROUND',(0,0),(-1,0),TEAL),('VALIGN',(0,0),(-1,-1),'TOP'),
        ('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),
        ('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[PALE,colors.white]),
        ('LINEBELOW',(0,0),(-1,0),.6,TEAL),('LINEBELOW',(0,-1),(-1,-1),.4,colors.HexColor('#b6cfd0'))]))
    return value


def figure_flow(value,sty):
    with fitz.open(value['path']) as doc:
        rect=doc[0].rect
    height=WIDTH*rect.height/rect.width
    width=WIDTH
    if height>330:width*=330/height;height=330
    pic=Image(str(value['path']),width=width,height=height,hAlign='CENTER')
    caption=para(value['caption'],sty['small'])
    pic.keepWithNext=True
    gap=Spacer(1,7);gap.keepWithNext=True
    return [Spacer(1,6),pic,gap,caption]


def preserve_summary():
    if not SUMMARY.exists():
        with fitz.open(PDF) as doc:assert len(doc)==18,'Original summary must be preserved before replacement.'
        SUMMARY.write_bytes(PDF.read_bytes())
    old=OUT/'pdf_validation_summary.json'
    if not old.exists():old.write_bytes((OUT/'pdf_validation.json').read_bytes())


def main():
    content=sections()
    sources=sorted({p for item in content for p in item['sources']})
    for path in sources:assert (ROOT/path).exists(),path
    frozen=J('outputs/final/frozen_artifacts.json')['sha256']
    for path,digest in frozen.items():assert sha(ROOT/path)==digest,path
    preserve_summary()
    art=figures();sty=styles();story=[]
    story+=[Spacer(1,43),para('연구 · 구현 · 검증 · 사용 · 팀 통합',sty['coverlabel']),
            para('LogGuard AI',sty['covertitle']),para('프로젝트 종합 설명서',sty['covertitle']),
            para('Windows 로그의 텍스트와 시간·프로세스 문맥을 활용한<br/>침해 징후 탐지 연구 및 검토 앱'.replace('<br/>','\n'),sty['coversub']),Spacer(1,20)]
    story.append(table([['이 상세판이 설명하는 것','현재 상태'],['연구와 모델','데이터·라벨·전처리·TF-IDF·바이트 NLP·GRU·보정'],['평가와 실패','내부/호스트 제외/외부 결과·오탐·미탐·NLP 기여'],['팀 통합과 실행','세 코드의 채택 근거·수집·DB·화면·검증·인계'],['변경 경계','추가 학습 없음. 현재 가중치·임계값·탐지 지표 유지']],sty))
    story+=[Spacer(1,18),para('LogGuard AI Team  ·  2026-12-10 KST',sty['small']),
            para('기존 18쪽 요약본을 보존하고 상세 설명을 확장했다. 현재 기본 v2의 외부 탐지율은 27.29%, 실제 FPR은 4.24%다. 연구·시연 산출물의 완료와 모든 환경의 실사용 성능 완성을 구분한다.',sty['body']),PageBreak()]

    story+=[para('이 문서의 읽는 순서',sty['chapter']),para('이 문서는 기존 짧은 통합 요약을 대신하는 독립적인 종합 설명서다. 새 팀원이 코드와 여러 PDF를 모두 열기 전에 프로젝트의 목적·계산·실험·운영 경계를 이해할 수 있도록 작성했다. 각 절 끝에 실제 코드 또는 저장 결과의 로컬 경로를 적었다.',sty['body'])]
    story.append(table([['읽는 목적','추천 순서'],['프로젝트 전체 이해','1~3장 → 9~11장 → 12~15장'],['NLP·딥러닝 구현 설명','4~8장. 입력 차원·수식·학습·보정까지 확인'],['발표 준비','1.2 → 10장 → 12.4 → 15.2 → 16장'],['팀원/다른 PC 인계','13~14장과 17장의 파일 사전'],['용어가 낯선 경우','17.1 용어 사전을 먼저 확인']],sty))
    story.append(para('근거의 세 수준',sty['section']))
    for text in [
        '직접 계산한 저장 결과: 현재 프로젝트의 원본 감사·사용자 완료 학습·고정 외부 추론에서 생성된 CSV·JSON이다. 이 상세판 제작은 그 결과를 읽고 그래프를 그렸으며 모델을 재학습하지 않았다.',
        '팀원 산출물의 보고 결과: 제공 ZIP·노트북 출력·PDF를 정적으로 검토했다. 저장 모델을 같은 조건에서 재실행하지 않은 수치는 재현 완료 성능으로 취급하지 않는다.',
        '기능 시연: 합성·공개 재구성 입력으로 저장·표시·관계 조회를 확인한다. 기능 검사 통과율과 실제 공격 탐지율은 다른 지표다.']:
        story.append(para(text,sty['body']))
    story.append(para('연구 결론을 읽을 때 “같은 보정 예산”과 “같은 실제 FPR”, “이벤트”와 “공격/구간”, “예측 문맥”과 “검토용 근거”를 계속 구분한다. 이 구분은 결론을 제한하기 위한 형식이 아니라 수치가 의미하는 바를 정확히 설명하는 기준이다.',sty['body']))
    story.append(PageBreak())
    story.append(para('목차',sty['chapter']))
    story.append(para('장·절 제목을 누르면 해당 페이지로 이동한다. PDF 책갈피에서도 같은 구조를 볼 수 있다.',sty['small']))
    toc=TableOfContents();toc.levelStyles=[sty['toc0'],sty['toc1']];toc.dotsMinLevel=0
    story.append(toc)

    chapter=None
    for number,item in enumerate(content):
        if item['chapter']!=chapter:
            if chapter is None:story.append(PageBreak())
            else:story.extend([CondPageBreak(240),Spacer(1,21)])
            chapter=item['chapter']
            heading=para(chapter,sty['chapter']);heading.toc_level=0;heading.bookmark_key=f'chapter-{chapter.split(".")[0]}'
            story.append(heading)
        heading=para(item['title'],sty['section']);heading.toc_level=1;heading.bookmark_key=f'section-{number}'
        story.append(heading)
        body=[]
        for text in item['paragraphs']:body.append(para(text,sty['body']))
        if item['figure']=='architecture':body.extend(figure_flow(art[item['figure']],sty))
        if item['table']:body.append(table(item['table'],sty))
        if item['code']:
            block=[para('계산 흐름 / 실행 예시',sty['small'])]
            # Korean comments use the body font to avoid unsupported monospace glyphs.
            for line in item['code'].splitlines():
                block.append(para(line or ' ',sty['small'] if any(ord(c)>255 for c in line) else sty['code']))
            for line in block[:-1]:line.keepWithNext=True
            body.extend(block)
        if item['figure'] and item['figure']!='architecture':body.extend(figure_flow(art[item['figure']],sty))
        if item['note']:
            note=Table([[para(item['note'],sty['small'])]],colWidths=[WIDTH])
            note.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#fff3df')),('BOX',(0,0),(-1,-1),.4,colors.HexColor('#e6c994')),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),4)]))
            body.append(note)
        source_text='로컬 근거:  '+'  ·  '.join(item['sources'])
        body[-1].keepWithNext=True
        story.extend(body)
        story.append(para(source_text,sty['small']))

    document=ProjectDoc(str(PDF));document.multiBuild(story)
    for path,digest in frozen.items():assert sha(ROOT/path)==digest,path
    with fitz.open(PDF) as doc:
        pages=len(doc);texts=[p.get_text() for p in doc]
        outline=len(doc.get_toc())
    manifest={
        'report':'output/pdf/'+PDF.name,'summary_preserved':'output/pdf/'+SUMMARY.name,
        'date_kst':'2026-12-10','pages':pages,'chapters':len({s['chapter'] for s in content}),
        'sections':len(content),'narrative_characters':sum(sum(map(len,s['paragraphs'])) for s in content),
        'extracted_text_characters':sum(map(len,texts)),'outline_entries':outline,
        'tables':sum(bool(s['table']) for s in content)+2,'figures':len(art),
        'pdf_bytes':PDF.stat().st_size,'pdf_sha256':sha(PDF),
        'summary_sha256':sha(SUMMARY),'training_performed':False,
        'model_scoring_performed_for_report':False,'frozen_artifact_hashes_verified':True,
        'source_hash_scope':'Snapshot at PDF build time; packaging/validation receipts can subsequently be refreshed.',
        'source_files':[{'path':p,'sha256':sha(ROOT/p)} for p in sources],
        'content_source_sha256':sha(ROOT/'tools/project_report_content.py'),
        'builder_source_sha256':sha(Path(__file__)),
        'headings':document.headings,
        'figures_inventory':[{'key':k,'path':v['path'].relative_to(ROOT).as_posix(),'caption':v['caption'],'sources':v['sources']} for k,v in art.items()],
        'qa_state':'rendered page inspection pending',
        'publication':'local PDF and local execution bundle; no external upload'}
    write_json(OUT/'detailed_report_manifest.json',manifest)
    print(json.dumps({k:manifest[k] for k in ['report','pages','chapters','sections','tables','figures','pdf_bytes','pdf_sha256']},ensure_ascii=False,indent=2),flush=True)


if __name__=='__main__':main()
