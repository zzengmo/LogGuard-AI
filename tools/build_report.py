"""실제 실험 산출물만 읽어 한국어 설명 PDF를 만든다. 모델을 학습하지 않는다."""
from pathlib import Path
import json, math, html, sys
import numpy as np
import pandas as pd
from reportlab.pdfgen import canvas
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image, KeepTogether
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.pagesizes import A4
from reportlab.graphics.shapes import Drawing, Rect, String, Line, Polygon

ROOT=Path(__file__).resolve().parents[1]; OUT=ROOT/'outputs'
DEST=ROOT/'output'/'pdf'; DEST.mkdir(parents=True,exist_ok=True)
FONT=Path(r'C:\Windows\Fonts')
pdfmetrics.registerFont(TTFont('Korean',str(FONT/'malgun.ttf')))
pdfmetrics.registerFont(TTFont('KoreanBold',str(FONT/'malgunbd.ttf')))
pdfmetrics.registerFontFamily('Korean',normal='Korean',bold='KoreanBold',italic='Korean',boldItalic='KoreanBold')
NAVY=colors.HexColor('#142b42'); BLUE=colors.HexColor('#227b9c'); INK=colors.HexColor('#203244')
MUTED=colors.HexColor('#526579'); PALE=colors.HexColor('#eef4f7'); LINE=colors.HexColor('#d9e3eb')
CORAL=colors.HexColor('#bd654a'); WIDTH=A4[0]-84
styles={
 'body':ParagraphStyle('body',fontName='Korean',fontSize=9.3,leading=15.5,textColor=INK,wordWrap='CJK',spaceAfter=10),
 'small':ParagraphStyle('small',fontName='Korean',fontSize=8,leading=12.2,textColor=MUTED,wordWrap='CJK',spaceAfter=8),
 'title':ParagraphStyle('title',fontName='KoreanBold',fontSize=21,leading=29,textColor=NAVY,wordWrap='CJK',spaceAfter=17),
 'sub':ParagraphStyle('sub',fontName='KoreanBold',fontSize=11.5,leading=18,textColor=BLUE,spaceBefore=10,spaceAfter=9,wordWrap='CJK'),
 'cell':ParagraphStyle('cell',fontName='Korean',fontSize=7.8,leading=11.5,textColor=INK,wordWrap='CJK'),
 'head':ParagraphStyle('head',fontName='KoreanBold',fontSize=7.8,leading=11.5,textColor=colors.white,wordWrap='CJK'),
 'cover':ParagraphStyle('cover',fontName='KoreanBold',fontSize=38,leading=47,textColor=NAVY,spaceAfter=15),
}
story=[]; section_no=0
def P(text,style='body'):
    story.append(Paragraph(html.escape(str(text)).replace('\n','<br/>'),styles[style]))
def H(text): P(text,'sub')
def page(title,subtitle=''):
    global section_no
    if story: story.append(PageBreak())
    section_no+=1
    P(f'{section_no:02d}  /  LOGGUARD AI','small'); P(title,'title')
    if subtitle: P(subtitle,'small')
def T(headers,rows,widths=None):
    widths=widths or [WIDTH/len(headers)]*len(headers)
    data=[[Paragraph(html.escape(str(v)),styles['head']) for v in headers]]
    data += [[Paragraph(html.escape(str(v)),styles['cell']) for v in row] for row in rows]
    table=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT')
    table.setStyle(TableStyle([
      ('BACKGROUND',(0,0),(-1,0),NAVY),('VALIGN',(0,0),(-1,-1),'TOP'),
      ('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),
      ('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7),
      ('LINEBELOW',(0,0),(-1,0),.5,NAVY),('ROWBACKGROUNDS',(0,1),(-1,-1),[PALE,colors.white]),
      ('LINEBELOW',(0,1),(-1,-1),.3,LINE)]))
    story.extend([table,Spacer(1,11)])
def figure(name,width=WIDTH):
    from PIL import Image as PILImage
    path=OUT/'figures'/name
    with PILImage.open(path) as img: w,h=img.size
    story.extend([Image(str(path),width=width,height=width*h/w),Spacer(1,8)])
def box(text):
    table=Table([[Paragraph(html.escape(text),styles['body'])]],colWidths=[WIDTH])
    table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),PALE),('BOX',(0,0),(-1,-1),.5,LINE),
      ('LEFTPADDING',(0,0),(-1,-1),12),('RIGHTPADDING',(0,0),(-1,-1),12),
      ('TOPPADDING',(0,0),(-1,-1),11),('BOTTOMPADDING',(0,0),(-1,-1),5)]))
    story.extend([table,Spacer(1,12)])
def fmt(x,d=1): return f'{float(x)*100:.{d}f}%'
def num(x): return f'{int(x):,}'
def J(name): return json.loads((OUT/name).read_text(encoding='utf-8'))
def footer(c,doc):
    c.setStrokeColor(LINE); c.line(42,41,A4[0]-42,41)
    c.setFont('Korean',7); c.setFillColor(MUTED)
    c.drawString(42,28,'LogGuard AI  |  연구·구현 설명서  |  2026-12-08 KST')
    c.drawRightString(A4[0]-42,28,f'{doc.page:02}')
    if doc.page>1:
        c.setFont('Korean',7); c.drawRightString(A4[0]-42,A4[1]-30,'DATA  /  LANGUAGE  /  CONTEXT')

