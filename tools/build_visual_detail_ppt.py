"""Visual explanation of saved data and frozen v2; no training or bulk processing."""
from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'work/ppt_overview/vendor'))
import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_CHART_TYPE, XL_MARKER_STYLE
from pptx.enum.shapes import MSO_AUTO_SHAPE_TYPE as S
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Pt
import build_overview_ppt as ui
from v2_input import canonical_event, clean, byte_tokens, window

OUT=ROOT/'output/ppt';WORK=ROOT/'work/ppt_visual';ASSETS=OUT/'visual_assets'
BG='F7F9FA';INK='142C38';TEAL='167D8D';BLUE='5678AE';AMBER='BE8738';GRAY='738591';PALE='DDE8EC'
FONT='Pretendard'


def J(path):return json.loads((ROOT/path).read_text(encoding='utf-8-sig'))
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def T(sl,x,y,w,h,value,size=27,color=INK,bold=False,align=ui.PP_ALIGN.LEFT):
    return ui.text(sl,x,y,w,h,value,size,color,bold,align,font=FONT)
def L(sl,x1,y1,x2,y2,color=PALE,width=2,arrow=False,dash=False):return ui.line(sl,x1,y1,x2,y2,color,width,arrow,dash)
def R(sl,x,y,w,h,color):return ui.shape(sl,x,y,w,h,color)
def dot(sl,x,y,r=8,color=TEAL):return ui.shape(sl,x-r,y-r,r*2,r*2,color,kind=S.OVAL)
def circle(sl,x,y,d,label,color=TEAL,fill=None,size=30):
    ui.shape(sl,x,y,d,d,fill,color,kind=S.OVAL,line_width=2)
    T(sl,x+4,y+d/2-size*.64,d-8,size*1.5,label,size,color,True,ui.PP_ALIGN.CENTER)
def pic(sl,name,x,y,w):return sl.shapes.add_picture(str(ASSETS/name),ui.U(x),ui.U(y),width=ui.U(w))
def caption(sl,value,x=100,y=777,w=1400,color=GRAY,size=21):T(sl,x,y,w,42,value,size,color)
def put_notes(sl,value):
    notes=sl.notes_slide
    if notes.notes_text_frame is None:
        sp=OxmlElement('p:sp');nv=OxmlElement('p:nvSpPr')
        cnv=OxmlElement('p:cNvPr');cnv.set('id','999');cnv.set('name','Presentation Notes');nv.append(cnv)
        nv.append(OxmlElement('p:cNvSpPr'));np=OxmlElement('p:nvPr');ph=OxmlElement('p:ph');ph.set('type','body');ph.set('idx','1');np.append(ph);nv.append(np);sp.append(nv)
        sp.append(OxmlElement('p:spPr'));tx=OxmlElement('p:txBody');tx.append(OxmlElement('a:bodyPr'));tx.append(OxmlElement('a:lstStyle'));tx.append(OxmlElement('a:p'));sp.append(tx)
        notes.shapes._spTree.append(sp)
    notes.notes_text_frame.text=value


