"""외부 평가를 근거로 앱 모델을 선택한다. 가중치와 경보 임계값은 변경하지 않는다."""
import csv,json
from full_extract import ROOT


def read_result(name):
    path=ROOT/'outputs/posttrain'/name
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None


def recommended_model():
    result=read_result('external_summary.json')
    return result.get('recommended_app_model','v1') if result else 'v1'


def available_models():
    v1=ROOT/'outputs/full/models'
    v2_files=all((ROOT/'outputs/v2'/name).is_file() for name in ['deployment.json','training_protocol.json','models/nlp_context.pt'])
    approval=read_result('app_deployment.json')
    if v2_files and approval:
        current=json.loads((ROOT/'outputs/v2/deployment.json').read_text(encoding='utf-8'))
        v2_files=current['model_sha256'].get('nlp_context')==approval['weights'].get('nlp_context')
    return {'v1':all((v1/name).is_file() for name in ['deployment_bundle.joblib','deep_full_seed42.pt','deep_struct_context_seed42.pt','deep_struct_current_seed42.pt']),
            'v2':v2_files}


def make_detector(version,budget):
    if version=='v1':
        from full_predict import FullLogGuardDetector
        return FullLogGuardDetector(budget=budget,mode='consensus')
    if version=='v2':
        if not available_models()['v2']:
            raise ValueError('검증한 v2 모델과 현재 가중치가 다릅니다. 모델 파일과 새 검증 결과를 확인하세요.')
        from v2_predict import V2Detector
        return V2Detector(budget=budget,model_name='nlp_context')
    raise ValueError('지원하지 않는 모델입니다.')


def model_info(version):
    return {'selected':version,'name':'v2 텍스트·문맥 모델' if version=='v2' else 'v1 합의 모델',
            'recommended':recommended_model(),'available':available_models(),
            'scope':'공개 외부 자료의 고정 임계값 평가를 확인하고 모델을 선택하세요. 새 PC의 오탐률 보장은 아닙니다.'}


def external_review():
    path=ROOT/'outputs/posttrain/external_metrics.csv'
    metrics=[]
    if path.exists():
        with path.open(encoding='utf-8-sig') as stream:metrics=list(csv.DictReader(stream))
    return {'summary':read_result('external_summary.json'),'data':read_result('external_data_audit.json'),
            'diagnostics':read_result('diagnostics.json'),'false_positives':read_result('false_positive_summary.json'),
            'metrics':[row for row in metrics if float(row['budget'])==.0001]}
