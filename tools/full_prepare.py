"""모든 대상 이벤트를 표집 없이 정규화하고, 전체 학습 문서의 IDF를 누적한다."""
from pathlib import Path
import collections, hashlib, json, os, re, sys, time
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from sklearn.feature_extraction.text import HashingVectorizer
from full_extract import ROOT,FULL,RAW,OUT,HOSTS,archive_plan

NORM=FULL/'normalized'; NORM.mkdir(parents=True,exist_ok=True)
PREP_VERSION='normalized-full-v2-parent-separate'
HASH_DIM=65536
TEXT_DIM=64
TOKEN_PATTERN=r'(?u)[a-z_][a-z0-9_.:\\/-]*|[-/][a-z][a-z0-9_-]*|[|;&]'
CAT_FIELDS=['channel','provider','event_code','level','process_name','parent_name']
SPLIT_NAMES=['train','tune','calibration','test']
SEED=42
FPR_BUDGETS=[.01,.001,.0001]
TARGET_FPR=.01
IDENTITY_LINES=re.compile(r'(?im)^(?:utctime|creationutctime|processguid|parentprocessguid|sourceprocessguid|targetprocessguid|processid|parentprocessid|sourceprocessid|targetprocessid|sourcethreadid|user|sourceuser|targetuser|parentimage|parentcommandline):[^\n]*')
GUID_RE=re.compile(r'\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b')
DATE_RE=re.compile(r'\b\d{4}-\d{2}-\d{2}[t ]\d{2}:\d{2}:\d{2}(?:\.\d+)?z?')
IP_RE=re.compile(r'\b(?:\d{1,3}\.){3}\d{1,3}\b')
ACCOUNT_PATH_RE=re.compile(r'(?<=\\users\\)[^\\\s\"\']+')
ACCOUNT_RE=re.compile(r'\b(?:baduser\d+|client\d+|acme-[a-z0-9-]+)\b')
HASH_RE=re.compile(r'\b[0-9a-f]{16,}\b')
NUMBER_RE=re.compile(r'\b\d{5,}\b')
SPACE_RE=re.compile(r'\s+')

def normalize_full_text(value):
    """계정/시각/GUID를 치환하고, 현재 메시지의 직접 부모 명령은 별도 분기로 분리한다."""
    text=IDENTITY_LINES.sub(' ',str(value).lower())
    for pattern,replacement in [(GUID_RE,' guid '),(DATE_RE,' timestamp '),(IP_RE,' ipaddress '),
        (ACCOUNT_PATH_RE,'account'),(ACCOUNT_RE,'account'),(HASH_RE,' hashvalue '),(NUMBER_RE,' number ')]:
        text=pattern.sub(replacement,text)
    return SPACE_RE.sub(' ',text).strip()

def split_codes(times):
    """월의 일(day) 번호가 아닌 절대 UTC 날짜로 분리하여 12월을 올바르게 학습에 포함한다."""
    return np.select([times<pd.Timestamp('2025-01-09',tz='UTC'),
        times<pd.Timestamp('2025-01-10',tz='UTC'),times<pd.Timestamp('2025-01-11',tz='UTC')],
        [0,1,2],default=3).astype(np.uint8)

def hashing_vectorizer(binary=False):
    return HashingVectorizer(n_features=HASH_DIM,alternate_sign=False,norm=None,binary=binary,
        lowercase=False,token_pattern=TOKEN_PATTERN,ngram_range=(1,2),dtype=np.float32)