INFO=[
('03 데이터 소개','세 자료의 역할을 먼저 나눴습니다','학습 자료와 개발 자료, 외부 비교 자료를 구분합니다','자료의 양보다 역할이 먼저입니다. DEDALE은 제공 라벨이 있는 두 호스트의 주 학습 자료입니다. RulePilot은 이미 관찰한 추가 개발 자료이며 시나리오를 분리해 사용했습니다. Cerberus Trace는 당시 저장 모델을 고정한 외부 비교에 사용했습니다. 현재는 결과를 보았으므로 향후 새 모델의 블라인드 테스트로 부르지 않습니다.','outputs/v2/data_plan.json · outputs/posttrain/external_data_audit.json'),
('03 데이터 소개','로그 한 건에는 실행 내용과 연결 정보가 있습니다','같은 관측이 JSON과 Windows XML 등 다른 형식으로 기록됩니다','이 장의 로그는 구조를 설명하는 무해한 가상 예시입니다. 왼쪽은 Winlogbeat JSON, 오른쪽은 Windows XML의 일부입니다. 명령·실행 이미지·시각·이벤트 ID·프로세스 식별자가 포함될 수 있습니다. 모든 이벤트에 모든 필드가 있다는 뜻은 아닙니다. 다음 전처리 장에서 실제 변환 규칙을 이어 설명합니다.','tools/full_extract.py · tools/full_windows.py · tools/v2_input.py'),
('03 데이터 소개','제공 정답과 이벤트 키로 라벨을 연결했습니다','공격 표시 9,566건 연결 · 누락 0건 — 연결 성공과 라벨 진실성은 다릅니다','이벤트 키는 호스트, 채널, 제공자, record ID, 시각, 이벤트 ID로 구성합니다. record ID가 없으면 메시지를 추가합니다. 같은 방식으로 제공 라벨의 키를 만들어 원본과 연결했습니다. class 1은 9,566건 모두 연결됐습니다. class 1과 2 합집합은 10,593건이며 그중 class 2만 있는 1,027건은 이진 목표에서 제외합니다. class 0은 제공 공격 목록에 없는 배경 기록이며 전부 사람이 정상으로 재검수한 라벨은 아닙니다.','outputs/full/dedale_join_audit.json · tools/full_extract.py'),
('04 EDA·전처리','라벨 범위에 맞춰 대상을 좁혔습니다','672개 시간대 전수 처리 · 표집과 학습 행 제한 없음','전체 원본 188,115,925줄을 확인했고 라벨 제공 두 호스트의 14,640,624개 이벤트를 보존했습니다. 호스트 범위를 확인하고 이벤트 키로 중복을 처리했으며 시각을 검증했습니다. class 2만 있는 1,027건을 이진 목표에서 제외한 합계는 14,639,597건입니다. 그 기록을 원본에서 삭제했다는 의미는 아닙니다. 공격 관련 수반 관측은 문맥에 남길 수 있습니다.','outputs/full/archive_coverage.json · outputs/full/dedale_split_counts.csv'),
('04 EDA·전처리','공격 표시의 로그 유형도 편중돼 있습니다','EDA: 학습 전에 라벨 분포와 관측 특성을 확인하는 과정','저장된 학습 가중치 감사에서 공격 표시를 모델의 이벤트 ID 그룹별로 집계했습니다. DEDALE train의 8,055건은 기타 그룹이 7,936건으로 대부분입니다. RulePilot train의 68건은 ID 1 그룹 37건, 스크립트 ID 그룹 24건, 기타 7건입니다. 이 그래프는 학습 공격 표시의 구성비이며 전체 로그 유형 분포나 외부 성능이 아닙니다. 추가 자료로 일부 표현을 보완했어도 다양한 공격을 모두 배웠다고 말할 수 없습니다.','outputs/v2/training_weights.json · tools/v2_pipeline.py:family'),
('04 EDA·전처리','배경만 맞혀도 정확도는 높아집니다','이진 목표에서 공격 표시는 약 0.065%입니다','DEDALE 이진 목표는 배경 14,630,031건과 공격 표시 9,566건입니다. 따라서 모든 기록을 배경이라고 예측해도 정확도는 약 99.935%입니다. 이 수치는 좋은 탐지 성능의 증거가 아닙니다. 공격 중 얼마나 찾았는지와 배경에서 얼마나 경보했는지를 따로 평가하고, 학습에는 클래스·출처·양성 그룹 가중치를 사용했습니다.','outputs/full/dedale_split_counts.csv · outputs/v2/training_weights.json'),
('04 EDA·전처리','서로 다른 필드를 공통 관측으로 모았습니다','원본 형식보다 실제로 관측한 명령·스크립트·대상이 기준입니다','공통 입력 함수는 명령, 스크립트, 기타 관측을 분리합니다. 명령은 event_data의 CommandLine과 process.command_line 등에서 가져오며, 4104 스크립트는 ScriptBlockText 또는 메시지에서 읽습니다. 기타 관측은 Image, ImageLoaded, TargetFilename 등 허용 필드를 정렬한 key=value로 구성합니다. 부모 텍스트와 관계 식별자는 별도 경로입니다. 라벨은 예측 입력과 분리합니다. 이 장은 문맥을 새로 추가한 구현이 아니라 현재 동결된 입력 규칙을 설명합니다.','tools/v2_input.py:canonical_event'),
('04 EDA·전처리','같은 실행 표현을 정리하고 식별 흔적을 줄였습니다','정규화와 일부 마스킹의 실제 전후 예시','실제 clean 함수로 검증한 가상 명령을 보여줍니다. 소문자화, 널 문자 제거, 연속 공백 정리 후 사용자 경로를 account 표기로 대체합니다. GUID, IP, SID, 시각과 일부 해시도 패턴에 맞으면 치환합니다. 사용자 이름을 외우는 효과를 줄이려는 설계이며 모든 개인정보 제거와 모든 누출 방지를 보장하지는 않습니다. 시각과 호스트, 프로세스 GUID는 별도 관계 연결용 메타데이터로 관리합니다.','tools/v2_input.py:clean · work/ppt_visual/examples.json'),
('04 EDA·전처리','시간순 분할로 배움과 시험의 역할을 분리했습니다','DEDALE class 0·1 합계 · UTC 기준','train은 가중치 학습, tune은 가중치 선택, calibration은 정상 점수로 경보 기준 설정, test는 고정 모델 내부 평가입니다. RulePilot은 별도로 학습 8개, 선택 2개, 보정 3개 시나리오로 분리했습니다. DEDALE train 9,016,736건에 RulePilot train 191,170건을 더한 v2 학습 대상은 epoch당 9,207,906건입니다. 평가 정답으로 임계값을 다시 맞추지 않았습니다.','outputs/full/dedale_split_counts.csv · outputs/v2/data_plan.json'),
('04 EDA·전처리','텍스트는 512바이트, 관측 상태는 별도 수치로 준비합니다','긴 입력은 앞·뒤 선택 · 짧은 입력은 0 채움','명령 160바이트, 스크립트 224바이트, 기타 128바이트를 이어 512바이트를 만듭니다. command=와 script= 접두도 각 예산에 포함됩니다. 긴 입력은 앞 약 3분의 2와 뒤 약 3분의 1을 남기고 중간에 점 세 개를 넣습니다. 짧으면 0으로 채웁니다. 정보가 없는 경우에도 관측 유무를 별도 수치로 남깁니다. 바이트는 단어 수가 아니며 중요한 중간 내용이 잘릴 수 있습니다. 기존 DEDALE 원본 캐시는 메시지 6000자 제한도 있으므로 잘린 원문을 복구하지는 못합니다.','tools/v2_input.py:byte_tokens/window · configs/v2.json'),
('05 모델 실행','현재 텍스트와 과거 실행 문맥을 합쳐 판단합니다','텍스트 표현 → 현재 이벤트 → 시간·부모 문맥 → 점수','현재 v2는 텍스트와 범주, 관측 수치로 현재 이벤트를 표현합니다. 같은 호스트의 과거 이력은 GRU로, 부모 정보는 관측된 부모 노드 또는 힌트로 연결합니다. 마지막에 현재 점수와 문맥 보정값을 결합합니다. 그림은 생성형 개념 이미지이고 아래 연결 도식이 실제 구현의 역할을 설명합니다. 이 모델은 대화형 LLM이 아닙니다.','tools/v2_model.py · tools/v2_pipeline.py'),
('05 모델 실행','바이트 임베딩이 문자열을 숫자 벡터로 바꿉니다','단어 사전 대신 UTF-8 바이트 값 0–255를 사용합니다','command= 접두의 실제 ASCII 바이트 일부를 예시로 보여줍니다. 각 바이트는 학습 가능한 32차원 벡터를 조회하며 입력 512개는 512 곱하기 32의 표현이 됩니다. 0은 패딩으로 사용합니다. 표의 점은 차원을 나타낼 뿐 학습된 실제 벡터 값을 공개한 것이 아닙니다. 새 실행 파일 이름도 바이트로 표현할 수 있지만 그 의미나 악성을 항상 이해한다는 뜻은 아닙니다.','tools/v2_model.py:ByteAttentionEncoder · work/ppt_visual/examples.json'),
('05 모델 실행','CNN은 가까운 7개 바이트의 패턴을 추출합니다','이웃 범위 7 · 이동 간격 4 · 출력 128개 위치','CNN은 임베딩된 인접 바이트 7개를 한 번에 참고하고 4칸씩 이동합니다. 가장자리 패딩 3을 사용해 512개 위치를 128개 위치의 96차원 표현으로 바꿉니다. 이웃한 명령 문자열과 옵션의 국소 패턴을 배우는 역할입니다. 원 안의 숫자는 바이트 위치를 설명하는 도식이며 실제 공격 판정 결과가 아닙니다.','tools/v2_model.py:conv'),
('05 모델 실행','Transformer는 떨어진 위치의 정보를 함께 참고합니다','1층 · 4개 head · 대표 위치 CLS에서 96차원 표현 추출','CNN 출력에 대표 토큰 CLS와 위치 정보를 더합니다. 1층 Transformer의 4개 head는 입력 내 여러 위치 사이의 관계를 결합합니다. 패딩 구간은 마스크 처리하고 CLS 표현을 정규화해 텍스트 벡터 96차원을 얻습니다. 연결선은 구조 설명이며 실제 학습 attention 가중치를 측정한 시각화가 아닙니다. 사전학습 BERT나 LLM을 가져온 구조가 아닙니다.','tools/v2_model.py:ByteAttentionEncoder.forward'),
('05 모델 실행','텍스트에 이벤트 종류와 관측 상태를 더합니다','96 + 32 + 9 = 137차원 → 현재 이벤트 노드 96차원','텍스트 표현 96차원, 채널·provider·EventID·level 네 범주의 각 8차원 표현으로 총 32차원, 관측 수치 9개를 연결합니다. 범주는 512개 버킷으로 해시하며 누락은 0입니다. 수치에는 명령·스크립트·이미지·부모·기타·프로세스 식별자 유무, 명령과 스크립트 길이, 원문 잘림 표시가 있습니다. 137차원을 선형층과 정규화, 활성화로 현재 노드 96차원에 투영합니다.','tools/v2_input.py:categorical_ids/numeric · tools/v2_model.py:node'),
('05 모델 실행','GRU는 현재보다 앞선 다섯 기록을 누적합니다','같은 호스트 · 엄격한 과거 · 600초 안 · 최대 5개','시간축에서 현재 이전 600초 이내의 최대 다섯 기록만 문맥으로 사용합니다. 현재와 같은 시각인 다른 이벤트도 과거로 사용하지 않도록 같은 시각 묶음을 늦게 반영합니다. 자료 역할 또는 시나리오 그룹이 바뀌면 문맥을 초기화합니다. 96차원 과거 노드와 로그 변환한 시간 간격 하나를 합쳐 GRU에 넣고 32차원 은닉 상태를 96차원 시간 표현으로 투영합니다. 이벤트 사이 순서는 문자열 내부의 순서와 다른 정보입니다.','tools/v2_pipeline.py:build_store · tools/v2_model.py:history'),
('05 모델 실행','부모 정보와 이력의 보유 상태로 문맥 비중을 조절합니다','관측된 부모 연결 → 없으면 텍스트 힌트 → 정보가 없으면 부재 표시','부모 프로세스는 현재 프로그램을 실행시킨 프로그램입니다. 같은 호스트에서 부모 GUID와 일치하는 이전 600초 내 부모 노드가 있으면 참고합니다. 없을 때 관측된 부모 텍스트 힌트를 이용할 수 있습니다. 이름만으로 부모를 만들어내지는 않습니다. gate는 현재 노드와 이력 보유 비율, 부모 유무를 참고해 문맥 반영 비중을 조절합니다. 이력과 부모가 모두 없으면 문맥 보정값은 0이 됩니다.','tools/v2_model.py:context_gate · tools/v2_pipeline.py:parent/hint'),
('05 모델 실행','가중 손실로 불균형을 반영해 3회 학습했습니다','저장 이력 · 9,207,906개 학습 대상 / epoch · 행 표집 없음','저장된 실제 학습 손실은 약 0.771, 0.477, 0.310으로 감소했습니다. 클래스와 출처, 양성 이벤트 그룹에 가중치를 적용한 이진 손실을 사용합니다. 클래스 가중치 상한은 100이며 이것이 모든 양성의 최종 가중치가 동일하게 100이라는 뜻은 아닙니다. 이력과 부모 드롭아웃으로 정보 부족을 고려했고 최종 epoch는 tune 기준으로 선택했습니다. 손실 감소는 외부 성능 보장이 아니며 이번 문서 제작에서는 학습하지 않았습니다.','outputs/v2/models/nlp_context_audit.json · outputs/v2/training_weights.json · configs/v2.json'),
('05 모델 실행','세 비교군으로 바뀐 요소를 구분했습니다','운영 기준 비교와 NLP 기여 비교를 분리합니다','v1은 TF-IDF와 정형 특징, GRU 및 고정 합의 정책의 기존 기준입니다. v2의 텍스트 벡터 제외 모델은 raw 텍스트 벡터만 0으로 두고 범주와 관측 수치, 시간과 부모 문맥을 유지합니다. 텍스트에서 유래한 길이나 정보 유무까지 전부 제거한 실험은 아닙니다. v2 텍스트와 문맥 모델을 앱 기본값으로 연결했습니다. 실제 AP와 외부 TP/FP 수치는 뒤 결과 파트에서 한 번만 설명합니다.','outputs/v2/deployment.json · tools/v2_model.py · outputs/release/operational_policy.json'),
('05 모델 실행','학습한 점수가 고정 기준을 넘으면 경보합니다','정상 보정 자료로 기준 설정 → 외부 자료에는 그대로 적용','정상 보정 점수로 이벤트 ID 그룹별 기준을 정하고 출처별 기준 중 보수적인 값을 사용합니다. 기본 보정 예산은 0.01%입니다. 모델의 logit 점수가 해당 고정 기준 이상이면 경보를 저장합니다. 보정 예산 0.01%가 외부 실제 오탐률 0.01%를 보장하지 않습니다. 점수도 감염 확률이 아닙니다. 이후 앱에서 보는 프로세스 근거와 5분 요약은 검토 기능이며 이 점수에 새 입력으로 합친 기능이 아닙니다.','outputs/v2/deployment.json · tools/v2_pipeline.py:calibrate'),
]


