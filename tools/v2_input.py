"""Winlogbeat, 기존 원본 캐시, XML에 공통 적용하는 v2 입력 계약.

모델 입력은 명시한 관측 필드만 사용한다. 정답·호스트·계정·rule/MITRE
정보는 텍스트에 포함하지 않는다. 로그에 기록된 명령은 실행하지 않는다.
"""
import hashlib
import json
import re

INPUT_VERSION='canonical-observations-v2'
TOKEN_LENGTH=512
CATEGORY_FIELDS=('channel','provider','event_code','level')
NUMERIC_DIM=9
ALLOWED_DATA=('commandline','scriptblocktext','image','sourceimage','targetimage',
    'parentimage','parentcommandline','targetfilename','destinationhostname','destinationport',
    'protocol','eventtype','targetobject','details','grantedaccess','calltrace','imageloaded')
KEY_NAMES={key:key for key in ALLOWED_DATA}
GUID=re.compile(r'\b[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}\b',re.I)
DATE=re.compile(r'\b\d{4}-\d{2}-\d{2}[t ]\d{2}:\d{2}:\d{2}(?:\.\d+)?z?',re.I)
IP=re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b')
HASH=re.compile(r'\b[0-9a-f]{16,}\b',re.I)
SID=re.compile(r'\bs-1-(?:\d+-){1,12}\d+\b',re.I)
USER_PATH=re.compile(r'(\\users\\)[^\\\s\"\']+',re.I)
IDENTITY=re.compile(r'\b(?:desktop-[a-z0-9]+|client\d+|baduser\d+)\b',re.I)


def get(obj,path,default=''):
    for key in path.split('.'):
        if not isinstance(obj,dict):return default
        obj=obj.get(key,default)
    return default if obj is None else obj


def clean(value):
    text=str(value or '').lower().replace('\x00','')
    for pattern,replacement in [(GUID,'<guid>'),(DATE,'<timestamp>'),(IP,'<ip>'),
        (SID,'<sid>'),(USER_PATH,r'\1<account>'),(IDENTITY,'<identity>'),(HASH,'<hash>')]:
        text=pattern.sub(replacement,text)
    return re.sub(r'\s+',' ',text).strip()


def message_fields(message):
    result={};current=None
    for line in str(message or '').splitlines():
        match=re.match(r'^\s*([A-Za-z][A-Za-z0-9_ ]{0,50}):\s*(.*)$',line)
        if match:
            current=re.sub(r'\s+','',match.group(1)).lower()
            result[current]=match.group(2)
        elif current and line.strip():result[current]+='\n'+line
    return result


def script_from_message(message):
    text=str(message or '').replace('\r\n','\n')
    first,_,rest=text.partition('\n')
    if re.search(r'script\s*block|scriptblock|스크립트|脚本|scriptblock',first,re.I):text=rest
    text=re.split(r'(?im)^\s*(?:scriptblock id|scriptblockid|path|경로|路径)\s*:',text)[0]
    return text.strip()


