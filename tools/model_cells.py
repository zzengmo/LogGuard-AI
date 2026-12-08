"""노트북으로 삽입되는 전처리/모델/평가 함수. 모든 실제 분석은 ipynb에 포함된다."""
import copy, gc, math, platform, random
from scipy import sparse
from scipy.special import expit
from sklearn.feature_extraction import DictVectorizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import ExtraTreesClassifier
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve, precision_recall_curve
import joblib
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
import torch
from torch import nn
from torch.utils.data import Dataset, DataLoader

if Path(r'C:\Windows\Fonts\malgun.ttf').exists():
    font_manager.fontManager.addfont(r'C:\Windows\Fonts\malgun.ttf')
    plt.rcParams['font.family']='Malgun Gothic'
plt.rcParams.update({'axes.unicode_minus':False,'figure.dpi':130,'savefig.bbox':'tight'})
torch.set_num_threads(2)

def normalize_text(value):
    """식별값을 줄이고 실행 옵션을 남긴다. 영어 불용어/구두점을 일괄 삭제하지 않는다."""
    text=str(value).lower()
    # 원본 메시지의 시각/레코드/GUID/계정 줄은 실행 내용보다 실험 환경을 외울 위험이 크다.
    text=re.sub(r'(?im)^(?:utctime|creationutctime|processguid|parentprocessguid|sourceprocessguid|targetprocessguid|processid|parentprocessid|sourcethreadid|user|sourceuser|targetuser):[^\n]*',' ',text)
    text=re.sub(r'\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b',' guid ',text)
    text=re.sub(r'\b\d{4}-\d{2}-\d{2}[t ]\d{2}:\d{2}:\d{2}(?:\.\d+)?z?',' timestamp ',text)
    text=re.sub(r'\b(?:\d{1,3}\.){3}\d{1,3}\b',' ipaddress ',text)
    text=re.sub(r'(?<=\\users\\)[^\\\s\"\']+','account',text)
    text=re.sub(r'\b(?:baduser\d+|client\d+|acme-[a-z0-9-]+)\b','account',text)
    text=re.sub(r'\b[0-9a-f]{16,}\b',' hashvalue ',text)
    text=re.sub(r'\b\d{5,}\b',' number ',text)
    return re.sub(r'\s+',' ',text).strip()

def load_dedale_frame():
    audit=pd.read_csv(RESULT/'dedale_extraction_audit.csv')
    parts=[]
    full_found=set()
    for hour in audit.hour:
        part=pd.read_parquet(CACHE/(hour+'.parquet'))
        full_found.update(part.uid)
        # 정답과 무관한 동일한 표집 확률을 적용한다. 테스트 양성을 별도로 추가하지 않는다.
        selected=part.uid.map(lambda uid:int(uid[:8],16)%SAMPLE_MODULUS==0)
        part=part.loc[selected].copy()
        part['text']=[normalize_text(c[:1800]+' '+m[:2200]) for c,m in zip(part.command,part.message)]
        part['parent_text']=[normalize_text(n+' '+c[:2200]) for n,c in zip(part.parent_name,part.parent_command)]
        parts.append(part.drop(columns=['message','command','parent_command']))
    frame=pd.concat(parts,ignore_index=True)
    duplicates=int(frame.uid.duplicated().sum())
    frame=frame.drop_duplicates('uid').copy()
    frame['timestamp']=pd.to_datetime(frame.timestamp,utc=True,errors='raise')
    frame['hour']=frame.timestamp.dt.strftime('%Y-%m-%dT%H')
    day=frame.timestamp.dt.day
    # 1/9에서 모델을 고르고, 1/10에서 경보 기준만 설정한다. 1/11-13 정답은 학습에 없다.
    frame['split']=np.select([day<=8,day==9,day==10],['train','tune','calibration'],default='test')
    frame=frame.sort_values(['timestamp','host','uid'],kind='stable').reset_index(drop=True)
    label_sets=read_label_sets()
    found=full_found
    match={tag:{'expected':len(label_sets[tag+'_expected']),
                'matched':len(found & label_sets[tag+'_expected']),
                'missing':len(label_sets[tag+'_expected']-found)} for tag in ['class1','class12']}
    assert all(v['missing']==0 for v in match.values()), f'정답 매칭 누락: {match}'
    assert frame.uid.is_unique
    summary=frame.groupby(['split','host','label']).size().rename('rows').reset_index()
    summary.to_csv(RESULT/'dedale_split_counts.csv',index=False,encoding='utf-8-sig')
    (RESULT/'dedale_join_audit.json').write_text(json.dumps({'duplicates_removed':duplicates,'matching':match},indent=2),encoding='utf-8')
    for split in ['train','tune','calibration','test']:
        assert set(frame.loc[(frame.split==split)&frame.label.isin([0,1]),'label'])=={0,1}, f'{split}에 두 클래스 필요'
    frame.to_parquet(CACHE/'dedale_prepared.parquet',index=False)
    return frame