def base(sl,i):
    sec,title,sub,_,_=INFO[i-1];model=i>10
    sl.background.fill.solid();sl.background.fill.fore_color.rgb=ui.rgb(BG)
    T(sl,100,33,1240,30,sec+'   /   '+('MODEL' if model else 'DATA → INPUT'),18,TEAL,True)
    T(sl,100,85,1390,62,title,39,INK,True)
    T(sl,100,172,1390,62,sub,26,GRAY)
    L(sl,100,246,1500,246,PALE,1)
    T(sl,101,819,1390,23,'근거: '+INFO[i-1][4],13,GRAY)
    T(sl,100,855,1070,24,'LogGuard AI  ·  상세 시각화  ·  제공 자료와 동결된 v2 구현 기준',15,GRAY)
    speaker=3 if model else 2;minute=10 if model else 5;j=(i-1)%10
    start=minute*60+j*30;end=start+30
    time=f'{start//60:02}:{start%60:02}–{end//60:02}:{end%60:02}'
    T(sl,1160,855,340,24,f'발표자 {speaker} · {time} · {i:02}/20',15,GRAY,align=ui.PP_ALIGN.RIGHT)
    put_notes(sl,f'발표자 {speaker} | {time} | 권장 30초\n\n'+INFO[i-1][3]+'\n\n로컬 근거: '+INFO[i-1][4])


