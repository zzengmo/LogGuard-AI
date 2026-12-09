"""기존 결과를 보존하는 호스트 제외 재학습과 NLP 일반화 평가.

두 호스트의 날짜 분할은 유지한다. 각 fold의 IDF/범주/스케일/학습/
보정은 학습 호스트만 사용한다. 테스트 호스트의 과거 로그는 추론 문맥으로만
관측한다. 기존 테스트를 이미 보았으므로 추가 검증은 탐색적이라고 명시한다.
"""
from pathlib import Path
import copy
import hashlib
import json
import math
import random
import sys
import time

import joblib
import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.preprocessing import normalize

from full_features import FullFeatureStore, SPARSE_CACHE, FEATURES, hashed_tfidf
from full_prepare import HASH_DIM, TEXT_DIM, FPR_BUDGETS
from full_train import FullContextNet, DEVICE, torch
from full_evaluate import classification_metrics, threshold_for_budget, valid_split_indices
from full_extract import ROOT, OUT

DEST = ROOT / 'outputs' / 'release'
CACHE = ROOT / 'work' / 'release'
VERSION = 'host-holdout-v1'
EPOCHS = 3
BATCH = 4096
HOST_NAMES = ['client1.breach.local', 'client2.breach.local']


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.partial')
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding='utf-8')
    temp.replace(path)


def protocol(store):
    value = {
        'version': VERSION, 'feature_signature': store.manifest['signature'],
        'epochs_fixed_before_new_test_scoring': EPOCHS, 'batch_size': BATCH,
        'seed': 42, 'optimizer': 'AdamW lr=0.0005 weight_decay=0.0005',
        'folds': [{'train_host': HOST_NAMES[1-h], 'held_out_host': HOST_NAMES[h]}
                  for h in [0, 1]],
        'models': ['structured_context', 'text_context'],
        'training_sampling': False, 'positive_replay_per_batch': 16,
        'preprocessing_fit': 'training host, train dates, labels 0/1 only',
        'threshold_fit': 'training host calibration background only',
        'test': 'held-out host, original test dates, all labels 0/1',
        'model_selection': 'fixed final epoch; no test or held-out host tune selection',
        'context': 'past events, same host and original split; no cross-host links',
        'limitations': [
            'Exploratory extension: original test results were already inspected.',
            'Two hosts from one dataset/campaign are not independent organizations.',
            'A fold with no positive test events has undefined recall, not zero recall.',
            'Tool novelty means executable-name novelty, not a new attack family.'
        ]}
    path = DEST / 'research_protocol.json'
    if path.exists():
        if json.loads(path.read_text(encoding='utf-8')) != value:
            raise RuntimeError('기존 추가 평가 프로토콜이 다릅니다. 새 버전을 사용하세요.')
    else:
        save_json(path, value)
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class HostStore(FullFeatureStore):
    def __init__(self, base, folder, meta):
        self.manifest = base.manifest
        self.arrays = dict(base.arrays)
        self.arrays['text'] = np.load(folder / 'text.npy', mmap_mode='r')
        self.arrays['hint_text'] = np.load(folder / 'hint_text.npy', mmap_mode='r')
        self.prep = joblib.load(folder / 'preprocessing.joblib')
        self.lookup = np.array(meta['category_lookup'], dtype=np.int16)
        self.dim = TEXT_DIM + self.prep['struct_dim']
        self.n = base.n

    def current(self, indices, use_text=True):
        indices = np.asarray(indices, dtype=np.int64)
        out = np.zeros((len(indices), self.dim), np.float32)
        if use_text:
            out[:, :TEXT_DIM] = np.clip((self.arrays['text'][indices].astype(np.float32)
                - self.prep['text_mean']) / self.prep['text_scale'], -8, 8)
        old = self.arrays['cats'][indices]
        codes = np.where(old >= 0, self.lookup[np.maximum(old, 0)], -1)
        rows = np.repeat(np.arange(len(indices)), codes.shape[1])
        cols = codes.ravel()
        valid = cols >= 0
        out[rows[valid], TEXT_DIM + cols[valid]] = 1
        out[:, -2:] = self.arrays['numeric'][indices].astype(np.float32)
        return out


