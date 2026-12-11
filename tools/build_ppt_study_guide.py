"""Build a Korean study PDF from saved evidence; never train or run inference."""
from pathlib import Path
from html import escape
from datetime import datetime
from zoneinfo import ZoneInfo
import csv
import hashlib
import json
import math
import re
import sys
import zipfile
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'work/ppt_overview/vendor'))
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle, Spacer, Image, Flowable
from reportlab.graphics.shapes import Drawing, String, Line, Circle, Rect, Polygon
import pymupdf
from PIL import Image as PILImage, ImageOps, ImageDraw, ImageFont
import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.font_manager import FontProperties
from study_guide_content import pages, WEB_SOURCES

WORK = ROOT / 'work/ppt_study_guide'
OUT = ROOT / 'output/pdf'
PDF = OUT / 'LogGuard_AI_PPT맞춤_팀원학습가이드.pdf'
MANIFEST = OUT / 'ppt_study_guide_manifest.json'
INK = '#172B3A'
TEAL = '#12758C'
BLUE = '#557CBA'
MUTED = '#607888'
PALE = '#F1F7FA'
RULE = '#CCDFE8'
AMBER = '#B76D22'
PAGE_W, PAGE_H = A4
LEFT = 47
WIDTH = PAGE_W - 2 * LEFT
FONT_PATH = 'C:/Windows/Fonts/malgun.ttf'
BOLD_PATH = 'C:/Windows/Fonts/malgunbd.ttf'
F = 'StudyRegular'
FB = 'StudyBold'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def rows(path):
    with (ROOT / path).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def pick(data, **where):
    found = [r for r in data if all(str(r.get(k)) == str(v) for k, v in where.items())]
    assert len(found) == 1, (where, len(found))
    return found[0]