def label(sl,x,y,num,title,body,w=390):
    T(sl,x,y,80,59,num,45,TEAL,True)
    T(sl,x+90,y+5,w-90,44,title,29,INK,True)
    T(sl,x+90,y+61,w-90,80,body,23,GRAY)


def d01(sl,c):
    pic(sl,'logstream.png',610,278,900)
    for i,(title,body) in enumerate([('DEDALE','주 학습 · 라벨 제공 두 호스트'),('RulePilot','추가 개발 · 13개 시나리오 분리'),('Cerberus Trace','고정 외부 비교 · 이후 회귀 자료')]):
        y=295+i*146
        T(sl,100,y,470,48,title,38,TEAL,True)
        T(sl,102,y+64,490,44,body,25)
        if i<2:L(sl,101,y+122,545,y+122,PALE,1)
    caption(sl,'생성형 개념 이미지 · 실제 원본 형식과 정답 연결은 다음 장에서 확인',680,746,820,size=18)


def d02(sl,c):
    T(sl,100,281,620,43,'Winlogbeat JSON · 발췌',30,TEAL,True)
    T(sl,851,281,649,43,'Windows XML · 발췌',30,BLUE,True)
    L(sl,790,282,790,726,PALE,1)
    left=['"event_id": 1,','"UtcTime": "10:00:00",','"CommandLine":', '  "NOTEPAD.EXE note.txt",','"ParentImage": "explorer.exe",','"ProcessGuid": "<guid>"']
    right=['<EventID>1</EventID>','<Data Name="UtcTime">…</Data>','<Data Name="CommandLine">','  NOTEPAD.EXE note.txt','</Data>','<Data Name="ProcessGuid">…</Data>']
    for i,(a,b) in enumerate(zip(left,right)):
        T(sl,103,352+i*55,638,43,a,26,INK if i!=3 else TEAL,i==3)
        T(sl,855,352+i*55,645,43,b,25,INK if i!=3 else TEAL,i==3)
    caption(sl,'구조 설명용 가상 발췌 · 이벤트마다 명령·스크립트·부모 정보의 보유 여부는 다릅니다.')


def d03(sl,c):
    for x,head,body in [(100,'원본 이벤트','호스트 · 채널 · provider\nrecord ID · 시각 · EventID'),(914,'제공 정답 목록','동일한 키 생성 규칙\nclass 1 / class 1·2 목록')]:
        T(sl,x,290,560,45,head,32,TEAL,True);T(sl,x,356,560,86,body,27)
    L(sl,659,364,742,364,TEAL,2,True);L(sl,901,364,818,364,TEAL,2,True)
    circle(sl,746,325,72,'키',TEAL,size=26)
    for x,n,title,desc,color in [(100,'0','배경','공격 목록 밖\n정상 전수 재검수는 아님',GRAY),(590,'1','공격 표시','9,566건 연결\n제공 정답 기준',TEAL),(1080,'2','수반 표시','1,027건 · 이진 목표 제외\n관측 문맥에는 허용',AMBER)]:
        T(sl,x,503,130,128,n,94,color,True)
        T(sl,x+144,519,272,42,title,30,color,True)
        T(sl,x+144,582,280,88,desc,24)
    caption(sl,'공격 이벤트 수는 독립 공격 횟수가 아닙니다. 연결 누락 0건은 라벨 정확도 100%를 의미하지 않습니다.',size=22)


def d04(sl,c):
    rows=[('188,115,925','원본 전체 줄','672개 시간대 · 2024/12/23–2025/1/19'),
          ('14,640,624','라벨 범위의 관측 이벤트','두 호스트 확인 · 키 중복 처리 · 시각 검증'),
          ('14,639,597','class 0·1 이진 목표','class 2만 있는 1,027건은 목표에서 제외')]
    L(sl,137,343,137,713,PALE,3)
    for i,(n,title,body) in enumerate(rows):
        y=290+i*166;dot(sl,137,y+43,10,TEAL if i<2 else AMBER)
        T(sl,192,y,660,83,n,64,TEAL,True)
        T(sl,955,y+2,545,46,title,29,INK,True)
        T(sl,955,y+69,545,71,body,23,GRAY)
    caption(sl,'전수 처리 결과의 대상 범위 조정입니다. 원본 삭제나 무작위 표집이 아닙니다.',size=23)


