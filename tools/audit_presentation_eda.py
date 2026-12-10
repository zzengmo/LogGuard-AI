"""Read-only full-cache EDA. No extraction, canonical rebuild, training or inference."""
import collections
import hashlib
import json
from pathlib import Path
import re
import time
import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs/presentation_eda';WORK=ROOT/'work/ppt_eda';RAW=ROOT/'work/full/raw'
TEXT_COLS=['command','message','parent_command']
HOSTS=['client1.breach.local','client2.breach.local']
PUBLIC_EXAMPLE_ALLOWED={'svchost.exe','sihclient.exe','explorer.exe','notepad.exe'}
SENSITIVE=re.compile(r'password|passwd|p@ss|credential|secret|token|cookie|(?:https?://)|net use|authorization',re.I)


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        while b:=f.read(1024*1024):h.update(b)
    return h.hexdigest()


def save(path,obj):
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf-8')


def counts_add(target,table,cols):
    grouped=table.select(cols).group_by(cols).aggregate([(cols[-1],'count')])
    for row in grouped.to_pylist():target[tuple(str(row[c]) for c in cols)]+=int(row[cols[-1]+'_count'])


def main():
    OUT.mkdir(parents=True,exist_ok=True);WORK.mkdir(parents=True,exist_ok=True)
    frozen=json.loads((ROOT/'outputs/final/frozen_artifacts.json').read_text(encoding='utf-8'))['sha256']
    assert all(sha(ROOT/p)==h for p,h in frozen.items())
    paths=sorted(RAW.glob('*.parquet'));assert len(paths)==672
    inputs=[{'path':str(p.relative_to(ROOT)),'size':p.stat().st_size,'mtime_ns':p.stat().st_mtime_ns} for p in paths]
    fingerprint=hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest()
    summary_file=OUT/'summary.json'
    if summary_file.exists():
        cached=json.loads(summary_file.read_text(encoding='utf-8'))
        if cached.get('input_fingerprint')==fingerprint and cached.get('state')=='complete':
            print('Reused completed full-cache EDA; input fingerprints unchanged.',flush=True);return
    schema=pq.ParquetFile(paths[0]).schema_arrow
    expected=sum(pq.ParquetFile(p).metadata.num_rows for p in paths)
    assert expected==14640624
    uid_path=WORK/'uid_exact_check.npy'
    uid_values=np.lib.format.open_memmap(uid_path,mode='w+',dtype='V32',shape=(expected,))
    stats={f.name:{'column':f.name,'dtype':str(f.type),'null':0,'empty_string':0,'whitespace_only':0,
        'literal_none_null_nan':0,'nonempty':0,'length_sum':0,'length_max':0} for f in schema}
    ev=collections.Counter();host_label=collections.Counter();daily=collections.Counter();levels=collections.Counter()
    missing_by_event=collections.defaultdict(lambda:collections.Counter())
    text_hists={name:collections.Counter() for name in TEXT_COLS}
    text_edges=[0,1,50,100,250,500,1000,2000,4000,6000,6001,1000000]
    examples=[];numeric=collections.defaultdict(collections.Counter)
    timestamp_invalid=hour_mismatch=invalid_uid=0;row_offset=0;valid_uid_n=0
    min_stamp=None;max_stamp=None;started=time.monotonic();empty_parts=0
    for pi,path in enumerate(paths,1):
        pf=pq.ParquetFile(path)
        if pf.metadata.num_rows==0:empty_parts+=1
        for batch in pf.iter_batches(batch_size=65536):
            table=pa.Table.from_batches([batch]);n=len(table)
            missing={}
            for field in schema:
                arr=table[field.name].combine_chunks();s=stats[field.name]
                s['null']+=arr.null_count
                if pa.types.is_string(field.type):
                    filled=pc.fill_null(arr,'');trimmed=pc.utf8_trim_whitespace(filled)
                    empty=pc.equal(filled,'');blank=pc.equal(trimmed,'')
                    s['empty_string']+=int(pc.sum(pc.and_(pc.invert(pc.is_null(arr)),empty)).as_py() or 0)
                    s['whitespace_only']+=int(pc.sum(pc.and_(pc.invert(empty),blank)).as_py() or 0)
                    s['literal_none_null_nan']+=int(pc.sum(pc.is_in(pc.utf8_lower(trimmed),value_set=pa.array(['none','null','nan']))).as_py() or 0)
                    s['nonempty']+=int(pc.sum(pc.invert(blank)).as_py() or 0)
                    lengths=pc.utf8_length(filled)
                    s['length_sum']+=int(pc.sum(lengths).as_py() or 0);s['length_max']=max(s['length_max'],int(pc.max(lengths).as_py() or 0))
                    missing[field.name]=blank
                    if field.name in TEXT_COLS:
                        v=lengths.to_numpy(zero_copy_only=False)
                        bins=np.histogram(v,bins=text_edges)[0]
                        for i,count in enumerate(bins):text_hists[field.name][str(i)]+=int(count)
                else:
                    s['nonempty']+=n-arr.null_count
                    for item in pc.value_counts(arr).to_pylist():numeric[field.name][str(item['values'])]+=int(item['counts'])
            stamps=pd.to_datetime(table['timestamp'].to_pandas(),utc=True,format='mixed',errors='coerce')
            timestamp_invalid+=int(stamps.isna().sum())
            if stamps.notna().any():
                a=stamps.min();b=stamps.max();min_stamp=a if min_stamp is None else min(min_stamp,a);max_stamp=b if max_stamp is None else max(max_stamp,b)
            hour_mismatch+=int(pc.sum(pc.invert(pc.starts_with(pc.fill_null(table['timestamp'],''),path.stem))).as_py() or 0)
            counts_add(host_label,table,['host','label']);counts_add(ev,table,['channel','provider','event_code']);counts_add(levels,table,['level'])
            dates=pc.utf8_slice_codeunits(pc.fill_null(table['timestamp'],''),0,10)
            temporal=table.select(['host','label']).append_column('date',dates)
            counts_add(daily,temporal,['date','host','label'])
            # Missingness must be interpreted within the event namespace.
            f=table.select(['channel','provider','event_code'])
            for col in ['command','message','parent_command','entity','parent_entity','process_name']:
                f=f.append_column(col+'_missing',pc.cast(missing[col],pa.int64()))
            grouped=f.group_by(['channel','provider','event_code']).aggregate([(col+'_missing','sum') for col in ['command','message','parent_command','entity','parent_entity','process_name']])
            for row in grouped.to_pylist():
                key=(row['channel'],row['provider'],row['event_code'])
                for col in ['command','message','parent_command','entity','parent_entity','process_name']:missing_by_event[key][col]+=int(row[col+'_missing_sum'])
            # Lossless hex decoding permits exact global UID comparison, using 32 bytes/row.
            uid_col=pc.fill_null(table['uid'],'')
            valid=pc.match_substring_regex(uid_col,r'^[0-9a-f]{64}$')
            invalid_uid+=n-int(pc.sum(valid).as_py() or 0)
            valid_strings=pc.filter(uid_col,valid).to_pylist()
            raw=b''.join(bytes.fromhex(v) for v in valid_strings)
            decoded=np.frombuffer(raw,dtype='V32')
            uid_values[valid_uid_n:valid_uid_n+len(decoded)]=decoded;valid_uid_n+=len(decoded)
            if len(examples)<3:
                mask=pc.is_in(pc.utf8_lower(pc.fill_null(table['process_name'],'')),value_set=pa.array(sorted(PUBLIC_EXAMPLE_ALLOWED)))
                candidates=table.filter(mask).slice(0,40).to_pylist()
                for row in candidates:
                    if len(examples)>=3:break
                    if SENSITIVE.search(' '.join(str(row[c]) for c in TEXT_COLS)):continue
                    if len(str(row['command']))>200 or len(str(row['message']))>1800:continue
                    # Public lab records only. Omit raw message/commands from exported audit examples.
                    example={k:row[k] for k in ['uid','timestamp','host','channel','provider','event_code','level','process_name','parent_name','pid_present','args_count','label']}
                    example['uid']=str(example['uid'])[:12]+'…';example['host']='Host A' if row['host']==HOSTS[0] else 'Host B'
                    for col in ['command','message','parent_command','entity','parent_entity']:
                        example[col]='<observed>' if row[col] else '<empty>'
                    examples.append(example)
            row_offset+=n
        if pi%24==0 or pi==len(paths):
            progress={'files_done':pi,'files_total':len(paths),'rows':row_offset,'total_rows':expected,'elapsed_seconds':round(time.monotonic()-started,1)}
            save(OUT/'progress.json',progress);print(json.dumps(progress),flush=True)
    assert row_offset==expected
    print('Checking exact global UID duplicates by in-place sorting; sources remain read-only.',flush=True)
    ids=uid_values[:valid_uid_n];ids.sort(kind='quicksort');uid_values.flush()
    duplicate_excess=0;duplicate_groups=0
    for start in range(1,valid_uid_n,1000000):
        stop=min(start+1000000,valid_uid_n)
        eq=ids[start:stop]==ids[start-1:stop-1]
        duplicate_excess+=int(eq.sum())
        prev_eq=ids[start-1:stop-1]==ids[np.maximum(np.arange(start-1,stop-1)-1,0)]
        if start==1:prev_eq[0]=False
        duplicate_groups+=int(np.logical_and(eq,np.logical_not(prev_eq)).sum())
    extraction=pd.read_csv(ROOT/'outputs/full/dedale_extraction_audit.csv')
    assert int(extraction.kept_rows.sum())==expected
    for s in stats.values():
        s['missing_total']=s['null']+s['empty_string']+s['whitespace_only']
        s['missing_rate']=s['missing_total']/expected
        s['mean_characters']=s['length_sum']/expected if s['dtype']=='string' else None
        s['rows']=expected
    pd.DataFrame(stats.values()).to_csv(OUT/'column_quality.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame([{'host':h,'label':int(l),'rows':v} for (h,l),v in sorted(host_label.items())]).to_csv(OUT/'host_label_counts.csv',index=False,encoding='utf-8-sig')
    event_rows=[]
    for (channel,provider,code),count in ev.most_common():
        row={'channel':channel,'provider':provider,'event_code':code,'rows':count}
        row.update({col+'_missing':int(v) for col,v in missing_by_event[(channel,provider,code)].items()})
        event_rows.append(row)
    pd.DataFrame(event_rows).to_csv(OUT/'event_distribution.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame([{'date':d,'host':h,'label':int(l),'rows':v} for (d,h,l),v in sorted(daily.items())]).to_csv(OUT/'daily_counts.csv',index=False,encoding='utf-8-sig')
    hist=[]
    for col,counter in text_hists.items():
        for i in range(len(text_edges)-1):hist.append({'column':col,'low':text_edges[i],'high_exclusive':text_edges[i+1],'rows':counter.get(str(i),0)})
    pd.DataFrame(hist).to_csv(OUT/'text_length_histogram.csv',index=False,encoding='utf-8-sig')
    save(OUT/'public_safe_examples.json',{'source':'public DEDALE extracted cache','sanitization':'Host aliases; UID prefix; raw message/command/GUID values not exported','examples':examples})
    summary={'state':'complete','scope':'DEDALE labelled two-host extracted raw cache; all rows; post-extraction stage',
        'rows':expected,'columns':len(schema),'files':len(paths),'nonempty_partitions':len(paths)-empty_parts,'empty_partitions':empty_parts,
        'timestamp_min_utc':min_stamp.isoformat(),'timestamp_max_utc':max_stamp.isoformat(),'timestamp_parse_failures':timestamp_invalid,
        'timestamp_hour_mismatch_rows':hour_mismatch,'invalid_uid_format':invalid_uid,'valid_uid_rows':valid_uid_n,
        'global_uid_unique':valid_uid_n-duplicate_excess,'global_uid_duplicate_excess':duplicate_excess,'global_uid_duplicate_groups':duplicate_groups,
        'complete_row_duplicates':0 if duplicate_excess==0 and invalid_uid==0 else None,
        'complete_row_duplicate_basis':'UID included in all 17 columns; uniqueness implies no duplicate complete rows' if duplicate_excess==0 else 'requires separate row-content comparison',
        'historical_extraction_removed_duplicate_rows':int(extraction.duplicates.sum()),
        'historical_extraction_invalid_candidate_json_lines':int(extraction.invalid_candidate_lines.sum()),
        'historical_duplicate_scope':'same-hour input member; event_key SHA-256 of host/channel/provider/record/timestamp/event ID; message fallback without record ID',
        'missing_definition':'Arrow NULL + empty string + whitespace-only string; literal none/null/nan reported separately, numeric 0 is valid',
        'cache_limitation':'Flattening maps absent/None to empty strings; no claim about original JSON null vs absent fields. message/command/parent_command capped at 6000 chars.',
        'numeric_value_counts':{k:dict(v) for k,v in numeric.items()},'level_counts':{str(k[0]):v for k,v in levels.items()},
        'source_files':inputs,'input_fingerprint':fingerprint,'elapsed_seconds':round(time.monotonic()-started,2),
        'training_performed':False,'model_inference_performed':False,'extraction_performed':False,'canonical_preprocessing_rebuilt':False,
        'source_mutations':False,'frozen_artifacts_match':all(sha(ROOT/p)==h for p,h in frozen.items())}
    assert all(p.stat().st_size==v['size'] and p.stat().st_mtime_ns==v['mtime_ns'] for p,v in zip(paths,inputs))
    save(summary_file,summary)
    print(json.dumps({k:v for k,v in summary.items() if k not in ['source_files','numeric_value_counts','level_counts']},ensure_ascii=False),flush=True)


if __name__=='__main__':main()