def evidence():
    src = read_json('work/full_talk_script/source_contents.json')
    assert src['slide_count'] == 42
    assert sha(src['source']) == src['source_sha256']
    assert src['source_sha256'] == '8e5135570aa8b832a82693af39867453b313404f4ef12e05d15e169c2f0319e8'
    with zipfile.ZipFile(src['source']) as z:
        main = ET.fromstring(z.read('ppt/presentation.xml'))
        ns = {'p': 'http://schemas.openxmlformats.org/presentationml/2006/main'}
        assert len(main.find('p:sldIdLst', ns)) == 42
    eda = read_json('outputs/presentation_eda/summary.json')
    archive = read_json('outputs/full/archive_coverage.json')
    audit = read_json('outputs/v2_dedale_only/dataset_audit.json')
    external = read_json('outputs/v2_dedale_only/external/external_data_audit.json')
    assert eda['rows'] == 14640624 and eda['columns'] == 17 and eda['files'] == 672
    assert eda['numeric_value_counts']['label'] == {'0': 14630031, '1': 9566, '2': 1027}
    assert eda['global_uid_duplicate_excess'] == 0 and eda['timestamp_parse_failures'] == 0
    assert eda['historical_extraction_removed_duplicate_rows'] == 89246
    assert archive['raw_lines'] == 188115925
    assert sum(x['binary_rows'] for x in audit['split_counts'].values()) == 14639597
    assert sum(x['context_only'] for x in audit['split_counts'].values()) == 1027
    assert audit['split_counts']['train']['binary_rows'] == 9016736
    assert audit['rulepilot_rows'] == audit['cerberus_rows'] == 0
    assert external['raw_evtx_rows'] == 81568
    assert external['unique_evaluation_events'] == 64538
    assert external['evaluation_positive'] == 16547 and external['evaluation_negative'] == 47991

    v1data = rows('outputs/release/operational_comparison.csv')
    v2data = rows('outputs/v2_dedale_only/metrics.csv')
    extdata = rows('outputs/v2_dedale_only/external/external_metrics.csv')
    v1 = pick(v1data, model='deep_full', split='test', budget='0.0001')
    v2 = pick(v2data, model='nlp_context', role='test', source='dedale', budget='0.0001')
    e1 = pick(extdata, model='v1_nlp_single', budget='0.0001')
    e2 = pick(extdata, model='v2_dedale_only', budget='0.0001')
    for row, expected in [(v1, (701, 5905, 2, 4323130)), (v2, (641, 280, 62, 4328755)),
                          (e1, (2283, 3407, 14264, 44584)), (e2, (4983, 5755, 11564, 42236))]:
        assert tuple(int(row[k]) for k in ('TP', 'FP', 'FN', 'TN')) == expected
        tp, fp, fn, tn = expected
        for key, val in [('recall', tp / (tp + fn)), ('precision', tp / (tp + fp)), ('FPR', fp / (fp + tn))]:
            assert abs(float(row[key]) - val) < 1e-12
    assert int(pick(v1data, model='deep_full', split='test', budget='0.01')['FP']) == 60154
    pair = read_json('output/ppt/nlp_presentation_manifest.json')['paired_external_nlp']
    assert pair == {'extra_TP': 4131, 'lost_TP': 1431, 'removed_FP': 2849, 'added_FP': 5197}
    assert 4131 - 1431 == int(e2['TP']) - int(e1['TP'])
    assert 5197 - 2849 == int(e2['FP']) - int(e1['FP'])
    roc = rows('outputs/v2_dedale_only/external/retrospective_roc.csv')
    for cap, a, b in [(4, (22, 4), (20, 4)), (47, (90, 47), (147, 45)), (479, (428, 478), (769, 479))]:
        for model, expected in [('v1_nlp_single', a), ('v2_dedale_only', b)]:
            row = pick(roc, model=model, score_kind='default_policy_margin', FP_budget=cap)
            assert (int(row['TP']), int(row['FP'])) == expected
            assert row['applied_to_app'] == 'False'
    assert 64 + 6 + 43 + 119 + 4 + 119 + 48 + 2 == 405
    assert 32 + 16 + 32 + 2 == 82
    assert 160 + 224 + 128 == 512
    assert 96 + 4 * 8 + 9 == 137
    assert 96 * 3 + 2 == 290
    idf = math.log(4 / 3) + 1
    norm = math.sqrt(4 * idf ** 2 + 1)
    assert round(idf / norm, 4) == 0.4661 and round(1 / norm, 4) == 0.3620

    frozen = read_json('outputs/final/frozen_artifacts.json')['sha256']
    protected = {str(p): sha(ROOT / p) for p in frozen}
    for p, expected in frozen.items():
        assert protected[p] == expected, ('historical frozen hash mismatch', p)
    new_path = 'outputs/v2_dedale_only/models/nlp_context.pt'
    protected[new_path] = sha(ROOT / new_path)
    assert protected[new_path] == read_json('outputs/v2_dedale_only/training_complete.json')['models']['nlp_context']
    return dict(source=src, eda=eda, archive=archive, audit=audit, external=external,
                metrics=[v1, v2, e1, e2], paired=pair, protected_before=protected,
                toy_tfidf=dict(idf=idf, rare_normalized=idf/norm, common_normalized=1/norm))


