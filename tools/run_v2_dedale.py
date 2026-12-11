"""기존 DEDALE 전용 실험을 저장 잠금 재시도와 함께 실행. 기본 동작은 상태 확인."""
import sys
import v2_dedale_only as experiment
from dedale_io import resilient_storage


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    with resilient_storage(experiment, record_runtime='--run-training' in argv):
        return experiment.main(argv)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(main())