def prepare_fold(base, held, signature):
    """해시 빈도는 기존 희소 행의 존재에서 재계산; IDF 값 자체는 재사용하지 않는다."""
    folder = CACHE / f'held_host_{held}'
    folder.mkdir(parents=True, exist_ok=True)
    ready = folder / 'preprocessing.json'
    if ready.exists():
        meta = json.loads(ready.read_text(encoding='utf-8'))
        if meta['signature'] != signature:
            raise RuntimeError('Host preprocessing cache mismatch')
        return HostStore(base, folder, meta), meta
    counts = np.zeros(HASH_DIM, np.int64)
    categories = set()
    docs = 0
    for k, block in enumerate(base.manifest['blocks']):
        if block['split'] != 0:
            continue
        ix = np.arange(block['start'], block['stop'])
        mask = (base.arrays['host'][ix] != held) & (base.arrays['label'][ix] != 2)
        if not mask.any():
            continue
        tx = sparse.load_npz(SPARSE_CACHE / block['path'])[mask]
        tx.eliminate_zeros()
        counts += np.bincount(tx.indices, minlength=HASH_DIM)
        docs += int(mask.sum())
        categories.update(np.unique(base.arrays['cats'][ix[mask]]).tolist())
        if k % 400 == 0:
            print(f'host {held} fit preprocessing block={k} docs={docs:,}', flush=True)
    assert counts.max() <= docs
    idf = (np.log((1+docs)/(1+counts))+1).astype(np.float32)
    lookup = np.full(base.prep['struct_dim']-2, -1, np.int16)
    known = sorted(c for c in categories if c >= 0)
    lookup[known] = np.arange(len(known), dtype=np.int16)
    text = np.lib.format.open_memmap(folder/'text.npy', mode='w+', dtype=np.float16,
                                   shape=base.arrays['text'].shape)
    sums = np.zeros(TEXT_DIM, np.float64)
    squares = np.zeros(TEXT_DIM, np.float64)
    seen = 0
    for k, block in enumerate(base.manifest['blocks']):
        ix = np.arange(block['start'], block['stop'])
        # 原 TF-IDF의 L2 스케일은 새 IDF로 재가중하고 다시 L2 정규화하면 상쇄된다.
        tx = sparse.load_npz(SPARSE_CACHE/block['path'])
        tx = tx.multiply(idf/base.prep['idf']).tocsr()
        normalize(tx, copy=False)
        projected = base.prep['projector'].transform(tx).astype(np.float16)
        text[block['start']:block['stop']] = projected
        train = ((base.arrays['host'][ix] != held) & (base.arrays['split'][ix] == 0)
                 & (base.arrays['label'][ix] != 2))
        if train.any():
            values = projected[train].astype(np.float64)
            sums += values.sum(0)
            squares += (values*values).sum(0)
            seen += int(train.sum())
        if k % 500 == 0:
            print(f'host {held} transform block={k}/{len(base.manifest["blocks"])}', flush=True)
    assert seen == docs
    hints = np.lib.format.open_memmap(folder/'hint_text.npy', mode='w+', dtype=np.float16,
                                     shape=base.arrays['hint_text'].shape)
    ptr = 0
    for part in base.manifest['parts']:
        frame = pd.read_parquet(ROOT/'work/full/normalized'/(part['hour']+'.parquet'),
                                columns=['timestamp','host','uid','parent_text'])
        frame = frame.sort_values(['timestamp','host','uid'], kind='stable')
        values = frame.loc[frame.parent_text.str.len()>0, 'parent_text']
        for start in range(0, len(values), 3000):
            vectors = base.prep['projector'].transform(hashed_tfidf(values.iloc[start:start+3000], idf)).astype(np.float16)
            hints[ptr:ptr+len(vectors)] = vectors
            ptr += len(vectors)
    assert ptr == base.manifest['hint_rows']
    text.flush(); hints.flush()
    mean = sums/docs
    prep = dict(base.prep)
    prep.update(idf=idf, struct_dim=len(known)+2, text_mean=mean.astype(np.float32),
                text_scale=np.sqrt(np.maximum(squares/docs-mean*mean, 1e-6)).astype(np.float32))
    joblib.dump(prep, folder/'preprocessing.joblib')
    meta = {'signature': signature, 'held_out_host': HOST_NAMES[held],
            'fit_host': HOST_NAMES[1-held], 'fit_original_rows': docs,
            'category_lookup': lookup.tolist(), 'struct_dimensions': len(known)+2,
            'hint_rows': ptr, 'fit_excluded_held_out_host': True}
    save_json(ready, meta)
    return HostStore(base, folder, meta), meta