def structured_dict(row):
    # 허용목록: 정답, 날짜, 호스트, 프로세스/GUID/계정 식별자는 입력하지 않는다.
    return {k:str(row[k]) for k in ['channel','provider','event_code','level','process_name','parent_name']} | {
        'args_count_log':float(np.log1p(min(max(row['args_count'],0),200))),
        'pid_present':float(row['pid_present'])}

def causal_indices(frame, length=5, horizon_seconds=600):
    """각 split/호스트/수집시간 안에서 엄격히 과거인 이벤트만 연결한다.

    같은 시각의 이벤트 순서는 불명확하므로 문맥에서 제외한다. GUID 부모가 없으면
    PID를 임의로 연결하지 않는다. 직접 기록된 부모 명령은 별도 입력으로 사용할 수 있다.
    """
    n=len(frame); seq=np.full((n,length),-1,dtype=np.int32)
    parent=np.full(n,-1,dtype=np.int32); gaps=np.zeros((n,length),dtype=np.float32)
    records=frame.to_dict('records'); histories={}; entities={}
    # pandas 3은 기본 datetime 해상도가 us일 수 있다. ns로 명시한 뒤 초로 환산한다.
    stamps=frame.timestamp.dt.as_unit('ns').astype('int64').to_numpy()/1e9
    for i,row in enumerate(records):
        key=(row['split'],row['host'],row['hour'])
        history=histories.setdefault(key,collections.deque(maxlen=64))
        valid=[j for j in history if 0<stamps[i]-stamps[j]<=horizon_seconds][-length:]
        if valid:
            seq[i,-len(valid):]=valid
            gaps[i,-len(valid):]=np.log1p(stamps[i]-stamps[valid])/np.log1p(horizon_seconds)
        if row['parent_entity']:
            candidate=entities.get(key+(row['parent_entity'],),-1)
            if candidate>=0 and 0<stamps[i]-stamps[candidate]<=horizon_seconds:
                parent[i]=candidate
        if row['entity']: entities[key+(row['entity'],)]=i
        history.append(i)
    # 시간/호스트/분할 불변식을 자동 확인한다.
    for indices in [seq.ravel(),parent]:
        targets=np.repeat(np.arange(n),length) if indices.size==n*length else np.arange(n)
        valid=indices>=0; src=indices[valid]; dst=targets[valid]
        assert np.all(stamps[src]<stamps[dst])
        assert np.all(stamps[dst]-stamps[src]<=horizon_seconds)
        for col in ['host','split','hour']:
            values=frame[col].to_numpy(); assert np.all(values[src]==values[dst])
    return seq,parent,gaps

