"""외부 시험의 실제 결과와 정답 연결 한계를 별도 PDF로 작성한다."""
from pathlib import Path
import hashlib
import html
import json
import sys
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate,Paragraph,Table,TableStyle,Spacer,PageBreak

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs/external'


def build():
    read=lambda name:json.loads((OUT/name).read_text(encoding='utf-8'))
    summary=read('summary.json');audit=read('ground_truth_audit.json');protocol=read('protocol.json')
    metrics=pd.read_csv(OUT/'metrics.csv');coverage=pd.read_csv(OUT/'scenario_coverage.csv')
    primary=summary['unique_event_metrics']
    pdfmetrics.registerFont(TTFont('ExternalKorean',r'C:\Windows\Fonts\malgun.ttf'))
    pdfmetrics.registerFont(TTFont('ExternalBold',r'C:\Windows\Fonts\malgunbd.ttf'))
    navy=colors.HexColor('#173740');teal=colors.HexColor('#236f6c');muted=colors.HexColor('#607b81')
    width=A4[0]-84
    styles={'title':ParagraphStyle('title',fontName='ExternalBold',fontSize=22,leading=30,textColor=navy,spaceAfter=18,wordWrap='CJK'),
        'body':ParagraphStyle('body',fontName='ExternalKorean',fontSize=10,leading=17,spaceAfter=12,textColor=navy,wordWrap='CJK'),
        'small':ParagraphStyle('small',fontName='ExternalKorean',fontSize=8,leading=13,spaceAfter=9,textColor=muted,wordWrap='CJK'),
        'cell':ParagraphStyle('cell',fontName='ExternalKorean',fontSize=8,leading=12,wordWrap='CJK'),
        'head':ParagraphStyle('head',fontName='ExternalBold',fontSize=8,leading=12,textColor=colors.white,wordWrap='CJK')}
    story=[]
    def p(text,style='body'):story.append(Paragraph(html.escape(str(text)),styles[style]))
    def title(text):
        if story:story.append(PageBreak())
        p('LOGGUARD AI / INDEPENDENT EXTERNAL TEST','small');p(text,'title')
    def table(head,rows,widths):
        data=[[Paragraph(html.escape(str(t)),styles['head']) for t in head]]
        data.extend([Paragraph(html.escape(str(t)),styles['cell']) for t in row] for row in rows)
        t=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),navy),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.HexColor('#edf4f1'),colors.white]),('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),8),('LINEBELOW',(0,0),(-1,-1),.3,colors.HexColor('#d7e3df'))]))
        story.extend([t,Spacer(1,14)])
    pct=lambda x:f'{100*float(x):.2f}%'
    num=lambda x:f'{int(x):,}'
    title('외부 공격 로그에서 실제로 탐지했는가?')
    p('학습에 사용하지 않은 RulePilot 공개 Atomic Test 로그를 기존 모델과 임계값 그대로 평가했다. 다운로드한 원본 EVTX를 읽었으며 공격 명령이나 프로그램은 실행하지 않았다.')
    table(['기본 합의 경보 · 보정 예산 0.01%','실측'],[
        ['고유 평가 이벤트',num(primary['n'])],['연결된 공격 정답 이벤트',num(primary['positive'])],
        ['탐지 TP / 누락 FN',f"{num(primary['TP'])} / {num(primary['FN'])}"],
        ['공격 정답 재현율',pct(primary['recall'])],['배경 경보 FP',num(primary['FP'])],
        ['정밀도 / 배경 경보율',f"{pct(primary['precision'])} / {pct(primary['FPR'])}"],
        ['정답 공격에 경보한 유형',f"{summary['scenarios_with_annotated_attack_detected']} / {summary['scenarios_with_matched_attack_labels']}"],
    ],[300,width-300])
    p('배경 경보율과 정밀도는 제공된 정답 문서의 완전성을 가정한 값이다. 정답에 없는 공격이 배경에 포함됐을 수 있다. 위 재현율도 실제로 연결된 공격 정답에 대한 값이며 모든 실제 공격의 탐지율이 아니다.','small')
    p('기존 DEDALE 테스트 결과와 이번 외부 결과를 별도로 보고한다. 외부 자료를 보고 재학습하거나 임계값을 낮춰 결과를 맞추지 않았다.','small')

    title('정답과 원본 로그를 어떻게 연결했나')
    p('원본 ZIP의 모든 EVTX 26개를 Windows Event Log API로 읽었다. 수집기의 XML 변환, 명령줄 평탄화와 텍스트 정규화를 그대로 적용했다. 정답 문서의 Message 텍스트는 모델 입력으로 사용하지 않았다.')
    table(['연결 감사','결과'],[['정답 문서 블록',num(audit['annotation_blocks'])],['연결된 블록',num(audit['matched_blocks'])],['연결되지 않은 블록',num(audit['unmatched_blocks'])],['모호한 블록',num(audit['ambiguous_blocks'])],['고유 공격 정답 이벤트',num(audit['unique_matched_positive_events'])],['시나리오 간 중복 이벤트 행',num(summary['cross_scenario_duplicate_rows'])]],[300,width-300])
    p('호스트·채널·이벤트 ID·레코드 번호로 원본을 연결했다. 레코드 번호가 재사용되면 원본 파일명과 UTC 시각으로 구분하고, 모호한 경우를 자동 악성/정상으로 단정하지 않았다. 같은 시나리오의 중복은 제거하고 시나리오 간 중복도 별도로 공개했다.')
    p('웹사이트는 14개 기술을 설명하지만 다운로드한 자료의 실제 시나리오·정답 파일은 13개다. 실제 포함된 범위만 평가했다. 겹치는 이벤트의 고유 집계는 첫 시나리오에서 계산된 문맥을 사용하며 시나리오별 평가는 별도로 제공한다.','small')
    p('전처리 입력: 원본 이벤트 필드만. 정답·기술명·파일 분류·공격 설명은 입력에서 제외. 모델 파일·전처리기·정책의 SHA-256을 평가 전후 비교했다.','small')

    title('공격 유형별 결과')
    p('아래는 각 시나리오 내부의 고유 이벤트 평가다. 유형 탐지는 해당 유형의 정답 공격 이벤트에 경보한 경우만 인정하며, 배경에 경보했다는 이유로 성공 처리하지 않는다.','small')
    table(['유형','이벤트','공격 정답','TP','FN','배경 경보'],[[row.scenario,num(row.unique_rows),num(row.positive),num(row.TP),num(row.positive-row.TP),num(row.FP)] for row in coverage.itertuples()],[82,90,85,65,65,width-387])
    p('공격 유형 하나에 여러 개의 Atomic Test와 연관 이벤트가 포함될 수 있다. 유형 탐지 수, 이벤트 탐지 수와 독립 공격 건수를 구분해야 한다.','small')

    title('같은 외부 로그에서 모델 비교')
    chosen=metrics[(metrics.scenario=='unique_events_across_scenarios')&(metrics.budget==.0001)]
    table(['모델 · 같은 0.01% 보정 예산','TP','FN','배경 FP','재현율'],[[row.model,num(row.TP),num(row.FN),num(row.FP),pct(row.recall)] for row in chosen.itertuples()],[180,65,65,100,width-410])
    p('동일한 기존 보정 예산이어도 외부 자료의 실제 배경 경보율은 달라질 수 있다. 모델을 고르거나 임계값을 바꾸는 데 외부 정답을 사용하지 않았다. 0.1%·1%의 사전 지정 보조 설정 결과도 metrics.csv에 보존했다.')
    p('이번 시험은 공개 실험실 공격의 외부 검증이다. 새 조직의 실제 보안 효과, 모든 미학습 도구·공격 계열 또는 상용 보안 제품의 실제 미탐 보완을 입증하지 않는다. 전처리 표현·언어·프로세스 분포와 관측 문맥이 학습 자료와 다르므로 일반화 결과를 별도로 읽어야 한다.')
    p('재현: .venv\\Scripts\\python.exe tools\\external_validate.py. 다운로드 ZIP과 EVTX XML 변환 캐시는 work/external에 보존한다. 원래 모델과 outputs/full 및 outputs/release의 결과는 변경하지 않는다.','small')
    p('원본·정답: https://sites.google.com/view/rulepilot/dataset','small')
    p('원본 ZIP SHA-256: '+protocol['download_sha256'],'small')
    p('상세 결과: outputs/external/metrics.csv, scenario_coverage.csv, ground_truth_matches.csv, protocol.json, implementation_validation.json.','small')
    dest=ROOT/'output/pdf/LogGuard_AI_external_test.pdf'
    def footer(canvas,doc):
        canvas.setStrokeColor(teal);canvas.line(42,40,A4[0]-42,40)
        canvas.setFont('ExternalKorean',7);canvas.setFillColor(muted)
        canvas.drawString(42,27,'LogGuard AI / external validation / 2026-12-09 KST')
        canvas.drawRightString(A4[0]-42,27,str(doc.page))
    SimpleDocTemplate(str(dest),pagesize=A4,leftMargin=42,rightMargin=42,topMargin=48,bottomMargin=55,title='LogGuard AI external validation').build(story,onFirstPage=footer,onLaterPages=footer)
    print('External report:',dest,flush=True)
    return dest


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');build()
