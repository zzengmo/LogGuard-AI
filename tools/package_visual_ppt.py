"""Package reviewed visual slides and editable sources with explicit membership."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output/ppt';WORK=ROOT/'work/ppt_visual'


def J(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,o):p.write_text(json.dumps(o,ensure_ascii=False,indent=2),encoding='utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--record-completed-visual-review',action='store_true');args=ap.parse_args()
    assert args.record_completed_visual_review
    validation=J(OUT/'visual_content_validation.json')
    assert set(['detail','full'])<=set(validation)
    for mode in ['detail','full']:assert not validation[mode]['native_text_overflows']
    assert validation['frozen_artifacts_preserved'] and validation['older_presentations_preserved']
    # Mark review only after the rendered slide sheets and dense examples were inspected.
    for name in ['visual_content_validation.json','visual_detail_manifest.json','visual_detail_native_validation.json','visual_full_native_validation.json']:
        obj=J(OUT/name);obj['visually_reviewed']=True
        obj['review_scope']='All 20 detail pages; integrated overview/results/appendices and section transitions; full-size donut, masking, attention, model overview and table.'
        save(OUT/name,obj)
    guide=OUT/'LogGuard_AI_시각화강화판_사용안내.txt'
    guide.write_text('''LogGuard AI · 데이터·전처리·모델 상세 시각화 강화판

먼저 볼 파일
LogGuard_AI_데이터_전처리_모델_상세.pptx / PDF: 요청한 세 파트만 모은 20장
LogGuard_AI_20분_시각화강화_전체.pptx / PDF: 개요·결과까지 연결한 본편 29장 + 부록 2장

상세판의 구성
01 세 자료의 역할: DEDALE / RulePilot / Cerberus Trace
02 Winlogbeat JSON과 Windows XML 로그 한 건의 구조
03 원본 이벤트와 제공 정답의 키 연결, class 0·1·2 처리
04 원본 전체 → 라벨 제공 두 호스트 → 이진 목표 필터링
05 학습 공격 표시의 이벤트 ID 그룹 편중 그래프
06 클래스 불균형과 정확도 지표의 한계
07 원본 필드 → command / script / details / parent_text 매핑
08 실제 함수로 검증한 소문자화·공백 정리·사용자 경로 치환 전후
09 시간순 train / tune / calibration / test 분할
10 512바이트 입력 구성, 긴 입력·짧은 입력·결측 처리
11 현재 텍스트·현재 이벤트·과거 문맥의 전체 흐름
12 UTF-8 바이트 → 학습 가능한 32차원 임베딩
13 CNN의 이웃 7개·이동 간격 4, 128×96 출력
14 1층·4개 head Transformer와 CLS 표현
15 텍스트 96 + 범주 32 + 관측 수치 9 → 현재 노드 96
16 과거 600초·최대 5개 이력과 GRU
17 관측 부모/힌트·문맥 부재와 gate 결합
18 저장 학습 손실과 불균형 가중치·학습 설정
19 v1 / v2 텍스트 제외 / v2 텍스트+문맥 비교 설계
20 보정 자료로 정한 고정 임계값과 경보 저장

전체판의 발표 배분
발표자 1: 1–5장, 개요·목표 / 0–5분
발표자 2: 6–15장, 데이터·EDA·전처리 / 5–10분
발표자 3: 16–25장, 모델 구조·학습·판정 / 10–15분
발표자 4: 26–29장, 결과·시연·한계 / 15–20분
30–31장: 일정과 기술 부록 / 본편 시간 제외
상세 파트는 한 장에 한 단계씩 넘기는 방식으로 30초씩 배분했습니다. 실제 시간은 화면 설명과 전환을 포함해 리허설합니다.
설명을 더 길게 해야 하는 자리에서는 상세 20장을 별도 세션으로 사용해도 됩니다.

편집과 그림
글꼴은 Pretendard이며 PPT에 Regular와 Bold를 포함했습니다. 새 문구 편집용 TTF와 라이선스도 동봉했습니다.
신규 파트는 카드 컨테이너 대신 여백·선·원형 노드·표·막대·실제 데이터 차트로 구성했습니다.
본문은 짧은 문구로 줄였고, 자세한 설명과 로컬 근거는 각 슬라이드의 노트에 넣었습니다.
visual_assets의 3개 PNG는 기본 제공 image_gen 도구로 만든 개념 이미지입니다. prompts.json에 최종 프롬프트를 담았습니다.
그래프 수치는 저장된 라벨 집계·가중치 감사·학습 이력에서 읽었고, 문자열 예시는 무해한 가상 입력을 실제 clean 함수로 확인했습니다.

결과 해석
외부 결과는 기존 고정 평가값을 유지했습니다. 모델 가중치·입력·임계값을 변경하거나 새 학습·대규모 전처리·추론을 수행하지 않았습니다.
제공 라벨 연결 성공은 라벨 자체의 진실성을 새로 검수했다는 뜻이 아닙니다. 배경 기록은 모두 독립적으로 정상 재검수한 자료가 아닙니다.
보정 예산과 실제 외부 FPR, 생성형 개념도와 실제 수치 그래프는 구분해 설명합니다.
''',encoding='utf-8-sig')
    entries={guide:guide.name}
    for stem in ['LogGuard_AI_데이터_전처리_모델_상세','LogGuard_AI_20분_시각화강화_전체']:
        for ext in ['.pptx','.pdf']:entries[OUT/(stem+ext)]=stem+ext
    for p in (OUT/'visual_assets').iterdir():
        if p.suffix in {'.png','.json','.txt'}:entries[p]='visual_assets/'+p.name
    for name in ['Pretendard-Regular.ttf','Pretendard-Bold.ttf','LICENSE.txt','font_source.json']:entries[ROOT/'work/ppt_talk/fonts'/name]='fonts/'+name
    for name in ['visual_content_validation.json','visual_detail_manifest.json','visual_detail_native_validation.json','visual_full_native_validation.json']:entries[OUT/name]='validation/'+name
    archive=ROOT/'dist/LogGuard_AI_visual_detail_presentation.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for source,target in entries.items():z.write(source,target)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for source,target in entries.items():assert hashlib.sha256(z.read(target)).hexdigest()==sha(source)
    report={'archive':str(archive.relative_to(ROOT)),'bytes':archive.stat().st_size,'sha256':sha(archive),
        'members':len(entries),'artifacts':{str(p.relative_to(ROOT)):sha(p) for p in entries},
        'archive_crc_and_hashes_verified':True,'visually_reviewed':True,'training_performed':False}
    save(OUT/'visual_distribution_manifest.json',report)
    print(json.dumps({'archive':report['archive'],'bytes':report['bytes'],'members':len(entries)},ensure_ascii=False))


if __name__=='__main__':main()