def prepare_features(frame, max_train=50000):
    train_all=np.flatnonzero((frame.split=='train')&frame.label.isin([0,1]))
    positives=train_all[frame.label.iloc[train_all].to_numpy()==1]
    negatives=train_all[frame.label.iloc[train_all].to_numpy()==0]
    rng=np.random.default_rng(SEED)
    selected=np.sort(np.r_[positives,rng.choice(negatives,min(len(negatives),max(1,max_train-len(positives))),replace=False)])
    splits={'train':selected}
    splits.update({s:np.flatnonzero((frame.split==s)&frame.label.isin([0,1])) for s in ['tune','calibration','test']})
    # 학습 배경만 줄인다. 평가 배경은 전부 남겨 FPR 계산의 분모를 보존한다.
    vectorizer=TfidfVectorizer(lowercase=False,token_pattern=r'(?u)[a-z_][a-z0-9_.:\\/-]*|[-/][a-z][a-z0-9_-]*|[|;&]',
                              ngram_range=(1,2),min_df=2,max_features=10000,sublinear_tf=True,dtype=np.float32)
    vectorizer.fit(frame.text.iloc[selected])
    text=vectorizer.transform(frame.text)
    struct_vectorizer=DictVectorizer(dtype=np.float32,sparse=True)
    structs=[structured_dict(row) for row in frame.to_dict('records')]
    struct_vectorizer.fit([structs[i] for i in selected])
    structured=struct_vectorizer.transform(structs).tocsr(); del structs
    svd=TruncatedSVD(n_components=min(48,text.shape[1]-1),n_iter=4,random_state=SEED)
    svd.fit(text[selected])
    text_dense=svd.transform(text).astype(np.float32)
    scaler=StandardScaler().fit(text_dense[selected])
    text_dense=np.clip(scaler.transform(text_dense),-8,8).astype(np.float32)
    dense=np.c_[text_dense,structured.toarray()].astype(np.float32)
    # 부모 GUID가 안 잡혀도 현재 이벤트가 직접 제공한 ParentCommandLine은 시점상 사용 가능하다.
    parent_dense=np.zeros_like(dense)
    present=(frame.parent_text.str.len()>0).to_numpy()
    pdense=svd.transform(vectorizer.transform(frame.parent_text.loc[present]))
    parent_dense[present,:text_dense.shape[1]]=np.clip(scaler.transform(pdense),-8,8)
    seq,parent,gaps=causal_indices(frame)
    linked=parent>=0; parent_dense[linked]=dense[parent[linked]]
    parent_mask=(linked|present).astype(np.float32)
    prep={'vectorizer':vectorizer,'struct_vectorizer':struct_vectorizer,'svd':svd,'scaler':scaler,
          'text_dim':text_dense.shape[1],'sequence_length':5,'horizon_seconds':600}
    audit={'cohort_train_rows':len(train_all),'fit_train_rows':len(selected),'fit_positive_rows':len(positives),
           'vocabulary':len(vectorizer.vocabulary_),'struct_dimensions':structured.shape[1],
           'svd_variance_fraction':float(svd.explained_variance_ratio_.sum()),
           'previous_context_coverage':float((seq>=0).any(1).mean()),'parent_guid_coverage':float(linked.mean()),
           'parent_any_coverage':float(parent_mask.mean())}
    (RESULT/'feature_audit.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
    return prep,splits,text,structured,dense,parent_dense,parent_mask,seq,gaps

class ContextDataset(Dataset):
    def __init__(self,indices,features,parent_features,parent_mask,seq,gaps,labels):
        self.indices=indices; self.x=features; self.p=parent_features; self.pm=parent_mask
        self.seq=seq; self.gaps=gaps; self.y=labels
    def __len__(self): return len(self.indices)
    def __getitem__(self,index):
        i=self.indices[index]; previous=self.seq[i]; valid=previous>=0
        history=np.zeros((len(previous),self.x.shape[1]),np.float32)
        history[valid]=self.x[previous[valid]]
        return (self.x[i],history,self.p[i],self.pm[i],self.gaps[i],valid.astype(np.float32),self.y[i])

class LogGuardNet(nn.Module):
    """현재 텍스트+정형 / 과거 이벤트 GRU / 부모 정보의 세 가지 입력 경로."""
    def __init__(self,dim,text_dim,use_time=True,use_parent=True,use_text=True):
        super().__init__()
        self.text_dim=text_dim; self.use_time=use_time; self.use_parent=use_parent; self.use_text=use_text
        self.encoder=nn.Sequential(nn.Linear(dim,64),nn.LayerNorm(64),nn.ReLU(),nn.Dropout(.15))
        self.gru=nn.GRU(65,32,batch_first=True)
        self.head=nn.Sequential(nn.Linear(64+32+64+2,64),nn.ReLU(),nn.Dropout(.15),nn.Linear(64,1))
    def forward(self,current,history,parent,parent_mask,gaps,history_mask):
        if not self.use_text:
            current=current.clone(); current[:,:self.text_dim]=0
            history=history.clone(); history[:,:,:self.text_dim]=0
            parent=parent.clone(); parent[:,:self.text_dim]=0
        current_encoded=self.encoder(current)
        if self.use_time:
            encoded=self.encoder(history)*history_mask.unsqueeze(-1)
            recurrent,_=self.gru(torch.cat([encoded,gaps.unsqueeze(-1)],dim=-1))
            temporal=recurrent[:,-1,:]*(history_mask.sum(1)>0).unsqueeze(-1)
            coverage=history_mask.mean(1)
        else:
            temporal=torch.zeros((len(current),32),device=current.device); coverage=torch.zeros_like(parent_mask)
        if self.use_parent: parent_encoded=self.encoder(parent)*parent_mask.unsqueeze(-1)
        else: parent_encoded=torch.zeros_like(current_encoded); parent_mask=torch.zeros_like(parent_mask)
        return self.head(torch.cat([current_encoded,temporal,parent_encoded,coverage[:,None],parent_mask[:,None]],1)).squeeze(1)

def neural_scores(model,indices,data,batch_size=768):
    model.eval(); values=[]
    with torch.no_grad():
        for batch in DataLoader(ContextDataset(indices,*data),batch_size=batch_size,shuffle=False,num_workers=0):
            values.append(model(*[x.float() for x in batch[:-1]]).numpy())
    # float32 배열과 float64 스칼라를 직접 비교하면 임계값이 다시 반올림될 수 있다.
    # 경계 동점을 확실히 제외하도록 평가/추론 점수의 비교 타입을 float64로 통일한다.
    return np.concatenate(values).astype(np.float64)

def train_neural(name,seed,config,features,parent_features,parent_mask,seq,gaps,labels,splits,text_dim,epochs=6):
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    model=LogGuardNet(features.shape[1],text_dim,**config)
    data=(features,parent_features,parent_mask,seq,gaps,labels)
    train=ContextDataset(splits['train'],*data)
    loader=DataLoader(train,batch_size=512,shuffle=True,num_workers=0,generator=torch.Generator().manual_seed(seed))
    y=labels[splits['train']]; weight=torch.tensor(float(min(50,(y==0).sum()/max(1,(y==1).sum()))))
    loss_fn=nn.BCEWithLogitsLoss(pos_weight=weight)
    optimizer=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.0005)
    best=-1; best_state=None; history=[]; started=time.monotonic()
    for epoch in range(1,epochs+1):
        model.train(); total=0
        for batch in loader:
            optimizer.zero_grad(set_to_none=True)
            logits=model(*[x.float() for x in batch[:-1]])
            loss=loss_fn(logits,batch[-1].float()); loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(),2.0); optimizer.step()
            total+=float(loss.detach())*len(logits)
        tune=neural_scores(model,splits['tune'],data)
        ap=average_precision_score(labels[splits['tune']],tune)
        history.append({'model':name,'seed':seed,'epoch':epoch,'train_loss':total/len(train),'tune_ap':ap})
        if ap>best: best=ap; best_state=copy.deepcopy(model.state_dict())
    model.load_state_dict(best_state)
    torch.save({'state_dict':model.state_dict(),'input_dim':features.shape[1],'text_dim':text_dim,
                'config':config,'seed':seed},RESULT/'models'/f'{name}_seed{seed}.pt')
    print(f'{name} seed={seed}: tune AP={best:.4f}, {time.monotonic()-started:.1f}s',flush=True)
    return model,pd.DataFrame(history)

