"""전수 실험의 실제 지표를 읽어 보고서와 노트북용 그림을 만든다."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from sklearn.metrics import precision_recall_curve,roc_curve
from full_features import ROOT,FULL,OUT,FullFeatureStore
from full_evaluate import valid_split_indices

FIGURES=OUT/'figures'; FIGURES.mkdir(parents=True,exist_ok=True)
if Path(r'C:\Windows\Fonts\malgun.ttf').exists():
    font_manager.fontManager.addfont(r'C:\Windows\Fonts\malgun.ttf'); plt.rcParams['font.family']='Malgun Gothic'
plt.rcParams.update({'axes.unicode_minus':False,'font.size':12,'figure.dpi':150,'savefig.bbox':'tight'})

def full_visualizations():
    metrics=pd.read_csv(OUT/'dedale_metrics.csv')
    comparison=json.loads((OUT/'dedale_complement_analysis.json').read_text())
    base=comparison['baseline_name']; store=FullFeatureStore(); test=valid_split_indices(store,3)
    y=(store.arrays['label'][test]==1).astype(int)
    names=list(dict.fromkeys([base,'text_TFIDF_SGD','structured_text_SGD','deep_current','deep_full','complement_union']))
    fig,axes=plt.subplots(1,2,figsize=(11,4.4))
    for name in names:
        score=np.load(OUT/'scores'/(name+'_3.npy'),mmap_mode='r')
        p,r,_=precision_recall_curve(y,score); ix=np.unique(np.linspace(0,len(p)-1,min(len(p),2000)).astype(int))
        axes[0].plot(r[ix],p[ix],label=name,lw=1.3)
        fpr,tpr,_=roc_curve(y,score); ix=np.unique(np.linspace(0,len(fpr)-1,min(len(fpr),2000)).astype(int))
        axes[1].plot(fpr[ix],tpr[ix],label=name,lw=1.3)
    axes[0].set(xlabel='재현율',ylabel='정밀도',title='DEDALE 전수 테스트 PR')
    axes[0].legend(fontsize=10.5,loc='best')
    axes[1].set(xlabel='FPR',ylabel='재현율',title='낮은 오탐 구간 ROC (사후 비교)',xlim=(0,.02),ylim=(0,1.02))
    axes[1].axvline(.01,color='gray',ls='--',lw=.8); axes[1].axvline(.001,color='gray',ls=':',lw=.8)
    fig.tight_layout(); fig.savefig(FIGURES/'full_pr_roc.png'); plt.close(fig)
    audit=pd.read_csv(OUT/'dedale_extraction_audit.csv')
    audit['date']=audit.hour.str[:10]
    daily=audit.groupby('date')[['kept_rows','class1','class2']].sum()
    fig,axes=plt.subplots(2,1,figsize=(10,6.1),sharex=True)
    positions=np.arange(len(daily)); dates=[x[5:] for x in daily.index]
    axes[0].bar(positions,daily.kept_rows,color='#294c68'); axes[0].set(ylabel='이벤트 수',title='대상 장치 전 기간 이벤트 분포')
    axes[1].bar(positions,daily.class1,label='직접 공격(클래스 1)',color='#bf644a')
    axes[1].bar(positions,daily.class2,bottom=daily.class1,label='연관(클래스 2)',color='#c6a56c')
    axes[1].legend(fontsize=10); axes[1].set(ylabel='라벨 이벤트 수',xlabel='UTC 날짜')
    ticks=np.unique(np.r_[positions[::3],positions[-1]])
    axes[1].set_xticks(ticks); axes[1].set_xticklabels([dates[j] for j in ticks],rotation=60,ha='right',fontsize=10)
    fig.tight_layout(); fig.savefig(FIGURES/'full_distribution.png'); plt.close(fig)
    selected=metrics[(metrics.split=='test')&(metrics.budget==.01)&metrics.model.isin(
        ['deep_struct_current','deep_current','deep_time','deep_parent','deep_struct_context','deep_full'])]
    fig,axes=plt.subplots(1,2,figsize=(11,4.5))
    axes[0].barh(selected.model,selected.recall,color='#277995'); axes[0].set(xlabel='재현율',xlim=(0,1.01),title='구성 요소 비교')
    axes[1].barh(selected.model,selected.FPR*100,color='#bc8c51'); axes[1].axvline(1,color='gray',ls='--')
    axes[1].set(xlabel='관측 FPR (%)',title='실제 전수 테스트 오탐률')
    fig.tight_layout(); fig.savefig(FIGURES/'full_ablation.png'); plt.close(fig)
    budgets=metrics[(metrics.split=='test')&metrics.model.isin([base,'deep_full','complement_union'])]
    fig,axes=plt.subplots(1,2,figsize=(10,4.1))
    for name,sub in budgets.groupby('model'):
        sub=sub.sort_values('budget')
        axes[0].plot(sub.budget*100,sub.recall,'o-',label=name)
        axes[1].plot(sub.budget*100,sub.precision,'o-',label=name)
    for ax in axes: ax.set_xscale('log'); ax.set_xlabel('보정 FPR 예산 (%)'); ax.grid(alpha=.2)
    axes[0].set(ylabel='재현율',ylim=(0,1.02),title='경보 예산별 탐지율'); axes[1].set(ylabel='정밀도',ylim=(0,1.02),title='경보 중 공격 비율')
    axes[0].legend(fontsize=10)
    fig.tight_layout(); fig.savefig(FIGURES/'full_budgets.png'); plt.close(fig)
    errors=pd.read_csv(OUT/'acme_process_error_analysis.csv').nlargest(10,'FP').sort_values('FP')
    fig,ax=plt.subplots(figsize=(9,4.5)); ax.barh(errors.process_name,errors.FP,color='#bd654a')
    ax.set(xlabel='배경 이벤트 오탐 수',title='ACME 정형+텍스트 모델: 오탐이 집중된 프로그램')
    fig.tight_layout(); fig.savefig(FIGURES/'acme_false_positives.png'); plt.close(fig)
    summary={'figures':[p.name for p in sorted(FIGURES.glob('*.png'))],
        'note':'지표는 전수 계산, PR/ROC 그림은 가독성을 위해 곡선의 최대 2000개 점을 표시'}
    (OUT/'visualization_manifest.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
    print('Figures created:',summary['figures'])
    return summary

if __name__=='__main__': full_visualizations()
