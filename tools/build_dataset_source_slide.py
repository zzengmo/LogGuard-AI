"""Place the supplied genuine website capture in an editable, one-slide LogGuard layout."""
from pathlib import Path
import hashlib
import json
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'work/ppt_overview/vendor'))
from pptx import Presentation
from PIL import Image
from pptx.enum.text import PP_ALIGN
import build_overview_ppt as ui

WORK=ROOT/'work/ppt_dataset_source'
SOURCE=Path('C:/Users/kdt66/Downloads/LogGuard_AI_개요 (1).pptx')
IMAGE=Path('C:/Users/kdt66/Desktop/KakaoTalk_20261210_172957054.png')
DOI='https://doi.org/10.57745/Y5JLDG'


def T(sl,x,y,w,h,value,size=25,color='ink',bold=False,align=PP_ALIGN.LEFT):
    return ui.text(sl,x,y,w,h,value,size,color,bold,align,font='Pretendard')


def crop_picture(sl,box,x,y,width,name):
    # Native PPT viewport crop only: the embedded original PNG bytes are unmodified.
    with Image.open(IMAGE) as image:iw,ih=image.size
    x0,y0,x1,y1=box
    height=width*(y1-y0)/(x1-x0)
    picture=sl.shapes.add_picture(str(IMAGE),ui.U(x),ui.U(y),ui.U(width),ui.U(height))
    picture.name=name
    picture.crop_left=x0/iw;picture.crop_right=1-x1/iw
    picture.crop_top=y0/ih;picture.crop_bottom=1-y1/ih
    return picture


def main():
    WORK.mkdir(parents=True,exist_ok=True)
    original_sha=hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    prs=Presentation(str(SOURCE))
    for i,entry in reversed(list(enumerate(prs.slides._sldIdLst))):
        if i!=7:
            prs.part.drop_rel(entry.rId);prs.slides._sldIdLst.remove(entry)
    sl=prs.slides[0]
    for sh in list(sl.shapes):sl.shapes._spTree.remove(sh._element)
    sl.background.fill.solid();sl.background.fill.fore_color.rgb=ui.rgb('bg')
    T(sl,100,62,1120,58,'데이터 소개·컬럼 구성',44,'ink',True)
    T(sl,1240,70,260,34,'02 데이터 EDA',18,'teal',align=PP_ALIGN.RIGHT)
    ui.line(sl,100,137,245,137,'teal',3)

    T(sl,100,170,760,36,'DEDALE 공개 배포 페이지',25,'teal',True)
    crop_picture(sl,(30,74,1555,134),100,221,760,'원본 웹사이트 화면 · 데이터셋 제목')
    crop_picture(sl,(34,186,1305,413),100,263,760,'원본 웹사이트 화면 · 데이터셋 인용 영역')
    T(sl,100,421,760,30,'사이트 설명 · 원본 일부 확대',18,'muted')
    crop_picture(sl,(355,446,881,480),100,466,760,'사이트 설명 첫 문장 · 원본 확대')
    link=T(sl,100,530,760,25,'출처  doi.org/10.57745/Y5JLDG',18,'teal')
    link.text_frame.paragraphs[0].runs[0].hyperlink.address=DOI

    ui.icon(sl,'database',900,168,60,'teal')
    T(sl,1000,155,500,92,'14,640,624',64,'teal',True)
    T(sl,1000,248,500,45,'분석 대상 이벤트',29,'ink',True)
    T(sl,1000,310,500,37,'라벨 제공 두 Windows 호스트',23,'muted')
    T(sl,1000,372,500,100,'17',76,'teal',True)
    T(sl,1000,464,500,43,'저장 컬럼',28,'ink',True)
    T(sl,1000,522,500,33,'문자열 14개 · 숫자형 3개',23,'muted')

    ui.line(sl,100,561,1500,561,'line',1.3)
    for x,value,label in [(100,'672','시간 단위 파일'),(610,'28일','2024.12.23–2025.01.19 UTC'),(1120,'2대','CLIENT1 · CLIENT2')]:
        T(sl,x,591,430,61,value,44,'teal',True)
        T(sl,x,658,430,39,label,23,'muted')
    ui.line(sl,100,701,1500,701,'line',1.3)
    T(sl,100,718,1400,45,'전체 원본 188,115,925줄 → 라벨 범위에 맞는 두 호스트를 선택',26,'teal',True)
    T(sl,100,780,1400,24,'근거: presentation_eda/summary.json · full/archive_coverage.json  /  사이트 화면: 사용자 제공 원본 발췌',13,'muted')
    ui.line(sl,0,814,1600,814,'7DA4BC',1)
    T(sl,100,844,1100,28,'LogGuard AI  ·  자연어처리 기반 Windows 침해 징후 탐지',16,'muted')
    T(sl,1350,844,150,28,'08 / 34',16,'muted',align=PP_ALIGN.RIGHT)
    sl.notes_slide.notes_text_frame.text=('사용자가 제공한 실제 데이터 배포 사이트 캡처를 사용했습니다. '
       '왼쪽 위는 원본의 제목/인용 영역, 아래는 설명 첫 문장을 PowerPoint의 비파괴 자르기로 확대했습니다. '
       '원본 그림 픽셀은 변경하지 않았으며 자르기 재설정으로 전체 그림을 볼 수 있습니다. '
       '오른쪽 수치는 프로젝트 분석 범위이며 사이트 전체 데이터 규모와 구분합니다. '
       '캡처의 버전 표기를 이번 학습 자료의 버전 검증 근거로 해석하지 않습니다. 출처: '+DOI)
    prs.save(str(WORK/'dataset_draft.pptx'))
    manifest={'source':str(SOURCE),'source_sha256':original_sha,'image':str(IMAGE),
              'image_sha256':hashlib.sha256(IMAGE.read_bytes()).hexdigest(),'slides':1,'font':'Pretendard',
              'native_picture_crops':True,'original_png_pixels_modified':False,'source_url':DOI,
              'original_presentation_unchanged':hashlib.sha256(SOURCE.read_bytes()).hexdigest()==original_sha}
    (WORK/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Created editable data introduction slide with original PNG and native crops.')


if __name__=='__main__':main()
