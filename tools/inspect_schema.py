from pathlib import Path
import json, zipfile, bz2, collections, sys
sys.stdout.reconfigure(encoding='utf-8')
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'work' / 'inspection'
with zipfile.ZipFile(ROOT/'system_logs_labels.zip') as z:
    for n in z.namelist():
        if not n.endswith('.jsonl'): continue
        rows=[json.loads(x) for x in z.open(n)]
        counts=collections.Counter((x['@timestamp'][:13], x.get('host',{}).get('name','')) for x in rows)
        print(n, len(rows), json.dumps(counts.most_common(30),ensure_ascii=False))
        print('sample', json.dumps(rows[0],ensure_ascii=False)[:6500])
        (OUT/(n.split('/')[-2]+'_'+n.split('/')[-1]+'.summary.json')).write_text(json.dumps({'n':len(rows),'hours':{'|'.join(k):v for k,v in sorted(counts.items())}, 'sample':rows[0]},ensure_ascii=False,indent=2),encoding='utf-8')
with zipfile.ZipFile(ROOT/'system_logs_winlogbeat.zip') as z:
    names=sorted([n for n in z.namelist() if '2025-01-06T10_' in n or '2024-12-23T10_' in n])
    for n in names:
        print('shard',n)
        with z.open(n) as s, bz2.open(s,'rt',encoding='utf-8') as f:
            for i,line in enumerate(f):
                if i>=2: break
                print(line[:6500])
try:
    import pyarrow.parquet as pq
    for p in ROOT.glob('*.parquet'):
        pf=pq.ParquetFile(p)
        print(p.name, pf.metadata.num_rows, 'groups',pf.num_row_groups)
        print(pf.schema_arrow)
        df=next(pf.iter_batches(batch_size=3)).to_pandas()
        (OUT/(p.stem+'_schema.txt')).write_text(str(pf.schema_arrow)+'\n'+df.to_string(),encoding='utf-8')
        print(df.to_string())
except ImportError: print('pyarrow not installed yet')