def chart_assets(facts):
    fp = FontProperties(fname=FONT_PATH)
    plt.rcParams.update({'axes.unicode_minus': False, 'font.size': 11})
    # A log axis explicitly discloses the immense class imbalance.
    fig, ax = plt.subplots(figsize=(8, 3.3), dpi=190)
    labels = ['Class 0 · 배경', 'Class 1 · 직접 공격', 'Class 2 · 수반 기록']
    vals = [14630031, 9566, 1027]
    ax.barh(range(3), vals, color=[TEAL, BLUE, '#AABCC8'], height=.43)
    ax.invert_yaxis()
    ax.set_xscale('log')
    ax.set_xlim(100, 120000000)
    ax.set_yticks(range(3), labels, fontproperties=fp, fontsize=11)
    for i, v in enumerate(vals): ax.text(v*1.17, i, f'{v:,}', va='center', fontsize=11, color=INK)
    ax.set_xlabel('이벤트 수 · 로그 눈금 (10배 간격)', fontproperties=fp, fontsize=10)
    ax.grid(axis='x', color=RULE, linewidth=.6)
    ax.set_axisbelow(True)
    for s in ax.spines.values(): s.set_visible(False)
    ax.tick_params(axis='both', length=0, labelsize=9)
    fig.patch.set_facecolor('white')
    fig.tight_layout(pad=1.2)
    fig.savefig(WORK/'labels.png', bbox_inches='tight', facecolor='white')
    plt.close(fig)

    fig, axs = plt.subplots(2, 2, figsize=(8, 5.0), dpi=180)
    specs = [('내부 · 탐지율 (%)', 'recall', facts['metrics'][:2], 107, 2),
             ('내부 · 실제 FPR (%)', 'FPR', facts['metrics'][:2], .158, 5),
             ('외부 · 탐지율 (%)', 'recall', facts['metrics'][2:], 36, 2),
             ('외부 · 실제 FPR (%)', 'FPR', facts['metrics'][2:], 14, 2)]
    for ax, (title, key, rs, xmax, decimals) in zip(axs.ravel(), specs):
        vals = [float(r[key])*100 for r in rs]
        ax.barh([0, 1], vals, color=[BLUE, TEAL], height=.43)
        ax.invert_yaxis()
        ax.set_yticks([0, 1], ['V1', 'V2'], fontsize=10)
        ax.set_xlim(0, xmax)
        for i, v in enumerate(vals):
            display = f'{v:.{decimals}f}'.rstrip('0').rstrip('.') if decimals == 5 else f'{v:.2f}'
            ax.text(v + xmax*.025, i, display, va='center', fontsize=10, color=INK)
        ax.set_title(title, loc='left', fontproperties=fp, fontsize=11, color=INK, pad=12)
        ax.grid(axis='x', color=RULE, linewidth=.6)
        ax.set_axisbelow(True)
        ax.tick_params(axis='both', length=0, labelsize=9)
        for s in ax.spines.values(): s.set_visible(False)
    fig.tight_layout(pad=1.3, h_pad=2.4, w_pad=2.2)
    fig.savefig(WORK/'metrics.png', bbox_inches='tight', facecolor='white')
    plt.close(fig)


def col(value): return colors.HexColor(value)


def label(d, x, y, value, size=10, color=INK, bold=False, anchor='middle'):
    for i, line in enumerate(value.split('\n')):
        d.add(String(x, y - i*(size+4), line, fontName=FB if bold else F,
                     fontSize=size, fillColor=col(color), textAnchor=anchor))


def arrow(d, x1, y1, x2, y2, color=TEAL, width=1.3):
    d.add(Line(x1, y1, x2, y2, strokeColor=col(color), strokeWidth=width))
    angle = math.atan2(y2-y1, x2-x1)
    s = 5
    p = [x2, y2, x2-s*math.cos(angle-.48), y2-s*math.sin(angle-.48),
         x2-s*math.cos(angle+.48), y2-s*math.sin(angle+.48)]
    d.add(Polygon(p, fillColor=col(color), strokeColor=None))


def stage(d, x, y, width, title, subtitle='', number=None):
    # Open type + thin rules keep technical diagrams distinct from boxed UI.
    d.add(Line(x, y, x+width, y, strokeColor=col(TEAL), strokeWidth=2))
    label(d, x+width/2, y-21, title, size=11, bold=True)
    if subtitle: label(d, x+width/2, y-40, subtitle, size=9, color=MUTED)
    if number is not None:
        d.add(Circle(x+9, y+12, 9, fillColor=col(TEAL), strokeColor=None))
        label(d, x+9, y+9, str(number), size=8, color='#FFFFFF', bold=True)