def canonical_event(event):
    """정답 값과 무관하며, 같은 관측 필드를 가진 수집 형식은 같은 표현을 만든다."""
    flat='timestamp' in event and 'event_code' in event and 'command' in event
    message=event.get('message','')
    data=message_fields(message)
    if not flat:
        data.update({str(k).lower():str(v or '') for k,v in get(event,'winlog.event_data',{}).items()})
    def first(*values):return next((str(v) for v in values if v is not None and str(v)!=''),'')
    code=str(event.get('event_code','')) if flat else str(get(event,'winlog.event_id',get(event,'event.code')))
    command=first(data.get('commandline'),event.get('command') if flat else get(event,'process.command_line'))
    if not command and not flat:
        args=get(event,'process.args',[])
        command=' '.join(map(str,args)) if isinstance(args,list) else str(args)
    image=first(data.get('image'),data.get('sourceimage'),data.get('newprocessname'),
                event.get('process_name') if flat else get(event,'process.executable',get(event,'process.name')))
    parent=first(data.get('parentimage'),data.get('parentprocessname'),
                 event.get('parent_name') if flat else get(event,'process.parent.executable',get(event,'process.parent.name')))
    parent_command=first(data.get('parentcommandline'),event.get('parent_command') if flat else get(event,'process.parent.command_line'))
    script=first(data.get('scriptblocktext'),script_from_message(message) if code=='4104' else '')
    # raw cache는 최대 6000자의 메시지를 보존한다. 이 제한을 길이 신호로 공개한다.
    clipped=bool(flat and len(str(message))>=6000)
    extras={key:clean(data.get(key,'')) for key in ALLOWED_DATA if key not in
            {'commandline','scriptblocktext','image','sourceimage','parentimage','parentcommandline'}}
    if not script and not command and not any(extras.values()) and not image:
        extras['observation']=clean(re.sub(r'(?im)^.*(?:user|guid|utc.?time|computername|recordnumber)\s*[:=].*$',' ',str(message)))
    fields={'image':clean(image),**extras}
    other='\n'.join(key+'='+value for key,value in sorted(fields.items()) if value)
    masked='\n'.join(key+'='+('<process>' if key=='image' else value) for key,value in sorted(fields.items()) if value)
    entity=first(data.get('processguid'),data.get('sourceprocessguid'),
                 event.get('entity') if flat else get(event,'process.entity_id')).lower().strip('{}')
    parent_entity=first(data.get('parentprocessguid'),event.get('parent_entity') if flat else get(event,'process.parent.entity_id')).lower().strip('{}')
    host=first(event.get('host') if flat else get(event,'host.name')).lower()
    stamp=first(event.get('timestamp') if flat else event.get('@timestamp'))
    channel=first(event.get('channel') if flat else get(event,'winlog.channel'))
    provider=first(event.get('provider') if flat else get(event,'winlog.provider_name',get(event,'event.provider')))
    level=first(event.get('level') if flat else get(event,'log.level')).lower()
    uid=event.get('uid') if flat else None
    if not uid:
        # Preserve the existing event identity; never use it as a learned input.
        from full_extract import event_key
        uid=event_key(event)
    return {'uid':uid,'timestamp':stamp,'host':host,'channel':channel,'provider':provider,
        'event_code':code,'level':level,'process_name':image.replace('/','\\').rsplit('\\',1)[-1].lower(),
        'entity':entity,'parent_entity':parent_entity,'command':clean(command),'script':clean(script),
        'details':other,'masked_details':masked,
        'parent_text':clean(parent)+'\n'+clean(parent_command) if parent or parent_command else '',
        'numeric':[float(bool(command)),float(bool(script)),float(bool(image)),
                   float(bool(parent or parent_command or parent_entity)),float(any(extras.values())),
                   float(bool(entity)),min(len(command),8192)/8192,min(len(script),8192)/8192,float(clipped)]}


def window(value,limit):
    raw=str(value).encode('utf-8',errors='replace').replace(b'\x00',b'')
    if len(raw)<=limit:return raw+b'\0'*(limit-len(raw))
    head=(limit-3)*2//3;tail=limit-3-head
    return raw[:head]+b'...'+raw[-tail:]


def byte_tokens(row,masked=False):
    """단어 사전 없이 새 이름/문자열을 표현하고 명령·스크립트 앞/뒤를 함께 보존한다."""
    return (window('command='+row['command'],160)+window('script='+row['script'],224)+
            window(row['masked_details'] if masked else row['details'],128))


def categorical_ids(row,buckets=512):
    values=[]
    for field in CATEGORY_FIELDS:
        text=str(row.get(field,'')).lower()
        digest=hashlib.blake2b((field+'\0'+text).encode(),digest_size=8).digest()
        values.append(1+int.from_bytes(digest,'little')%(buckets-1) if text else 0)
    return values
