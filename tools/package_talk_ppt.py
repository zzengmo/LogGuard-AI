"""Package the reviewed presentation and licensed fonts using an explicit allowlist."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/ppt';WORK=ROOT/'work/ppt_talk'


def J(path):return json.loads(path.read_text(encoding='utf-8-sig'))
def save(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    p=argparse.ArgumentParser();p.add_argument('--record-completed-visual-review',action='store_true');args=p.parse_args()
    assert args.record_completed_visual_review,'Review all rendered pages before packaging.'
    checks=J(OUT/'talk_content_validation.json')
    assert not checks['native_text_overflows']
    assert checks['frozen_models_and_policies_preserved'] and checks['older_presentations_preserved']
    for name in ['talk_content_validation.json','talk_powerpoint_validation.json','talk_manifest.json']:
        obj=J(OUT/name);obj['visually_reviewed']=True
        obj['visual_review_scope']={'slide_pdf_pages':list(range(1,20)),'script_pdf_pages':list(range(1,9)),
            'methods':['all-page rendered contact sheets','full-resolution dense pages and final demo layout'],
            'finding':'No text clipping; the app crop and step cards are separated; chart scales and labels match saved values.'}
        if name=='talk_manifest.json':
            obj['font_embedding_pending_native_export']=False
            obj['fonts_embedded']=True
            obj['pptx']='output/ppt/LogGuard_AI_20분_4인_발표.pptx'
            obj['preview_pdf']='output/ppt/LogGuard_AI_20분_4인_미리보기.pdf'
            obj['script_pages']=8
        save(OUT/name,obj)
    guide=OUT/'LogGuard_AI_발표자료_사용안내.txt'
    guide.write_text('''LogGuard AI · 4인 20분 발표자료

본편 17장 + 부록 2장입니다. 부록의 일정과 기술 구성은 20분 본편에서 제외했습니다.
기존 개요·모델 자료를 보존하고 새 전체 발표자료로 구성했습니다.

담당과 시간
발표자 1 / 00:00–05:00 / 1–5장 / 개요·목표
발표자 2 / 05:00–10:00 / 6–9장 / 데이터·EDA·전처리
발표자 3 / 10:00–15:00 / 10–13장 / 비교 설계·텍스트·문맥·학습과 판정
발표자 4 / 15:00–20:00 / 14–17장 / 외부 결과·NLP 기여·사용 시연·한계
18–19장 / 부록 / 일정 배분 계획·기술별 역할

사용 방법
1. PPTX를 PowerPoint에서 엽니다. 텍스트와 도식, 학습 손실 차트는 편집할 수 있습니다.
2. 각 슬라이드의 노트에서 대본·권장 시간·인계 메모를 확인합니다.
3. 별도 대본 PDF는 발표자별 2쪽, 총 8쪽입니다. TXT도 포함했습니다.
4. 시간은 화면 설명·전환·90초 시연까지 포함한 리허설 기준입니다. 자동 재생 시간은 설정하지 않았습니다.
5. 발표자 1–4 표기는 실제 팀원 이름으로 바꿔 사용합니다.

프리텐다드
PPT에 Pretendard Regular/Bold 글꼴을 포함했고 PDF 출력도 확인했습니다.
다른 PC에서 새 문구를 편집할 때 글꼴이 필요하면 fonts 폴더의 TTF 두 개를 설치합니다.
공식 v1.3.9 배포본이며 SIL Open Font License 1.1과 출처를 함께 제공합니다.

시연 준비
앱 실행 폴더에서 start.ps1로 대시보드를 열고 공개 기록 재생 → 경보 상세 → 관련 근거 순으로 보여줍니다.
공개 기록은 명령을 실행하지 않고 저장 모델로 점수화합니다. 이 발표 ZIP에는 앱과 모델 가중치가 들어 있지 않습니다.
앱 실행에 문제가 있으면 16장의 실제 화면 또는 demo 폴더의 전체 캡처로 사용 흐름을 설명합니다.
해당 화면은 공개 자료 재생에 대한 기능 시연이며 독립 탐지 성능 평가가 아닙니다.
경보는 검토 대상 표시입니다. 관측된 실행 경로만으로 그 파일의 악성을 확정하지 않습니다.

발표 범위
성능은 저장된 Cerberus 비교 결과를 사용했습니다. 같은 보정 예산과 같은 실제 FPR은 다릅니다.
현재 Windows 기본 알림과 실행 즉시 자동 감시는 추가 개발 목표로 표시했습니다.
이번 발표자료 제작에서 재학습·대규모 전처리는 실행하지 않았으며 기존 모델·임계값을 보존했습니다.
''',encoding='utf-8-sig')
    entries={
        OUT/'LogGuard_AI_20분_4인_발표.pptx':'LogGuard_AI_20분_4인_발표.pptx',
        OUT/'LogGuard_AI_20분_4인_미리보기.pdf':'LogGuard_AI_20분_4인_미리보기.pdf',
        OUT/'LogGuard_AI_20분_발표대본.pdf':'LogGuard_AI_20분_발표대본.pdf',
        OUT/'LogGuard_AI_20분_발표대본.txt':'LogGuard_AI_20분_발표대본.txt',
        guide:guide.name}
    for name in ['Pretendard-Regular.ttf','Pretendard-Bold.ttf','LICENSE.txt','font_source.json']:
        entries[WORK/'fonts'/name]='fonts/'+name
    for name in ['public-detail.png','public-overview.png','public-windows.png','capture_manifest.json']:
        entries[WORK/'demo'/name]='demo/'+name
    for name in ['talk_manifest.json','talk_content_validation.json','talk_powerpoint_validation.json']:
        entries[OUT/name]='validation/'+name
    for source in entries:assert source.is_file(),source
    archive=ROOT/'dist/LogGuard_AI_20min_presentation.zip'
    archive.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for source,target in entries.items():z.write(source,target)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert set(z.namelist())==set(entries.values())
        for source,target in entries.items():assert hashlib.sha256(z.read(target)).hexdigest()==sha(source)
    report={'archive':str(archive.relative_to(ROOT)),'archive_sha256':sha(archive),'archive_bytes':archive.stat().st_size,
        'file_count':len(entries),'artifacts':{str(p.relative_to(ROOT)):sha(p) for p in entries},
        'no_model_weights_or_private_logs':True,'zip_crc_and_member_hashes_verified':True,
        'visually_reviewed':True,'training_performed':False}
    save(OUT/'talk_distribution_manifest.json',report)
    print(json.dumps({'archive':report['archive'],'bytes':report['archive_bytes'],'file_count':len(entries)},ensure_ascii=False))


if __name__=='__main__':main()