def diagram(kind):
    if kind == 'overview':
        d = Drawing(WIDTH, 170)
        stage(d, 0, 143, 142, '관측', '명령·원문·과거 기록', 1)
        stage(d, 180, 143, 142, '판단', '텍스트 표현 + 문맥 모델', 2)
        stage(d, 360, 143, 140, '검토', '경보·경로·관측 근거', 3)
        arrow(d, 146, 115, 174, 115); arrow(d, 326, 115, 354, 115)
        label(d, WIDTH/2, 50, '공부의 중심: 데이터 → 표현 → 모델 → 기준 → 해석', size=11, bold=True)
        label(d, WIDTH/2, 27, '외워야 할 결론보다, 설명할 수 있는 연결을 만든다.', size=10, color=MUTED)
        return d
    if kind == 'pipeline':
        d = Drawing(WIDTH, 162)
        for i, (a,b) in enumerate([('원본 읽기','대상·중복 점검'),('정답·시각 정리','라벨 연결·UTC 분할'),('입력 만들기','텍스트·범주·수치'),('문맥·학습','과거·부모 → 모델')]):
            x=i*129
            stage(d,x,133,111,a,b,i+1)
            if i<3:arrow(d,x+113,106,x+124,106)
        label(d, WIDTH/2, 48, '각 단계의 캐시·완료 기록은 서로 다르다.', size=11, bold=True)
        label(d, WIDTH/2, 24, '672/672라는 숫자만으로 전체 파이프라인 완료를 판단하지 않는다.', size=9.5, color=MUTED)
        return d
    if kind == 'timeline':
        d = Drawing(WIDTH, 173)
        arrow(d, 20, 93, WIDTH-12, 93)
        for x, name, time, color in [(60,'이전 기록','t-90초',BLUE),(175,'이전 기록','t-30초',BLUE),(292,'이전 기록','t-1초',BLUE),(407,'현재 목표','t',TEAL)]:
            d.add(Circle(x,93,6,fillColor=col(color),strokeColor=None))
            label(d,x,120,name,size=10,bold=True);label(d,x,69,time,size=9,color=MUTED)
        label(d, 235, 154, '같은 호스트·같은 분할 / 엄격히 이전 / 600초 이내 최대 5건',size=10,bold=True)
        d.add(Line(50,35,370,35,strokeColor=col(RULE),strokeWidth=1))
        label(d,235,15,'현재와 동시각·미래의 기록은 이력으로 넣지 않는다.',size=10,color=MUTED)
        return d
    if kind == 'v1':
        d=Drawing(WIDTH,184)
        for x, t, sub in [(0,'현재 405','공유 인코더 → 32'),(178,'과거 405 × 최대5','인코더32 + 간격1 → GRU16'),(356,'부모 405 / 힌트','공유 인코더 → 32')]:
            stage(d,x,165,144,t,sub)
        for x in [72,250,428]:arrow(d,x,107,x,83)
        d.add(Line(72,83,428,83,strokeColor=col(TEAL),strokeWidth=1))
        arrow(d,250,83,250,58)
        label(d,250,39,'현재32 + 과거16 + 부모32 + 상태2 = 82',size=11,bold=True)
        label(d,250,16,'MLP 82 → 32 → 1 logit',size=11,color=TEAL,bold=True)
        return d
    if kind == 'bytes':
        d=Drawing(WIDTH,106)
        x=0
        for n, name, color in [(160,'명령 160',BLUE),(224,'스크립트 224',TEAL),(128,'추가 128','#8CA6B7')]:
            width=WIDTH*n/512
            d.add(Rect(x,54,width-2,30,fillColor=col(color),strokeColor=None))
            label(d,x+(width-2)/2,65,name,size=10,color='#FFFFFF',bold=True)
            x+=width
        label(d,WIDTH/2,27,'512 UTF-8 바이트 = 160 + 224 + 128',size=11,bold=True)
        label(d,WIDTH/2,7,'긴 입력: 앞 + ... + 뒤 / 짧은 입력: 0 padding',size=9,color=MUTED)
        return d
    if kind == 'text_encoder':
        d=Drawing(WIDTH,105)
        items=[('바이트','길이512'),('Embedding','512 × 32'),('CNN','128 × 96'),('CLS·위치','129 × 96'),('Transformer','CLS → 96')]
        for i,(name,sub) in enumerate(items):
            x=i*103
            stage(d,x,81,88,name,sub)
            if i<4:arrow(d,x+90,52,x+99,52)
        label(d,WIDTH/2,9,'지역 바이트 패턴 → 위치 간 관계 → 이벤트 텍스트 표현',size=9.5,color=MUTED)
        return d
    if kind == 'gate':
        d=Drawing(WIDTH,130)
        items=[(0,140,'현재 기본 점수','96 → 48 → 1'),(180,128,'반영 계수','현재·상태 → 0~1'),(353,148,'문맥 보정값','현재·과거·부모·상태')]
        for x,w,a,b in items:stage(d,x,108,w,a,b)
        label(d,160,82,'+',size=22,bold=True,color=TEAL)
        label(d,330,82,'×',size=22,bold=True,color=TEAL)
        label(d,WIDTH/2,29,'문맥이 모두 없으면 반영 계수 0 → 현재 점수만 사용',size=10,bold=True)
        label(d,WIDTH/2,7,'보정값은 양수·음수 모두 가능 / 계수는 검증된 정확도 확률이 아님',size=9,color=MUTED)
        return d
    if kind == 'system':
        d=Drawing(WIDTH,108)
        items=[('Windows','읽을 수 있는 채널'),('로컬 수집·추론','고정 모델·고정 기준'),('로컬 DB','원본·점수·경보'),('전용 창·CMD','검토·관측 경로')]
        for i,(a,b) in enumerate(items):
            x=i*129;stage(d,x,84,112,a,b)
            if i<3:arrow(d,x+114,55,x+124,55)
        label(d,WIDTH/2,11,'수집 범위·권한 상태를 함께 확인 / 자동 차단·삭제 없음',size=9.5,color=MUTED)
        return d
    raise ValueError(kind)