def threshold_for_fpr(normal_scores,budget=TARGET_FPR):
    """정상 calibration 점수만 사용. 동점은 보수적으로 제외하여 FPR 예산을 넘지 않는다."""
    normal=np.sort(np.asarray(normal_scores,dtype=float))
    assert len(normal)>0 and np.isfinite(normal).all()
    allowed=int(np.floor(budget*len(normal)))
    return float(np.nextafter(normal[len(normal)-allowed-1],np.inf))

def wilson_interval(success,total,z=1.96):
    if total==0: return [None,None]
    p=success/total; den=1+z*z/total
    center=(p+z*z/(2*total))/den
    radius=z*math.sqrt(p*(1-p)/total+z*z/(4*total*total))/den
    return [max(0,center-radius),min(1,center+radius)]

def metrics(y,scores,threshold):
    y=np.asarray(y); scores=np.asarray(scores,dtype=np.float64); pred=scores>=threshold
    tp=int(np.sum(pred&(y==1))); fp=int(np.sum(pred&(y==0)))
    fn=int(np.sum(~pred&(y==1))); tn=int(np.sum(~pred&(y==0)))
    fpr,tpr,_=roc_curve(y,scores)
    return {'n':len(y),'positive':int(y.sum()),'TP':tp,'FP':fp,'FN':fn,'TN':tn,
            'recall':tp/max(1,tp+fn),'precision':tp/max(1,tp+fp),'FPR':fp/max(1,fp+tn),
            'FP_per_10000':10000*fp/max(1,fp+tn),'AP':float(average_precision_score(y,scores)),
            'ROC_AUC':float(roc_auc_score(y,scores)),'threshold':float(threshold),
            # 이것은 테스트 정답을 참조하는 ROC 요약이다. 배포 임계값으로 사용하면 안 된다.
            'retrospective_recall_at_1pct_FPR':float(np.max(tpr[fpr<=TARGET_FPR])),
            'FPR_Wilson_low':wilson_interval(fp,fp+tn)[0],'FPR_Wilson_high':wilson_interval(fp,fp+tn)[1]}