def prepare_hour(plan):
    hour=plan['hour']; raw=RAW/(hour+'.parquet'); dest=NORM/(hour+'.parquet')
    audit=NORM/(hour+'.json'); df_file=NORM/(hour+'.npz')
    signature={'version':PREP_VERSION,'hash_dim':HASH_DIM,'zip_crc32':plan['zip_crc32']}
    if dest.exists() and audit.exists() and df_file.exists():
        old=json.loads(audit.read_text(encoding='utf-8'))
        if old['signature']==signature: return old
        raise RuntimeError('정규화 캐시 설정이 달라졌습니다: '+hour)
    assert (RAW/(hour+'.json')).exists()
    started=time.monotonic(); total=0; train_docs=0; hints=0
    counts=np.zeros((4,2,3),dtype=np.int64); df_counts=np.zeros(HASH_DIM,dtype=np.int64)
    cats={name:set() for name in CAT_FIELDS}; writer=None
    tmp=dest.with_suffix('.partial.parquet'); vectorizer=hashing_vectorizer(binary=True)
    try:
        for batch in pq.ParquetFile(raw).iter_batches(batch_size=3000):
            frame=batch.to_pandas(); frame['timestamp']=pd.to_datetime(frame.timestamp,utc=True).dt.as_unit('ns')
            frame['split_code']=split_codes(frame.timestamp)
            frame['text']=[normalize_full_text(c[:1800]+'\n'+m[:2200]) for c,m in zip(frame.command,frame.message)]
            frame['parent_text']=[normalize_full_text(n+' '+c[:2200]) for n,c in zip(frame.parent_name,frame.parent_command)]
            hints+=int((frame.parent_text.str.len()>0).sum())
            frame=frame.drop(columns=['command','message','parent_command'])
            selected=(frame.split_code==0)&frame.label.isin([0,1])
            training=frame.loc[selected]
            if not training.empty:
                frequencies=training.text.value_counts(sort=False)
                matrix=vectorizer.transform(frequencies.index)
                df_counts+=np.asarray(matrix.T@frequencies.to_numpy(dtype=np.float64)).ravel().astype(np.int64)
                train_docs+=len(training)
                for name in CAT_FIELDS: cats[name].update(training[name].astype(str).unique())
            for (split,host,label),n in frame.groupby(['split_code','host','label']).size().items():
                counts[int(split),0 if host=='client1.breach.local' else 1,int(label)]+=int(n)
            total+=len(frame)
            table=pa.Table.from_pandas(frame,preserve_index=False)
            if writer is None: writer=pq.ParquetWriter(tmp,table.schema,compression='zstd')
            writer.write_table(table)
        if writer is None:
            # 빈 시간대도 처리 완료 항목으로 기록하고 유효한 Parquet로 남긴다.
            frame=pq.read_table(raw).to_pandas()
            frame['timestamp']=pd.to_datetime(frame.timestamp,utc=True).dt.as_unit('ns')
            frame['split_code']=np.array([],np.uint8); frame['text']=pd.Series([],dtype=str)
            frame['parent_text']=pd.Series([],dtype=str)
            frame.drop(columns=['command','message','parent_command']).to_parquet(tmp,index=False)
    finally:
        if writer is not None: writer.close()
    os.replace(tmp,dest)
    np.savez_compressed(df_file,df_counts=df_counts,counts=counts)
    result={'hour':hour,'rows':total,'training_docs':train_docs,'parent_hint_rows':hints,
            'categories':{k:sorted(v) for k,v in cats.items()},'signature':signature,
            'seconds':round(time.monotonic()-started,2)}
    audit.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'{hour} normalized rows={total:,} training_docs={train_docs:,}',flush=True)
    return result

def prepare_all(watch=True):
    plan=archive_plan(); processed=[]
    for item in plan:
        while not (RAW/(item['hour']+'.json')).exists():
            if not watch: raise FileNotFoundError(item['hour'])
            time.sleep(2)
        processed.append(prepare_hour(item))
        (OUT/'preparation_progress.json').write_text(json.dumps({'done':len(processed),'total':len(plan),
            'rows':sum(x['rows'] for x in processed)},indent=2),encoding='utf-8')
    df_counts=np.zeros(HASH_DIM,np.int64); counts=np.zeros((4,2,3),np.int64)
    cats={name:set() for name in CAT_FIELDS}; docs=0
    for item in processed:
        with np.load(NORM/(item['hour']+'.npz')) as saved:
            df_counts+=saved['df_counts']; counts+=saved['counts']
        docs+=item['training_docs']
        for name in CAT_FIELDS: cats[name].update(item['categories'][name])
    assert docs==int(counts[0,:,:2].sum()) and np.max(df_counts)<=docs
    idf=(np.log((1+docs)/(1+df_counts))+1).astype(np.float32)
    np.save(FULL/'idf.npy',idf)
    rows=[]
    for s,split in enumerate(SPLIT_NAMES):
        for h,host in enumerate(sorted(HOSTS)):
            for label in range(3): rows.append({'split':split,'host':host,'label':label,'rows':int(counts[s,h,label])})
    pd.DataFrame(rows).to_csv(OUT/'dedale_split_counts.csv',index=False,encoding='utf-8-sig')
    summary={'version':PREP_VERSION,'total_rows':int(counts.sum()),'training_docs':docs,
        'counts':counts.tolist(),'hash_dimensions':HASH_DIM,'projection_dimensions':TEXT_DIM,
        'parent_hint_rows':sum(x['parent_hint_rows'] for x in processed),
        'categories':{k:sorted(v) for k,v in cats.items()},
        'parts':[{'hour':x['hour'],'rows':x['rows']} for x in processed],
        'sampling_probability':1.0,'fit_training_row_limit':None}
    (FULL/'prepared_manifest.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    (OUT/'preprocessing_audit.json').write_text(json.dumps({k:v for k,v in summary.items() if k not in ['parts','categories']},indent=2),encoding='utf-8')
    print('FULL NORMALIZATION / IDF COMPLETE',summary['total_rows'],flush=True)
    return summary

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    from full_extract import HOSTS
    prepare_all()