def styles(scale=1):
    return {
        'title': ParagraphStyle('study-title', fontName=FB, fontSize=20, leading=29,
                                textColor=col(INK), wordWrap='CJK', spaceAfter=12),
        'cover': ParagraphStyle('study-cover', fontName=FB, fontSize=29, leading=40,
                                textColor=col(INK), wordWrap='CJK', spaceAfter=18),
        'goal': ParagraphStyle('study-goal', fontName=FB, fontSize=10.6*scale, leading=16.2*scale,
                              textColor=col(TEAL), wordWrap='CJK', spaceAfter=13*scale),
        'body': ParagraphStyle('study-body', fontName=F, fontSize=10.5*scale, leading=16.7*scale,
                              textColor=col(INK), wordWrap='CJK', spaceAfter=9*scale),
        'cell': ParagraphStyle('study-cell', fontName=F, fontSize=9.6*scale, leading=14.8*scale,
                              textColor=col(INK), wordWrap='CJK', spaceAfter=0),
        'th': ParagraphStyle('study-th', fontName=FB, fontSize=9.6*scale, leading=14.8*scale,
                            textColor=col(TEAL), wordWrap='CJK'),
        'formula': ParagraphStyle('study-formula', fontName=FB, fontSize=10.2*scale, leading=16.3*scale,
                                 textColor=col(TEAL), wordWrap='CJK', leftIndent=10, borderPadding=7,
                                 spaceAfter=5*scale),
        'answer': ParagraphStyle('study-answer', fontName=FB, fontSize=10.3*scale, leading=16.5*scale,
                                textColor=col(TEAL), wordWrap='CJK', leftIndent=10, spaceAfter=8*scale),
        'check': ParagraphStyle('study-check', fontName=F, fontSize=9.8*scale, leading=15.5*scale,
                               textColor=col(MUTED), wordWrap='CJK', spaceAfter=6),
        'source': ParagraphStyle('study-source', fontName=F, fontSize=7.2, leading=10.5,
                                textColor=col(MUTED), wordWrap='CJK'),
        'link': ParagraphStyle('study-link', fontName=F, fontSize=8.4*scale, leading=12.2*scale,
                              textColor=col(TEAL), wordWrap='CJK', spaceAfter=4.5*scale),
    }


def par(text, style):
    return Paragraph(escape(str(text)).replace('\n','<br/>'),style)


def table_widths(i,n):
    special={
        2:[.22,.20,.58],3:[.22,.35,.43],4:[.20,.80],5:[.29,.71],6:[.29,.25,.46],7:[.30,.25,.45],
        8:[.34,.23,.43],9:[.17,.37,.46],12:[.29,.22,.18,.31],14:[.32,.18,.24,.26],
        15:[.21,.79],17:[.19,.37,.44],19:[.21,.27,.52],20:[.25,.30,.45],21:[.32,.27,.20,.21],
        22:[.59,.41],23:[.24,.37,.39],24:[.52,.48],25:[.28,.40,.32],26:[.27,.73],27:[.29,.71],
        28:[.25,.75],29:[.25,.34,.41],30:[.25,.14,.14,.16,.31],31:[.18,.24,.24,.34],32:[.25,.36,.39],
        33:[.27,.73],34:[.31,.69],35:[.22,.43,.35],36:[.31,.69],37:[.31,.69],38:[.31,.69],
        39:[.08,.92],40:[.08,.92],41:[.21,.79],42:[.30,.70],
    }
    return [x*WIDTH for x in special.get(i,[1/n]*n)]


