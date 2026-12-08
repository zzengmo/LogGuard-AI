"""모든 학습 행을 사용하는 선형/GRU 학습. 체크포인트와 실제 노출 행 수를 보존한다."""
from pathlib import Path
import copy, gc, hashlib, json, math, os, random, sys, time
import joblib
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.linear_model import SGDClassifier
from sklearn.metrics import average_precision_score
from full_features import ROOT,FULL,OUT,FEATURES,SPARSE_CACHE,FullFeatureStore,sparse_structure
GPU_PACKAGES=ROOT/'.gpu-packages'
if (GPU_PACKAGES/'torch'/'__init__.py').exists() and 'torch' not in sys.modules:
    sys.path.insert(0,str(GPU_PACKAGES))
import torch
from torch import nn
from full_prepare import TEXT_DIM,SEED,SPLIT_NAMES

MODELS=OUT/'models'; MODELS.mkdir(parents=True,exist_ok=True)
TRAIN_VERSION='full-training-v2-cuda-support'
LINEAR_EPOCHS=3
NEURAL_EPOCHS=3
TRAIN_BATCH=4096
POSITIVE_REPLAY=16
torch.set_num_threads(4)
DEVICE=torch.device('cuda' if torch.cuda.is_available() and os.environ.get('LOGGUARD_FORCE_CPU')!='1' else 'cpu')
torch.set_float32_matmul_precision('highest')
if DEVICE.type=='cuda':
    torch.backends.cudnn.benchmark=False
    torch.backends.cudnn.deterministic=True
    torch.backends.cudnn.allow_tf32=False

class FullContextNet(nn.Module):
    """입력/부모 32차원 투영과 과거 GRU 16차원을 결합하는 작은 신경망."""
    def __init__(self,input_dim,text_dim=TEXT_DIM,use_time=True,use_parent=True,use_text=True):
        super().__init__()
        self.use_time=use_time; self.use_parent=use_parent; self.use_text=use_text; self.text_dim=text_dim
        self.encoder=nn.Sequential(nn.Linear(input_dim,32),nn.LayerNorm(32),nn.ReLU(),nn.Dropout(.1))
        self.gru=nn.GRU(33,16,batch_first=True)
        self.head=nn.Sequential(nn.Linear(32+16+32+2,32),nn.ReLU(),nn.Dropout(.1),nn.Linear(32,1))
    def forward(self,current,history,parent,parent_mask,gaps,history_mask):
        if not self.use_text:
            current=current.clone(); current[:,:self.text_dim]=0
            history=history.clone(); history[:,:,:self.text_dim]=0
            parent=parent.clone(); parent[:,:self.text_dim]=0
        cur=self.encoder(current)
        if self.use_time:
            encoded=self.encoder(history)*history_mask.unsqueeze(-1)
            recurrent,_=self.gru(torch.cat([encoded,gaps.unsqueeze(-1)],-1))
            temporal=recurrent[:,-1]*(history_mask.sum(1)>0).unsqueeze(-1)
            coverage=history_mask.mean(1)
        else:
            temporal=torch.zeros((len(cur),16),dtype=cur.dtype,device=cur.device); coverage=torch.zeros_like(parent_mask)
        if self.use_parent: par=self.encoder(parent)*parent_mask.unsqueeze(-1)
        else: par=torch.zeros_like(cur); parent_mask=torch.zeros_like(parent_mask)
        return self.head(torch.cat([cur,temporal,par,coverage[:,None],parent_mask[:,None]],1)).squeeze(1)

DEEP_CONFIGS={
    'deep_struct_current':dict(use_time=False,use_parent=False,use_text=False),
    'deep_current':dict(use_time=False,use_parent=False,use_text=True),
    'deep_time':dict(use_time=True,use_parent=False,use_text=True),
    'deep_parent':dict(use_time=False,use_parent=True,use_text=True),
    'deep_struct_context':dict(use_time=True,use_parent=True,use_text=False),
    'deep_full':dict(use_time=True,use_parent=True,use_text=True)}

