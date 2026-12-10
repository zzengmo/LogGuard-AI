"""Check installed inference runtime and frozen model; never train or collect logs."""
import importlib.metadata
import json
import os
os.environ.setdefault('LOGGUARD_FORCE_CPU','1')
from full_extract import ROOT


def main():
    needed=['outputs/v2/deployment.json','outputs/v2/training_protocol.json','outputs/v2/models/nlp_context.pt','outputs/posttrain/app_deployment.json']
    missing=[p for p in needed if not (ROOT/p).is_file()]
    if missing:raise SystemExit('모델 포함 실행 ZIP에서 파일을 복원하세요: '+', '.join(missing))
    from app_models import make_detector
    detector=make_detector('v2',.0001)
    print(json.dumps({'ready':True,'model':'v2','device':str(next(detector.model.parameters()).device),
        'runtime':{n:importlib.metadata.version(n) for n in ['numpy','pandas','pyarrow','scikit-learn','scipy','joblib','torch']},
        'training_performed':False,'live_collection_started':False},ensure_ascii=False))


if __name__=='__main__':main()