def d05(sl,c):
    names=['기타 ID','ID 1','스크립트 ID'];colors=[GRAY,TEAL,AMBER]
    for i,(name,col) in enumerate(zip(names,colors)):
        dot(sl,110+i*440,294,6,col);T(sl,130+i*440,276,400,39,name,24,col,True)
    rows=[('DEDALE train',8055,[7936,51,68]),('RulePilot train',68,[7,37,24])]
    for i,(name,total,counts) in enumerate(rows):
        y=373+i*180
        T(sl,100,y-7,385,43,name,30,INK,True)
        T(sl,102,y+49,340,39,f'공격 표시 {total:,}건',24,GRAY)
        x=500
        for count,col in zip(counts,colors):
            w=1000*count/total;R(sl,x,y,w,64,col);x+=w
        T(sl,501,y+84,999,42,' / '.join(f'{n} {v:,}' for n,v in zip(names,counts)),23,GRAY)
    caption(sl,'100% 구성비 · 모델 내 그룹: ID 1 / 4100·4103·4104·800 / 나머지 ID',size=22)


def d06(sl,c):
    ds=CategoryChartData();ds.categories=['배경','공격 표시'];ds.add_series('이진 목표',[14630031,9566])
    chart=sl.shapes.add_chart(XL_CHART_TYPE.DOUGHNUT,ui.U(80),ui.U(285),ui.U(650),ui.U(470),ds).chart
    chart.has_legend=False;chart.has_title=False
    # python-pptx does not expose doughnut hole size; write the OOXML value.
    holes=chart._chartSpace.xpath('.//c:holeSize')
    if holes:holes[0].set('val','82')
    else:
        hole=OxmlElement('c:holeSize');hole.set('val','82');chart._chartSpace.xpath('.//c:doughnutChart')[0].append(hole)
    for point,col in zip(chart.series[0].points,[TEAL,AMBER]):
        point.format.fill.solid();point.format.fill.fore_color.rgb=ui.rgb(col);point.format.line.fill.background()
    T(sl,207,438,400,84,'99.935%',58,TEAL,True,ui.PP_ALIGN.CENTER)
    T(sl,217,524,380,40,'배경만 예측한 정확도',24,GRAY,align=ui.PP_ALIGN.CENTER)
    T(sl,860,300,630,107,'9,566',76,AMBER,True)
    T(sl,862,402,635,76,'공격 표시 이벤트\n전체 이진 목표의 약 0.065%',29)
    L(sl,861,520,1500,520,PALE,2)
    T(sl,861,558,630,110,'정확도 하나 대신\n재현율과 실제 오탐률을 함께 평가',31,TEAL,True)
    caption(sl,'실제 제공 라벨의 비율 · 배경 14,630,031건 / 이진 목표 14,639,597건',size=23)


def d07(sl,c):
    headers=[(100,'원본 관측 필드',GRAY),(725,'공통 입력',TEAL)]
    for x,title,col in headers:T(sl,x,285,650,43,title,28,col,True)
    items=[('CommandLine / process.command_line','command','명령'),
           ('ScriptBlockText / 4104 메시지','script',"예: Write-Output 'demo'"),
           ('Image · ImageLoaded · TargetFilename…','details','기타 key=value'),
           ('ParentImage / ParentCommandLine','parent_text','별도 부모 힌트')]
    for i,(left,right,label_) in enumerate(items):
        y=359+i*95
        T(sl,100,y,620,46,left,25)
        L(sl,675,y+23,780,y+23,TEAL,2,True)
        T(sl,812,y,330,45,right,30,TEAL,True)
        T(sl,1175,y+6,325,40,label_,24,GRAY)
        L(sl,100,y+71,1500,y+71,PALE,1)
    caption(sl,'정답은 학습 목표로 분리 · 시각·호스트·GUID는 관계 연결용 메타데이터로 별도 관리',size=22)


def d08(sl,c):
    pic(sl,'normalization.png',922,306,570)
    T(sl,100,282,775,40,'BEFORE · 가상 명령',23,GRAY,True)
    T(sl,100,343,825,105,'NOTEPAD.EXE    C:\\Users\\Alice\\note.txt',29,INK,True)
    T(sl,100,475,800,42,'소문자화    →    공백 정리    →    사용자 경로 치환',24,TEAL,True)
    L(sl,101,549,900,549,PALE,2)
    T(sl,100,587,775,40,'AFTER · 실제 clean 함수 출력',23,TEAL,True)
    T(sl,100,645,1065,76,c['clean_command'],30,TEAL,True)
    caption(sl,'일부 GUID·IP·SID·시각·해시도 치환 · 모든 개인정보 제거를 보장하는 규칙은 아닙니다.',size=22)
    T(sl,1055,642,437,45,'생성형 정규화 개념 이미지',17,GRAY)


def d09(sl,c):
    vals=[('train','1/9 이전','9,016,736','가중치 학습'),('tune','1/9','647,334','가중치 선택'),
          ('calibration','1/10','645,789','정상 점수로 기준 설정'),('test','1/11 이후','4,329,738','고정 내부 평가')]
    L(sl,180,360,1420,360,PALE,3)
    for i,(role,date,count,job) in enumerate(vals):
        x=100+i*358;dot(sl,x+20,360,9,[TEAL,BLUE,AMBER,GRAY][i])
        T(sl,x,284,325,45,role,29,TEAL,True)
        T(sl,x,394,325,40,'2025년 '+date,24,GRAY)
        T(sl,x,465,330,66,count,39,INK,True)
        T(sl,x,559,332,74,job,27)
    L(sl,100,674,1500,674,PALE,1)
    T(sl,100,712,1400,67,'추가 RulePilot: 학습 8 / 선택 2 / 보정 3 시나리오\nv2 학습 합계: DEDALE 9,016,736 + RulePilot 191,170 = 9,207,906건 / epoch',24,GRAY)