def make_table(spec,i,st):
    heads,data=spec
    cells=[[par(t,st['th']) for t in heads]]+[[par(t,st['cell']) for t in row] for row in data]
    t=Table(cells,colWidths=table_widths(i,len(heads)),hAlign='LEFT')
    t.setStyle(TableStyle([
        ('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),
        ('RIGHTPADDING',(0,0),(-1,-1),7),('TOPPADDING',(0,0),(-1,-1),7),
        ('BOTTOMPADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,0),(-1,0),1,col(TEAL)),
        ('LINEBELOW',(0,1),(-1,-1),.4,col(RULE)),
        ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,col('#F8FBFC')]),
    ]))
    return t


def content_flowables(p,i,scale):
    st=styles(scale)
    fl=[par(p['title'],st['cover' if i==1 else 'title']),par(p['goal'],st['goal'])]
    fl.extend(par(t,st['body']) for t in p['paras'])
    if p['diagram']:fl.extend([Spacer(1,5),diagram(p['diagram']),Spacer(1,10)])
    if p['table']:fl.extend([make_table(p['table'],i,st),Spacer(1,12)])
    if p['formula']:
        fl.append(Spacer(1,3))
        fl.extend(par(t,st['formula']) for t in p['formula'])
        fl.append(Spacer(1,8))
    if p['figure']:
        path=WORK/(p['figure']+'.png')
        with PILImage.open(path) as img:w,h=img.size
        width=WIDTH-2
        fl.extend([Image(str(path),width=width,height=width*h/w),Spacer(1,12)])
    if p['answer']:fl.extend([Spacer(1,7),par(p['answer'],st['answer'])])
    if p['check']:fl.extend([Spacer(1,5),par('확인 질문  '+p['check'],st['check'])])
    if 'WEB_LINKS' in p['sources']:
        for key,name,url in WEB_SOURCES:
            raw=f'<link href="{escape(url,quote=True)}" color="{TEAL}">[{key}] {escape(name)}</link>'
            fl.append(Paragraph(raw,st['link']))
        fl.append(par('출처 열람·제작 기준: 2026-12-11 KST. 링크는 문서에서 누르면 열립니다.',st['source']))
    return fl


def sources_par(p):
    if 'WEB_LINKS' in p['sources']:return par('로컬 근거와 외부 참고 문서. 세부 해시·검수: ppt_study_guide_manifest.json',styles()['source'])
    s='근거: '+ ' · '.join(p['sources'])
    if any(x.startswith('W') for x in p['sources']):s+='  (W 번호 링크: 42쪽)'
    return par(s,styles()['source'])


def height(flowables):
    total=0
    for f in flowables:
        _,h=f.wrap(WIDTH,2000)
        total+=f.getSpaceBefore()+h+f.getSpaceAfter()
    return total


def section(i):
    if i<=4:return '기초와 공부 방법'
    if i<=10:return '데이터·EDA·정답'
    if i<=23:return '공통 전처리·V1·평가'
    if i<=31:return 'V2 개선·공정한 비교'
    if i<=35:return '실시간 시스템·해석'
    return '질의응답·복습·근거'


