"""Build the final Korean report from verified artifacts. No model training or scoring."""
from pathlib import Path
import json
from html import escape

import pandas as pd
from full_extract import ROOT

OUT = ROOT / 'outputs/final'
PDF = ROOT / 'output/pdf/LogGuard_AI_최종통합_요약본.pdf'


def read(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8'))


def charts():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    data = pd.read_csv(OUT / 'frozen_external_metrics.csv')
    labels = ['v1 consensus', 'v2 NLP + context', 'v2 without text']
    colors = ['#8c9da6', '#287b71', '#c69566']
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.1))
    for axis, field, title in zip(axes, ['recall', 'FPR', 'AP_raw_score'], ['Recall (%)', 'Actual FPR (%)', 'Average precision']):
        values = data[field].to_numpy() * (1 if field == 'AP_raw_score' else 100)
        axis.bar(range(3), values, color=colors, width=.6)
        axis.set_xticks(range(3), ['v1', 'v2 NLP', 'v2 no text'], fontsize=8)
        axis.set_title(title, fontsize=11)
        axis.set_ylim(0, max(values.max() * 1.28, .01))
        for i, value in enumerate(values):
            axis.text(i, value + max(values.max() * .03, .0001), f'{value:.2f}', ha='center', fontsize=8)
        axis.spines[['top', 'right']].set_visible(False)
    fig.suptitle('Frozen models on Cerberus Trace: 64,538 uniquely labelled events', fontsize=11)
    fig.tight_layout()
    fig.savefig(OUT / 'final_external_comparison.png', dpi=180)
    plt.close(fig)


