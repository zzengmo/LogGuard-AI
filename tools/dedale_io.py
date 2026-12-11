"""Windows 파일 잠금에 견디는 DEDALE 실험 전용 저장 계층. 학습 계산은 변경하지 않는다."""
from contextlib import contextmanager
from pathlib import Path
import errno
import hashlib
import json
import os
import sys
import tempfile
import time

VERSION = 'dedale-storage-retry-1'
PROGRESS_NAMES = frozenset({'preparation_progress.json', 'feature_progress.json', 'training_progress.json'})


def retry_file_operation(operation, attempts=10):
    for attempt in range(attempts):
        try:
            return operation()
        except OSError as exc:
            transient = (getattr(exc, 'winerror', None) in (5, 32, 33)
                         or exc.errno in (errno.EACCES, errno.EPERM))
            if not transient or attempt + 1 == attempts:
                raise
            time.sleep(min(.025 * 2**attempt, .5))


def atomic_json(path, value, *, optional_progress=False):
    """고유 임시 파일 사용, 잠금 재시도. 진행률만 실패 시 경고하고 다음 체크포인트를 유지한다."""
    path = Path(path)
    payload = json.dumps(value, ensure_ascii=False, indent=2)
    temporary = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix=path.name + '.', suffix='.partial', dir=path.parent)
        temporary = Path(name)
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(payload)
        retry_file_operation(lambda: os.replace(temporary, path))
        return True
    except OSError as exc:
        if optional_progress and isinstance(exc, PermissionError):
            print('[진행률 저장 건너뜀] ' + path.name + ': Windows 파일 잠금/권한 오류. '
                  '체크포인트 저장은 별도로 유지되며 다음 진행률 저장 때 다시 시도합니다.',
                  file=sys.stderr, flush=True)
            return False
        raise
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except PermissionError:
                # The unique temporary file is not an authoritative checkpoint.
                pass


@contextmanager
def resilient_storage(experiment, *, record_runtime=False):
    """기존 실행기/학습 코드 해시를 보존하고 이 프로세스의 실험 저장만 보강한다."""
    original_save = experiment.core.save
    original_replace = Path.replace
    roots = (experiment.WORK.resolve(), experiment.OUT.resolve())
    recorded = False

    def scoped(path):
        resolved = Path(path).resolve()
        return any(resolved.is_relative_to(root) for root in roots)

    def replacement(path, target):
        if scoped(path) and scoped(target):
            return retry_file_operation(lambda: original_replace(path, target))
        return original_replace(path, target)

    def save(path, value):
        nonlocal recorded
        if not scoped(path):
            return original_save(path, value)
        if record_runtime and not recorded:
            audit = {'version': VERSION, 'scope': 'file I/O only; input/model/loss/optimizer unchanged',
                     'original_training_protocol_is_preserved': True,
                     'runner_sha256': experiment.core.digest(Path(experiment.__file__)),
                     'io_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                     'started_by_user': True, 'training_started_by_agent': False}
            atomic_json(experiment.OUT / 'storage_runtime.json', audit)
            recorded = True
        return atomic_json(path, value, optional_progress=Path(path).name in PROGRESS_NAMES)

    experiment.core.save = save
    Path.replace = replacement
    try:
        yield
    finally:
        Path.replace = original_replace
        experiment.core.save = original_save
