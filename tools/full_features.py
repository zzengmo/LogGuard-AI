"""전 기간 이벤트를 디스크 특징 행렬로 변환한다. 학습 데이터를 표집하지 않는다."""
from pathlib import Path
import collections, gc, hashlib, json, os, sys, time
import joblib
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy import sparse
from sklearn.preprocessing import normalize
from sklearn.random_projection import SparseRandomProjection
from full_prepare import ROOT,FULL,NORM,OUT,HASH_DIM,TEXT_DIM,CAT_FIELDS,SPLIT_NAMES,SEED,hashing_vectorizer

FEATURES=FULL/'features'; FEATURES.mkdir(parents=True,exist_ok=True)
SPARSE_CACHE=FULL/'sparse'; SPARSE_CACHE.mkdir(parents=True,exist_ok=True)
FEATURE_VERSION='full-features-v1'
HORIZON_NS=600_000_000_000

def hashed_tfidf(texts,idf):
    """전체 학습 문서에서 구한 버킷 IDF를 사용한다. 중복 문자열 계산은 정확히 공유한다."""
    codes,unique=pd.factorize(pd.Series(texts,dtype=str),sort=False)
    counts=hashing_vectorizer().transform(unique).tocsr()
    counts.data=np.log(counts.data)+1
    counts=counts.multiply(idf).tocsr()
    normalize(counts,norm='l2',copy=False)
    return counts[codes].tocsr()

def make_category_maps(categories):
    maps={}; offset=0
    for field in CAT_FIELDS:
        maps[field]={value:offset+i for i,value in enumerate(categories[field])}
        offset+=len(categories[field])
    assert offset<32767
    return maps,offset+2

def encode_structure(frame,maps):
    codes=np.column_stack([frame[field].astype(str).map(maps[field]).fillna(-1).to_numpy(dtype=np.int16)
                           for field in CAT_FIELDS])
    numeric=np.column_stack([np.log1p(np.clip(frame.args_count.to_numpy(dtype=float),0,200))/np.log1p(200),
                              frame.pid_present.to_numpy(dtype=float)]).astype(np.float32)
    return codes,numeric

def sparse_structure(codes,numeric,dim):
    n=len(codes); rows=np.repeat(np.arange(n),codes.shape[1]); cols=codes.ravel(); valid=cols>=0
    result=sparse.csr_matrix((np.ones(valid.sum(),np.float32),(rows[valid],cols[valid])),shape=(n,dim))
    extra=sparse.csr_matrix((numeric.ravel(),(np.repeat(np.arange(n),2),np.tile([dim-2,dim-1],n))),shape=(n,dim))
    return (result+extra).tocsr()

def open_array(name,dtype,shape,mode='w+'):
    return np.lib.format.open_memmap(FEATURES/(name+'.npy'),mode=mode,dtype=dtype,shape=shape)