def build_pdf(material):
    c=canvas.Canvas(str(PDF),pagesize=A4,pageCompression=1)
    c.setTitle('LogGuard AI · PPT 맞춤 팀원 학습 가이드')
    c.setAuthor('LogGuard AI 프로젝트 팀')
    c.setSubject('42장 PPT의 데이터·전처리·NLP 모델·평가·실시간 시스템 공부 자료')
    page_layout=[]
    for i,p in enumerate(material,1):
        c.setFillColor(col(INK));c.setFont(FB,8.5)
        c.drawString(LEFT,PAGE_H-31,'LogGuard AI  /  TEAM STUDY GUIDE')
        c.setFillColor(col(MUTED));c.setFont(F,8)
        c.drawRightString(PAGE_W-LEFT,PAGE_H-31,section(i))
        c.setStrokeColor(col(RULE));c.setLineWidth(.65)
        c.line(LEFT,PAGE_H-42,PAGE_W-LEFT,PAGE_H-42)
        c.setFont(FB,8.5);c.setFillColor(col(TEAL))
        c.drawString(LEFT,PAGE_H-62,f"{i:02}  /  {p['slides']}")
        source=sources_par(p);_,sh=source.wrap(WIDTH,1000)
        source_bottom=45
        source_top=source_bottom+sh
        minimum=source_top+17
        top=PAGE_H-82
        chosen=None
        for scale in [1,.98,.96,.94]:
            fl=content_flowables(p,i,scale)
            hh=height(fl)
            if hh<=top-minimum:
                chosen=(scale,fl,hh);break
        assert chosen is not None, ('page too tall',i,p['title'],hh,top-minimum)
        scale,fl,hh=chosen
        c.bookmarkPage(f'study-{i}')
        c.addOutlineEntry(f"{i:02}. {p['title'].replace(chr(10),' · ')}",f'study-{i}',0,False)
        y=top
        for f in fl:
            y-=f.getSpaceBefore()
            _,h=f.wrap(WIDTH,2000)
            f.drawOn(c,LEFT,y-h)
            y-=h+f.getSpaceAfter()
        c.setStrokeColor(col(RULE));c.setLineWidth(.6)
        c.line(LEFT,source_top+6,PAGE_W-LEFT,source_top+6)
        source.drawOn(c,LEFT,source_bottom)
        c.setFillColor(col(MUTED));c.setFont(F,7.5)
        c.drawString(LEFT,24,'현재 PPT 42장 기준  ·  저장 결과·구현 근거로 공부하기')
        c.setFont(FB,8)
        c.drawRightString(PAGE_W-LEFT,24,f'{i:02} / {len(material):02}')
        page_layout.append(dict(page=i,title=p['title'],scale=scale,body_font_pt=10.5*scale,
                                content_height=hh,available_height=top-minimum,bottom=y,minimum=minimum))
        c.showPage()
    c.save()
    return page_layout


def normalized(s):
    return re.sub(r'\s+','',s).replace('\u200b','').replace('\u00ad','')