def d10(sl,c):
    x=100
    for label_,n,col in [('명령',160,TEAL),('스크립트',224,BLUE),('기타 관측',128,AMBER)]:
        w=1400*n/512;R(sl,x,306,w-4,108,col)
        T(sl,x+22,322,w-44,42,label_,28,'FFFFFF',True)
        T(sl,x+22,370,w-44,37,f'{n} bytes',25,'FFFFFF',True);x+=w
    for i,(title,body) in enumerate([('긴 입력','앞 약 2/3  +  …  +  뒤 약 1/3'),('짧은 입력','남는 자리는 0 채움'),('빠진 관측','정보 유무를 별도 수치로 기록')]):
        y=474+i*87
        T(sl,100,y,220,42,title,27,TEAL,True);T(sl,365,y,1120,46,body,28)
        L(sl,100,y+66,1500,y+66,PALE,1)
    caption(sl,'접두도 예산에 포함 · 512단어가 아님 · 잘린 중간 내용과 기존 캐시 6,000자 제한은 복구 불가',size=22)


def m01(sl,c):
    pic(sl,'representation.png',286,274,1070)
    stages=[('현재 텍스트','임베딩 → CNN → Transformer'),('현재 이벤트','텍스트 + 범주 + 관측 수치'),('문맥 결합','GRU 이력 + 부모 관측')]
    for i,(name,body) in enumerate(stages):
        x=100+i*477;T(sl,x,654,430,43,name,29,TEAL,True)
        T(sl,x,714,440,44,body,23,GRAY)
        if i<2:L(sl,x+430,678,x+470,678,TEAL,2,True)
    T(sl,100,281,245,87,'학습 가능한\n문자열 표현',27,TEAL,True)
    T(sl,1380,437,120,93,'최종\n점수',26,TEAL,True)
    L(sl,1358,477,1374,477,TEAL,2,True)
    caption(sl,'생성형 학습 표현 개념 이미지 · 세 장의 유리판이 실제 Transformer 층 수를 뜻하지는 않습니다.',size=19)


def m02(sl,c):
    chars=list('command=');nums=list(b'command=')
    T(sl,100,290,300,42,'문자열의 일부',27,GRAY,True)
    T(sl,100,409,300,42,'실제 바이트 값',27,GRAY,True)
    for i,(ch,n) in enumerate(zip(chars,nums)):
        x=408+i*128;circle(sl,x,281,74,ch,TEAL,'E5EFF1',29)
        T(sl,x-10,408,94,52,str(n),33,INK,True,ui.PP_ALIGN.CENTER)
        L(sl,x+37,365,x+37,394,TEAL,1,True)
        L(sl,x+37,477,x+37,520,PALE,2)
    T(sl,408,549,1060,65,'각 바이트 → 학습 가능한 32차원 벡터',36,TEAL,True)
    T(sl,409,657,1030,84,'512개 바이트 × 32차원\n패딩 값 0 · 새 문자열도 바이트로 입력 가능',28)
    caption(sl,'ASCII 예시 · 임베딩 값 자체는 실제 학습 가중치 시각화가 아닙니다.',size=22)


def m03(sl,c):
    for i in range(12):
        x=110+i*116;circle(sl,x,316,62,str(i),TEAL if i<7 else GRAY,None,24)
    L(sl,141,419,837,419,TEAL,5);T(sl,217,447,610,47,'한 번에 이웃 7개 위치 참고',29,TEAL,True)
    L(sl,605,533,1301,533,BLUE,5);T(sl,786,564,610,44,'4칸 이동해 다음 구간 추출',29,BLUE,True)
    L(sl,325,652,1280,652,PALE,2,True)
    T(sl,101,692,1390,64,'512 × 32    →    Conv1D: kernel 7 · stride 4 · padding 3    →    128 × 96',28,INK,True)
    caption(sl,'원 안의 숫자는 바이트 위치 · 실제 입력의 일부를 확대해 그린 구조도',size=21)


def m04(sl,c):
    for i,(label_,x) in enumerate([('CLS',100),('위치 1',390),('위치 40',680),('위치 90',970),('위치 128',1260)]):
        circle(sl,x,300,100,label_,TEAL if i==0 else BLUE,'E7EFF2',24)
    cols=[TEAL,BLUE,AMBER,GRAY]
    for h,col in enumerate(cols):
        yy=461+h*48;dot(sl,150,yy,6,col)
        for tx in [440,730,1020,1310]:L(sl,150,yy,tx,407,col,1)
        T(sl,100,yy+9,290,35,f'head {h+1}',19,col,True)
    T(sl,430,694,1060,62,'위치 정보 + 패딩 마스크 → CLS 표현 96차원',32,TEAL,True)
    caption(sl,'연결은 구조 설명용 · 실제 attention 가중치 아님 · 사전학습 BERT/LLM 아님',size=21)


def m05(sl,c):
    for i,(num,name,body,col) in enumerate([('96','텍스트','임베딩·CNN·Transformer',TEAL),('32','이벤트 범주','4개 범주 × 8차원',BLUE),('9','관측 수치','정보 유무·길이·잘림 표시',AMBER)]):
        x=100+i*477;T(sl,x,290,415,146,num,108,col,True)
        T(sl,x+2,447,420,44,name,32,col,True);T(sl,x+2,514,430,68,body,25)
        if i<2:T(sl,x+381,363,90,70,'+',50,GRAY)
    L(sl,100,633,1500,633,PALE,2)
    T(sl,100,674,1390,69,'137차원 연결    →    선형층·정규화·활성화    →    현재 노드 96차원',35,TEAL,True)
    caption(sl,'범주: 채널·provider·EventID·level · 512개 해시 버킷 · 누락 범주 0',size=21)


def m06(sl,c):
    T(sl,1035,283,465,34,'시각 순서도 · 간격 비례 아님',18,GRAY,align=ui.PP_ALIGN.RIGHT)
    L(sl,115,414,1490,414,PALE,3,True)
    stamps=['09:49','09:50:01','09:54','09:57','09:58:30','09:59:50','10:00','10:01']
    for i,stamp in enumerate(stamps):
        x=120+i*190;col=TEAL if 1<=i<=5 else AMBER if i==6 else GRAY
        dot(sl,x,414,17 if i==6 else 10,col)
        T(sl,x-67,459,150,42,stamp,24,col,i==6,ui.PP_ALIGN.CENTER)
        if i in [0,7]:T(sl,x-58,349,143,40,'제외',23,GRAY,align=ui.PP_ALIGN.CENTER)
    T(sl,1190,322,215,44,'현재 기록',29,AMBER,True)
    L(sl,310,561,1070,561,TEAL,4)
    T(sl,312,596,870,43,'이전 600초 · 최대 5개 · 같은 호스트',29,TEAL,True)
    T(sl,100,695,1390,65,'과거 노드 96 + 시간 간격 1 → GRU(은닉 32) → 시간 표현 96차원',30,INK,True)
    caption(sl,'미래·동시각 이벤트는 과거 입력에서 제외 · 자료 역할/시나리오 그룹이 바뀌면 문맥 초기화',size=21)