def selected_batches(store, code, host, shuffle=False, seed=42):
    for ix in store.iter_indices(code, batch_size=BATCH, shuffle=shuffle, seed=seed):
        ix = ix[store.arrays['host'][ix] == host]
        if len(ix):
            yield ix


def score(model, store, code, host):
    result = []
    with torch.inference_mode():
        for ix in selected_batches(store, code, host):
            data = store.batch(ix, use_text=model.use_text)
            result.append(model(*[torch.from_numpy(x).to(DEVICE) for x in data[:-1]]).cpu().numpy().astype(float))
    return np.concatenate(result) if result else np.array([], dtype=float)


def train_fold(store, held, signature, use_text):
    name = 'text_context' if use_text else 'structured_context'
    folder = DEST/'models'; folder.mkdir(parents=True, exist_ok=True)
    path = folder/f'held_host_{held}_{name}.pt'
    audit = path.with_suffix('.json')
    random.seed(42); np.random.seed(42); torch.manual_seed(42)
    if DEVICE.type == 'cuda': torch.cuda.manual_seed_all(42)
    model = FullContextNet(store.dim, use_text=use_text).to(DEVICE)
    if path.exists() and audit.exists():
        meta = json.loads(audit.read_text(encoding='utf-8'))
        if meta['signature'] != signature:
            raise RuntimeError('Host model cache mismatch')
        model.load_state_dict(torch.load(path, map_location='cpu', weights_only=True)['state_dict'])
        model.eval()
        return model, meta
    host = 1-held
    lo, hi = store.split_range(0)
    train_mask = (store.arrays['host'][lo:hi] == host) & (store.arrays['label'][lo:hi] != 2)
    positive = np.flatnonzero(train_mask & (store.arrays['label'][lo:hi] == 1))+lo
    total = int(train_mask.sum())
    steps = sum(1 for _ in selected_batches(store, 0, host))
    assert len(positive)
    weight = (total-len(positive))/(len(positive)+16*steps)
    loss_fn = torch.nn.BCEWithLogitsLoss(pos_weight=torch.tensor(weight, dtype=torch.float32, device=DEVICE))
    optimizer = torch.optim.AdamW(model.parameters(), lr=.0005, weight_decay=.0005)
    history = []
    for epoch in range(1, EPOCHS+1):
        model.train(); seen = 0; started = time.monotonic()
        rng = np.random.default_rng(42+epoch)
        for step, ix in enumerate(selected_batches(store, 0, host, True, 42+epoch)):
            seen += len(ix)
            replay = rng.choice(positive, size=16)
            ix = np.r_[ix, replay]
            data = store.batch(ix, use_text=use_text)
            tensors = [torch.from_numpy(x).to(DEVICE) for x in data]
            optimizer.zero_grad(set_to_none=True)
            loss = loss_fn(model(*tensors[:-1]), tensors[-1])
            loss.backward(); torch.nn.utils.clip_grad_norm_(model.parameters(), 5.)
            optimizer.step()
            if (step+1) % 350 == 0:
                print(f'host={held} {name} epoch={epoch} rows={seen:,}/{total:,}', flush=True)
        assert seen == total
        history.append({'epoch': epoch, 'original_training_rows': seen,
                        'positive_replay_rows': 16*steps, 'seconds': time.monotonic()-started})
        save_json(DEST/'research_progress.json', {'held_out_host': HOST_NAMES[held],
                  'model': name, 'epochs_done': epoch, 'epochs_total': EPOCHS, 'history': history})
    torch.save({'state_dict': model.state_dict(), 'input_dim': store.dim,
                'config': {'use_text': use_text, 'use_time': True, 'use_parent': True}}, path)
    meta = {'signature': signature, 'held_out_host': HOST_NAMES[held], 'train_host': HOST_NAMES[host],
            'model': name, 'original_training_rows_per_epoch': total, 'epochs': EPOCHS,
            'history': history, 'device': str(DEVICE), 'test_used_for_selection': False}
    save_json(audit, meta)
    model.eval()
    return model, meta


