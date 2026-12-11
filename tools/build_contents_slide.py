"""Editable single contents slide; reuses the existing LogGuard theme and embedded fonts."""
from pathlib import Path
import hashlib
import json
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'work/ppt_overview/vendor'))
from pptx import Presentation
import build_overview_ppt as ui

WORK=ROOT/'work/ppt_contents'
SOURCE=ROOT/'output/ppt/LogGuard_AI_NLP_최종발표.pptx'
ITEMS=[
 ('프로젝트 개요',['주제 선정 배경·실제 사례','프로젝트 설명','개발 일정·사용 기술']),
 ('데이터 EDA',['데이터 소개·컬럼 구성','중복·결측치 점검','라벨 불균형·데이터 분포']),
 ('전처리',['로그 추출·라벨 연결','시간순 데이터 분할','텍스트 정규화']),
 ('모델 소개',['V1 모델·평가 결과·한계','V2 추가 전처리·모델 구조','V1·V2 내부·외부 성능 비교']),
 ('시연',['CMD 감시 화면·수집 상태','의심 행동 경보 확인','프로그램 경로·판단 근거 확인']),
 ('결과 해석',['내부·외부 결과 종합','탐지 성능·오탐의 한계','향후 개선방안']),
]


def T(sl,x,y,w,h,text,size,color='ink',bold=False):
    return ui.text(sl,x,y,w,h,text,size,color,bold,font='Pretendard')


def main():
    WORK.mkdir(parents=True,exist_ok=True)
    source_sha=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    prs=Presentation(str(SOURCE))
    for i,entry in reversed(list(enumerate(prs.slides._sldIdLst))):
        if i!=1:
            prs.part.drop_rel(entry.rId);prs.slides._sldIdLst.remove(entry)
    sl=prs.slides[0]
    # Keep the left-hand title, accent and vertical rule from the supplied template.
    for sh in list(sl.shapes)[3:]:sl.shapes._spTree.remove(sh._element)
    for i,(title,subtitles) in enumerate(ITEMS):
        y=65+i*123
        T(sl,581,y+3,73,38,f'{i+1:02}',22,'teal',True)
        T(sl,670,y,810,39,title,31,'ink',True)
        for j,value in enumerate(subtitles):
            T(sl,683,y+42+j*25,797,32,'•  '+value,20,'muted')
        if i<5:ui.line(sl,667,y+119,1480,y+119,'line',1)
    T(sl,1415,844,100,30,'02 / 34',16,'muted')
    sl.notes_slide.notes_text_frame.text='기존 34장 발표자료의 2번 목차 슬라이드 교체용입니다. 원본 발표자료는 변경하지 않았습니다.\n'+'\n'.join(f'{i+1:02} {title}: '+', '.join(values) for i,(title,values) in enumerate(ITEMS))
    prs.save(str(WORK/'contents_draft.pptx'))
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==source_sha
    (WORK/'manifest.json').write_text(json.dumps({'source':str(SOURCE),'source_sha256':source_sha,
          'slides':1,'font':'Pretendard','editable':True,'items':ITEMS,
          'original_presentation_unchanged':True,'training_performed':False},ensure_ascii=False,indent=2),encoding='utf-8')
    print('Built one editable contents slide; original presentation unchanged.')


if __name__=='__main__':main()