def main():
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image, Flowable
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    for name, filename in [('KR', 'malgun.ttf'), ('KRB', 'malgunbd.ttf')]:
        pdfmetrics.registerFont(TTFont(name, str(Path('C:/Windows/Fonts') / filename)))
    styles = {
        'body': ParagraphStyle('body', fontName='KR', fontSize=10, leading=16, spaceAfter=11, wordWrap='CJK', textColor=colors.HexColor('#233d45')),
        'small': ParagraphStyle('small', fontName='KR', fontSize=8, leading=12, spaceAfter=7, wordWrap='CJK', textColor=colors.HexColor('#526970')),
        'heading': ParagraphStyle('heading', fontName='KRB', fontSize=20, leading=29, spaceAfter=20, wordWrap='CJK', textColor=colors.HexColor('#174f4d')),
        'sub': ParagraphStyle('sub', fontName='KRB', fontSize=12, leading=18, spaceBefore=7, spaceAfter=9, wordWrap='CJK'),
        'cover': ParagraphStyle('cover', fontName='KRB', fontSize=34, leading=46, spaceAfter=22, wordWrap='CJK', textColor=colors.HexColor('#174f4d'))}
    story = []
    def p(text, style='body'):
        return Paragraph(escape(str(text)).replace('\n', '<br/>'), styles[style])
    def paragraph(text, style='body'):
        story.append(p(text, style))
    def table(rows, widths=None):
        result = Table([[p(value, 'small') for value in row] for row in rows], colWidths=widths or [500 / len(rows[0])] * len(rows[0]), repeatRows=1)
        result.setStyle(TableStyle([('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e3efeb')),
            ('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LEFTPADDING', (0, 0), (-1, -1), 9),
            ('RIGHTPADDING', (0, 0), (-1, -1), 9), ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8), ('LINEBELOW', (0, 0), (-1, -1), .4, colors.HexColor('#d7e3df'))]))
        story.extend([result, Spacer(1, 13)])
    def page(number, title):
        if story:story.append(PageBreak())
        paragraph(f'{number:02d}  {title}', 'heading')
    def image(path, width=500):
        import pymupdf
        pix = pymupdf.Pixmap(str(path))
        story.append(Image(str(path), width=width, height=width * pix.height / pix.width))
        story.append(Spacer(1, 12))
    class Architecture(Flowable):
        def __init__(self):super().__init__();self.width=500;self.height=215
        def draw(self):
            c=self.canv
            boxes=[(0,150,'명령·스크립트·관측 필드','고정 512바이트 입력'),(175,150,'텍스트 인코더','임베딩·CNN·Transformer'),
                   (350,150,'이벤트 노드','범주 4개·수치 9개 결합'),(0,45,'과거 노드','최대 5개 → GRU'),
                   (175,45,'부모 노드','관측된 부모·결측 표시'),(350,45,'게이트 결합','현재 점수 + 문맥 잔차')]
            for x,y,title,body in boxes:
                c.setFillColor(colors.HexColor('#eaf3ee'));c.roundRect(x,y,150,58,7,fill=1,stroke=0)
                c.setFillColor(colors.HexColor('#174f4d'));c.setFont('KRB',9);c.drawCentredString(x+75,y+36,title)
                c.setFont('KR',8);c.drawCentredString(x+75,y+17,body)
            c.setStrokeColor(colors.HexColor('#6c9c91'))
            for x in [150,325]:c.line(x,179,x+25,179)
            c.line(425,150,425,103);c.line(325,74,350,74)
            c.line(75,45,75,20);c.line(75,20,425,20);c.line(425,20,425,45)
    summary = read('outputs/final/integration_summary.json')
    audit = read('outputs/final/team_audit.json')
    metrics = pd.read_csv(OUT / 'frozen_external_metrics.csv')
    functional = read('outputs/final/functional_examples.json')['examples']
    checks = read('outputs/final/regression_validation.json')
    browser = read('outputs/final/browser_validation.json')
    charts()

    paragraph('LogGuard AI', 'cover')
    paragraph('최종 통합 프로젝트 설명서', 'heading')
    paragraph('동결된 NLP 탐지 모델 · 프로세스 근거 검토 · UTC 5분 구간 요약')
    story.append(Spacer(1, 22))
    table([['이번에 완료한 범위', '확인된 상태'], ['세 구현 검토와 기능 통합', '사용자 v2 기반 + 서우상 문맥 설계 + 김형민 구간 요약'],
           ['새 학습·가중치 변경', '없음. 기존 모델·전처리·임계값 보존'], ['검증', f'Python {checks["total_python_tests"]}개 / 실제 브라우저 {len(browser["checks"])}개 통과'],
           ['실제 외부 성능', 'v2 탐지율 27.29% / 실제 FPR 4.24% 유지']], [170,330])
    paragraph('이번 완료는 연구·발표·재현 가능한 앱의 통합을 뜻한다. 모델의 탐지율을 새로 높였다는 주장이 아니며, 실전 보안 제품의 탐지 성능을 보장하지 않는다.')
    paragraph('작성일 2026-12-10 KST. 데이터 분할·구간화는 UTC. 기존 v1/v2 연구 결과와 팀원 원본은 보존했다.', 'small')

    page(2, '문제 정의와 최종 연구 질문')
    paragraph('Windows에서는 정상 관리 작업과 침해 활동이 같은 실행 도구를 사용할 수 있다. 이벤트 ID나 프로그램명만으로 판단하기 어려운 행동을 명령줄·스크립트·로그 텍스트와 과거 문맥으로 분석한다.')
    paragraph('연구 질문', 'sub')
    paragraph('Windows 로그의 텍스트 특징과 시간·프로세스 문맥을 결합하면, 구조화 필드 기반 탐지보다 같은 오탐 조건에서 더 많은 침해 행위를 찾을 수 있는가?')
    table([['구분', '최종 구현'], ['탐지', '고정 v2 텍스트·문맥 모델. v1 합의 모델 선택 가능'], ['검토', '실제 관측한 동일·부모·자식 프로세스의 과거 기록'], ['요약', '호스트·입력 출처별 UTC 5분 구간'], ['한계', '보정 예산과 실제 새 환경 FPR은 다르다. 상용 제품의 실제 미탐 표본을 입증한 실험은 아니다.']],[105,395])
    paragraph('로그 이벤트, 경보 이벤트, 반복 행동 사건, 5분 구간은 서로 다른 단위다. 이벤트 수를 독립적인 공격 횟수로 소개하지 않는다.')

    page(3, '세 구현을 확인한 근거와 채택 범위')
    table([['구현', '실제 확인', '이번 반영'], ['사용자 v2', '학습된 두 모델·입력 해시·실제 CPU 추론·앱', '메인 탐지·수집·저장·모델 전환 기반'],
           ['서우상', '노트북 28셀, 코드 12셀, 학습·평가 출력. 저장 가중치 미포함', '프로세스 식별자와 엄격한 과거 문맥을 경보 검토에 활용'],
           ['김형민', '699파일, Python 8개, 캐시 672개, 활성 추론용 모델', '호스트별 고정 UTC 5분 구간 요약']],[80,230,190])
    paragraph('팀원 코드의 개념·설계 장점을 새 검토 계층에 반영했다. 세 사람의 가중치를 하나로 합친 모델을 학습하거나, 서로 다른 성능표를 합쳐 새 성능을 만든 것은 아니다.')
    paragraph('두 ZIP의 CRC·파일별 SHA-256, Python/노트북 문법, 김형민 캐시 전체의 행 수와 저장 보고서 지표 85개를 점검했다. 모델 파일을 임의로 역직렬화하거나 팀원 학습 코드를 실행하지 않았다.')
    paragraph('서우상 노트북은 마지막 셀에 완료 출력과 커널 종료 기록이 함께 있다. 실제 저장 여부는 ZIP만으로 확정하지 않는다. 사용자가 추가 모델 없이 진행하기로 하여 설계만 참고했다.')

    page(4, '데이터·정답·학습 범위')
    table([['자료', '관측·역할', '주의점'], ['DEDALE', '원본 188,115,925줄 중 두 라벨 제공 호스트 14,640,624이벤트', '클래스 1 공격, 클래스 2 이진 평가 제외·문맥 허용'],
           ['RulePilot', '13시나리오, 26 EVTX. v2에서는 과거 관찰 개발 자료', 'v2의 새로운 블라인드 테스트로 부르지 않음'],
           ['Cerberus Trace', '81,568개 전수 점수화 / 정답과 유일 연결된 64,538개 평가', '제공 라벨 사용. 모호한 CSV 연결 6,479행 제외']],[100,240,160])
    paragraph('v2는 모델당 epoch별 약 9,207,906행으로 3회 학습된 가중치를 사용한다. 추가 학습을 실행하지 않았다. 행이 많다는 사실만으로 공격 유형의 다양성이 충분하다고 해석하지 않는다.')
    paragraph('Cerberus 평가의 악성 표시 이벤트는 16,547개, 정상 표시 이벤트는 47,991개다. 정답과 연결되지 않은 17,030개도 관측 문맥에는 남겼다. 제공 라벨을 독립적으로 다시 주석한 결과가 아니다.')

    page(5, '현재 NLP 모델의 정확한 구조')
    story.append(Architecture())
    paragraph('현재 ByteAttentionEncoder는 사전학습 없이 프로젝트 데이터로 학습한 경량 인코더다. UTF-8 바이트 임베딩 → CNN → Transformer로 명령·스크립트 표현을 만들고, 범주·수치와 과거 GRU·부모 노드를 결합한다.')
    table([['구성', '실제 설정'], ['텍스트', '명령 160 + 스크립트 224 + 기타 관측 128 = 512바이트'], ['Transformer', '은닉 96, 1층, attention head 4, feed-forward 192'], ['문맥', '같은 호스트의 과거 최대 5이벤트·10분, 관측 가능한 부모 정보'], ['비교군', '같은 구조에서 텍스트 표현을 제외한 no_text_context']],[100,400])
    paragraph('BERT·CodeBERT·Llama를 새로 적용하지 않았다. 긴 문자열은 앞·뒤를 선택하므로 중간 단서가 사라질 수 있다. 기존 DEDALE 캐시의 6,000자 원문 제한도 남는다.', 'small')

    page(6, '모델의 문맥과 검토용 문맥을 구분')
    table([['구분', '고정된 탐지 입력', '새로운 검토용 연결'], ['목적', '모델 점수 계산', '사용자가 경보 근거 확인'], ['범위', '학습 때 사용한 호스트의 과거 노드·부모', '같은 출처·호스트의 동일/부모/자식 식별자'], ['시각', '기존 추론기 유지', '현재보다 엄격히 이전 600초, 최대 10개'], ['식별자 없음', '기존 모델의 결측 처리', '이름만 같은 다른 프로세스를 연결하지 않음'], ['점수 반영', '있음', '없음']],[85,205,210])
    paragraph('서우상 코드의 프로세스별 과거 문맥 설계를 검토 계층에 반영했다. v2의 과거 5개 호스트 문맥을 다른 문맥으로 바꿔 넣지 않았다. 학습과 추론의 입력 계약을 보존하기 위한 선택이다.')
    paragraph('같은 시각·다른 출처·다른 호스트·관계없는 프로세스의 기록이 섞이지 않는지 시험했다. 연결된 기록은 악성이라는 판정이 아니라 관측된 식별자 관계다.')

    page(7, '5분 구간과 반복 행동 사건')
    paragraph('김형민 코드에서 사용한 호스트별 UTC 5분 구간 아이디어를 새 요약 화면에 반영했다. 계산은 floor(UTC 초 / 300) × 300이며 입력 출처와 호스트를 함께 구분한다.')
    table([['표시 단위', '묶는 기준', '보존 내용'], ['이벤트', '원본 고유 식별자', '원본·점수·임계값·경보·지연 여부'], ['반복 행동 사건', '같은 출처·호스트·프로세스·정규화 텍스트의 가까운 반복', '기존 확인 완료 상태·사건 개수'], ['UTC 5분 구간', '같은 출처·호스트·고정된 5분 경계', '모든 정상/경보 이벤트 수와 상세 기록']],[90,225,185])
    paragraph('경보 26개를 2개 구간에서 확인할 수 있어도 오탐 24개를 제거했다는 뜻은 아니다. 원래 경보는 모두 남고 사용자에게 보여주는 묶음의 단위만 달라진다.')
    paragraph('구간 상세는 처음 200개를 보여주며 초과 여부를 표시한다. 표시 한도로 원본을 삭제하거나 추가 성능 평가에서 제외하지 않는다.')

    page(8, '모델·개인 기록·버전 보존')
    paragraph('v2의 모델 두 개와 학습 시점의 v2_input.py, v2_model.py, v2_pipeline.py SHA-256을 대조했다. 모델·설정·임계값을 바꾸지 않고 v1 추론도 유지했다.')
    table([['경로', '역할'], ['outputs/v2/', '사용자가 완료한 학습·모델·고정 보정'], ['outputs/posttrain/', '기존 오탐 분석·Cerberus 평가 근거'], ['outputs/final/', '이번 통합 감사·기능 검사·동결 해시'], ['work/live/, work/live_v2/', '모델별 개인 원본·예측·사건·검토 인덱스'], ['tools/full_review.py', '새 프로세스 근거·5분 구간 요약 계층']],[190,310])
    paragraph('기존 DB에는 검토용 인덱스를 추가한다. 원본 예측 payload·경보·확인 완료 상태를 유지하는 마이그레이션을 시험했다. v1/v2를 전환해도 모델별 기록은 분리되고 다시 선택하면 복원된다.')

    page(9, '기존 DEDALE 테스트: 탐지·오탐 교환')
    table([['설정', '정탐 / 703', '오탐', '미탐', '정밀도'], ['v1 기본 합의', '703', '648', '0', '52.04%'], ['v2 텍스트·문맥', '601', '295', '102', '67.08%']],[150,90,80,80,100])
    paragraph('같은 기존 DEDALE 테스트 4,329,738행에서 v2는 오탐이 적지만 v1이 잡던 공격 표시 이벤트 일부를 놓친다. 보정 예산은 0.01%이며 모델의 학습 자료·구조가 다르다. 순수 NLP 효과로 모든 차이를 설명하지 않는다.')
    paragraph('문맥을 제거한 탐색적 점검에서는 오탐 219개가 내려갔지만 잡던 양성 12개도 잃고 3개를 회복했다. 이를 근거로 문맥을 무조건 끄거나 현재 임계값을 수정하지 않았다.')
    paragraph('모든 테스트 행에 low_support 표시가 있어, 이 표시만으로 오탐을 골라 제거할 수 없다. 행위군별 정상 보정 표본과 실제 입력 분포를 함께 검토해야 한다.')

    page(10, '같은 Cerberus 자료에서의 외부 비교')
    rows=[['모델','정탐','오탐','재현율','정밀도','실제 FPR']]
    names={'v1_consensus':'v1 합의','v2_nlp_context':'v2 텍스트','v2_no_text_context':'v2 텍스트 제외'}
    for row in metrics.to_dict('records'):
        rows.append([names[row['model']],f"{row['TP']:,}",f"{row['FP']:,}",f"{100*row['recall']:.2f}%",f"{100*row['precision']:.2f}%",f"{100*row['FPR']:.2f}%"])
    table(rows,[110,70,80,80,80,80])
    paragraph('세 모델 모두 같은 관측 81,568개를 점수화한 기존 결과이며, 유일하게 정답이 연결된 64,538개를 평가했다. 고정 보정 예산은 0.01%다. 외부 정답으로 앱 임계값을 다시 맞추지 않았다.')
    image(OUT/'final_external_comparison.png')
    paragraph('이번 통합 이후의 탐지 성능은 기존 값 그대로다. 검토 화면을 개선한 것을 외부 탐지율·FPR 개선으로 보고하지 않는다.', 'small')

    page(11, 'NLP 기여와 같은 오탐 조건의 해석')
    paragraph('현재 외부 자료에서 텍스트 모델 AP는 약 0.4834, 텍스트 제외 모델은 약 0.2424였다. 텍스트 표현이 도움이 된 비교 근거지만, 단일 실행·한 외부 자료에서 얻은 결과로 모든 환경의 우수성을 보장하지 않는다.')
    table([['비교', '해석'], ['같은 calibration 예산', '동일한 보정 목표를 사용. 실제 test FPR까지 같은 것은 아님'], ['같은 실제 FPR의 ROC', '테스트 정답을 본 사후 순위 진단. 운영 임계값으로 사용하지 않음'], ['실제 FPR 0.01% 진단', 'v1 최대 재현율 약 0.16%, v2 약 0.09%로 v1이 높은 경우도 있음'], ['개선 주장 범위', '같은 자료의 고정 정책에서 v2가 TP를 늘리고 FP를 줄인 결과. 새 자료 전체 보장 아님']],[160,340])
    paragraph('이번 Cerberus 결과도 이미 관찰한 개발·회귀 근거다. 다음 모델 개선 이후에는 다른 독립 정답 자료가 필요하다. 과거 RulePilot의 20.7%와 이번 27.29%를 직접적인 향상 수치로 비교하지 않는다.')

    page(12, '팀원 모델 결과: 조건이 다른 비교')
    table([['구현·조건', '탐지', '오탐', '평가 단위'], ['김형민 공통 필드 1차', '5/25', '0/8', 'RulePilot 33개 5분 구간'], ['김형민 현재 2단계', '6/25', '2/8', '같은 33개 구간, 저장 보고서'], ['김형민 참고 장비 적응', '22/25', '3/8', '라벨된 반대 장비 학습 + 전체 평가 배치 순위'], ['서우상 문맥 TF-IDF', '58/92', '51,320/233,502', 'RulePilot 이벤트, 제공 PDF의 기록']],[170,65,110,155])
    paragraph('김형민의 현재 2단계는 1차 미경보 구간에만 CNN·양방향 GRU를 적용한다. RulePilot에서 양성 1개와 배경 경보 2개를 추가했고 DEDALE에서는 추가 정탐 없이 오탐 24개가 늘었다. 이 OR 결합을 최종 탐지에 그대로 채택하지 않았다.')
    paragraph('서우상 ZIP에는 노트북만 있어 새 입력의 저장 모델 추론을 재현하지 않았다. 위 외부 수치는 제공 PDF의 보고값이다. 세 구현의 단위·자료·분할·학습 조건이 달라 직접 성능 순위를 매길 수 없다.')

    page(13, '재학습 없는 통합의 실제 검사')
    table([['검사', '현재 실행 결과'], ['새 통합 검사', '9개 통과: 식별자·시간·호스트·출처 경계, UTC 구간, 중복·지연, DB 이전, 모델 분리, 점수 일치'], ['기존 서비스·수집·고정 모델', '8개 통과'], ['모델 전환·저장 v2', '5개 통과'], ['실제 Edge 브라우저', f'{len(browser["checks"])}개 통과, JavaScript 오류 0, 모바일 가로 넘침 없음']],[160,340])
    table([['기능 확인 입력 163행', '경보 이벤트', '반복 사건', '경보 포함 5분 구간'], *[[row['model'],row['preserved_alert_events'],row['repeated_action_cases'],row['alert_five_minute_windows']] for row in functional]],[170,100,100,130])
    paragraph('163행은 무해한 합성 3행과 공개 기록을 재구성한 160행이다. 화면·저장·요약 기능 점검에만 사용한다. 독립 공격 평가, 실사용 FPR 또는 구간 수준의 탐지율 추정에 사용하지 않는다.')

    page(14, '화면: 호스트별 5분 구간 검토')
    image(ROOT/'work/final_browser/window-desktop.png')
    paragraph('격리된 테스트 DB의 실제 브라우저 화면이다. 경보 이벤트 수를 유지하면서 같은 호스트·입력 출처의 5분 구간을 요약한다. 구간을 선택하면 해당 구간의 저장 기록을 확인할 수 있다.')
    paragraph('검사에는 개인 PC 로그를 사용하지 않았고 실시간 수집을 시작하지 않았다.', 'small')

    page(15, '화면: 관련 프로세스의 과거 근거')
    image(ROOT/'work/final_browser/process-evidence.png')
    paragraph('합성 FINAL-TEST 기록에서 같은 프로세스와 부모 프로세스를 연결한 화면이다. 같은 실행 파일명만 가진 무관한 프로세스는 연결하지 않는다. 모델이 사용한 문맥 개수와 검토용 근거를 별도로 표시한다.')
    paragraph('명령줄·스크립트·프로세스/부모 식별자의 관측 여부를 표시한다. 필드 결측은 이벤트 종류에 따라 정상일 수 있으며 자동으로 악성을 뜻하지 않는다.', 'small')

    page(16, '설치·사용·전달')
    paragraph('최종 실행 묶음 LogGuard_AI_final_team_app.zip을 새 폴더에 풀고 Windows 64비트·Python 3.12 환경에서 설치한다. 원본 27GB 데이터나 학습 캐시는 앱 추론에 필요하지 않다.')
    table([['순서', '명령·동작'], ['1. 환경 설치', 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\setup.ps1'], ['2. 앱 실행', 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\start.ps1'], ['3. 접속', 'http://127.0.0.1:8765'], ['4. 확인', '샘플 분석 → 전체 이벤트 → 관련 프로세스 → 5분 구간'], ['5. 연구', '연구 결과에서 고정 외부 지표와 최종 PDF 확인']],[110,390])
    paragraph('Python Launcher가 있으면 py -3.12 -c "import sys; print(sys.executable)"로 경로를 확인해 setup.ps1 -Python에 전달한다. 기본 CPU 실행을 지원하며 다른 PC의 가상 환경은 복사하지 않는다.')
    paragraph('실시간 수집은 사용자가 화면에서 시작한다. 채널이 없거나 권한이 부족하면 수집 상태에 표시한다. 감사 정책 변경·Sysmon 설치·원본 명령 실행·차단은 수행하지 않는다.')

    page(17, '완료 범위와 남은 성능 한계')
    table([['완료', '남은 과제'], ['고정 모델·전처리·임계값과 원본 보존', '외부 탐지율 27.29%, 실제 FPR 4.24% 개선은 별도 모델 연구 필요'], ['세 구현의 장점과 조건 감사', '서우상 저장 가중치 미제공으로 세 모델의 공통 추론 순위 미확정'], ['프로세스 근거·5분 구간·앱 통합', '검토 묶음 감소와 실제 오탐 감소를 구분'], ['검증·문서·실행 묶음', '새 독립 환경·공격 단위·실제 운영 경보량 검증 필요']],[240,260])
    paragraph('모델을 더 강한 사전학습 인코더로 교체하거나, 학습 입력의 프로세스 문맥을 바꾸려면 별도 학습·보정·검증이 필요하다. 이번 요청은 추가 학습 없이 마무리하는 범위이므로 해당 변경은 수행하지 않았다.')
    paragraph('정상 보정 표본이 적은 행위군, 긴 스크립트의 절단, 데이터 수집 환경 차이, 제공 라벨의 불확실성은 남는다. 최종 앱은 연구용 보완 탐지·검토 도구이며 침해 여부의 확정 진단을 대신하지 않는다.')

    page(18, '재현 근거·출처·팀 기여')
    paragraph('기여 표기는 제공된 산출물의 설계·구현을 기준으로 한다. 서우상과 김형민의 원본 코드·보고서를 보존하고, 사용자가 학습한 v2를 메인으로 유지했다.')
    for text in ['최신 통합: outputs/final/integration_summary.json',
        '팀 ZIP 감사: outputs/final/team_audit.json',
        '모델 동결: outputs/final/frozen_artifacts.json',
        '기능 검사: implementation_checks.json, regression_validation.json, browser_validation.json',
        '고정 외부 성능: outputs/final/frozen_external_metrics.csv',
        '원래 외부 조건: outputs/posttrain/external_protocol.json',
        'DEDALE: https://dedale.inria.fr/download.html',
        'RulePilot: https://sites.google.com/view/rulepilot/dataset',
        'Cerberus Trace: https://github.com/bazz-066/cerberus-trace',
        'Cerberus 고정 커밋: 69933c61491fa966068c44c11172889898fbe789']:
        paragraph(text, 'small')
    paragraph('보존한 v2 가중치 SHA-256', 'sub')
    for name,value in read('outputs/v2/training_complete.json')['models'].items():
        paragraph(name + '\n' + value, 'small')
    paragraph('PDF의 기능 검증은 이 통합본에서 수행했다. 외부 탐지 지표는 원래 고정 모델 평가의 보존 결과이며 이번에 새로운 외부 실험을 수행한 것으로 표시하지 않는다.')

    PDF.parent.mkdir(parents=True, exist_ok=True)
    def decorate(canvas, doc):
        canvas.setStrokeColor(colors.HexColor('#276b62'));canvas.line(46,800,549,800)
        canvas.setFillColor(colors.HexColor('#60726a'));canvas.setFont('KR',8)
        canvas.drawString(46,812,'LogGuard AI | 최종 통합 프로젝트 · 추가 학습 없음')
        canvas.drawString(46,28,'2026-12-10 KST | 고정 탐지 · 프로세스 검토 · UTC 5분 구간')
        canvas.drawRightString(549,28,str(doc.page))
    document = SimpleDocTemplate(str(PDF), pagesize=(595,842), leftMargin=46, rightMargin=49,
        topMargin=60, bottomMargin=48, title='LogGuard AI 최종 통합 프로젝트 설명서', author='LogGuard AI Team')
    document.build(story,onFirstPage=decorate,onLaterPages=decorate)
    print(PDF, flush=True)


if __name__ == '__main__':
    main()