def novelty_analysis(base):
    """기존 고정 모델의 미학습 실행파일명/텍스트 표현 진단. 신규 공격 계열로 해석하지 않는다."""
    train_lo, train_hi = base.split_range(0)
    train_cats = base.arrays['cats'][train_lo:train_hi, 4]
    known = set(np.unique(train_cats).tolist())
    train_hash = np.unique(base.arrays['text_hash'][train_lo:train_hi])
    ix = valid_split_indices(base, 3)
    y = base.arrays['label'][ix]
    unseen_tool = ~np.isin(base.arrays['cats'][ix, 4], list(known))
    unseen_text = ~np.isin(base.arrays['text_hash'][ix], train_hash)
    rows = []
    thresholds = json.loads((OUT/'thresholds.json').read_text())['thresholds']
    for subset, mask in [('all_test', np.ones(len(ix), bool)),
                         ('unseen_executable_name', unseen_tool), ('unseen_normalized_text', unseen_text)]:
        for name in ['deep_full', 'deep_struct_context', 'deep_struct_current']:
            values = np.load(OUT/'scores'/f'{name}_3.npy', mmap_mode='r')
            for budget in FPR_BUDGETS:
                if not mask.any():
                    continue
                metrics = classification_metrics(y[mask], values[mask], thresholds[name][f'{budget:g}'], budget)
                if not metrics['positive']: metrics['recall'] = None
                rows.append({'subset': subset, 'model': name, 'budget': budget, **metrics})
    pd.DataFrame(rows).to_csv(DEST/'nlp_novelty_metrics.csv', index=False, encoding='utf-8-sig')


def run():
    DEST.mkdir(parents=True, exist_ok=True); CACHE.mkdir(parents=True, exist_ok=True)
    base = FullFeatureStore()
    signature = protocol(base)
    complete=DEST/'research_complete.json'
    if complete.exists():
        cached=json.loads(complete.read_text(encoding='utf-8'))
        if cached['protocol_signature']!=signature: raise RuntimeError('Research protocol changed')
        if not cached.get('model_sha256'):
            cached['model_sha256']={path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in (DEST/'models').glob('*.pt')}
            save_json(complete,cached)
        for name,digest in cached.get('model_sha256',{}).items():
            if hashlib.sha256((DEST/'models'/name).read_bytes()).hexdigest()!=digest:
                raise RuntimeError('Research model changed: '+name)
        print('Reusing completed host-holdout evaluation',flush=True)
        return cached
    novelty_analysis(base)
    rows = []; audits = []
    for held in [0, 1]:
        store, prep_audit = prepare_fold(base, held, signature)
        for use_text in [False, True]:
            model, audit = train_fold(store, held, signature, use_text)
            calibration = score(model, store, 2, 1-held)
            cal_ix = np.concatenate(list(selected_batches(store, 2, 1-held)))
            assert len(calibration) == len(cal_ix)
            # 보정 임계값을 저장한 뒤에 held-out test를 점수화한다.
            thresholds = {f'{b:g}': threshold_for_budget(calibration[store.arrays['label'][cal_ix] == 0], b)
                          for b in FPR_BUDGETS}
            save_json(DEST/'models'/f'held_host_{held}_{audit["model"]}_thresholds.json', thresholds)
            test = score(model, store, 3, held)
            test_ix = np.concatenate(list(selected_batches(store, 3, held)))
            y = store.arrays['label'][test_ix]
            for budget in FPR_BUDGETS:
                metrics = classification_metrics(y, test, thresholds[f'{budget:g}'], budget)
                if not metrics['positive']: metrics['recall'] = None
                rows.append({'held_out_host': HOST_NAMES[held], 'model': audit['model'],
                             'budget': budget, **metrics})
            audit['preprocessing'] = {k:v for k,v in prep_audit.items() if k != 'category_lookup'}
            audits.append(audit)
            pd.DataFrame(rows).to_csv(DEST/'host_holdout_metrics.csv', index=False, encoding='utf-8-sig')
            del model
            print(f'HOST HOLDOUT COMPLETE {held} {audit["model"]}', flush=True)
        del store
    hashes={path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in (DEST/'models').glob('*.pt')}
    save_json(DEST/'research_complete.json', {'protocol_signature': signature, 'models': audits,'model_sha256':hashes,
        'host_holdout_fit_host_only': True, 'all_training_rows_used': True,
        'zero_positive_test_recall_is_null': True, 'results_exploratory': True})
    print('RESEARCH EXTENSION COMPLETE', flush=True)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    run()