def training_fingerprint(store,extra):
    text=json.dumps({'feature_signature':store.manifest['signature'],'training_version':TRAIN_VERSION,
        'linear_epochs':LINEAR_EPOCHS,'neural_epochs':NEURAL_EPOCHS,'batch':TRAIN_BATCH,
        'positive_replay':POSITIVE_REPLAY,**extra},sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()

def split_labels(store,code):
    lo,hi=store.split_range(code)
    labels=np.asarray(store.arrays['label'][lo:hi]); mask=labels!=2
    return labels[mask].astype(np.int8)

def neural_predict(model,store,code,batch_size=4096):
    values=[]; model.eval()
    device=next(model.parameters()).device
    with torch.inference_mode():
        for indices in store.iter_indices(code,batch_size=batch_size):
            batch=store.batch(indices,use_time=model.use_time,use_parent=model.use_parent,use_text=model.use_text)
            result=model(*[torch.from_numpy(x).to(device) for x in batch[:-1]]).cpu().numpy()
            values.append(result.astype(np.float64))
    return np.concatenate(values)

def positive_rows(store):
    lo,hi=store.split_range(0)
    return np.flatnonzero(store.arrays['label'][lo:hi]==1).astype(np.int64)+lo

def make_sgd(seed):
    # partial_fit으로 전체 자료를 순회한다. average는 배치 순서에 따른 변동을 줄인다.
    return SGDClassifier(loss='log_loss',alpha=1e-5,learning_rate='constant',eta0=.005,
                         average=True,random_state=seed)

def fit_linear_models(store,force=False):
    signature=training_fingerprint(store,{'kind':'linear'}); saved=MODELS/'linear_models.joblib'
    if saved.exists() and not force:
        bundle=joblib.load(saved)
        if bundle['signature']==signature:
            print('Reusing completed full-data linear models',flush=True); return bundle
    models={name:make_sgd(SEED) for name in ['structured_SGD','text_TFIDF_SGD','structured_text_SGD']}
    blocks=[b for b in store.manifest['blocks'] if b['split']==0
            and np.any(store.arrays['label'][b['start']:b['stop']]!=2)]
    positives=positive_rows(store)
    px=[]
    for block in blocks:
        local=np.flatnonzero(store.arrays['label'][block['start']:block['stop']]==1)
        if len(local): px.append(sparse.load_npz(SPARSE_CACHE/block['path'])[local])
    positive_text=sparse.vstack(px,format='csr')
    positive_struct=sparse_structure(store.arrays['cats'][positives],store.arrays['numeric'][positives].astype(np.float32),store.prep['struct_dim'])
    assert len(positives)==positive_text.shape[0]
    counts=json.loads((FULL/'prepared_manifest.json').read_text(encoding='utf-8'))['counts'][0]
    nneg=sum(x[0] for x in counts); npos=sum(x[1] for x in counts)
    effective_weight=nneg/(npos+POSITIVE_REPLAY*len(blocks))
    y_tune=split_labels(store,1); best={n:-1.0 for n in models}; best_models={}; history=[]
    for epoch in range(1,LINEAR_EPOCHS+1):
        rng=np.random.default_rng(SEED+epoch); order=rng.permutation(len(blocks)); seen=0; started=time.monotonic()
        for k,bidx in enumerate(order):
            b=blocks[int(bidx)]; ix=np.arange(b['start'],b['stop']); valid=store.arrays['label'][ix]!=2
            ix=ix[valid]; local=np.flatnonzero(valid); permutation=rng.permutation(len(ix)); ix=ix[permutation]; local=local[permutation]
            if not len(ix): continue
            tx=sparse.load_npz(SPARSE_CACHE/b['path'])[local]
            sx=sparse_structure(store.arrays['cats'][ix],store.arrays['numeric'][ix].astype(np.float32),store.prep['struct_dim'])
            y=(store.arrays['label'][ix]==1).astype(np.int64); seen+=len(ix)
            replay=rng.integers(len(positives),size=POSITIVE_REPLAY)
            tx=sparse.vstack([tx,positive_text[replay]],format='csr'); sx=sparse.vstack([sx,positive_struct[replay]],format='csr')
            y=np.r_[y,np.ones(len(replay),np.int64)]
            weight=np.where(y==1,.5*effective_weight,.5).astype(float)
            matrices={'structured_SGD':sx,'text_TFIDF_SGD':tx,'structured_text_SGD':sparse.hstack([sx,tx],format='csr')}
            for name in models: models[name].partial_fit(matrices[name],y,classes=np.array([0,1]),sample_weight=weight)
            if (k+1)%100==0:
                print(f'linear epoch={epoch} blocks={k+1}/{len(blocks)} original_rows={seen:,}',flush=True)
        assert seen==nneg+npos,(seen,nneg+npos)
        predictions=linear_predict(models,store,1)
        for name in models:
            ap=float(average_precision_score(y_tune,predictions[name]))
            history.append({'model':name,'seed':SEED,'epoch':epoch,'tune_ap':ap,'original_training_rows':seen,
                            'replayed_positive_rows':POSITIVE_REPLAY*len(blocks),'seconds':time.monotonic()-started})
            if ap>best[name]: best[name]=ap; best_models[name]=copy.deepcopy(models[name])
        pd.DataFrame(history).to_csv(OUT/'linear_training_history.csv',index=False)
        print(f'linear epoch {epoch} tune AP: '+str({n:round(float(average_precision_score(y_tune,predictions[n])),4) for n in models}),flush=True)
    bundle={'signature':signature,'models':best_models,'tune_ap':best,'positive_weight':effective_weight,
            'original_training_rows_per_epoch':nneg+npos,'epochs':LINEAR_EPOCHS,'sampling_probability':1.0}
    joblib.dump(bundle,saved); return bundle

def linear_predict(models,store,code):
    collected={name:[] for name in models}
    for b in store.manifest['blocks']:
        if b['split']!=code: continue
        ix=np.arange(b['start'],b['stop']); valid=store.arrays['label'][ix]!=2; ix=ix[valid]
        if not len(ix): continue
        tx=sparse.load_npz(SPARSE_CACHE/b['path'])[np.flatnonzero(valid)]
        sx=sparse_structure(store.arrays['cats'][ix],store.arrays['numeric'][ix].astype(np.float32),store.prep['struct_dim'])
        for name,model in models.items():
            matrix=sx if name=='structured_SGD' else tx if name=='text_TFIDF_SGD' else sparse.hstack([sx,tx],format='csr')
            collected[name].append(model.decision_function(matrix).astype(np.float64))
    return {name:np.concatenate(values) for name,values in collected.items()}

def fit_deep_model(store,name,config,seed=42,force=False):
    signature=training_fingerprint(store,{'name':name,'config':config,'seed':seed})
    dest=MODELS/(name+f'_seed{seed}.pt'); audit=MODELS/(name+f'_seed{seed}.json')
    if dest.exists() and audit.exists() and not force:
        meta=json.loads(audit.read_text())
        if meta['signature']==signature:
            model=FullContextNet(store.dim,**config).to(DEVICE)
            checkpoint=torch.load(dest,map_location='cpu',weights_only=True); model.load_state_dict(checkpoint['state_dict'])
            print('Reusing completed model',name,seed,flush=True); return model,meta
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    if DEVICE.type=='cuda': torch.cuda.manual_seed_all(seed)
    model=FullContextNet(store.dim,**config).to(DEVICE)
    optimizer=torch.optim.AdamW(model.parameters(),lr=.0005,weight_decay=.0005)
    positives=positive_rows(store); lo,hi=store.split_range(0)
    npos=len(positives); nneg=int(np.sum(store.arrays['label'][lo:hi]==0)); steps=math.ceil((hi-lo)/TRAIN_BATCH)
    positive_weight=nneg/(npos+POSITIVE_REPLAY*steps)
    loss_fn=nn.BCEWithLogitsLoss(pos_weight=torch.tensor(positive_weight,dtype=torch.float32,device=DEVICE))
    y_tune=split_labels(store,1); best_ap=-1.; best_state=None; history=[]; stale=0
    partial=dest.with_suffix('.partial.pt')
    if partial.exists() and not force:
        resume=torch.load(partial,map_location='cpu',weights_only=True)
        if resume['signature']==signature:
            model.load_state_dict(resume['model']); optimizer.load_state_dict(resume['optimizer'])
            best_ap=resume['best_ap']; best_state=resume['best_state']; history=resume['history']; stale=resume['stale']
            torch.random.set_rng_state(resume['torch_rng'])
            if DEVICE.type=='cuda' and resume.get('cuda_rng') is not None: torch.cuda.set_rng_state(resume['cuda_rng'])
    epochs=range(len(history)+1,NEURAL_EPOCHS+1) if not (len(history)>=2 and stale>=1) else []
    for epoch in epochs:
        model.train(); rng=np.random.default_rng(seed+100*epoch); seen=0; replayed=0; total_loss=0.; started=time.monotonic()
        for step,ix in enumerate(store.iter_indices(0,batch_size=TRAIN_BATCH,shuffle=True,seed=seed+epoch)):
            seen+=len(ix); replay=rng.choice(positives,size=POSITIVE_REPLAY,replace=True); replayed+=len(replay)
            indices=np.r_[ix,replay]
            batch=store.batch(indices,**config)
            tensors=[torch.from_numpy(x).to(DEVICE) for x in batch]
            optimizer.zero_grad(set_to_none=True); logits=model(*tensors[:-1])
            loss=loss_fn(logits,tensors[-1]); loss.backward(); nn.utils.clip_grad_norm_(model.parameters(),2.0); optimizer.step()
            total_loss+=float(loss.detach())*len(indices)
            if (step+1)%100==0:
                print(f'{name} seed={seed} epoch={epoch} batch={step+1}/{steps} original_rows={seen:,}',flush=True)
        assert seen==nneg+npos,(name,seen,nneg+npos)
        tune=neural_predict(model,store,1); ap=float(average_precision_score(y_tune,tune))
        history.append({'model':name,'seed':seed,'epoch':epoch,'train_loss':total_loss/(seen+replayed),
            'tune_ap':ap,'original_training_rows':seen,'replayed_positive_rows':replayed,'seconds':time.monotonic()-started})
        if ap>best_ap+1e-7:
            best_ap=ap; best_state=copy.deepcopy(model.state_dict()); stale=0
        else: stale+=1
        pd.DataFrame(history).to_csv(OUT/(name+f'_seed{seed}_history.csv'),index=False)
        torch.save({'signature':signature,'model':model.state_dict(),'optimizer':optimizer.state_dict(),
            'best_ap':best_ap,'best_state':best_state,'history':history,'stale':stale,'torch_rng':torch.random.get_rng_state(),
            'cuda_rng':torch.cuda.get_rng_state() if DEVICE.type=='cuda' else None},
            dest.with_suffix('.writing.pt'))
        os.replace(dest.with_suffix('.writing.pt'),partial)
        print(f'{name} seed={seed} epoch={epoch} tune_AP={ap:.5f} seconds={time.monotonic()-started:.1f}',flush=True)
        if epoch>=2 and stale>=1: break
    model.load_state_dict(best_state)
    meta={'signature':signature,'name':name,'seed':seed,'config':config,'best_tune_ap':best_ap,
        'original_training_rows_per_epoch':nneg+npos,'completed_epochs':len(history),'positive_weight':positive_weight,
        'positive_replay_per_batch':POSITIVE_REPLAY,'input_dim':store.dim,'text_dim':TEXT_DIM,
        'sampling_probability':1.0,'row_limit':None}
    meta.update(device=str(DEVICE),torch_version=torch.__version__,
                device_name=torch.cuda.get_device_name(0) if DEVICE.type=='cuda' else 'CPU')
    torch.save({'state_dict':model.state_dict(),'input_dim':store.dim,'text_dim':TEXT_DIM,'config':config},dest)
    audit.write_text(json.dumps(meta,indent=2),encoding='utf-8')
    return model,meta

def fit_all_full_models(force=False):
    store=FullFeatureStore(); linear=fit_linear_models(store,force=force)
    model_audits=[]
    for name,config in DEEP_CONFIGS.items():
        model,meta=fit_deep_model(store,name,config,SEED,force=force); model_audits.append(meta)
        del model; gc.collect()
    for seed in [43,44]:
        model,meta=fit_deep_model(store,'deep_full',DEEP_CONFIGS['deep_full'],seed,force=force)
        model_audits.append(meta); del model; gc.collect()
    report={'feature_signature':store.manifest['signature'],'linear':{k:v for k,v in linear.items() if k!='models'},
            'deep_models':model_audits,'training_all_original_rows':True,'row_limit':None,'sampling_probability':1.0}
    (OUT/'training_audit.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print('ALL FULL-DATA MODELS TRAINED',flush=True)
    return report

if __name__=='__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    while not (FEATURES/'manifest.json').exists(): time.sleep(2)
    fit_all_full_models()