def m07(sl,c):
    stages=[('부모 GUID 일치','이전 600초 안의\n관측 부모 노드'),('노드가 없으면','관측된 부모 텍스트\n힌트 사용 가능'),('부모도 이력도 없으면','문맥 보정 0\n현재 점수로 판단')]
    for i,(head,body) in enumerate(stages):
        x=100+i*477;circle(sl,x,290,56,str(i+1),TEAL,None,24)
        T(sl,x,385,438,67,head,29,TEAL,True)
        T(sl,x,481,430,102,body,28)
        if i<2:L(sl,x+396,322,x+464,322,TEAL,2,True)
    L(sl,100,628,1500,628,PALE,2)
    T(sl,101,675,1390,67,'최종 점수 = 현재 점수 + gate × 문맥 보정값',39,INK,True)
    caption(sl,'gate: 현재 노드 + 이력 보유 비율 + 부모 유무를 보고 반영 비중을 조절',size=23)


def font_chart(chart):
    chart.font.name=FONT;chart.font.size=Pt(19)
    for props in chart._chartSpace.xpath('.//a:defRPr | .//a:rPr | .//a:endParaRPr'):
        for key in ['latin','ea','cs']:
            for old in list(props):
                if old.tag.endswith('}'+key):props.remove(old)
            e=OxmlElement('a:'+key);e.set('typeface',FONT);props.append(e)


def m08(sl,c):
    ds=CategoryChartData();ds.categories=['1회','2회','3회'];ds.add_series('가중 학습 손실',c['loss'])
    chart=sl.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS,ui.U(100),ui.U(315),ui.U(820),ui.U(391),ds).chart
    chart.has_legend=False;chart.has_title=False
    chart.value_axis.minimum_scale=0;chart.value_axis.maximum_scale=1;chart.value_axis.major_unit=.2
    for axis in [chart.value_axis,chart.category_axis]:axis.tick_labels.font.name=FONT;axis.tick_labels.font.size=Pt(19)
    chart.series[0].format.line.color.rgb=ui.rgb(TEAL);chart.series[0].format.line.width=Pt(3)
    chart.series[0].marker.style=XL_MARKER_STYLE.CIRCLE;chart.series[0].marker.size=8
    chart.plots[0].has_data_labels=True;dl=chart.plots[0].data_labels;dl.font.name=FONT;dl.font.size=Pt(18);dl.number_format='0.000'
    font_chart(chart)
    T(sl,104,279,790,40,'가중 학습 손실 · 저장된 실제 이력',27,TEAL,True)
    for i,(value,title) in enumerate([('100','클래스 가중치 상한'),('256','배치 크기'),('0.0003','학습률')]):
        y=295+i*143
        T(sl,1055,y,440,63,value,47,TEAL,True);T(sl,1059,y+72,430,40,title,25,GRAY)
    caption(sl,'학습 시 이미지 필드 마스킹 0.30 · 이력/부모 dropout 0.25/0.30 · tune으로 가중치 선택',size=21)


def m09(sl,c):
    cols=[(100,'기존 v1','운영 기준'),(590,'v2 · 텍스트 제외','NLP 기여 비교'),(1080,'v2 · 텍스트+문맥','기본 앱 연결')]
    for x,name,role in cols:T(sl,x,290,420,72,name,30,TEAL,True);T(sl,x,366,420,40,role,24,GRAY)
    rows=[('텍스트','텍스트 · TF-IDF','96차원 벡터를 0으로','학습 인코더'),('관측','관측 · 정형 특징','범주·수치 유지','범주·수치 유지'),
          ('실행 이력','문맥 · GRU·합의','시간·부모 문맥 유지','시간·부모 문맥 유지')]
    for i,(name,*values) in enumerate(rows):
        y=454+i*87;L(sl,100,y-15,1500,y-15,PALE,1)
        for (x,_,_),v in zip(cols,values):T(sl,x,y,420,57,v,25)
    caption(sl,'텍스트 제외 모델에도 길이·정보 유무 수치가 남음 · 실제 성능 수치는 결과 파트에서 제시',size=21)


def m10(sl,c):
    for i,(title,body) in enumerate([('정상 보정 점수','이벤트 ID 그룹별 기준 설정'),('고정 임계값','출처별 기준 중 보수적인 값 사용'),('새 이벤트 점수','점수 ≥ 기준이면 경보 저장')]):
        x=100+i*477;circle(sl,x,294,64,str(i+1),TEAL,None,26)
        T(sl,x,402,430,55,title,33,TEAL,True);T(sl,x,489,430,83,body,27)
        if i<2:L(sl,x+390,326,x+465,326,TEAL,2,True)
    L(sl,100,626,1500,626,PALE,2)
    T(sl,100,668,1395,61,'기본 보정 예산 0.01%  ≠  외부 실제 오탐률 보장',36,AMBER,True)
    caption(sl,'모델 점수는 감염 확률이 아님 · 관련 프로세스 근거·5분 요약은 별도의 검토 기능',size=22)


FUNCS=[d01,d02,d03,d04,d05,d06,d07,d08,d09,d10,m01,m02,m03,m04,m05,m06,m07,m08,m09,m10]