def build():
    required=['dedale_metrics.csv','acme_metrics.csv','provenance.json','validation_checks.json']
    missing=[n for n in required if not (OUT/n).exists()]
    if missing: raise FileNotFoundError('먼저 메인 노트북을 실행하세요: '+', '.join(missing))
    metrics=pd.read_csv(OUT/'dedale_metrics.csv'); test=metrics[metrics.split=='test'].set_index('model')
    acme=pd.read_csv(OUT/'acme_metrics.csv'); atest=acme[acme.split=='official_test'].set_index('model')
    comparison=J('dedale_complement_analysis.json'); feature=J('feature_audit.json'); provenance=J('provenance.json')
    join=J('dedale_join_audit.json'); checks=J('validation_checks.json'); acme_info=J('acme_inventory.json')
    counts=pd.read_csv(OUT/'dedale_split_counts.csv'); extraction=pd.read_csv(OUT/'dedale_extraction_audit.csv')
    baseline=comparison['selected_structured_baseline']; base=test.loc[baseline]; main=test.loc['deep_full']
    delta=main.recall-base.recall
    fair_delta=main.retrospective_recall_at_1pct_FPR-base.retrospective_recall_at_1pct_FPR
    ci=comparison['paired_host_hour_bootstrap_recall_delta_CI95']
    total=int(counts.rows.sum()); positive=int(counts.loc[counts.label==1,'rows'].sum())

    page('LogGuard AI','자연어 기반 미탐지 사이버 침해 행위 탐지 시스템')
    P('로그의 텍스트와\n실행 문맥을 함께 읽다','cover')
    P('데이터 소개 · 설계 근거 · 실제 실험 · 코드 해설 · 재현 방법','sub')
    P('이 설명서는 메인 노트북의 실제 실행 결과를 바탕으로 작성했다. 사용자가 각 선택의 이유를 이해하고, 결과를 검증하며, 발표에서 근거와 한계를 설명할 수 있도록 구성했다.')
    T(['주 실험 표본','테스트 양성','보정 오탐 예산'],[[num(total)+' 이벤트',num(main.positive)+' 이벤트','정상 이벤트의 1%']])
    box(f'주 결합 모델 테스트 재현율 {fmt(main.recall)}, 관측 오탐률 {fmt(main.FPR,2)}. 정형 기준 대비 재현율 차이 {100*delta:+.1f}% 포인트. 테스트 ROC의 동일 1% 예산에서 차이 {100*fair_delta:+.1f}% 포인트. 고정 보정 기준과 사후 동일 예산 비교는 구분해서 읽어야 한다.')
    H('전달물')
    P('LogGuard_AI.ipynb: 핵심 분석 코드와 실행 출력이 담긴 단일 메인 파일. outputs/: 실제 지표·그림·모델·경보·감사 기록. 이 PDF: 전 과정의 이유와 해석. 원본 데이터 4개는 수정하지 않았다.')
    P(f"추가 ACME 실험의 정형+텍스트 모델은 공식 테스트 FPR {fmt(atest.loc['ACME_struct_text','FPR'],2)}로, 보정 예산을 유지하지 못했다. 이 일반화 한계도 함께 보고한다.",'small')
    P('연구용 오프라인 프로토타입이다. 실제 보안 제품이 놓친 침해 정답이나 실시간 Windows 수집기는 제공되지 않았으므로, 상용 제품 미탐·제로데이 탐지 성능을 입증한 결과는 아니다.','small')

    page('프로젝트 문제와 검증 가능한 목표')
    H('사용자가 겪는 문제')
    P('침해가 기존 경보를 통과하면 일반 사용자는 감염 사실을 모를 수 있다. Windows 이벤트에는 실행 명령과 프로세스 관계가 남아도, 정상 관리 작업과 공격이 같은 프로그램을 사용하고 로그 양이 많아 수동 구분이 어렵다.')
    H('이 프로젝트가 시험한 가설')
    P('이벤트 ID·정형 필드만 보는 기준 모델에 비해, 명령줄·원본 메시지의 텍스트 특징과 이전 이벤트·부모 프로세스 정보를 결합한 모델이 같은 오탐 예산에서 더 많은 공격 연관 이벤트를 찾을 수 있는지 비교한다.')
    T(['개념','이 구현에서의 의미'],[
      ['자연어','영어 문장뿐 아니라 옵션·경로·명령 구문을 포함한 비정형 로그 텍스트'],
      ['시간 문맥','동일 호스트/분할/수집시간, 10분 이내의 엄격히 과거인 최대 5개 이벤트'],
      ['프로세스 문맥','과거 부모 GUID 이벤트 또는 현재 이벤트가 직접 제공하는 부모 명령'],
      ['보완 탐지','구조 기준이 경보하지 않은 양성 중 AI/보완 점수가 추가 경보한 수'],
      ['미탐지','기준 모델의 누락으로 대리 평가. 상용 보안 제품의 실제 미탐과 동일하지 않음']],[85,WIDTH-85])
    H('완료 기준')
    P('원본에서 정답을 연결하고 누출을 막아 학습한다. 동일 설계에서 비교 모델·제거 실험·반복 시드를 평가한다. 저장 모델의 추론이 재현되는지 확인하고, 근거를 읽을 수 있는 경보를 만든다. 실제 수집·배포는 다음 단계다.')

    page('전체 흐름과 파일 안내')
    T(['단계','처리','선택 이유'],[
      ['1. 원본 조사','PDF와 ZIP/Parquet 구조·스키마 확인','제공처 설명과 실제 로컬 파일이 같은지 확인'],
      ['2. 정답 연결','이벤트 키로 정확 매칭, 클래스 2 제외','시간 근접성만으로 정답이 번지는 오류 방지'],
      ['3. 범위·분할','고정 시간대, UID 20%, 날짜별 4분할','메모리 제약과 미래 정보 누출을 함께 통제'],
      ['4. 특징 추출','TF-IDF/SVD, 구조 허용목록, 과거 문맥','수업 원리를 실행 로그에 맞게 적용'],
      ['5. 학습','선형·트리·GRU, 5개 제거 구성','텍스트/문맥/모델 복잡도의 효과 분리'],
      ['6. 평가','보정 FPR 1%, 실제 테스트 FPR/AP/재현율','낮은 오탐 조건에서 가설을 확인'],
      ['7. 검증·전달','체크포인트 리플레이, 별도 ACME 실험','실행 가능성과 자료 차이에 대한 정직한 해석']],[64,174,WIDTH-238])
    P('핵심 학습·평가 코드는 외부 스크립트를 호출하는 래퍼가 아니라 노트북 셀 안에 직접 들어 있다. tools의 *_cells.py와 build_notebook.py는 작성·유지보수용 원본이다. build_report.py는 결과 파일을 읽어 PDF 서식만 만든다.')
    P('원본과 캐시를 섞지 않는다. work/cache에는 시간대별 추출 결과, outputs에는 보고할 지표와 모델, output/pdf에는 설명서를 둔다. 재실행 시 원본은 읽기만 하며 시간별 추출은 재사용한다.')

    page('데이터 4개: 단위와 실제 크기','근거: 로컬 파일 메타데이터, 제공처 [D1][D2][A1][A2]')
    inv=pd.read_csv(OUT/'input_inventory.csv')
    rows=[]
    meanings={'system_logs_winlogbeat.zip':'Windows 이벤트 원본, 시간별 JSONL.bz2',
      'system_logs_labels.zip':'공격 연관 이벤트 부분집합',
      'train-process_uber_summary.parquet':'공식 학습 프로세스 요약',
      'test-process_uber_summary.parquet':'공식 테스트 프로세스 요약'}
    for r in inv.itertuples(): rows.append([r.file,f'{r.bytes/1e6:,.1f} MB',meanings[r.file]])
    T(['파일','실제 크기','단위/역할'],rows,[191,80,WIDTH-271])
    P('Windows ZIP에는 디렉터리를 포함해 674개 항목이 있다. 내부 .bz2를 해독해야 JSONL이 나온다. ZIP 안의 파일 크기 합은 완전히 풀린 JSON 텍스트의 크기가 아니다. Parquet는 열 기반 저장 형식이므로 필요한 열만 배치로 읽을 수 있다.')
    T(['ACME 파일','행 수','열 수','red_team=1'],[[i['file'].split('-')[0],num(i['rows']),i['columns'],num(i['red_team_rows'])] for i in acme_info],[110,125,85,WIDTH-320])
    P('DEDALE의 Windows 이벤트와 ACME4의 프로세스 요약은 관측 단위부터 다르다. 별개 실험으로 사용한 이유는 파일을 합쳤을 때 모델이 공격 대신 수집 형식이나 데이터 출처를 학습할 수 있기 때문이다.')

    page('DEDALE: 무엇이 한 행인가','근거: 실제 JSONL 스키마와 클래스 1/2 파일, [D1]')
    P('DEDALE은 모의 기업 네트워크에서 발생한 정상 활동과 여러 단계의 공격을 수집한 자료다. 이 프로젝트는 Winlogbeat의 Windows 시스템 이벤트를 사용한다. 한 프로세스가 파일을 여러 개 만들면 여러 행이 생기므로 이벤트 수를 공격 횟수로 읽으면 안 된다.')
    T(['필드','내용','사용'],[
      ['@timestamp','이벤트 시각(UTC)','분할·과거 문맥. 모델의 날짜 입력에서 제외'],
      ['host.name','발생 장치','CLIENT1/2 범위·호스트 경계. 모델 입력 제외'],
      ['winlog.event_id / channel','이벤트 종류·로그 채널','정형 기준 모델 입력'],
      ['process.command_line / args','실행 파일과 옵션·인수','텍스트 입력'],
      ['message','원본 이벤트 설명·세부 값','식별자 정규화 뒤 텍스트 입력'],
      ['process.entity_id / parent.entity_id','프로세스 GUID 관계','과거 부모 연결에만 사용, GUID 자체는 입력 제외'],
      ['winlog.record_id','채널 내 레코드 식별값','정답 연결·중복 제거. 모델 입력 제외']],[154,153,WIDTH-307])
    H('원본 텍스트를 사용하는 이유')
    P('같은 powershell.exe나 cmd.exe도 인수에 따라 정상 관리와 공격이 달라진다. ID나 실행 파일 이름만으로는 옵션·경로·명령 조합을 충분히 표현하기 어렵다. 다만 이 자료의 악성 파일명 같은 실험 고유 단서도 학습될 수 있어 외부 검증이 필요하다.')

    page('DEDALE: 정답, 매칭, 배경의 의미')
    label_inventory=J('label_inventory.json')
    T(['파일의 정답 범위','원본 정답 행','고유 키','선택 코호트 기대/매칭'],[
      [i['label'],num(i['rows']),num(i['unique_keys']),f"{num(join['matching'][i['label']]['expected'])} / {num(join['matching'][i['label']]['matched'])}"] for i in label_inventory],[112,93,93,WIDTH-298])
    P('클래스 1은 직접 공격 연결 이벤트다. 클래스 1+2 파일에는 공격의 결과나 부수 동작도 들어 있다. 클래스 2만 해당하는 행은 학습·평가 정답에서 제외한다. 정상으로 간주하면 모델이 부수 효과를 공격으로 탐지할 때 부당한 오탐이 될 수 있기 때문이다.')
    P('키는 호스트·채널·공급자·레코드 번호·시각·이벤트 ID를 JSON 배열로 직렬화하여 SHA-256으로 만든다. 레코드 번호가 없으면 메시지를 보조값으로 쓴다. 동일 호스트·동일 시각의 모든 이벤트를 양성으로 확장하는 규칙은 사용하지 않는다.')
    box(f"선택 시간대 정답의 누락 키 수는 클래스 1 {join['matching']['class1']['missing']}개, 클래스 1+2 {join['matching']['class12']['missing']}개다. 이 검증은 20% 표집 이전 원본 코호트 전체를 기준으로 한다.")
    P('CLIENT1·CLIENT2 이외 Windows 장치는 이 실험에서 정상 정답을 부여하지 않는다. 같은 ZIP에 있는 Linux internal_server 라벨도 Windows 이벤트에 연결하지 않는다. 미매칭 배경은 제공된 라벨 범위 안에서의 음성이며 완전한 무해성 보장은 아니다.')

    page('추출·표집: 무엇을 평가했는가')
    T(['설정','실제 값'],[
      ['날짜/시각','2025-01-06~13, 매일 UTC 08·10·11·15시'],
      ['장치','CLIENT1.breach.local, CLIENT2.breach.local'],
      ['시간별 원본','32개 bz2; 내부 압축 파일 합 '+f'{extraction.compressed_bz2_bytes.sum()/1e9:.2f} GB'],
      ['읽은 JSONL 행',num(extraction.scanned_lines.sum())+' (다른 장치 포함)'],
      ['대상 장치 추출',num(extraction.kept_rows.sum())+' 이벤트 (표집 전)'],
      ['모델링 표본',num(total)+' 이벤트; SHA-256 키 앞 8자리 정수 mod 5 = 0'],
      ['표집 후 직접 공격',num(positive)+' 이벤트'],
      ['파싱 오류/중복','후보 파싱 오류 '+num(extraction.invalid_candidate_lines.sum())+', 추출 중복 '+num(extraction.duplicates.sum())]],[150,WIDTH-150])
    P('8일의 같은 4개 시간을 고정한 제한 코호트다. 전체 월이나 24시간 운영 성능을 대표한다고 보장할 수 없다. 시간대는 정상·공격이 모두 존재하는 연구 구간을 담는 설계 선택이며, 다른 시간대에 대한 성능은 따로 측정해야 한다.')
    P('메모리 여유가 적어 이벤트 키 해시로 20%를 선택했다. 클래스 0·1·2 모두 같은 확률 규칙이므로 평가 양성만 추가하거나 평가 배경을 별도로 줄이지 않는다. FPR은 보존된 배경 표본의 비율이며 전수 값은 아니다. 표집된 이전 이벤트로 문맥을 구성하므로 전체 로그의 정확한 인접 관계와 차이가 난다.')
    P('SAMPLE_MODULUS=1이면 선택 시간대 전 이벤트를 모델링한다. 날짜·시간 설정을 넓혀 코호트를 확대할 수 있다. 전체 월로 확장하려면 12월 데이터와 분할 경계, 메모리, 실행 시간을 함께 설계해야 한다.')

    page('날짜 분할과 실제 클래스 분포')
    pivot=counts.groupby(['split','label']).rows.sum().unstack(fill_value=0)
    order=['train','tune','calibration','test']
    T(['부분','UTC 날짜','배경','클래스 1','클래스 2'],[[s,{'train':'1/6~8','tune':'1/9','calibration':'1/10','test':'1/11~13'}[s],num(pivot.loc[s,0]),num(pivot.loc[s,1]),num(pivot.loc[s,2])] for s in order],[87,80,110,110,WIDTH-387])
    P('train은 학습용이다. tune은 epoch와 구조 기준 모델을 고르는 데만 쓴다. calibration은 모델 선택 뒤 경보 임계값을 정한다. test는 최종 비교에만 쓴다. 특징 사전·SVD·스케일러는 train의 학습 표본에만 fit한다.')
    figure('dedale_distribution.png')
    P('그래프의 공격 이벤트는 시기별로 몰린다. 같은 캠페인의 DLL·파일 생성 폭증이 포함되므로 높은 이벤트 재현율이 많은 독립 공격을 찾았다는 뜻은 아니다. 날짜 분할은 무작위 행 분할의 누출을 줄이지만 공격 캠페인이나 템플릿의 중복까지 제거하지 않는다.','small')

    page('ACME4: 데이터 의미와 날짜 역전','근거: 실제 Parquet 열·시각·라벨 계산, [A1][A2][A3]')
    T(['파일','첫 관측 최소(UTC)','첫 관측 최대(UTC)'],[[i['file'].split('-')[0],i['first_seen_min'][:19],i['first_seen_max'][:19]] for i in acme_info],[82,209,WIDTH-291])
    P('공식 train 파일은 2024년 9월의 더 나중 구간이고 test는 그 이전 구간이다. 이름만 보고 train→미래 test라고 설명하면 잘못이다. 이 구현은 제공된 분할의 분포 차이 실험으로 보고하며 미래 예측 성능이라고 주장하지 않는다.')
    P('red_team은 공격팀 연관 프로세스를 표시한다. 공격 계정에서 실행한 브라우저·메모장처럼 동작 자체는 정상인 프로세스도 포함될 수 있다. 따라서 이 정답은 DEDALE의 직접 공격 이벤트와 같은 의미가 아니다.')
    T(['허용 입력','제외 입력과 이유'],[
      ['process_name, args','red_team, bad_user, label_*: 정답 또는 정답 생성 흔적'],
      ['os_family, arch','Sigma/MITRE/LOLBAS 파생: 기존 탐지 결과를 직접 재학습하는 혼동'],
      ['parent_pid_hash 존재 여부','호스트, 계정, PID, 파일 해시: 환경·정답 식별값 암기'],
      ['인수의 정규화된 텍스트','종료 시각/수명 집계/파일·망·DLL 합계: 탐지 시점 이후 정보 위험']],[195,WIDTH-195])
    P('실제 첫 관측 시각으로 공식 학습 내부를 train(<9/18), tune(9/18~19), calibration(≥9/20)으로 나눈다. 학습은 모든 양성+배경 10%를 쓴다. tune/보정은 해당 기간 전수다. 보정 양성이 매우 드물어 10% 표집 시 0개가 되는 문제를 사전 점검에서 확인해 평가 기간을 전수로 바꿨다. 공식 테스트는 모두 배치 평가하며 train과 같은 프로세스 ID는 제거한다.')

    page('전처리: 지워야 할 것과 남겨야 할 것')
    T(['처리','이유','주의'],[
      ['소문자화','Windows 경로·옵션의 대소문자 변동 축소','모든 언어·인수에서 대소문자가 무의미한 것은 아님'],
      ['GUID/긴 해시/시각/큰 숫자 치환','실험 인스턴스와 순서 암기 완화','작은 숫자·포트 일부는 남아 있음'],
      ['사용자 경로·baduser·client·ACME 호스트 치환','라벨과 강하게 연결된 계정/장치 이름 축소','다른 위치의 모든 계정 문자열을 완벽히 익명화하는 도구는 아님'],
      ['원본 메시지의 식별 줄 제거','중복 정형 식별값을 텍스트로 우회 입력하지 않도록 함','message의 모든 잠재 누출을 제거했다고 보장할 수 없음'],
      ['옵션·경로·파이프·세미콜론 보존','실행 행위가 담긴 기호를 유지','일반 문장용 구두점 제거는 사용하지 않음'],
      ['명령 앞 1,800자+메시지 앞 2,200자','CPU/메모리 제한, 명령 앞부분 우선','뒤쪽 악성 구문은 잘릴 수 있음']],[122,190,WIDTH-312])
    H('간단한 예')
    box('입력: C:\\Users\\baduser3\\tool.exe -Mode Read\n변환: c:\\users\\account\\tool.exe -mode read')
    P('형태소 분석이나 한국어 불용어 제거를 쓰지 않은 이유는 데이터 텍스트가 Windows 명령·경로·영문 메시지이기 때문이다. 수업 기법을 무조건 쓰기보다 데이터의 의미를 보존하는 규칙을 선택했다. 원본 명령은 끝까지 문자열이며 실행하지 않는다.')

    page('수업 연결: DTM·TF-IDF·저차원 표현','근거: 수업 자료 [C1][C2], 구현 정의 [S1]')
    P('문서별 토큰 개수를 행렬로 나타낸 것이 DTM이다. 예를 들어 여러 로그에 공통인 “process”보다 일부 명령에만 나타나는 옵션 조합이 구별에 도움이 될 수 있다. TF-IDF는 문서 내 빈도와 문서 간 희귀도를 함께 반영한다.')
    T(['요소','이 구현의 정확한 정의'],[
      ['TF','토큰이 등장하면 1 + ln(등장 횟수), 등장하지 않으면 0'],
      ['IDF','ln((1 + 학습 문서 수) / (1 + 해당 토큰 문서 수)) + 1'],
      ['정규화','문서 벡터 L2 정규화. 분모/분자의 +1은 smoothing'],
      ['n-gram','단어 1그램과 2그램. 인접 옵션 조합의 일부를 표현'],
      ['사전','학습 문서 빈도 2 이상, 상위 최대 10,000개'],
      ['SVD',f"최대 48차원; 실제 텍스트 차원 {feature.get('vocabulary')}개 → {min(48,feature['vocabulary']-1)}개. 학습 분산 설명 비율 {fmt(feature['svd_variance_fraction'])}"]],[80,WIDTH-80])
    P('수업의 핵심 원리는 같지만 TF를 단순 횟수로 쓰는 예제와 달리 여기서는 로그 스케일을 사용한다. 흔한 단어를 무조건 0으로 만들지는 않는다. IDF는 전체 자료가 아니라 학습 문서에서만 계산해 평가 텍스트의 분포를 미리 보지 않는다.')
    P('SVD는 큰 희소 벡터를 작은 연속 벡터로 바꿔 신경망 계산을 줄인다. 문맥 기반 사전학습 언어모델과는 다르며, 압축이 항상 분류 성능을 높이지도 않는다. 선형 TF-IDF 모델은 압축하지 않은 특징을 사용해 압축 손실과 딥러닝 효과를 비교할 수 있게 했다.')
    P('분산 설명 비율은 텍스트 벡터의 변동을 얼마나 보존했는지를 뜻한다. 탐지 정확도나 공격 재현율과 같은 수치가 아니다.','small')

    page('기준 모델: 공정한 비교가 필요한 이유')
    T(['모델','입력','역할'],[
      ['structured_LR','이벤트/프로세스 정형 필드','가벼운 선형 기준'],
      ['structured_Trees','같은 정형 필드','비선형 정형 기준, ExtraTrees 120개'],
      ['text_TFIDF_LR','정규화 텍스트 TF-IDF','수업 기반 텍스트 기준'],
      ['structured_text_LR','정형 + TF-IDF','딥러닝 이전에 텍스트의 가치 확인'],
      ['deep_current','현재 정형 + SVD 텍스트','문맥 없는 신경망 기준'],
      ['deep_full','현재 + 과거 GRU + 부모','연구 가설의 주 결합 모델']],[125,184,WIDTH-309])
    P('한 개의 약한 정형 모델만 두면 복잡한 모델이 이기기 쉬운 비교가 된다. 그래서 선형 모델과 트리를 둘 다 두고 tune AP가 높은 정형 모델을 기준으로 선택했다. 테스트 결과를 보고 기준 모델을 바꾸지 않는다.')
    box(f'선택된 구조 기준: {baseline}. 학습용 전체 이진 이벤트 {num(feature["cohort_train_rows"])}개 중 실제 fit은 {num(feature["fit_train_rows"])}개, 이 안의 양성은 {num(feature["fit_positive_rows"])}개다. 양성은 모두 유지하고 배경만 난수 시드 42로 줄였다.')
    P('학습 재표집과 class_weight는 불균형의 영향을 완화하지만 원래 확률 분포를 바꾼다. 따라서 모델 점수를 감염 확률로 부르지 않고, 별도 정상 보정 자료에서 경보 기준을 정한다. 테스트 배경은 학습용 음성 재표집을 적용하지 않는다.')

    page('문맥 연결: 미래 정보를 보지 않기')
    T(['검사','적용 규칙'],[
      ['호스트 경계','다른 장치의 바로 앞 이벤트를 이전 문맥에 넣지 않음'],
      ['분할 경계','train/tune/calibration/test 사이에 문맥 연결 없음'],
      ['관측 시간','현재보다 엄격히 이전 시각만 허용, 같은 timestamp 제외'],
      ['수집 구간','동일 UTC 수집시간, 10분 이내, 최대 5개'],
      ['부모 관계','GUID 일치만 연결. PID 재사용으로 잘못 연결하지 않음'],
      ['부모 누락','현재 이벤트에 직접 남은 ParentCommandLine/부모 이름 사용 가능'],
      ['클래스 2','정답으로는 제외, 당시 관측 필드는 과거 문맥에 사용 가능']],[112,WIDTH-112])
    P('예를 들어 10:00의 명령을 판단할 때 10:02의 네트워크 전송이나 같은 프로세스의 최종 파일 쓰기 총량을 넣으면 미래 정보를 본 셈이다. 이 구현은 이전 시각을 assert로 검증하고, ACME에서는 수명 전체 집계를 입력에서 제외한다.')
    T(['실제 연결 범위','코호트 전체 비율'],[
      ['이전 이벤트가 1개 이상',fmt(feature['previous_context_coverage'])],
      ['과거 GUID 부모 연결',fmt(feature['parent_guid_coverage'])],
      ['직접 부모 정보 포함한 부모 분기',fmt(feature['parent_any_coverage'])]],[320,WIDTH-320])
    P('부모 분기의 정보 범위는 정교한 전체 프로세스 그래프와 다르다. 기본 표집과 수집시간 경계 때문에 많은 부모가 관측되지 않는다. 관계가 없을 때는 0벡터와 마스크를 사용하며 존재하지 않는 관계를 만들어내지 않는다.')
    P('현재 이벤트의 원본 message 자체에 부모 이름·명령이 포함될 수도 있다. 따라서 부모 분기를 끄는 제거 실험은 모든 부모 정보를 제거하는 실험이 아니라, 명시적인 부모 표현 경로를 더했을 때의 효과를 비교한다.','small')

    page('딥러닝 구조와 학습 설정')
    d=Drawing(WIDTH,185)
    def node(x,y,w,h,label,fill=PALE):
        d.add(Rect(x,y,w,h,rx=6,ry=6,fillColor=fill,strokeColor=LINE))
        for i,t in enumerate(label.split('\n')): d.add(String(x+w/2,y+h/2+5-i*14,t,fontName='Korean',fontSize=9,textAnchor='middle',fillColor=INK))
    node(0,120,145,55,'현재 이벤트\nSVD 텍스트 + 정형')
    node(0,55,145,50,'이전 5개 이벤트\n표현 + 시간 간격')
    node(0,0,145,45,'부모 로그/명령')
    node(190,120,120,55,'공유 투영\n64차원')
    node(190,55,120,50,'GRU\n32차원')
    node(190,0,120,45,'공유 투영\n64차원 + 마스크')
    node(370,55,WIDTH-370,75,'결합 → MLP\n위험 점수 → 임계값')
    for yy in [145,80,23]: d.add(Line(145,yy,190,yy,strokeColor=BLUE,strokeWidth=1.4))
    for yy in [145,80,23]: d.add(Line(310,yy,370,90,strokeColor=BLUE,strokeWidth=1.4))
    story.extend([d,Spacer(1,12)])
    T(['항목','고정 설정'],[
      ['이벤트 입력',f"SVD {min(48,feature['vocabulary']-1)} + 정형 {feature['struct_dimensions']}차원"],
      ['현재/부모 인코더','Linear → LayerNorm → ReLU → Dropout 0.15, 64차원'],
      ['시간 분기','GRU 입력 64차원+로그 시간 간격, 은닉 32차원'],
      ['분류기','현재 64 + 시간 32 + 부모 64 + 마스크 2 → 64 → 1'],
      ['학습','AdamW lr=0.001, weight_decay=0.0005, batch 512, 최대 6 epoch'],
      ['손실/안정화','가중 BCEWithLogits, 양성 가중치 최대 50, 기울기 clip 2.0'],
      ['선택/반복','tune AP 최고 epoch 복원. 주 seed 42, 결합 모델 43·44 추가']],[113,WIDTH-113])
    P('GRU는 이전 순서의 정보를 요약한다. 모델을 작게 만든 이유는 CPU 재현성과 과적합 완화다. 사전학습 대형 모델·Transformer가 항상 더 낫다고 가정하지 않았으며, 이 구성의 최적성을 입증하는 대규모 탐색도 수행하지 않았다.','small')
    P('가중 BCE는 양성 오분류에 더 큰 비용을 주는 손실이다. 점수 z와 sigmoid(z)=p에 대해 L = -w·y·ln(p) -(1-y)·ln(1-p)이며, w는 학습 배경/양성 비율과 50 중 작은 값이다. 학습 손실이 낮아져도 최종 평가는 별도 테스트로 확인한다.','small')

    page('평가 지표와 1% 오탐 임계값')
    T(['지표','계산','해석'],[
      ['재현율','TP/(TP+FN)','공격 연관 이벤트 중 경보한 비율'],
      ['정밀도','TP/(TP+FP)','경보 중 정답 양성 비율'],
      ['FPR','FP/(FP+TN)','배경 이벤트가 경보된 비율'],
      ['정상 1만 건당 오탐','FPR × 10,000','이벤트 단위 부담. 시간당 경보 수와는 다름'],
      ['AP','정밀도-재현율 곡선 요약','불균형 자료의 순위 성능'],
      ['ROC-AUC','TPR-FPR 곡선 면적','전체 점수 분리 능력; 낮은 FPR만 대표하지 않음']],[98,133,WIDTH-231])
    P('정확도는 주 지표로 쓰지 않는다. 공격 비율이 매우 낮으면 모든 행을 정상이라고 해도 정확도가 높기 때문이다. 주 결과는 재현율·관측 FPR·AP와 실제 TP/FP 수로 제시한다.')
    H('임계값을 고르는 과정')
    P('calibration 배경 점수를 정렬하고, 허용 FP 수 floor(0.01 × 배경 수)를 넘지 않는 경계 바로 위 값을 택한다. 경계에 동점이 있으면 한꺼번에 포함하지 않는다. 모델별 임계값은 다르지만 보정 예산은 같다. 테스트 정답으로 임계값을 고르지 않는다.')
    box('고정 보정 임계값: 실제 배포에 가까운 평가이나 테스트 FPR이 달라질 수 있다.\n테스트 ROC의 동일 FPR: 테스트 정답을 쓰는 사후 분리 능력 비교이며 사용할 경보 기준은 아니다.')
    P('FPR의 Wilson 95% 구간은 이벤트를 독립 표본으로 간주한 근사다. 로그 간 상관 때문에 실제 불확실성을 과소평가할 수 있어, 모델 재현율 차이는 호스트-시간 군집 bootstrap도 함께 사용했다.')

    page('DEDALE 실제 결과: 고정 보정 기준')
    names=['structured_LR','structured_Trees','text_TFIDF_LR','structured_text_LR','deep_current','deep_time','deep_parent','deep_full','deep_struct_context','complement_union']
    T(['모델','TP / FP','재현율','FPR','AP'],[[n,f'{int(test.loc[n,"TP"])} / {int(test.loc[n,"FP"])}',fmt(test.loc[n,'recall']),fmt(test.loc[n,'FPR'],2),f'{test.loc[n,"AP"]:.3f}'] for n in names],[166,91,82,82,WIDTH-421])
    P(f'주 테스트는 배경 {num(main.TN+main.FP)}개와 직접 공격 {num(main.positive)}개다. 주 결합 모델은 TP {num(main.TP)}, FP {num(main.FP)}, 정상 1만 건당 오탐 {main.FP_per_10000:.1f}개를 기록했다. 구조 기준 {baseline} 대비 재현율 차이는 {100*delta:+.1f}% 포인트다.')
    P(f'구조 기준 관측 FPR {fmt(base.FPR,2)}, 주 결합 모델 {fmt(main.FPR,2)}. 같은 calibration 1% 예산이라도 테스트에서는 다르므로, 재현율 하나만으로 “동일한 실제 오탐에서 개선”이라고 주장하지 않는다.')
    P('어떤 모델이 가장 좋았는지는 이 표의 여러 지표와 운영 예산을 함께 보아야 한다. 연구 가설을 만족시키려고 낮은 결과를 숨기거나 기준 모델을 바꾸지 않았다.')

    page('같은 테스트 오탐 예산에서의 사후 비교')
    figure('dedale_pr_roc.png')
    T(['모델','테스트 ROC 재현율 @ FPR ≤ 1%'],[[n,fmt(test.loc[n,'retrospective_recall_at_1pct_FPR'])] for n in [baseline,'text_TFIDF_LR','structured_text_LR','deep_current','deep_full','complement_union']],[247,WIDTH-247])
    P(f'같은 테스트 ROC 예산에서 주 결합 모델과 구조 기준의 재현율 차이는 {100*fair_delta:+.1f}% 포인트다. '+('이 코호트의 사후 비교에서는 결합 모델의 증가가 관측되었다.' if fair_delta>0 else '이 코호트의 사후 비교에서는 결합 모델의 증가를 확인하지 못했다.'))
    P('곡선의 점을 선택하는 데 테스트 정답이 쓰였으므로 이 임계값을 저장 모델에 적용하지 않는다. 실제 경보는 별도 보정 데이터에서 정한 기준을 유지한다. 반복 캠페인·표집·선택 시간대라는 한계도 그대로 남는다.','small')

    page('구성 요소 제거와 난수 시드 반복')
    figure('dedale_ablation.png')
    seeds=['deep_full','deep_full_seed43','deep_full_seed44']
    T(['시드','재현율','실제 FPR','AP'],[[42 if n=='deep_full' else int(n[-2:]),fmt(test.loc[n,'recall']),fmt(test.loc[n,'FPR'],2),f'{test.loc[n,"AP"]:.3f}'] for n in seeds],[100,135,135,WIDTH-370])
    P('제거 실험은 같은 기본 모델에서 시간·부모 분기를 켜거나 끈 비교다. deep_struct_context는 텍스트 차원을 0으로 만들어 정형·관계 정보만 사용한다. 특정 분기가 항상 도움이 된다는 가정 없이 결과를 읽는다. 분기를 꺼도 클래스에 파라미터가 정의되어 있지만 사용하지 않는 경로에는 학습 신호가 흐르지 않는다.')
    no_text=test.loc['deep_struct_context']
    P(f'실제로 텍스트 없는 구조·문맥 모델은 재현율 {fmt(no_text.recall)}, 관측 FPR {fmt(no_text.FPR,2)}였다. 주 텍스트 결합 모델보다 이 지표가 좋았으므로, 같은 문맥에서 텍스트를 추가한 효과가 입증되었다고 결론 내릴 수 없다. 구조 기준보다 복잡한 문맥 모델이 좋아졌다는 사실과 NLP 자체의 기여는 구분해야 한다.','small')
    P('추가 시드는 초기화에 따른 변동을 확인하기 위한 것이다. 가장 잘 나온 seed로 주 결과를 바꾸지 않았다. 세 번의 반복만으로 폭넓은 통계적 안정성이 확보되었다고 보기는 어렵다.')

    page('보완 경보: 추가 탐지와 잃은 탐지')
    T(['비교','실제 이벤트 수'],[
      ['구조 기준 TP',comparison['baseline_TP']],['주 AI TP',comparison['deep_TP']],
      ['AI만 추가로 찾은 양성',comparison['deep_additional_TP']],['구조 기준은 찾고 AI는 놓친 양성',comparison['deep_lost_TP']],
      ['재보정 보완 경보의 추가 TP',comparison['union_additional_TP']],['재보정 보완 경보의 상실 TP',comparison['union_lost_TP']],
      ['보완 경보의 순 TP 변화',f"{comparison['union_net_TP_change']:+d}"]],[365,WIDTH-365])
    P('기존 경보에 AI 경보를 그냥 OR하면 양성을 더 찾는 대신 오탐도 늘 수 있다. 여기서는 tune 배경 점수의 중앙값·표준편차로 두 점수의 스케일을 맞추고 최대값을 취한다. 합성 점수도 정상 calibration에서 다시 1% 예산으로 보정한다. 따라서 기존 TP 일부를 잃을 수 있다.')
    union=test.loc['complement_union']
    P(f'보완 경보의 정밀도는 {fmt(union.precision)}다. 즉 경보 {num(union.TP+union.FP)}개 중 공격 정답은 {num(union.TP)}개이고 나머지는 배경이다. 재현율이 높아도 경보 부담은 크므로, 운영에서는 더 낮은 FPR 예산과 중복 경보 묶음 평가가 필요하다.','small')
    H('불확실성')
    P(f'고정 보정 기준의 AI-구조 재현율 차이에 대한 호스트-시간 paired bootstrap 95% 구간은 [{100*ci[0]:+.1f}, {100*ci[1]:+.1f}]% 포인트다. 테스트 군집 {comparison["test_host_hour_clusters"]}개를 같은 방식으로 1,000번 재표집했다. 양성이 없는 재표집은 구간 계산에서 제외한다.')
    P('군집 수가 적고 같은 공격 실행에서 수많은 이벤트가 생길 수 있다. 이 구간은 선택 코호트 내부의 불확실성 참고치이며 외부 조직의 신뢰구간이나 실제 독립 공격 단위의 성공률이 아니다.')

    page('일반화·오류 분석의 해석')
    T(['진단','실제 값'],[
      ['정규화 텍스트가 학습에 등장한 테스트 비율',fmt(comparison['test_normalized_text_seen_fraction'])],
      ['학습에 없던 정규화 텍스트 이벤트',num(comparison['novel_text_rows'])],
      ['그중 직접 공격 라벨 이벤트',num(comparison['novel_text_positive_rows'])]],[360,WIDTH-360])
    if comparison.get('novel_text_metrics'):
        T(['새 텍스트 부분집합 모델','재현율','FPR','AP'],[[n,fmt(v['recall']),fmt(v['FPR'],2),f"{v['AP']:.3f}"] for n,v in comparison['novel_text_metrics'].items()],[205,102,102,WIDTH-409])
    P('새 문자열이라는 조건은 새 공격 종류라는 의미가 아니다. 파일명·옵션·인수 일부만 달라도 새로운 텍스트가 되며, 같은 공격 캠페인의 변형일 수도 있다. 미학습 환경 일반화를 주장하려면 다른 조직·장치·공격 캠페인을 통째로 빼고 검증해야 한다.')
    H('노트북에서 확인할 오류')
    P('dedale_test_predictions.parquet에는 테스트 정답과 모델별 원점수가 남아 있다. 임계값 이상인 배경(FP)과 임계값 미만인 양성(FN)을 골라 같은 시간의 원본 캐시를 찾아볼 수 있다. 대량 파일·DLL 이벤트가 TP를 지배하는지, 정상 관리 명령이 FP로 반복되는지 확인한다.')
    P('TF-IDF 선형 모델의 큰 양성 계수 토큰은 모델과 라벨의 연관성을 보여준다. 인과적 공격 근거나 GRU의 판단 설명으로 바꿔 말하지 않는다. 위험 점수와 관측 증거를 분리해 표시한다.')

    page('ACME4 추가 실험: 실제 결과')
    T(['모델','TP / FP','재현율','FPR','AP'],[[n,f'{int(r.TP)} / {int(r.FP)}',fmt(r.recall),fmt(r.FPR,2),f'{r.AP:.3f}'] for n,r in atest.iterrows()],[160,94,84,84,WIDTH-422])
    overlap=J('acme_overlap_audit.json')
    P(f'공식 테스트 {num(overlap["test_rows_evaluated"])}개를 평가했다. 공식 학습과 PID_HASH가 겹쳐 제거한 테스트 행은 {num(overlap["official_test_rows_removed_for_train_id_overlap"])}개다. 테스트는 결과를 유리하게 보이도록 양성만 늘리거나 배경을 표집하지 않았다.')
    fit=pd.read_csv(OUT/'acme_fit_counts.csv').pivot(index='split',columns='red_team',values='rows').fillna(0)
    T(['공식 학습 내부','배경','red_team=1'],[[s,num(fit.loc[s,0]),num(fit.loc[s,1])] for s in ['train','tune','calibration']],[190,160,WIDTH-350])
    P('이 추가 실험은 수집 형식과 정답 의미가 다른 자료에서도 텍스트의 역할을 점검하는 별도 기준 실험이다. DEDALE 모델의 무학습 전이를 측정한 것이 아니며, ACME 결과가 DEDALE 모델의 일반화 성능을 직접 증명하지 않는다.')
    P(f"정형+텍스트 모델의 실제 테스트 오탐률은 {fmt(atest.loc['ACME_struct_text','FPR'],2)}로 보정 예산 1%를 크게 넘었다. 이 추가 실험에서는 고정 임계값의 분포 간 전이가 실패했다. 프로그램·계정 분포 변화와 라벨 의미, 시간 차이를 추가 진단해야 하며, 높은 재현율만 보고 운영 가능하다고 판단해서는 안 된다.")
    P('red_team이 넓은 연관 라벨이므로 사용자 계정·실험 주체를 외우는 편법의 위험이 높다. 명시적 정답 열을 제외하고 계정을 치환했어도 인수·프로그램에 남은 실험 흔적은 존재할 수 있다. 테스트 시기가 과거라는 조건도 반드시 함께 보고한다.')

    page('사용자 경보와 저장 모델 사용법')
    alerts=J('alert_examples.json')
    if alerts:
        a=alerts[0]
        T(['경보 항목','실제 리플레이 예시'],[
          ['제목',a['title']],['장치/시각',a['host']+' / '+a['timestamp']],
          ['프로세스',a['evidence']['process']],['점수 / 임계값',f"{a['risk_score']:.4f} / {a['threshold']:.4f}"],
          ['이전 이벤트/부모',str(a['evidence']['past_event_count'])+'개 / '+str(a['evidence']['parent_context_available'])],
          ['관측 텍스트',a['evidence']['normalized_log_excerpt'][:280]],['권장 행동',a['recommended_action']]],[105,WIDTH-105])
    P('경보는 관측한 증거와 모델 점수를 보여준다. 침해가 확정되었다거나 감염 확률이 몇 %라고 말하지 않는다. 사용자는 실행 주체·명령의 목적을 확인하고 필요하면 보안 담당자에게 원본 이벤트를 전달한다. 자동 삭제·차단·명령 실행은 하지 않는다.')
    P('이 첫 경보는 오프라인 정답 대조에서 미매칭 배경(오탐)에 해당한다. 정상처럼 보이는 Windows 유지보수 로그도 경보할 수 있다는 실제 예다. 정답은 사용자 경보 생성에 사용하지 않고 사후 평가에만 사용했다.','small')
    H('추론 인터페이스')
    P('노트북의 LogGuardDetector는 저장 전처리기와 모델을 불러온다. 기본 mode=complement_union은 재보정 보완 경보다. deep_full과 structured_baseline 모드로 개별 비교도 가능하다. score_events(events)에 JSON 객체 목록을 시간순으로 넣는다. 호출 사이 최근 10분을 보존하고 과거 시각 입력은 중단한다. 위 표는 주 신경망(deep_full)의 예시다.')
    P('기본 sample=True는 학습과 같은 UID 20% 정책이다. sample=False로 모든 이벤트를 점수화할 수 있으나 전체 스트림 문맥·FPR로 다시 검증해야 한다. EVTX 직접 수집·UI·EDR 연동은 추가 개발 범위다.')

    page('검증과 재현 정보')
    rows=[]
    for key,val in checks.items():
        if key=='replay_max_absolute_error': continue
        rows.append([key,str(val)])
    T(['검증 항목','결과'],rows,[330,WIDTH-330])
    P(f'체크포인트 재로딩 후 라벨 없는 리플레이와 원 실험의 최대 점수 차이: {checks["replay_max_absolute_error"]:.8g}. 한 번에 넣은 로그와 두 호출로 나눈 로그의 점수 일치도 확인했다. 정답 매칭·호스트·분할·엄격한 과거 시각은 실행 중 assert로 검사한다.')
    versions=provenance['packages']
    T(['환경','실제 버전'],[['Python',provenance['python']],['PyTorch',versions['torch']],['scikit-learn',versions['scikit-learn']],['pandas / pyarrow',versions['pandas']+' / '+versions['pyarrow']],['numpy / matplotlib',versions['numpy']+' / '+versions['matplotlib']]],[170,WIDTH-170])
    P('provenance.json은 원본 크기·수정 시각, 작은 파일의 SHA-256, 선택 ZIP 멤버 CRC, 버전·시드·범위를 기록한다. 27GB 원본 전체 SHA-256은 기본 실행에서 생략했다. requirements.txt는 실제 사용한 직접 의존성 버전을 고정한다. 다른 하드웨어·라이브러리에서는 완전히 동일한 부동소수점 값이 보장되지 않는다.')

    page('실행 순서와 결과 파일 찾기')
    T(['순서','할 일'],[
      ['1','데이터 4개와 LogGuard_AI.ipynb가 같은 폴더인지 확인한다.'],
      ['2','PowerShell에서 ./setup.ps1을 실행한다. Python을 못 찾으면 -Python에 실제 Python 3.12 경로를 지정한다.'],
      ['3','VS Code/Jupyter에서 .venv 커널로 메인 노트북을 연다. 저장된 출력은 실행 없이 읽을 수 있다.'],
      ['4','위에서 아래로 모두 실행한다. 추출은 캐시를 재사용하고 모델은 다시 학습한다.'],
      ['5','마지막 셀이 실제 결과 파일에서 이 PDF를 생성한다. PDF만 재생성하면 모델은 다시 학습하지 않는다.']],[48,WIDTH-48])
    T(['파일/폴더','내용'],[
      ['outputs/dedale_metrics.csv','모든 모델의 tune·보정·테스트 TP/FP/AP/FPR'],
      ['outputs/acme_metrics.csv','ACME 보정·공식 테스트 전체 지표'],
      ['outputs/dedale_complement_analysis.json','추가·상실·순 탐지, bootstrap, 새 텍스트 진단'],
      ['outputs/models/','신경망 체크포인트와 전처리·선형 모델'],
      ['outputs/alert_examples.json','정답을 사용하지 않고 만든 사용자 경보 예시'],
      ['outputs/validation_checks.json','구현 검증 결과'],
      ['work/cache/','시간별 원본 추출·분석 표본 캐시'],
      ['output/pdf/','설명 PDF와 검토용 렌더링은 별도 work에 저장']],[253,WIDTH-253])
    P('원본을 바꿨다면 기존 캐시를 다른 이름으로 보관하고 새 캐시로 실행한다. 표집 비율·날짜·시간을 바꿨다면 모델·보정·테스트도 전부 다시 실행한다. 연구 결과를 비교할 때는 provenance와 함께 보관한다.','small')
    P('편집기 없이 실행할 때: .venv/Scripts/python.exe tools/execute_notebook.py. 실행 출력이 메인 노트북에 저장된다.','small')

    page('결론과 다음 검증 과제')
    box(('일부 지표 개선을 관측했지만 NLP 결합의 일관된 우월성은 입증하지 못했다.' if fair_delta>0 else '연구 가설은 이 코호트의 사후 동일 오탐 비교에서 지지되지 않았다.')+f' 주 결합 모델의 동일 1% FPR 사후 재현율 차이는 {100*fair_delta:+.1f}% 포인트다. 고정 보정 임계값에서는 실제 FPR과 재현율을 함께 비교해야 한다.')
    H('현재 결과로 말할 수 있는 것')
    P('정해진 코호트·정답 정의·표집 정책에서 텍스트·시간·부모 정보의 기여를 같은 절차로 비교했다. 데이터 연결, 정답 입력 제외, 시간 경계, 저장/로드 추론과 결과 재생성을 구현했다. 이 내용은 연구 프로토타입의 구현 완성도를 뒷받침한다.')
    H('현재 결과로 말할 수 없는 것')
    P('실제 백신/EDR이 놓친 공격의 추가 탐지율, 다른 조직의 경보 부담, 처음 보는 공격 계열의 성능, 미래 제로데이 탐지 성공률은 이 자료로 입증할 수 없다. 이벤트 레이블의 누락·모호성, 단일 캠페인 반복, 원본 잘림과 표집, 낮은 부모 연결률도 남는다.')
    P(f"특히 ACME 추가 실험에서는 정형+텍스트 모델의 테스트 FPR이 {fmt(atest.loc['ACME_struct_text','FPR'],2)}로 증가했다. 정상 보정 분포와 다른 환경에서도 같은 오탐 조건이 유지된다고 보장할 수 없다는 실제 반례다.",'small')
    H('다음 단계의 우선순위')
    P('첫째, 동일 시간대 전수와 월 전체 정상 자료로 FPR을 다시 보정한다. 둘째, 공격 캠페인·장치·환경을 분리한 외부 검증과 실제 독립 공격/경보 묶음 단위 평가를 한다. 셋째, 허용된 환경에서 Windows 수집기를 연결하고 관측 지연·처리량·경보 중복을 측정한다. 마지막으로 기존 보안 경보와 합쳐 추가 탐지와 오탐의 순변화를 평가한다.')
    P('무조건 성공했다고 결론 내리는 대신, 확인한 범위와 아직 필요한 증거를 분리하는 것이 이 연구의 핵심이다.')

    page('처음 읽는 사람을 위한 용어 풀이')
    T(['용어','이 프로젝트에서 이해할 뜻'],[
      ['로지스틱 회귀','각 특징에 학습된 계수를 곱해 더하는 선형 분류기다. 특정 토큰의 큰 계수는 라벨과의 연관성을 뜻하며 공격 원인이라는 뜻은 아니다.'],
      ['ExtraTrees','여러 무작위 결정 트리를 합친다. 이벤트 종류와 프로세스 이름이 함께 나타나는 비선형 조합을 정형 필드만으로 학습할 수 있다.'],
      ['One-hot','각 범주에 별도 칸을 만들고 해당하면 1, 아니면 0으로 표현한다. 실행 파일 이름을 임의의 큰 숫자 순서로 비교하는 문제를 피한다.'],
      ['GRU와 게이트','과거 이벤트 요약을 얼마나 유지하고 새 정보를 얼마나 반영할지 학습하는 반복 신경망이다. 어느 공격 규칙을 사람이 직접 넣는 방식과 다르다.'],
      ['epoch / batch','epoch는 학습 표본을 한 번 훑는 단위, batch는 한 번의 가중치 업데이트에 쓰는 묶음이다. 여기서는 최대 6번, 묶음 512개다.'],
      ['AdamW / 정규화','손실을 줄이도록 가중치를 업데이트하는 방법이다. weight decay는 지나치게 큰 가중치를 억제하고 Dropout 0.15는 학습 중 일부 표현을 무작위로 꺼 과적합을 줄인다.'],
      ['LayerNorm / scaler','입력·중간 표현의 크기를 안정화한다. scaler의 평균·표준편차는 학습 부분에서만 구하고 평가에는 그 값을 그대로 적용한다.'],
      ['seed / 체크포인트','seed는 난수 시작값, 체크포인트는 학습한 가중치 저장본이다. 주 시드를 고정하고 저장본 재로딩으로 추론 재현을 검사한다.'],
      ['보정 / 원점수','여기서 보정은 정상 자료로 경보 임계값을 정하는 작업이다. 점수를 감염 확률로 바꾸는 확률 보정과 다르다. 음수 점수도 나올 수 있다.'],
      ['bootstrap','호스트-시간 군집을 중복 허용하여 반복 뽑고 결과 차이의 변동을 살피는 방법이다. 모든 외부 환경을 대표하는 보장은 아니다.']],[100,WIDTH-100])

    page('노트북 코드 찾아보기')
    P('아래 번호는 42개 셀 중 위에서부터 센 위치다. Jupyter의 In [ ] 실행 횟수와는 다르다. 설명 셀을 먼저 읽고 바로 다음 코드를 보는 순서를 권한다. 코드의 한국어 주석은 이유와 경계를 설명한다.')
    T(['내용','셀 위치','핵심 함수/산출물'],[
      ['설정·파일 소개','4, 6','범위/오탐 예산, input_inventory.csv'],
      ['정답 연결·원본 추출','8, 10, 11','event_key, flatten_event, extract_dedale'],
      ['텍스트·날짜 분할','13~15','normalize_text, load_dedale_frame'],
      ['특징·인과적 문맥','18','structured_dict, causal_indices, prepare_features'],
      ['GRU와 학습','20','ContextDataset, LogGuardNet, train_neural'],
      ['임계값과 평가','22','threshold_for_fpr, metrics'],
      ['주 비교 실험','24, 25','run_dedale, dedale_metrics.csv'],
      ['그림·반복·새 텍스트','27, 28, 30','PR/ROC/제거 실험, complement JSON'],
      ['저장 모델·검증','32, 34, 35','LogGuardDetector, validate_implementation'],
      ['ACME 추가 실험','37, 38','run_acme, 공식 테스트 전체 배치 평가'],
      ['계보·최종 결론·PDF','40, 42','provenance.json, 실제 결과 기반 설명서']],[137,77,WIDTH-214])
    P('한 번에 코드를 모두 외울 필요는 없다. 먼저 데이터 단위와 정답 정의, 학습/평가 경계, 오탐률과 재현율을 설명할 수 있게 이해한다. 그다음 TF-IDF와 과거 문맥이 어떤 벡터로 연결되는지 따라가면 된다.')

    page('발표·질의응답을 위한 설명')
    for q,a in [
      ('왜 NLP인가?','실행 파일 이름이나 이벤트 ID가 같아도 명령 인수·옵션·경로 조합은 다르다. 그 차이를 텍스트 특징으로 표현하려는 목적이다.'),
      ('왜 수업의 TF-IDF를 쓰는가?','원리와 결과를 설명하기 쉽고 CPU에서 재현할 수 있다. 깊은 모델의 효과를 판단할 기준도 제공한다.'),
      ('왜 GRU인가?','과거 이벤트 순서와 시간 차이를 작고 재현 가능한 반복 신경망으로 요약하려는 선택이다. 최적이라는 주장은 하지 않는다.'),
      ('클래스 2는 왜 빼는가?','악성 행위 자체가 아닌 부수 이벤트가 포함된다. 정상이나 직접 공격으로 단정하면 평가 의미가 달라지므로 주 이진 정답에서 제외한다.'),
      ('오탐 1%면 충분한가?','연구 예시 예산이다. 운영 로그가 많으면 1%도 경보가 많으므로 더 낮은 예산과 경보 묶음 단위로 다시 평가해야 한다.'),
      ('성능이 높으면 미탐 탐지에 성공한 것인가?','기준 모델 누락을 더 찾았다는 대리 증거다. 실제 기존 제품 미탐 정답과 운영 자료가 있어야 제품 수준 주장을 할 수 있다.'),
      ('ACME 테스트 날짜가 앞서도 되는가?','제공 분할 실험은 가능하지만 미래 성능으로 말하면 안 된다. 이 설명서에서는 날짜 역전을 공개하고 분포 차이 실험으로 해석한다.')]:
        H(q); P(a)

    page('근거 자료와 출처')
    sources=[
      ('[D1] DEDALE 공식 다운로드·라벨링·이용 조건','https://dedale.inria.fr/download.html'),
      ('[D2] DEDALE 데이터 배포 DOI','https://doi.org/10.57745/Y5JLDG'),
      ('[A1] Lawrence Livermore National Laboratory Wintap 데이터 소개','https://gdo-wintap.llnl.gov/'),
      ('[A2] ACME4 Gold 공식 파일 배포','https://gdo168.llnl.gov/data/ACME4/gold/'),
      ('[A3] Wintap-PyUtil 라벨 설명','https://github.com/llnl/Wintap-PyUtil/blob/main/README-Labels.md'),
      ('[S1] scikit-learn TfidfVectorizer 정의','https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.TfidfVectorizer.html'),
      ('[S2] PyTorch GRU 정의','https://docs.pytorch.org/docs/stable/generated/torch.nn.GRU.html')]
    for label,url in sources:
        P(label,'sub')
        story.append(Paragraph(f'<a href="{html.escape(url,quote=True)}" color="#227b9c">{html.escape(url)}</a>',styles['small']))
    H('사용자가 제공한 수업·가이드')
    P('[C1] 카운트기반의단어표현_추가.pdf: 총 8쪽, DTM(1~2쪽), TF-IDF(3~8쪽). [C2] NLP.pdf: 총 198쪽, RNN(실제 PDF 11~14쪽), 토큰화(30~37쪽 등)·정규화 개념을 참고했다. 데이터 위치 확인에는 LogGuard_AI_Dataset_Download_Guide.pdf(1쪽)를 사용했다. 첨부 자료는 사용자 요청과 구분해 학습 참고자료로 읽었다.')
    P('실제 행 수·시각·정답 수·지표·연결률은 로컬 원본과 outputs의 계산 결과다. 외부 설명과 로컬 실측을 구분했다. 출처 확인 기준일은 2026-12-08(KST)다. DEDALE 이용·재배포 시 공식 페이지 링크와 데이터 인용을 포함한다.','small')

    pdf=DEST/'LogGuard_AI_설명서.pdf'
    doc=SimpleDocTemplate(str(pdf),pagesize=A4,leftMargin=42,rightMargin=42,topMargin=54,bottomMargin=54,
                          title='LogGuard AI - 프로젝트 구현·실험 설명서',author='LogGuard AI',
                          subject='Windows 로그 NLP 탐지: 데이터, 설계 근거, 실제 결과와 재현')
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    print('PDF created:',pdf)

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if (ROOT/'outputs'/'full'/'validation_checks.json').exists():
        from build_full_report import build_full_report
        build_full_report()
    else:
        build()