def create_feature_store():
    manifest=json.loads((FULL/'prepared_manifest.json').read_text(encoding='utf-8'))
    completed=FEATURES/'manifest.json'
    signature=hashlib.sha256((FULL/'prepared_manifest.json').read_bytes()+FEATURE_VERSION.encode()).hexdigest()
    if completed.exists():
        saved=json.loads(completed.read_text(encoding='utf-8'))
        if saved['signature']==signature: return saved
        raise RuntimeError('특징 캐시 버전이 달라졌습니다.')
    n=manifest['total_rows']; hmax=manifest['parent_hint_rows']; idf=np.load(FULL/'idf.npy')
    maps,sdim=make_category_maps(manifest['categories'])
    projector=SparseRandomProjection(n_components=TEXT_DIM,density=.1,random_state=SEED,dense_output=True)
    projector.fit(sparse.csr_matrix((1,HASH_DIM),dtype=np.float32))
    projector.components_=projector.components_.astype(np.float32)
    checkpoint_path=FEATURES/'checkpoint.joblib'
    checkpoint=joblib.load(checkpoint_path) if checkpoint_path.exists() else None
    if checkpoint is not None: assert checkpoint['signature']==signature
    mode='r+' if checkpoint is not None else 'w+'
    specs={'text':(np.float16,(n,TEXT_DIM)),'cats':(np.int16,(n,len(CAT_FIELDS))),
      'numeric':(np.float16,(n,2)),'label':(np.int8,(n,)),'split':(np.uint8,(n,)),
      'host':(np.uint8,(n,)),'timestamp':(np.int64,(n,)),'text_hash':(np.uint64,(n,)),
      'uid_prefix':(np.uint32,(n,)),'seq':(np.int32,(n,5)),'gaps':(np.float16,(n,5)),
      'parent':(np.int32,(n,)),'hint':(np.int32,(n,)),'hint_text':(np.float16,(max(hmax,1),TEXT_DIM))}
    arrays={name:open_array(name,dtype,shape,mode=mode) for name,(dtype,shape) in specs.items()}
    if checkpoint is None:
        arrays['seq'][:]=-1; arrays['gaps'][:]=0; arrays['parent'][:]=-1; arrays['hint'][:]=-1
    offset=0; hint_ptr=0; sums=np.zeros(TEXT_DIM,np.float64); squares=np.zeros(TEXT_DIM,np.float64)
    train_docs=0; blocks=[]; part_spans=[]; context_rows=parent_rows=any_parent_rows=0
    histories={0:collections.deque(maxlen=5),1:collections.deque(maxlen=5)}
    latest={}; relations={}; current_split=-1; pending=[]; pending_stamp=None
    started=time.monotonic()
    resume_part=-1
    if checkpoint is not None:
        offset=checkpoint['offset']; hint_ptr=checkpoint['hint_ptr']; sums=checkpoint['sums']; squares=checkpoint['squares']
        train_docs=checkpoint['train_docs']; blocks=checkpoint['blocks']; part_spans=checkpoint['part_spans']
        context_rows=checkpoint['context_rows']; parent_rows=checkpoint['parent_rows']; any_parent_rows=checkpoint['any_parent_rows']
        histories=checkpoint['histories']; latest=checkpoint['latest']; relations=checkpoint['relations']
        current_split=checkpoint['current_split']; pending=checkpoint['pending']; pending_stamp=checkpoint['pending_stamp']
        resume_part=checkpoint['part_number']

    def commit_pending():
        for i,host,entity,parent_entity,hint_idx,stamp,split in pending:
            histories[host].append((i,stamp))
            if entity:
                latest[(host,entity)]=(i,stamp)
                if parent_entity or hint_idx>=0: relations[(host,entity)]=(parent_entity,hint_idx,stamp)
        pending.clear()

    for part_number,part in enumerate(manifest['parts']):
        if part_number<=resume_part: continue
        hour=part['hour']; frame=pd.read_parquet(NORM/(hour+'.parquet'))
        if frame.empty: continue
        frame=frame.sort_values(['timestamp','host','uid'],kind='stable').reset_index(drop=True)
        assert len(frame)==part['rows'] and frame.uid.is_unique
        start=offset; stop=offset+len(frame); ts=frame.timestamp.dt.as_unit('ns').astype('int64').to_numpy()
        arrays['seq'][start:stop]=-1; arrays['gaps'][start:stop]=0
        arrays['parent'][start:stop]=-1; arrays['hint'][start:stop]=-1
        split=frame.split_code.to_numpy(dtype=np.uint8); host=(frame.host!='client1.breach.local').to_numpy(dtype=np.uint8)
        arrays['timestamp'][start:stop]=ts; arrays['split'][start:stop]=split; arrays['host'][start:stop]=host
        arrays['label'][start:stop]=frame.label.to_numpy(dtype=np.int8)
        arrays['text_hash'][start:stop]=pd.util.hash_pandas_object(frame.text,index=False).to_numpy(dtype=np.uint64)
        arrays['uid_prefix'][start:stop]=np.fromiter((int(uid[:8],16) for uid in frame.uid),dtype=np.uint32,count=len(frame))
        codes,numeric=encode_structure(frame,maps)
        arrays['cats'][start:stop]=codes; arrays['numeric'][start:stop]=numeric.astype(np.float16)
        own_hints=np.full(len(frame),-1,np.int32)
        for local in range(0,len(frame),3000):
            end=min(local+3000,len(frame)); sub=frame.iloc[local:end]
            tx=hashed_tfidf(sub.text,idf)
            cache_name=f'block_{start+local:010d}.npz'
            sparse.save_npz(SPARSE_CACHE/cache_name,tx,compressed=True)
            block={'start':start+local,'stop':start+end,'hour':hour,'split':int(split[local]),'path':cache_name}
            blocks.append(block)
            projected=projector.transform(tx).astype(np.float16)
            arrays['text'][start+local:start+end]=projected
            train=(sub.split_code.to_numpy()==0)&sub.label.isin([0,1]).to_numpy()
            if train.any():
                values=projected[train].astype(np.float64)
                sums+=values.sum(0); squares+=(values*values).sum(0); train_docs+=int(train.sum())
            present=sub.parent_text.str.len().to_numpy()>0
            if present.any():
                hints=projector.transform(hashed_tfidf(sub.parent_text.iloc[np.flatnonzero(present)],idf)).astype(np.float16)
                count=len(hints); arrays['hint_text'][hint_ptr:hint_ptr+count]=hints
                own_hints[local+np.flatnonzero(present)]=np.arange(hint_ptr,hint_ptr+count,dtype=np.int32)
                hint_ptr+=count
        for local,row in enumerate(frame[['entity','parent_entity']].itertuples(index=False,name=None)):
            i=start+local; stamp=int(ts[local]); h=int(host[local]); s=int(split[local])
            entity,parent_entity=row; own_hint=int(own_hints[local])
            if s!=current_split:
                commit_pending(); histories={0:collections.deque(maxlen=5),1:collections.deque(maxlen=5)}
                latest.clear(); relations.clear(); current_split=s; pending_stamp=None
            if pending_stamp is not None and stamp!=pending_stamp: commit_pending()
            pending_stamp=stamp
            history=[(j,t) for j,t in histories[h] if 0<stamp-t<=HORIZON_NS]
            if history:
                ids=[j for j,_ in history]; dt=[(stamp-t)/1e9 for _,t in history]
                arrays['seq'][i,-len(ids):]=ids
                arrays['gaps'][i,-len(ids):]=np.log1p(dt)/np.log1p(600)
                context_rows+=1
            relation=relations.get((h,entity)) if entity else None
            if relation is not None:
                known_parent,known_hint,discovered=relation
                assert discovered<stamp
                if not parent_entity: parent_entity=known_parent
                if own_hint<0: own_hint=known_hint
            candidate=latest.get((h,parent_entity)) if parent_entity else None
            if candidate is not None:
                parent_i,parent_stamp=candidate
                if 0<stamp-parent_stamp<=HORIZON_NS:
                    assert int(arrays['split'][parent_i])==s and int(arrays['host'][parent_i])==h
                    arrays['parent'][i]=parent_i; parent_rows+=1
            arrays['hint'][i]=own_hint
            if arrays['parent'][i]>=0 or own_hint>=0: any_parent_rows+=1
            pending.append((i,h,entity,parent_entity,own_hint,stamp,s))
        offset=stop
        part_spans.append({'hour':hour,'start':start,'stop':stop,'split':int(split[0])})
        # GUID 최근 이벤트는 10분 밖이면 제거한다. 자식의 관측된 부모 메타데이터는 별도로 보존한다.
        if len(latest)>50000: latest={k:v for k,v in latest.items() if int(ts[-1])-v[1]<=HORIZON_NS}
        if len(relations)>100000: relations={k:v for k,v in relations.items() if int(ts[-1])-v[2]<=86_400_000_000_000}
        for array in arrays.values(): array.flush()
        state={'signature':signature,'part_number':part_number,'offset':offset,'hint_ptr':hint_ptr,
            'sums':sums,'squares':squares,'train_docs':train_docs,'blocks':blocks,'part_spans':part_spans,
            'context_rows':context_rows,'parent_rows':parent_rows,'any_parent_rows':any_parent_rows,
            'histories':histories,'latest':latest,'relations':relations,'current_split':current_split,
            'pending':pending,'pending_stamp':pending_stamp}
        joblib.dump(state,FEATURES/'checkpoint.partial.joblib')
        os.replace(FEATURES/'checkpoint.partial.joblib',checkpoint_path)
        (OUT/'feature_progress.json').write_text(json.dumps({'parts_done':part_number+1,'parts_total':len(manifest['parts']),
            'rows':offset,'total_rows':n,'elapsed_seconds':round(time.monotonic()-started)},indent=2),encoding='utf-8')
        print(f'features {hour}: total={offset:,}/{n:,}',flush=True)
        del frame; gc.collect()
    commit_pending()
    assert offset==n and hint_ptr==hmax and train_docs==manifest['training_docs']
    mean=sums/train_docs; scale=np.sqrt(np.maximum(squares/train_docs-mean*mean,1e-6))
    prep={'idf':idf,'projector':projector,'category_maps':maps,'struct_dim':sdim,'text_dim':TEXT_DIM,
          'text_mean':mean.astype(np.float32),'text_scale':scale.astype(np.float32),
          'hash_dimensions':HASH_DIM,'pipeline_version':FEATURE_VERSION,'sequence_length':5,'horizon_seconds':600,
          'sampling_probability':1.0,'normalization_version':'normalized-full-v2-parent-separate'}
    joblib.dump(prep,FEATURES/'preprocessing.joblib')
    summary={'signature':signature,'rows':n,'hint_rows':hmax,'training_docs':train_docs,
        'struct_dimensions':sdim,'text_dimensions':TEXT_DIM,'blocks':blocks,'parts':part_spans,
        'previous_context_coverage':context_rows/n,'parent_guid_coverage':parent_rows/n,
        'parent_any_coverage':any_parent_rows/n,'elapsed_seconds':time.monotonic()-started}
    completed.write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    (OUT/'feature_audit.json').write_text(json.dumps({k:v for k,v in summary.items() if k not in ['blocks','parts','signature']},indent=2),encoding='utf-8')
    print('FULL FEATURE STORE COMPLETE',n,flush=True)
    return summary

