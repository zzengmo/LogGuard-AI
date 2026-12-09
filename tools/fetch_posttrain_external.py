"""고정 커밋의 공개 검증 로그만 받는다. 실행 코드나 모델 학습을 수행하지 않는다."""
from pathlib import Path
import hashlib,sys,urllib.request
from full_extract import ROOT

COMMIT='69933c61491fa966068c44c11172889898fbe789'
FILES=[('NLME.csv','NLME.csv','f63d2725db0d3b2fd6d7bb78b73542c4fe1a8eacd08537471bf33bca6d0463d3'),
       ('NLME%20EVTX.zip','NLME_EVTX.zip','4d510dcfe661ea25bc7517fbca0f346f286162f17215f7fb1c8361ffcc13be24')]


def main():
    folder=ROOT/'work/posttrain_sources';folder.mkdir(parents=True,exist_ok=True)
    for remote,name,digest in FILES:
        target=folder/name
        if target.exists():
            if hashlib.sha256(target.read_bytes()).hexdigest()!=digest:raise ValueError('Existing source differs: '+name)
            print('Already verified:',name,flush=True);continue
        request=urllib.request.Request(f'https://raw.githubusercontent.com/bazz-066/cerberus-trace/{COMMIT}/{remote}',headers={'User-Agent':'LogGuard-AI-external-validation'})
        with urllib.request.urlopen(request,timeout=120) as response:data=response.read()
        if hashlib.sha256(data).hexdigest()!=digest:raise ValueError('Downloaded source hash differs: '+name)
        target.write_bytes(data);print('Downloaded and verified:',name,flush=True)


if __name__=='__main__':main()
