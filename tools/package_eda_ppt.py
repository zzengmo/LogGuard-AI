"""Deliver the visually reviewed EDA slides with aggregate source tables."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'output/ppt';DATA=ROOT/'outputs/presentation_eda'


def J(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def save(p,obj):p.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--record-completed-visual-review',action='store_true');args=ap.parse_args()
    assert args.record_completed_visual_review
    checks=J(OUT/'eda_content_validation.json');assert not checks['native_text_overflows']
    for name in ['eda_manifest.json','eda_content_validation.json','eda_native_validation.json']:
        obj=J(OUT/name);obj['visually_reviewed']=True
        obj['review_scope']='All 17 PDF pages via contact sheets; full-size column dictionaries, missingness bars/heatmap and count appendix; no clipping, overlap or missing glyphs.'
        save(OUT/name,obj)
    guide=OUT/'LogGuard_AI_EDA_사용안내.txt'
    guide.write_text('''LogGuard AI · 컬럼 설명과 전수 EDA 보강판

이번 파일은 EDA 부분을 먼저 검토하기 위한 별도 상세판입니다. 본편 15장 + 부록 2장입니다.

페이지 안내
1 분석 범위와 데이터 크기
2 실제 공개 관측 행 발췌
3–5 전체 17개 컬럼의 타입·뜻·사용 위치·예시
6 중복 검사: 과거 추출에서 89,246건 제외 / 현재 전체 UID 추가 중복 0건
7 빈값 정의와 필수 관측 품질 검사
8 17컬럼 빈값 비율 막대그래프
9 이벤트 종류별 조건부 빈값 히트맵
10 이벤트 종류 빈도
11 호스트별 관측량·공격 표시 비중
12 UTC 날짜별 관측량
13 class 0·1·2 분포와 소수 클래스 확대
14 message 문자 길이 분포
15 발견 사항과 기존 전처리·평가 기준의 연결
16 빈값 집계 원표
17 검사 범위와 재현 근거

분석 대상
DEDALE의 라벨 제공 두 호스트에서 추출한 캐시 672파일, 14,640,624행, 17컬럼을 모두 확인했습니다.
원본 JSON을 다시 추출하거나 v2 입력을 재생성한 작업이 아닙니다. 모델 학습·추론을 실행하지 않았습니다.

중복 해석
89,246건은 기존 추출 감사에서 확인한 같은 시간 파일 안의 이벤트 키 중복 제외 횟수입니다.
이번에 남은 전체 캐시의 UID를 손실 없이 디코딩·정렬해 비교한 추가 중복은 0건입니다.
UID가 전체 17컬럼에 포함되므로, UID가 모두 유일하면 17컬럼 전체가 동일한 중복 행도 없습니다.
같은 명령이 다른 시각에 실행된 기록은 서로 다른 이벤트로 보존합니다.

빈값 해석
NULL, 빈 문자열, 공백만 있는 문자열을 구분해 집계했습니다. 숫자 0은 유효한 값으로 취급했습니다.
NULL은 0건이지만 command는 99.36%, parent_name/parent_command/parent_entity는 99.51%가 빈 문자열입니다.
이 수치는 추출 캐시의 직접 컬럼 기준입니다. v2가 메시지에서 재추출하고 과거 관계로 연결한 최종 문맥 부재율이 아닙니다.
캐시의 message는 전 행에 존재합니다. 필드 부재만으로 악성이나 손상을 판정하지 않습니다.
원본 JSON의 필드 없음과 NULL은 추출 때 빈 문자열로 합쳐질 수 있으므로 원본 NULL 수를 복구한 집계로 표현하지 않습니다.

그래프와 근거
PPT의 그림은 실제 전수 집계로 만든 도표입니다. PPT는 Pretendard 글꼴을 포함하며 글자와 도식을 편집할 수 있습니다.
notes에는 발표 설명과 해석 범위를 넣었습니다. CSV는 UTF-8 BOM이 있어 Excel에서 한글을 읽을 수 있습니다.
data/column_dictionary.csv: 17컬럼 타입·한국어 의미·사용 위치·예시·빈값
data/column_quality.csv: NULL·빈 문자열·공백·문자 길이 집계
data/event_distribution.csv: 채널·제공자·이벤트 ID별 행 수와 빈값
data/host_label_counts.csv: 호스트·라벨별 행 수
data/daily_counts.csv: UTC 날짜·호스트·라벨별 행 수
data/text_length_histogram.csv: 명령·원문·부모 명령 문자 길이 구간별 빈도
data/summary.json: 검사 기준·전체 UID 결과·입력 파일 지문·원본 보존 확인
code/audit_presentation_eda.py: 읽기 전용 전수 집계 코드(해당 원본 캐시가 있는 PC에서 재현)

class 0은 제공 공격 목록 밖의 배경이며 전수 정상 재검수 라벨이 아닙니다.
class 2는 이진 목표에서 제외하되 관측 문맥에 둘 수 있습니다. 공격 표시 이벤트 수는 독립 공격 횟수가 아닙니다.
기존 모델·임계값·성능·이전 PPT와 PDF는 보존했습니다.
''',encoding='utf-8-sig')
    entries={guide:guide.name}
    for ext in ['pptx','pdf']:
        p=OUT/f'LogGuard_AI_EDA_컬럼_품질_상세.{ext}';entries[p]=p.name
    for name in ['column_dictionary.csv','column_quality.csv','event_distribution.csv','host_label_counts.csv','daily_counts.csv','text_length_histogram.csv','summary.json','public_safe_display_examples.json']:entries[DATA/name]='data/'+name
    for name in ['audit_presentation_eda.py']:entries[ROOT/'tools'/name]='code/'+name
    for name in ['eda_manifest.json','eda_content_validation.json','eda_native_validation.json']:entries[OUT/name]='validation/'+name
    for name in ['Pretendard-Regular.ttf','Pretendard-Bold.ttf','LICENSE.txt','font_source.json']:entries[ROOT/'work/ppt_talk/fonts'/name]='fonts/'+name
    archive=ROOT/'dist/LogGuard_AI_EDA_review.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p,dest in entries.items():z.write(p,dest)
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        for p,dest in entries.items():assert hashlib.sha256(z.read(dest)).hexdigest()==sha(p)
    report={'archive':str(archive.relative_to(ROOT)),'bytes':archive.stat().st_size,'sha256':sha(archive),
        'members':len(entries),'artifacts':{str(p.relative_to(ROOT)):sha(p) for p in entries},
        'zip_crc_and_member_hashes_verified':True,'visually_reviewed':True,'training_performed':False}
    save(OUT/'eda_distribution_manifest.json',report)
    print(json.dumps({'archive':report['archive'],'bytes':report['bytes'],'members':report['members']},ensure_ascii=False))


if __name__=='__main__':main()