def validate_and_render(material):
    doc=pymupdf.open(PDF)
    assert len(doc)==42
    issues=[];coverage=[];links=[]
    for i,(pg,p) in enumerate(zip(doc,material),1):
        extracted=pg.get_text()
        assert '\x00' not in extracted and '\ufffd' not in extracted,('unsupported glyph',i)
        txt=normalized(extracted)
        expected=[p['title'],p['goal']]+p['paras']+p['formula']
        if p['answer']:expected.append(p['answer'])
        if p['check']:expected.append(p['check'])
        if p['table']:
            h,r=p['table'];expected.extend(h)
            expected.extend(cell for row in r for cell in row)
        missing=[v for v in expected if normalized(v) not in txt]
        if missing:issues.append(dict(page=i,kind='missing_text',values=missing))
        for block in pg.get_text('dict')['blocks']:
            for ln in block.get('lines',[]):
                for span in ln['spans']:
                    x0,y0,x1,y1=span['bbox']
                    if x0<LEFT-1 or x1>PAGE_W-LEFT+1 or y0<13 or y1>PAGE_H-12:
                        issues.append(dict(page=i,kind='text_bounds',text=span['text'],bbox=span['bbox']))
        path=WORK/f'page_{i:02}.png'
        pg.get_pixmap(matrix=pymupdf.Matrix(1.45,1.45),alpha=False).save(path)
        coverage.append(dict(page=i,expected_text_items=len(expected),missing_items=len(missing),extracted_chars=len(pg.get_text())))
        links.extend(l.get('uri') for l in pg.get_links() if l.get('uri'))
    assert not issues, issues
    assert len(set(links))==7,(len(set(links)),links)
    font_details=[]
    for i,pg in enumerate(doc):
        for item in pg.get_fonts(full=True):
            info=doc.extract_font(item[0])
            font_details.append((item[3],len(info[3])))
    used_fonts={s['font'] for pg in doc for b in pg.get_text('dict')['blocks']
                for ln in b.get('lines',[]) for s in ln['spans']}
    assert all('MalgunGothic' in name for name in used_fonts),used_fonts
    assert all(size>0 for name,size in set(font_details) if 'MalgunGothic' in name),set(font_details)
    # Six-page sheets allow checking every page; larger individual renders are retained.
    font=ImageFont.truetype(BOLD_PATH,19)
    for start in range(1,43,6):
        sheet=PILImage.new('RGB',(1260,1896),'#E5ECF1')
        for j,number in enumerate(range(start,min(start+6,43))):
            im=PILImage.open(WORK/f'page_{number:02}.png').convert('RGB')
            im.thumbnail((590,850))
            x=20+(j%2)*630+(590-im.width)//2
            y=34+(j//2)*630
            # fit one A4 render into a 590×590 inspection area
            im.thumbnail((590,575))
            x=20+(j%2)*630+(590-im.width)//2
            sheet.paste(im,(x,y))
            ImageDraw.Draw(sheet).text((22+(j%2)*630,y-25),f'PAGE {number:02}',font=font,fill=INK)
        sheet.save(WORK/f'contact_{start:02}_{min(start+5,42):02}.jpg',quality=94)
    doc.close()
    return dict(page_count=42,all_content_visible=True,text_coverage=coverage,
                bounds_issues=issues,embedded_fonts=sorted(set(font_details)),used_fonts=sorted(used_fonts),
                external_links=sorted(set(links)),
                render_directory=str(WORK),visual_review_complete=False)


def main():
    WORK.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    pdfmetrics.registerFont(TTFont(F,FONT_PATH));pdfmetrics.registerFont(TTFont(FB,BOLD_PATH))
    pdfmetrics.registerFontFamily('Study',normal=F,bold=FB)
    facts=evidence()
    material=pages(facts)
    assert len(material)==42
    for p in material:
        for s in p['sources']:
            assert s.startswith('W') or (ROOT/s).exists(),('missing source',s)
    chart_assets(facts)
    layouts=build_pdf(material)
    validation=validate_and_render(material)
    protected_after={p:sha(ROOT/p) for p in facts['protected_before']}
    assert protected_after==facts['protected_before']
    assert sha(facts['source']['source'])==facts['source']['source_sha256']
    source_paths=sorted(set(s for p in material for s in p['sources'] if not s.startswith('W')))
    artifact_sources={s:sha(ROOT/s) for s in source_paths if (ROOT/s).is_file()}
    manifest=dict(created_kst=datetime.now(ZoneInfo('Asia/Seoul')).isoformat(timespec='seconds'),
        source_pptx=facts['source']['source'],source_sha256=facts['source']['source_sha256'],
        source_pptx_unchanged=True,source_slides=42,output=str(PDF),output_sha256=sha(PDF),
        pdf_pages=42,content_scope='PPT-aligned instructional guide, concepts, implementation, examples, QA and self-assessment',
        question_answers=24,self_assessment_questions=12,source_files=artifact_sources,
        guide_code_sha256=sha(__file__),content_code_sha256=sha(ROOT/'tools/study_guide_content.py'),
        metrics_verified=facts['metrics'],toy_tfidf_verified=facts['toy_tfidf'],
        protected_before=facts['protected_before'],protected_after=protected_after,
        models_and_policies_preserved=True,training_performed=False,inference_performed=False,
        preprocessing_performed=False,ppt_modified=False,published=False,
        page_layout=layouts,validation=validation,external_sources=WEB_SOURCES)
    MANIFEST.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    (WORK/'page_contents.json').write_text(json.dumps(material,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(pdf=str(PDF),pages=42,bytes=PDF.stat().st_size,
        minimum_body_font_pt=min(x['body_font_pt'] for x in layouts),
        scaled_pages=[x['page'] for x in layouts if x['scale']<1],
        text_checks=sum(x['expected_text_items'] for x in validation['text_coverage']),
        visual_review_pending=True),ensure_ascii=False))


if __name__=='__main__':main()