def main():
    WORK.mkdir(parents=True,exist_ok=True)
    baseline=WORK/'preserved_artifacts.json'
    if not baseline.exists():baseline.write_text(json.dumps({str(p.relative_to(ROOT)):sha(p) for p in OUT.iterdir() if p.suffix in {'.pptx','.pdf'}},indent=2),encoding='utf-8')
    frozen=J('outputs/final/frozen_artifacts.json')['sha256'];assert all(sha(ROOT/p)==v for p,v in frozen.items())
    counts=pd.read_csv(ROOT/'outputs/full/dedale_split_counts.csv')
    assert int(counts.loc[counts.label==0,'rows'].sum())==14630031
    assert int(counts.loc[counts.label==1,'rows'].sum())==9566
    assert int(counts.loc[counts.label==2,'rows'].sum())==1027
    weights=J('outputs/v2/training_weights.json')['positive_counts']
    assert [weights[f'(0, {n})'] for n in range(3)]==[7936,51,68]
    assert [weights[f'(1, {n})'] for n in range(3)]==[7,37,24]
    # Only tiny synthetic input examples; no training, inference, or source-data processing.
    command='  NOTEPAD.EXE    C:\\Users\\Alice\\note.txt  '
    event={'@timestamp':'2025-01-08T10:00:00Z','host':{'name':'DEMO-PC'},'winlog':{'event_id':1,'record_id':42,
        'channel':'Microsoft-Windows-Sysmon/Operational','provider_name':'Microsoft-Windows-Sysmon','event_data':{
        'CommandLine':command,'Image':'C:\\Windows\\System32\\notepad.exe','ParentImage':'C:\\Windows\\explorer.exe'}}}
    canonical=canonical_event(event);assert canonical['command']==r'notepad.exe c:\users\<account>\note.txt'
    tokens=byte_tokens(canonical);assert len(tokens)==512
    audit=J('outputs/v2/models/nlp_context_audit.json')
    ctx={'clean_command':canonical['command'],'loss':[v['loss'] for v in audit['history']]}
    examples={'synthetic_only':True,'raw_command':command,'canonical_command':canonical['command'],'byte_count':len(tokens),
        'prefix_bytes':list(b'command='),'numeric':canonical['numeric'],'no_inference':True,'no_training':True}
    (WORK/'examples.json').write_text(json.dumps(examples,ensure_ascii=False,indent=2),encoding='utf-8')
    # Start from the previous deck so its figures, notes, references, and charts survive.
    prs=Presentation(str(OUT/'LogGuard_AI_20분_4인_발표.pptx'))
    old=list(prs.slides._sldIdLst)
    new=[]
    for i,fn in enumerate(FUNCS,1):
        slide=prs.slides.add_slide(prs.slide_layouts[6]);base(slide,i);fn(slide,ctx)
        new.append(prs.slides._sldIdLst[-1])
    # Keep overview/results in the full deck; replace only the requested middle sections.
    order=old[:5]+new+old[13:]
    for sid in old[5:13]:prs.part.drop_rel(sid.rId)
    for sid in list(prs.slides._sldIdLst):prs.slides._sldIdLst.remove(sid)
    for sid in order:prs.slides._sldIdLst.append(sid)
    assert len(prs.slides)==31
    for n,slide in enumerate(prs.slides,1):
        if 6<=n<=25:
            for sh in slide.shapes:
                if sh.has_text_frame and sh.text.startswith('발표자 ') and sh.top>ui.U(800):
                    run=sh.text_frame.paragraphs[0].runs[0]
                    run.text=run.text.rsplit('·',1)[0]+f'· {n:02}/29'
        elif n<=29:
            for sh in slide.shapes:
                if sh.has_text_frame and sh.text.startswith('발표자 ') and sh.top>ui.U(800):
                    sh.text_frame.paragraphs[0].runs[0].text=sh.text.rsplit('·',1)[0]+f'· {n:02} / 29'
    # Suppress default Office shape shadows; diagrams remain fully editable.
    for slide in prs.slides:
        for sh in slide.shapes:
            sppr=sh._element.find('{http://schemas.openxmlformats.org/presentationml/2006/main}spPr')
            if sppr is not None and sppr.find('{http://schemas.openxmlformats.org/drawingml/2006/main}effectLst') is None:sppr.append(OxmlElement('a:effectLst'))
            for ref in sh._element.xpath('./p:style/a:effectRef'):ref.set('idx','0')
    prs.core_properties.title='LogGuard AI · 데이터·전처리·모델 시각화 강화판'
    prs.save(str(WORK/'full_draft.pptx'))
    # Standalone replacement section: same slides, no lossy shape copying.
    keep=list(prs.slides._sldIdLst)[5:25]
    for sid in list(prs.slides._sldIdLst):
        if sid not in keep:prs.part.drop_rel(sid.rId);prs.slides._sldIdLst.remove(sid)
    for i,slide in enumerate(prs.slides,1):
        for sh in slide.shapes:
            if sh.has_text_frame and sh.text.startswith('발표자 ') and sh.top>ui.U(800):sh.text_frame.paragraphs[0].runs[0].text=sh.text.rsplit('·',1)[0]+f'· {i:02} / 20'
    prs.save(str(WORK/'detail_draft.pptx'))
    assert all(sha(ROOT/p)==v for p,v in frozen.items())
    assert all(sha(ROOT/p)==v for p,v in J('work/ppt_visual/preserved_artifacts.json').items())
    manifest={'detail_slides':20,'full_slides':31,'main_slides':29,'appendix_slides':2,'font':FONT,
        'timing':{'speaker_1_seconds':300,'speaker_2_seconds':300,'speaker_3_seconds':300,'speaker_4_seconds':300},
        'detail_topics':[{'slide':i+1,'section':r[0],'title':r[1],'source':r[4]} for i,r in enumerate(INFO)],
        'style':'Open editorial layout; no filled rectangle card containers in the new sections; shapes only for quantitative bars and diagrams.',
        'generated_assets':['logstream.png','normalization.png','representation.png'],
        'generated_assets_directory':'output/ppt/visual_assets','prompt_file':'output/ppt/visual_assets/prompts.json',
        'training_performed':False,'inference_performed':False,'bulk_preprocessing_performed':False,'frozen_artifacts_preserved':True,
        'previous_presentations_preserved':True,'synthetic_examples_verified_with_frozen_clean_function':True,'visually_reviewed':False}
    (OUT/'visual_detail_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Built 20 visual detail slides; integrated full deck 29 main + 2 appendix. No training/inference.')


if __name__=='__main__':main()
