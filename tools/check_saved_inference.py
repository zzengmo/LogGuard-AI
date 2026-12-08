"""독립된 추론 점검. 노트북의 최종 검증과 같은 저장 모델을 사용한다."""
from pathlib import Path
import sys
sys.stdout.reconfigure(encoding='utf-8')
ROOT=Path(__file__).resolve().parents[1]
scope={'__name__':'verification'}
for name in ['extraction_cells.py','model_cells.py','inference_cells.py']:
    exec(compile((ROOT/'tools'/name).read_text(encoding='utf-8'),name,'exec'),scope)
pd=scope['pd']; np=scope['np']
frame=pd.read_parquet(ROOT/'work'/'cache'/'dedale_prepared.parquet',filters=[('split','=','test'),('hour','=','2025-01-11T08')]).head(1000)
expected=pd.read_parquet(ROOT/'outputs'/'dedale_test_predictions.parquet',columns=['uid','deep_full'])
detector=scope['LogGuardDetector'](sample=False,mode='deep_full')
out=detector.score_frame(frame.drop(columns=['label']))
matched=out.merge(expected,on='uid')
error=float(np.max(np.abs(matched.risk_score-matched.deep_full)))
print('Saved model replay rows=',len(matched),'max error=',error)
assert error<1e-4
boundary=frame.timestamp.iloc[len(frame)//2]
detector=scope['LogGuardDetector'](sample=False,mode='deep_full')
left=detector.score_frame(frame[frame.timestamp<boundary].drop(columns=['label']))
right=detector.score_frame(frame[frame.timestamp>=boundary].drop(columns=['label']))
chunks=pd.concat([left,right]).sort_values('uid'); whole=out.sort_values('uid')
error=float(np.max(np.abs(chunks.risk_score.to_numpy()-whole.risk_score.to_numpy())))
print('Stateful replay max error=',error)
assert error<1e-4
