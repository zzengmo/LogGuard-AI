"""명령 텍스트의 바이트 순서·주의집중과 과거 문맥을 학습하는 v2 모델.

이 모듈은 모델 정의만 제공한다. import/forward 검사로 학습하지 않는다.
"""
import math
from full_train import torch, DEVICE
from torch import nn


class ByteAttentionEncoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding=nn.Embedding(256,32,padding_idx=0)
        self.conv=nn.Conv1d(32,96,7,stride=4,padding=3)
        self.cls=nn.Parameter(torch.empty(1,1,96))
        self.position=nn.Parameter(torch.empty(1,129,96))
        layer=nn.TransformerEncoderLayer(96,4,192,dropout=.1,batch_first=True,norm_first=True,activation='gelu')
        self.attention=nn.TransformerEncoder(layer,1,enable_nested_tensor=False)
        self.norm=nn.LayerNorm(96)
        nn.init.normal_(self.cls,std=.02);nn.init.normal_(self.position,std=.02)

    def forward(self,tokens):
        encoded=self.conv(self.embedding(tokens.long()).transpose(1,2)).transpose(1,2)
        valid=nn.functional.max_pool1d((tokens!=0).float().unsqueeze(1),7,stride=4,padding=3).squeeze(1)>0
        cls=self.cls.expand(len(tokens),-1,-1)
        encoded=torch.cat([cls,encoded],dim=1)+self.position[:,:encoded.shape[1]+1]
        mask=torch.cat([torch.ones((len(tokens),1),dtype=torch.bool,device=tokens.device),valid],dim=1)
        return self.norm(self.attention(encoded,src_key_padding_mask=~mask)[:,0])


class LogGuardV2(nn.Module):
    def __init__(self,use_text=True,buckets=512,history_dropout=.25,parent_dropout=.3):
        super().__init__()
        self.use_text=use_text;self.history_dropout=history_dropout;self.parent_dropout=parent_dropout
        self.text=ByteAttentionEncoder()
        self.categories=nn.ModuleList([nn.Embedding(buckets,8,padding_idx=0) for _ in range(4)])
        self.node=nn.Sequential(nn.Linear(96+32+9,96),nn.LayerNorm(96),nn.GELU(),nn.Dropout(.1))
        self.history=nn.GRU(97,32,batch_first=True)
        self.history_projection=nn.Linear(32,96)
        self.current_head=nn.Sequential(nn.Linear(96,48),nn.GELU(),nn.Linear(48,1))
        self.context_head=nn.Sequential(nn.Linear(96*3+2,64),nn.GELU(),nn.Dropout(.1),nn.Linear(64,1))
        self.context_gate=nn.Linear(98,1)

    def forward(self,tokens,categories,numeric,references,gaps):
        tx=self.text(tokens) if self.use_text else torch.zeros((len(tokens),96),dtype=numeric.dtype,device=numeric.device)
        cat=torch.cat([embedding(categories[:,i].long()) for i,embedding in enumerate(self.categories)],dim=1)
        nodes=self.node(torch.cat([tx,cat,numeric],dim=1))
        valid=references>=0
        gathered=nodes[references.clamp(min=0)]*valid.unsqueeze(-1)
        current=gathered[:,0];past=gathered[:,1:6];parent=gathered[:,6]
        history_mask=valid[:,1:6];parent_mask=valid[:,6]
        if self.training:
            history_mask=history_mask & (torch.rand((len(current),1),device=current.device)>=self.history_dropout)
            parent_mask=parent_mask & (torch.rand(len(current),device=current.device)>=self.parent_dropout)
        past=past*history_mask.unsqueeze(-1);parent=parent*parent_mask.unsqueeze(-1)
        recurrent,_=self.history(torch.cat([past,(gaps*history_mask).unsqueeze(-1)],dim=-1))
        has_history=history_mask.any(1)
        temporal=self.history_projection(recurrent[:,-1])*has_history.unsqueeze(-1)
        coverage=history_mask.float().mean(1);pm=parent_mask.float()
        quality=torch.stack([coverage,pm],dim=1)
        gate=torch.sigmoid(self.context_gate(torch.cat([current,quality],dim=1))).squeeze(1)
        gate=gate*(has_history|parent_mask).float()
        residual=self.context_head(torch.cat([current,temporal,parent,quality],dim=1)).squeeze(1)
        return self.current_head(current).squeeze(1)+gate*residual
