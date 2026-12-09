"""실제 후속 검증 결과를 한국어 PDF·표·그림으로 설명한다. 모델 학습을 호출하지 않는다."""
from pathlib import Path
import collections,hashlib,json,sys
from html import escape
import numpy as np
import pandas as pd
from sklearn.metrics import roc_curve
from full_extract import ROOT

OUT=ROOT/'outputs/posttrain';SOURCE=ROOT/'work/posttrain_sources'


def read(name):return json.loads((OUT/name).read_text(encoding='utf-8'))


def augment_audit():
    """문맥 제거는 원인 확인용 반사실 점검이며 앱 정책에 적용하지 않는다."""
    from v2_pipeline import V2Store
    from v2_predict import V2Detector
    from posttrain_fp_audit import forward
    saved=np.load(SOURCE/'dedale_v2_test_scores.npz');ix=saved['indices'];full=saved['scores']
    detector=V2Detector()
    with V2Store() as store:
        mask=store.a['label'][ix]==1;positives=ix[mask];values=[]
        for start in range(0,len(positives),128):
            arrays=list(store.batch(positives[start:start+128],detector.cfg));arrays[3]=arrays[3].copy()
            arrays[3][:,1:]=-1;arrays[4]=np.zeros_like(arrays[4]);values.append(forward(detector.model,arrays))
        current=np.concatenate(values)
        thresholds=np.array([detector.thresholds[str(int(f))]['0.0001']['threshold'] for f in store.a['family'][positives]])
        full_alert=full[mask]>=thresholds;isolated=current>=thresholds
        audit=read('false_positive_summary.json')
        audit.update(positive_counterfactual_rows=len(positives),current_only_positive_detections=int(isolated.sum()),
                     current_only_lost_positive_detections=int(np.sum(full_alert&~isolated)),
                     current_only_recovered_positive_detections=int(np.sum(~full_alert&isolated)),
                     low_support_flag_is_also_set_for_all_test_rows=bool(all(detector.thresholds[str(int(f))]['0.0001']['low_support'] for f in np.unique(store.a['family'][ix]))))
        (OUT/'false_positive_summary.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2),encoding='utf-8')


def external_tables():
    labels=json.loads((SOURCE/'labels.json').read_text());observations={}
    with (SOURCE/'events.jsonl').open(encoding='utf-8') as stream:
        for line in stream:
            event=json.loads(line)
            from full_extract import event_key
            uid=event_key(event)
            if uid in labels:observations[uid]={'host':event['host']['name'],'event_code':event['winlog']['event_id']}
    host_rows=[];roc_rows=[]
    for name in ['v1_consensus','v2_nlp_context','v2_no_text_context']:
        frame=pd.read_parquet(SOURCE/(name+'_predictions.parquet'));frame=frame[frame.uid.isin(labels)].copy()
        frame['label']=frame.uid.map(labels);frame['host']=frame.uid.map(lambda uid:observations[uid]['host'])
        frame['alert']=frame.risk_score>=frame['threshold_0.0001']
        for host,group in frame.groupby('host'):
            y=group.label.to_numpy(dtype=bool);pred=group.alert.to_numpy()
            tp=int(np.sum(y&pred));fp=int(np.sum(~y&pred));p=int(y.sum());n=len(y)-p
            host_rows.append({'model':name,'host':host,'positive':p,'negative':n,'TP':tp,'FP':fp,
                              'recall':tp/p if p else None,'FPR':fp/n if n else None})
        y=frame.label.to_numpy();margin=frame.risk_score.to_numpy()-frame['threshold_0.0001'].to_numpy()
        fpr,tpr,_=roc_curve(y,margin)
        for target in [.0001,.001,.01]:
            keep=fpr<=target
            roc_rows.append({'model':name,'target_actual_FPR':target,'max_retrospective_recall':float(tpr[keep].max()),
                             'retrospective_only':True,'applied_to_app':False,
                             'meaning':'Test-label ROC ranking diagnostic; not a calibration or operational threshold.'})
    pd.DataFrame(host_rows).to_csv(OUT/'external_by_host.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame(roc_rows).to_csv(OUT/'external_retrospective_roc.csv',index=False,encoding='utf-8-sig')


def figures():
    import matplotlib
    matplotlib.use('Agg')
    from matplotlib import pyplot as plt,font_manager
    font_manager.fontManager.addfont(r'C:\Windows\Fonts\malgun.ttf');plt.rcParams['font.family']='Malgun Gothic'
    plt.rcParams['axes.unicode_minus']=False
    metrics=pd.read_csv(OUT/'external_metrics.csv');df=metrics[metrics.budget==.0001]
    names=['기존 v1','v2 텍스트·문맥','v2 텍스트 제외'];colors=['#879e98','#216a62','#bdc5c1']
    fig,axes=plt.subplots(1,2,figsize=(10.8,3.4),layout='constrained')
    for ax,values,title in [(axes[0],100*df.recall.to_numpy(),'미학습 외부 자료: 탐지율 (%)'),(axes[1],df.FP.to_numpy(),'같은 평가 구간: 오탐 수')]:
        bars=ax.bar(names,values,color=colors,width=.56)
        for bar,value in zip(bars,values):ax.annotate(f'{value:,.2f}' if ax is axes[0] else f'{value:,.0f}',(bar.get_x()+bar.get_width()/2,bar.get_height()),xytext=(0,5),textcoords='offset points',ha='center',fontsize=10)
        ax.set_title(title,fontsize=12,pad=18);ax.spines[['top','right']].set_visible(False);ax.set_ylim(0,max(values)*1.22+1)
    fig.savefig(OUT/'external_comparison.png',dpi=170);plt.close(fig)


def build_pdf():
    from reportlab.pdfgen import canvas
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak,Image,KeepTogether
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.lib.enums import TA_LEFT
    pdfmetrics.registerFont(TTFont('Korean',r'C:\Windows\Fonts\malgun.ttf'))
    pdfmetrics.registerFont(TTFont('KoreanBold',r'C:\Windows\Fonts\malgunbd.ttf'))
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name='KR',fontName='Korean',fontSize=10,leading=16,textColor=colors.HexColor('#243d3b'),spaceAfter=10,wordWrap='CJK'))
    styles.add(ParagraphStyle(name='KRTitle',parent=styles['KR'],fontName='KoreanBold',fontSize=25,leading=35,spaceAfter=20))
    styles.add(ParagraphStyle(name='KRHeading',parent=styles['KR'],fontName='KoreanBold',fontSize=16,leading=24,spaceBefore=10,spaceAfter=16))
    styles.add(ParagraphStyle(name='SmallKR',parent=styles['KR'],fontSize=8,leading=12,spaceAfter=6))
    story=[]
    def P(text,style='KR'):return Paragraph(escape(str(text)).replace('\n','<br/>'),styles[style])
    def para(text):story.append(P(text))
    def title(number,text):story.append(P(f'{number:02d}  {text}','KRHeading'))
    def table(rows,widths=None):
        cells=[[P(value,'SmallKR') for value in row] for row in rows]
        obj=Table(cells,colWidths=widths or [500/len(rows[0])]*len(rows[0]),repeatRows=1,hAlign='LEFT')
        obj.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e3efeb')),('VALIGN',(0,0),(-1,-1),'TOP'),
                                 ('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,0),(-1,-1),.4,colors.HexColor('#dce5e0'))]))
        story.extend([obj,Spacer(1,14)])
    def page():story.append(PageBreak())
    data=read('external_data_audit.json');summary=read('external_summary.json');fp=read('false_positive_summary.json');diag=read('diagnostics.json')
    metrics=pd.read_csv(OUT/'external_metrics.csv');default=metrics[metrics.budget==.0001].set_index('model')
    v1=default.loc['v1_consensus'];v2=default.loc['v2_nlp_context']
    names={'v1_consensus':'기존 v1 합의','v2_nlp_context':'v2 텍스트·문맥','v2_no_text_context':'v2 텍스트 제외'}
    story.extend([P('LogGuard AI','KRTitle'),P('v2 오탐 분석 · 미학습 외부 평가\n앱 연결 결과 설명서','KRTitle')])
    para('사용자가 학습을 완료한 v2 가중치를 그대로 보존하고, 학습 이후에 필요한 분석·외부 검증·앱 연결을 수행했다. 이번 작업에서는 optimizer, backward, 모델 재학습을 실행하지 않았다.')
    table([['확인 항목','실제 결과'],['DEDALE 기존 테스트','악성 703개 중 601개 탐지, 오탐 295개'],['새 외부 자료','Cerberus Trace의 EVTX 81,568개 전체 추론'],['외부 평가 범위','제공 정답과 유일하게 연결된 64,538개'],['외부 기본 비교','v1 탐지율 7.78% → v2 27.29%; 오탐 7,285 → 2,034'],['앱 연결','기본 v2, v1 선택 가능; 모델별 기록 분리']], [125,375])
    para('외부 성능이 개선된 한 자료를 확인했지만 v2의 실제 외부 오탐률은 4.24%이고 악성 표시 이벤트의 약 72.7%는 놓쳤다. 완전한 탐지, 실제 보안 제품의 미탐 발견, 새로운 조직이나 제로데이 대응을 입증한 결과가 아니다.')
    para('이전 RulePilot에서의 19/92(20.7%)와 이번 외부 결과를 직접 비교하면 안 된다. 아래 수치는 같은 새 외부 자료에 두 모델을 함께 적용한 비교다.')
    page();title(2,'데이터 소개와 선택 이유')
    table([['자료','역할과 주의점'],['DEDALE','Windows 원본의 라벨 제공 CLIENT1·CLIENT2 14,640,624행. v2 학습·보정·기존 테스트. 이 자료의 좋은 결과를 새 환경 성능으로 해석하지 않는다.'],['RulePilot','기존에 관찰했고 v2 학습·선택·보정에 사용한 개발 자료. 새로운 외부 최종 시험으로 재사용하지 않는다.'],['Cerberus Trace','이번 학습 이후 처음 평가한 별도 공개 Windows Sysmon 자료. CSV에 제공 라벨 0/1이 있어 비교를 재현할 수 있고 원본 EVTX를 함께 제공한다.']], [110,390])
    para(f"CSV는 {data['csv_rows']:,}행이며 악성 표시 17,215행, 정상 표시 53,802행이다. 원본 EVTX 3개에는 고유 관측 {data['unique_observed_events']:,}개가 있다. CSV에는 CommandLine이 없어 실제 명령과 부모 관계를 제공하는 원본 EVTX를 연결했다.")
    para('호스트·EventID·UtcTime·프로세스 GUID로 후보를 찾고, Image·TargetFilename·TargetObject 등 공통 관측 필드로 구분했다. 라벨 값이나 PE 검사 결과를 연결 단서 또는 모델 입력으로 사용하지 않았다.')
    table([['연결 결과','개수','처리'],['유일한 연결','64,538','평가: 악성 16,547 / 정상 47,991'],['모호한 CSV 연결','6,479','성능 계산에서 제외, 임의 정답 부여 없음'],['평가 정답 없는 관측','17,030','관측 문맥으로만 사용']], [180,80,240])
    para('모든 원본 관측은 점수화했다. 정답 연결이 모호한 행을 제외한 것은 성능에 따른 표집이 아니다. 제외 비율과 클래스 구성이 바뀌므로 선택 편향 가능성을 함께 남긴다. 제공 라벨은 독립적으로 다시 주석하지 않았고, 프로세스 연관 악성 표시를 독립 공격 횟수로 세지 않는다.')
    page();title(3,'실험 조건을 고정한 이유')
    para('외부 점수를 보기 전에 모델 SHA-256, 전체 데이터 범위, 정답 연결 원칙, 보정 예산, 앱 권장 선택 규칙을 outputs/posttrain/external_protocol.json에 고정했다. 새 자료에서 잘 나온 일부 시나리오만 고르지 않았다.')
    table([['조건','고정 내용'],['비교 모델','기존 v1 합의, v2 텍스트·문맥, 같은 v2의 텍스트 제외 모델'],['보정 예산','1%, 0.1%, 0.01%; 기본 0.01%'],['임계값','각 모델이 기존 calibration 배경에서 정한 값을 그대로 사용'],['입력','원본 EVTX 관측; label, RuleName, node_id, PE 검사 플래그 제외'],['문맥','같은 호스트의 엄격히 이전 이벤트와 부모 정보. 시간순 전체 처리'],['앱 권장 규칙','기본 예산에서 v2 TP가 v1 이상이고 FP가 v1 이하이며 한 항목은 개선되면 v2 권장']], [110,390])
    para('같은 보정 예산은 실제 외부 오탐률이 같다는 뜻이 아니다. 두 모델의 실제 FP/FPR을 반드시 함께 비교한다. 서로 다른 구조·학습 자료의 v1/v2 차이를 NLP만의 순수 효과로 해석할 수 없다.')
    para('지표의 뜻: TP는 잡은 악성, FP는 정상 표시 자료에 낸 경보, FN은 놓친 악성이다. 탐지율=TP/(TP+FN), 정밀도=TP/(TP+FP), FPR=FP/정상 표시 수다. 정상 비율이 높으면 전부 정상이라고 해도 정확도가 높아지므로 정확도 하나로 성능을 판단하지 않는다.')
    para('추가로 같은 실제 FPR에서 ROC 순위 성능을 계산했다. 이는 외부 정답으로 사후 계산한 진단이며 앱 임계값에 반영하지 않았다. external_retrospective_roc.csv에는 적용 불가 표시를 넣었다.')
    para('배치·프로세스별 문맥을 유지해 모든 관측을 처리했다. 정답이 없는 관측도 이전 문맥으로 사용하되 정상이라고 부르지 않았다. 각 버전은 같은 입력 순서를 사용하고 별도 상태를 유지했다.')
    para('추론에서 명령 문자열은 텍스트로만 처리한다. PowerShell·악성 실행 파일·기록 속 명령을 실행하지 않았다. 공개 로그를 읽는 것과 공격 재현을 구분한다.')
    page();title(4,'오탐 원인 분석과 근거')
    para('v2의 기존 DEDALE 테스트 4,329,738개를 저장 가중치로 다시 추론해 학습 종료 CSV의 TP 601, FP 295, FN 102를 재현했다. 일부 오류 사례만 보고 전체 원인을 단정하지 않도록 모든 오탐과 미탐을 추적했다.')
    para('v2는 텍스트 512바이트를 임베딩·CNN·attention으로 표현하고 과거 이벤트 GRU·부모 문맥을 더한다. 최종 점수는 현재 이벤트 점수 + 문맥 게이트 × 문맥 잔차다. 새 문자열을 표현할 수 있어도 정상 반복 행동을 공격 문맥으로 오인할 수 있어 두 분기의 영향을 분리했다.')
    top=list(fp['top_false_positive_processes'].items())[:6]
    table([['오탐 프로세스','건수']]+[[name or '(프로세스 정보 없음)',str(count)] for name,count in top],[360,140])
    para(f"오탐 295개 모두 과거 문맥이 있었다. 같은 가중치·임계값에서 과거·부모 참조만 제거하는 반사실 점검에서는 오탐 {fp['false_positives_cleared_in_current_only_counterfactual']}개가 경보 아래로 내려갔다. 그러나 이는 사후 진단이며 재보정한 운영 정책이 아니다.")
    para(f"악성 표시 703개도 같은 방식으로 점검했다. 문맥을 제거하면 {fp['current_only_positive_detections']}개를 탐지하고, 원래 잡던 {fp['current_only_lost_positive_detections']}개를 잃으며 {fp['current_only_recovered_positive_detections']}개를 새로 잡았다. 따라서 문맥을 무조건 끄는 해결책은 적용하지 않았다.")
    para('엄격한 0.01% 예산에서 모든 테스트 행에 저표본 경고가 켜졌다. 오탐만의 특징이 아니므로 이를 오탐 원인의 통계적 증거로 사용하지 않는다. 특히 프로세스 생성 행위군의 한 보정 출처는 배경 425개여서 허용 오탐 수가 0이고, 새로운 환경의 극단 꼬리 분포를 보장할 근거가 부족하다.')
    para('무해한 메모장 시연 3개를 연속 처리하면 2개에 경보가 났고 각각 새 문맥에서 처리하면 0개였다. 이는 문맥 영향의 작은 통제 점검이며 2/3을 실제 PC의 오탐률로 해석하면 안 된다.')
    page();title(5,'외부 평가 결과와 해석')
    story.append(Image(str(OUT/'external_comparison.png'),width=500,height=157));story.append(Spacer(1,12))
    table([['모델','TP / 16,547','FP / 47,991','탐지율','실제 FPR']]+
          [[names[name],f"{int(default.loc[name].TP):,}",f"{int(default.loc[name].FP):,}",f"{100*default.loc[name].recall:.2f}%",f"{100*default.loc[name].FPR:.2f}%"] for name in names],[140,95,95,85,85])
    para(f"기본 보정 예산 0.01%에서 v2는 v1보다 악성 표시 이벤트 {summary['extra_positive_events_vs_v1']:,}개를 추가로 잡고, v1만 잡던 {summary['lost_positive_events_vs_v1']:,}개를 놓쳤다. 순증은 3,228개다. 오탐은 {(1-v2.FP/v1.FP)*100:.2f}% 줄었지만 2,034개가 남았다. 정밀도는 {100*v1.precision:.2f}%에서 {100*v2.precision:.2f}%로 바뀌었다.")
    para('v2 텍스트 제외 모델은 이 기본 조건에서 TP 0, FP 7이었다. 텍스트 모델은 더 많이 탐지하지만 오탐도 늘었다. 이 차이만으로 동일 실제 오탐에서 NLP가 우수하다고 결론내리지 않는다.')
    roc=pd.read_csv(OUT/'external_retrospective_roc.csv');selected=roc[roc.target_actual_FPR==.0001]
    table([['사후 ROC 진단: 실제 FPR 0.01% 이하','최대 재현율']]+[[names[row.model],f'{100*row.max_retrospective_recall:.2f}%'] for row in selected.itertuples()],[360,140])
    para('위 ROC 표는 평가 정답을 사용한 사후 순위 비교다. 실제 앱은 이 표의 최적 임계값을 사용하지 않고 원래 저장된 보정 임계값을 유지한다. 외부 자료는 2022년 수집 기록으로, 미래 시점 일반화를 입증하지 않는다.')
    page();title(6,'앱 연결과 확인 방법')
    para('미리 정한 TP/FP 비교 규칙을 만족해 앱의 기본 연결을 v2로 선택했다. 학습 가중치·입력 계약·경보 임계값은 변경하지 않았다. 분석 모델 선택에서 기존 v1로 바꿀 수 있고, 분석 중·수집 중에는 전환을 막아 처리 도중 버전이 섞이지 않게 했다.')
    screenshot=ROOT/'work/posttrain_browser/monitor-desktop.png'
    if screenshot.exists():story.append(Image(str(screenshot),width=500,height=382));story.append(Spacer(1,10))
    para('프로젝트 폴더에서 powershell -NoProfile -ExecutionPolicy Bypass -File .\\start.ps1 실행 후 http://127.0.0.1:8765에 접속한다. 샘플 분석으로 저장 모델 동작을 확인하고 연구 결과에서 실제 외부 수치를 확인한다.')
    para('v1과 v2는 별도 로컬 분석 기록을 보관한다. v1은 work/live, v2는 work/live_v2를 사용한다. 모델 전환 후에도 해당 버전의 원본·사건·확인 상태가 유지된다. 입력 세부 화면은 사용 모델과 보정 근거 부족 여부를 표시한다.')
    para('새로 학습한 가중치가 검증한 모델 해시와 다르면 앱 연결을 거부한다. 모델 파일을 교체했을 때는 해당 버전의 검증 결과도 함께 확인해야 한다.')
    page();title(7,'검증·재현·보존')
    tests=read('application_tests.json');browser=read('browser_validation.json')
    table([['검증','결과'],['학습/저장 추론 일치','두 v2 모델 각각 테스트 첫 128행 최대 오차 0'],['호출 경계 일치','19행 단위 호출과 일괄 호출의 최대 오차 약 0.000002'],['서비스·수집·HTTP·모델 전환',f"{tests['tests']}개 검사 통과, 실패 {tests['failures']} / 오류 {tests['errors']}"],['실제 브라우저',f"{len(browser['checks'])}개 검사 통과, JavaScript 오류 0"],['학습 보존','완료 모델의 SHA-256을 작업 전후 대조. 새 optimizer/backward 없음']], [200,300])
    para('새 코드는 tools/posttrain_diagnose.py, posttrain_fp_audit.py, posttrain_prepare_external.py, posttrain_external.py, app_models.py에 있다. 평가 원자료는 work/posttrain_sources, 읽을 수 있는 작은 결과는 outputs/posttrain에 분리했다.')
    para('메인 LogGuard_AI.ipynb에는 기존 실행 결과를 보존하고 후속 검증 섹션을 추가했다. 새 섹션만 읽기·표시 실행했다. 이 PC의 과거 v1 특징 캐시가 완료 상태가 아니므로 노트북 전체를 무심코 다시 실행해 v1을 재학습하지 않는다.')
    para('dist/LogGuard_AI_v2_validated_app.zip은 코드·v1/v2 추론 모델·평가 결과·설명서를 담는 실행 묶음이다. 개인 로그, 데이터 원본, 가상 환경, 학습 캐시와 optimizer 체크포인트는 포함하지 않는다. app_bundle_manifest.json의 SHA-256으로 파일을 대조한다.')
    para('실시간 수집은 화면에서 사용자가 시작한다. 이 작업의 검증은 공개·시연 기록으로 수행했고 개인 실시간 로그를 수집하거나 외부로 보내지 않았다. 앱은 로그의 명령을 실행하거나 파일을 차단하지 않는다.')
    page();title(8,'남은 한계와 다음 학습의 조건')
    para('독립 외부 자료 하나에서 v1 대비 탐지와 오탐의 개선은 확인했다. 그러나 v2의 탐지율 27.29%, 실제 FPR 4.24%는 실사용 보안을 보장할 수준이라는 근거가 아니다. 정상 사례의 분포가 달라지면 오탐이 더 늘 수 있다.')
    para('제공 CSV의 라벨 생성 과정은 저장소 설명만으로 충분히 문서화되지 않았다. 원본과 유일하게 연결되는 부분만 사용했고 모호한 6,479행을 제외했다. 이벤트는 프로세스별로 상관되어 있으므로 수만 개 행을 독립적인 공격 표본 수로 소개하지 않는다.')
    para('이번 자료와 결과를 관찰했으므로 다음 모델 개발에서 Cerberus Trace도 개발·회귀 자료가 된다. 새 모델의 최종 성능 주장을 위해서는 다시 다른 독립 정답 자료를 확보해야 한다. 테스트 점수에 맞춰 현재 임계값을 반복 조정하지 않는다.')
    para('추가 학습을 원한다면 정상 작업의 반복·부모 문맥을 다양하게 확보하고, 문맥 유무별 성능·행위군별 보정 표본 수를 먼저 점검해야 한다. 가중치를 바꾸는 학습은 사용자가 직접 실행한다. 이 문서의 성능은 현재 저장 가중치에 한정된다.')
    story.append(P('자료 출처와 근거 파일','KRHeading'))
    for text in ['Cerberus Trace 원제공처: https://github.com/bazz-066/cerberus-trace',
                 '고정 커밋: 69933c61491fa966068c44c11172889898fbe789',
                 'CSV SHA-256: f63d2725db0d3b2fd6d7bb78b73542c4fe1a8eacd08537471bf33bca6d0463d3',
                 '원본 로그 ZIP SHA-256: 4d510dcfe661ea25bc7517fbca0f346f286162f17215f7fb1c8361ffcc13be24',
                 '성능표: outputs/posttrain/external_metrics.csv',
                 '오류 사례: outputs/posttrain/dedale_error_cases.csv',
                 '모델·외부 조건: outputs/posttrain/external_protocol.json',
                 '검증: application_tests.json, browser_validation.json, diagnostics.json']:
        story.append(P(text,'SmallKR'))
    destination=ROOT/'output/pdf/LogGuard_AI_v2_검증_앱연결.pdf';destination.parent.mkdir(parents=True,exist_ok=True)
    def decorate(c,doc):
        c.setStrokeColor(colors.HexColor('#276b62'));c.line(46,800,549,800)
        c.setFont('Korean',8);c.setFillColor(colors.HexColor('#60726a'));c.drawString(46,811,'LogGuard AI | 사용자 학습 이후 검증 기록')
        c.drawString(46,27,'2026-12-09 KST | 공개 로그 · 고정 모델 · 재학습 없음');c.drawRightString(549,27,str(doc.page))
    doc=SimpleDocTemplate(str(destination),pagesize=(595,842),leftMargin=46,rightMargin=49,topMargin=58,bottomMargin=48)
    doc.build(story,onFirstPage=decorate,onLaterPages=decorate)
    print(destination,flush=True)


def main():
    augment_audit();external_tables();figures();build_pdf()


if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8');main()