class FullFeatureStore:
    """디스크 배열에서 필요한 행만 읽는다. 전 이벤트의 밀집 행렬을 메모리에 만들지 않는다."""
    def __init__(self):
        self.manifest=json.loads((FEATURES/'manifest.json').read_text(encoding='utf-8'))
        self.prep=joblib.load(FEATURES/'preprocessing.joblib')
        self.arrays={name:np.load(FEATURES/(name+'.npy'),mmap_mode='r') for name in
            ['text','cats','numeric','label','split','host','timestamp','text_hash','uid_prefix','seq','gaps','parent','hint','hint_text']}
        self.dim=self.prep['text_dim']+self.prep['struct_dim']
        self.n=self.manifest['rows']
    def current(self,indices,use_text=True):
        indices=np.asarray(indices,dtype=np.int64); a=self.arrays
        # 신경망 배치는 한 번 할당한 배열에 직접 one-hot을 넣어 희소->밀집 중간 복사를 줄인다.
        result=np.zeros((len(indices),self.dim),np.float32)
        if use_text:
            result[:,:TEXT_DIM]=np.clip((a['text'][indices].astype(np.float32)-self.prep['text_mean'])/self.prep['text_scale'],-8,8)
        codes=a['cats'][indices]; rows=np.repeat(np.arange(len(indices)),codes.shape[1]); cols=codes.ravel()
        valid=cols>=0; result[rows[valid],TEXT_DIM+cols[valid]]=1
        result[:,-2:]=a['numeric'][indices].astype(np.float32)
        return result
    def batch(self,indices,use_time=True,use_parent=True,use_text=True):
        indices=np.asarray(indices,dtype=np.int64); a=self.arrays
        current=self.current(indices,use_text=use_text)
        previous=a['seq'][indices] if use_time else np.full((len(indices),1),-1,np.int32)
        valid=previous>=0; history=np.zeros((len(indices),previous.shape[1],self.dim),np.float32)
        if valid.any(): history[valid]=self.current(previous[valid],use_text=use_text)
        parent=np.zeros_like(current)
        parent_ids=a['parent'][indices] if use_parent else np.full(len(indices),-1,np.int32)
        linked=parent_ids>=0
        if linked.any(): parent[linked]=self.current(parent_ids[linked],use_text=use_text)
        hints=a['hint'][indices] if use_parent else np.full(len(indices),-1,np.int32)
        direct=(~linked)&(hints>=0)
        if direct.any() and use_text: parent[direct,:TEXT_DIM]=np.clip((a['hint_text'][hints[direct]].astype(np.float32)-self.prep['text_mean'])/self.prep['text_scale'],-8,8)
        parent_mask=(linked|direct).astype(np.float32)
        gap=a['gaps'][indices].astype(np.float32) if use_time else np.zeros((len(indices),1),np.float32)
        return (current,history,parent,parent_mask,gap,valid.astype(np.float32),
                (a['label'][indices]==1).astype(np.float32))
    def split_range(self,code):
        parts=[p for p in self.manifest['parts'] if p['split']==code]
        return parts[0]['start'],parts[-1]['stop']
    def iter_indices(self,code,batch_size=2048,shuffle=False,seed=42):
        start,stop=self.split_range(code); starts=np.arange(start,stop,batch_size,dtype=np.int64)
        rng=np.random.default_rng(seed)
        if shuffle: rng.shuffle(starts)
        for lo in starts:
            indices=np.arange(lo,min(lo+batch_size,stop),dtype=np.int64)
            indices=indices[self.arrays['label'][indices]!=2]
            if shuffle: rng.shuffle(indices)
            if len(indices): yield indices

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    while not (FULL/'prepared_manifest.json').exists(): time.sleep(2)
    create_feature_store()
