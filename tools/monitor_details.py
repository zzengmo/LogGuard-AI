"""Display-only observed evidence. These descriptions never change a model score."""
import ntpath
import re
from v2_input import get,message_fields

SECRET=re.compile(r'(?i)(\b(?:password|passwd|pwd|token|secret|authorization)\b\s*[:=]\s*)(?:"[^"]*"|\S+)')
ARG_SECRET=re.compile(r'(?i)(-(?:password|passwd|token|secret)\s+)(?:"[^"]*"|\S+)')


def redact(value,limit=4000):
    text=str(value or '').replace('\x00','')
    return ARG_SECRET.sub(r'\1[가림]',SECRET.sub(r'\1[가림]',text))[:limit]


def observed_details(event,prediction):
    data=message_fields(event.get('message',''))
    data.update({str(k).lower():str(v or '') for k,v in get(event,'winlog.event_data',{}).items()})
    def first(*values):return next((str(v) for v in values if v is not None and str(v)!=''),'')
    command=first(data.get('commandline'),get(event,'process.command_line'))
    image=first(data.get('image'),data.get('sourceimage'),data.get('newprocessname'),get(event,'process.executable'))
    parent=first(data.get('parentimage'),data.get('parentprocessname'),get(event,'process.parent.executable'))
    process=ntpath.basename(image) or str(prediction.get('process_name') or get(event,'process.name') or '프로그램 정보 없음')
    paths=[];seen=set()
    for role,value in [('실행 프로그램',image),('부모 프로그램',parent),('접근 대상',data.get('targetimage')),('대상 파일',data.get('targetfilename')),('로딩 모듈',data.get('imageloaded'))]:
        value=str(value or '').strip().strip('"')
        if not value or value.lower() in seen:continue
        if not (re.match(r'^[A-Za-z]:[\\/]',value) or value.startswith(('\\\\','\\Device\\'))):continue
        seen.add(value.lower());paths.append({'role':role,'path':redact(value,1000),'source':'로그 관측 필드'})
    if not paths and command:
        match=re.match(r'^\s*(?:"([A-Za-z]:\\[^"\r\n]+\.(?:exe|com|ps1|cmd|bat))"|([A-Za-z]:\\[^\r\n]*?\.(?:exe|com|ps1|cmd|bat)))(?:\s|$)',command,re.I)
        if match:paths.append({'role':'명령에서 관측한 실행 경로','path':redact(match.group(1) or match.group(2),1000),'source':'CommandLine 발췌'})
    code=str(get(event,'winlog.event_id',get(event,'event.code')));provider=str(get(event,'winlog.provider_name'))
    script=first(data.get('scriptblocktext'),'')
    category='실행 문맥 추가 확인';description='모델 점수가 저장된 경보 기준을 넘었습니다. 실행 시각과 명령, 관련 프로세스 기록을 확인하세요.'
    evidence=[]
    if code=='10' and 'sysmon' in provider.lower() and ntpath.basename(data.get('targetimage','')).lower()=='lsass.exe':
        category='인증 관련 프로세스 접근 관측';description='인증 관련 프로세스 접근이 기록됐습니다. 정상 보안 도구나 관리 작업인지 함께 확인해야 합니다.'
        evidence.append({'label':'접근 대상','value':redact(data.get('targetimage',''))})
    elif 'powershell' in provider.lower() or code=='4104':
        category='PowerShell 실행 기록 확인';description='PowerShell 명령 또는 스크립트 기록에서 모델 경보가 발생했습니다. 실행한 작업과 부모 프로그램을 확인하세요.'
        if re.search(r'(?i)(?:^|\s)-(?:enc|encodedcommand)\b',command):evidence.append({'label':'관측 특징','value':'인코딩된 명령 인자 사용'})
    elif '\\currentversion\\run' in str(data.get('targetobject','')).lower():
        category='자동 실행 설정 관측';description='자동 실행 관련 레지스트리 경로가 관측됐습니다. 설치·업데이트 작업인지 확인하세요.'
        evidence.append({'label':'설정 경로','value':redact(data.get('targetobject',''))})
    elif code=='4625' and 'security' in provider.lower():
        category='로그인 실패 기록 확인';description='실패한 로그인 기록에 모델 경보가 발생했습니다. 이 기록 한 건만으로 무차별 대입을 확정하지 않습니다.'
    if parent:evidence.append({'label':'관측 부모 프로그램','value':redact(parent)})
    if prediction.get('calibration_low_support'):evidence.append({'label':'판정 참고','value':'해당 이벤트 그룹의 보정 표본이 적습니다.'})
    if not prediction.get('alert'):
        category='이벤트 관측';description='이 기록의 모델 점수는 경보 기준을 넘지 않았습니다. 관측된 실행 정보를 확인할 수 있습니다.'
    return {'process':redact(process,160),'category':category,'description':description,'paths':paths,
        'primary_path':next((p['path'] for p in paths if p['role']=='실행 프로그램'),paths[0]['path'] if paths else None),
        'path_status':'observed' if paths else 'not_recorded','command':redact(command),'script':redact(script),
        'channel':str(get(event,'winlog.channel')),'event_code':code,'provider':provider,'evidence':evidence,
        'meaning':'침해 확정이나 파일의 악성 판정이 아닌 추가 검토 경보입니다.',
        'suggested_actions':['내가 실행한 작업인지 시각·명령·부모 프로그램을 확인하세요.','예상하지 않은 실행이면 원본 기록을 보존하고 보안 검사·관리자 확인을 진행하세요.'],
        'changes_prediction':False}
