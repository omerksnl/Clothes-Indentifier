"""Classical baseline and matched ResNet-50 attribute models."""
from __future__ import annotations

import math
import hashlib
import inspect
import json
import random
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageOps
from torch import nn
from torch.nn import functional as F
from torch.utils.data import Dataset, DataLoader
from torchvision.models import resnet50, ResNet50_Weights
from torchvision.transforms import functional as TF

from src.annotation.review import write_json
from .experiment_data import CATEGORIES, MULTILABEL, FEATURES, digest
from .experiment_metrics import empty_prediction, score

IMAGE_SIZE = 384


def full_image(path, size=IMAGE_SIZE):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source).convert('RGB')
        return ImageOps.pad(image, (size, size), method=Image.Resampling.BILINEAR, color=(245, 245, 245))


def gpu_profile(micro_batch=None):
    if not torch.cuda.is_available():
        return {'device': 'cpu', 'micro_batch': micro_batch or 4, 'precision': 'float32'}
    name = torch.cuda.get_device_name().upper()
    batch = 32 if 'A100' in name else 16 if 'L4' in name else 8
    bf16 = torch.cuda.get_device_capability()[0] >= 8 and torch.cuda.is_bf16_supported()
    return {'device': 'cuda', 'gpu': name, 'memory_gib': torch.cuda.get_device_properties(0).total_memory / 2**30,
            'micro_batch': micro_batch or batch, 'precision': 'bfloat16' if bf16 else 'float16'}


def save_checkpoint(path, payload):
    path = Path(path)
    temporary = path.with_suffix('.tmp')
    torch.save(payload, temporary)
    temporary.replace(path)


class AttributeModel(nn.Module):
    def __init__(self, encoder=True, pretrained=True):
        super().__init__()
        self.encoder = resnet50(weights=ResNet50_Weights.IMAGENET1K_V2 if pretrained else None) if encoder else nn.Identity()
        if encoder:
            self.encoder.fc = nn.Identity()
        self.dropout = nn.Dropout(0.2)
        self.heads = nn.ModuleDict({f: nn.Linear(2048, len(v)) for f, v in {**CATEGORIES, **MULTILABEL}.items()})
        self.heads['applicability'] = nn.Linear(2048, len(FEATURES))
        self.heads['rgb'] = nn.Linear(2048, 9)
        self.heads['present'] = nn.Linear(2048, 3)

    def forward(self, x):
        features = self.dropout(self.encoder(x))
        return {f: head(features) for f, head in self.heads.items()}


class ImageDataset(Dataset):
    def __init__(self, records, root, augment=False, cache=None):
        self.records, self.root, self.augment, self.cache = records, Path(root), augment, cache

    def __len__(self):
        return len(self.records)

    def __getitem__(self, i):
        r = self.records[i]
        flipped = self.augment and random.random() < .5
        if self.cache is not None:
            return self.cache[r['sha256']][int(flipped)].float(), i
        image = full_image(self.root / r['image_path'])
        if flipped:
            image = ImageOps.mirror(image)
        return TF.normalize(TF.to_tensor(image), [.485, .456, .406], [.229, .224, .225]), i


def frozen_features(records, root, output, device, batch_size):
    signature = digest({'weights': 'ResNet50_IMAGENET1K_V2', 'size': IMAGE_SIZE,
                        'preprocessing': inspect.getsource(full_image), 'tensor': inspect.getsource(ImageDataset.__getitem__)})[:16]
    path = Path(output) / f'resnet50_features_{signature}.pt'
    cache = torch.load(path, map_location='cpu', weights_only=True) if path.exists() else {}
    missing = list({r['sha256']: r for r in records if r['sha256'] not in cache}.values())
    if missing:
        encoder = resnet50(weights=ResNet50_Weights.IMAGENET1K_V2).to(device).eval()
        encoder.fc = nn.Identity()
        loader = DataLoader(ImageDataset(missing, root), batch_size=batch_size, shuffle=False, num_workers=0)
        with torch.inference_mode():
            for x, indices in loader:
                x = x.to(device)
                normal = encoder(x).cpu()
                mirrored = encoder(torch.flip(x, [-1])).cpu()
                for j, index in enumerate(indices.tolist()):
                    cache[missing[index]['sha256']] = torch.stack((normal[j], mirrored[j]))
        save_checkpoint(path, cache)
        del encoder
        if device.type == 'cuda':
            torch.cuda.empty_cache()
    return cache


def class_weights(records, device):
    weights = {}
    for f, labels in CATEGORIES.items():
        values = [r['targets']['categorical'][f] for r in records if r['targets']['categorical'][f] is not None]
        counts = np.bincount(values, minlength=len(labels)).astype(float)
        present = counts > 0
        w = np.ones(len(labels))
        if present.any():
            w[present] = np.sqrt(counts[present].sum() / (present.sum() * counts[present]))
        weights[f] = torch.tensor(np.clip(w, .3, 3), dtype=torch.float32, device=device)
    for f, labels in MULTILABEL.items():
        targets = np.asarray([r['targets']['multilabel'][f] for r in records if r['targets']['multilabel'][f] is not None])
        w = np.ones(len(labels))
        if len(targets):
            positives = targets.sum(axis=0)
            w = np.sqrt((len(targets) - positives + 1) / (positives + 1))
        weights[f] = torch.tensor(np.clip(w, .3, 3), dtype=torch.float32, device=device)
    return weights


def loss_for(output, records, weights):
    device = next(iter(output.values())).device
    losses = []
    for f in CATEGORIES:
        y = torch.tensor([r['targets']['categorical'][f] if r['targets']['categorical'][f] is not None else -100
                          for r in records], device=device)
        known = y != -100
        if known.any():
            losses.append(F.cross_entropy(output[f][known].float(), y[known], weight=weights[f]))
    for f, labels in MULTILABEL.items():
        known = [i for i, r in enumerate(records) if r['targets']['multilabel'][f] is not None]
        if known:
            y = torch.tensor([records[i]['targets']['multilabel'][f] for i in known], dtype=torch.float32, device=device)
            losses.append(F.binary_cross_entropy_with_logits(output[f][known].float(), y, pos_weight=weights[f]))
    app = torch.tensor([[r['targets']['applicability'][f] if r['targets']['applicability'][f] is not None else -1
                         for f in FEATURES] for r in records], dtype=torch.float32, device=device)
    known = app >= 0
    if known.any():
        losses.append(.2 * F.binary_cross_entropy_with_logits(output['applicability'].float()[known], app[known]))
    ci = [i for i, r in enumerate(records) if r['targets']['color_known']]
    if ci:
        present = torch.tensor([records[i]['targets']['present'] for i in ci], dtype=torch.float32, device=device)
        rgb = torch.tensor([records[i]['targets']['rgb'] for i in ci], dtype=torch.float32, device=device)
        losses.append(.25 * F.binary_cross_entropy_with_logits(output['present'][ci].float(), present))
        known = present.bool()
        losses.append(.25 * F.smooth_l1_loss(output['rgb'][ci].float().reshape(-1, 3, 3).sigmoid()[known], rgb[known]))
    return torch.stack(losses).sum() / max(1, len(CATEGORIES) + len(MULTILABEL)) if losses else output['rgb'].sum() * 0


def decode(output):
    result = []
    n = len(output['rgb'])
    cats = {f: output[f].argmax(1).cpu().tolist() for f in CATEGORIES}
    multi = {f: (output[f].sigmoid() >= .5).int().cpu().tolist() for f in MULTILABEL}
    apps = (output['applicability'].sigmoid() >= .5).int().cpu().tolist()
    colors = output['rgb'].reshape(-1, 3, 3).sigmoid().cpu().tolist()
    present = (output['present'].sigmoid() >= .5).int().cumprod(dim=1).cpu().tolist()
    for i in range(n):
        result.append({'categorical': {f: v[i] for f, v in cats.items()},
                       'multilabel': {f: v[i] for f, v in multi.items()},
                       'applicability': dict(zip(FEATURES, apps[i])), 'rgb': colors[i], 'present': present[i]})
    return result


@torch.inference_mode()
def predict_neural(model, records, root, device, batch_size, cache=None):
    model.eval()
    result = []
    for x, _ in DataLoader(ImageDataset(records, root, cache=cache), batch_size=batch_size, num_workers=0):
        result.extend(decode(model(x.to(device))))
    return result


def neural_optimizer(model, config):
    return torch.optim.AdamW([
        {'params': model.heads.parameters(), 'lr': config['head_lr']},
        {'params': model.encoder.parameters(), 'lr': config['encoder_lr']},
    ], weight_decay=config['weight_decay'])


def prepare_hardware(run, profile):
    path = run / 'hardware.json'
    if (run / 'last.pt').exists():
        if not path.exists():
            raise ValueError('Checkpoint hardware evidence missing; preserve this run and use a new --tag.')
        saved = json.loads(path.read_text())
        history = json.loads((run / 'history.json').read_text()) if (run / 'history.json').exists() else []
        for previous in [saved] + history:
            if any(previous.get(k, 'cpu' if k == 'gpu' else None) != profile.get(k, 'cpu' if k == 'gpu' else None)
                   for k in ('gpu', 'precision', 'micro_batch')):
                raise ValueError('Checkpoint hardware changed (GPU/precision/micro-batch). '
                                 'Resume on the original hardware or use a new --tag. Existing files are preserved.')
    write_json(path, profile)


def schedule_learning_rates(optimizer, config, epoch):
    factor = .1 + .9 * (1 + math.cos(math.pi * epoch / config['epochs'])) / 2
    for group, key in zip(optimizer.param_groups, ('head_lr', 'encoder_lr')):
        group['lr'] = config[key] * factor


def train_neural(records, root, output, run, config):
    if (run / 'training_summary.json').exists():
        print('Completed neural run exists; reusing. Select a new --tag to repeat.')
        return
    session_started = time.perf_counter()
    seed = config['seed']
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(True, warn_only=True)
    profile = gpu_profile(config.get('micro_batch'))
    micro = profile['micro_batch']
    if not 1 <= micro <= 32 or 32 % micro:
        raise ValueError('Micro batch must divide effective batch 32: 1,2,4,8,16,32.')
    device = torch.device(profile['device'])
    prepare_hardware(run, profile)
    print(profile, flush=True)
    if device.type == 'cuda':
        torch.cuda.reset_peak_memory_stats()
    frozen = config['method'] == 'frozen'
    cache = frozen_features(records['train'] + records['validation'], root, output, device, micro) if frozen else None
    last = run / 'last.pt'
    model = AttributeModel(encoder=not frozen, pretrained=not last.exists()).to(device)
    optimizer = neural_optimizer(model, config)
    amp = device.type == 'cuda'
    dtype = torch.bfloat16 if profile['precision'] == 'bfloat16' else torch.float16
    scaler = torch.amp.GradScaler('cuda', enabled=amp and dtype == torch.float16)
    weights = class_weights(records['train'], device)
    epoch, best, stale, history = 0, -1., 0, []
    previous_seconds = 0.
    if last.exists():
        state = torch.load(last, map_location='cpu', weights_only=False)
        model.load_state_dict(state['model'])
        optimizer.load_state_dict(state['optimizer'])
        if scaler.is_enabled() and state['scaler']:
            scaler.load_state_dict(state['scaler'])
        epoch, best, stale, history = state['epoch'] + 1, state['best'], state['stale'], state['history']
        previous_seconds = state.get('training_seconds', 0.)
        random.setstate(state['python_rng'])
        np.random.set_state(state['numpy_rng'])
        torch.set_rng_state(state['torch_rng'])
        if amp and state.get('cuda_rng') is not None:
            torch.cuda.set_rng_state_all(state['cuda_rng'])
        print(f'Resuming checkpoint at epoch {epoch + 1}; best validation F1={best:.4f}.', flush=True)
    for ep in range(epoch, config['epochs']):
        if not frozen and ep in (2, 5):
            stale = 0
        if stale >= config['patience'] and (frozen or ep >= 5):
            break
        model.train()
        if not frozen:
            for name, parameter in model.encoder.named_parameters():
                parameter.requires_grad_(ep >= 5 or (ep >= 2 and name.startswith('layer4.')))
            for module in model.encoder.modules():
                if isinstance(module, nn.BatchNorm2d):
                    module.eval()
        schedule_learning_rates(optimizer, config, ep)
        generator = torch.Generator().manual_seed(seed + ep)
        dataset = ImageDataset(records['train'], root, augment=True, cache=cache)
        loader = DataLoader(dataset, batch_size=micro, shuffle=True, generator=generator, num_workers=0,
                            pin_memory=amp)
        optimizer.zero_grad(set_to_none=True)
        total, count = 0., 0
        for batch_index, (x, indices) in enumerate(loader):
            selected = [records['train'][i] for i in indices.tolist()]
            window_start = (batch_index // (32 // micro)) * 32
            window_size = min(32, len(dataset) - window_start)
            with torch.autocast(device_type=device.type, dtype=dtype, enabled=amp):
                prediction = model(x.to(device))
                loss = loss_for(prediction, selected, weights)
            if not torch.isfinite(loss):
                raise ValueError('Non-finite loss; run stopped without updating checkpoint.')
            scaler.scale(loss * len(indices) / window_size).backward()
            if (batch_index + 1) % (32 // micro) == 0 or batch_index + 1 == len(loader):
                scaler.unscale_(optimizer)
                nn.utils.clip_grad_norm_(model.parameters(), 1.)
                scaler.step(optimizer)
                scaler.update()
                optimizer.zero_grad(set_to_none=True)
            total += float(loss.detach()) * len(indices)
            count += len(indices)
        predictions = predict_neural(model, records['validation'], root, device, micro, cache)
        validation = score(records['validation'], predictions, breakdown=False)
        value = validation['selection_macro_f1']
        if value is None:
            raise ValueError('Validation has no supported classification metrics.')
        improved = value > best + 1e-5
        best, stale = (value, 0) if improved else (best, stale + 1)
        history.append({'epoch': ep + 1, 'train_loss': total / count, 'validation_macro_f1': value,
                        'head_lr': optimizer.param_groups[0]['lr'], 'precision': profile['precision'],
                        'micro_batch': micro, 'gpu': profile.get('gpu', 'cpu')})
        payload = {'model': model.state_dict(), 'optimizer': optimizer.state_dict(), 'scaler': scaler.state_dict(),
                   'epoch': ep, 'best': best, 'stale': stale, 'history': history,
                   'python_rng': random.getstate(), 'numpy_rng': np.random.get_state(),
                   'torch_rng': torch.get_rng_state(), 'cuda_rng': torch.cuda.get_rng_state_all() if amp else None,
                   'training_seconds': previous_seconds + time.perf_counter() - session_started}
        if improved:
            save_checkpoint(run / 'best.pt', {'model': model.state_dict(), 'epoch': ep, 'validation': validation})
        save_checkpoint(last, payload)
        write_json(run / 'history.json', history)
        print(f"epoch {ep + 1}/{config['epochs']} loss={total / count:.4f} val_macro_f1={value:.4f} best={best:.4f}", flush=True)
    write_json(run / 'history.json', history)
    write_json(run / 'training_summary.json', {'epochs_completed': len(history), 'best_validation_macro_f1': best,
               'total_seconds_including_feature_extraction': previous_seconds + time.perf_counter() - session_started,
               'peak_vram_gib': torch.cuda.max_memory_allocated() / 2**30 if amp else None})


def classical_image_features(path):
    from skimage.color import rgb2gray, rgb2hsv
    from skimage.feature import hog, local_binary_pattern
    image = np.asarray(full_image(path, 128))
    hsv, gray = rgb2hsv(image), rgb2gray(image)
    hist = np.histogramdd(hsv.reshape(-1, 3), bins=(12, 4, 4), range=((0, 1), (0, 1), (0, 1)))[0].flatten()
    hist /= hist.sum()
    shape = hog(gray, orientations=9, pixels_per_cell=(16, 16), cells_per_block=(2, 2))
    lbp = local_binary_pattern((gray * 255).astype('uint8'), 24, 3, method='uniform')
    texture = np.histogram(lbp, bins=np.arange(27), density=True)[0]
    return np.concatenate((hist, shape, texture)).astype(np.float32)


def save_joblib(path, value):
    import joblib
    temporary = Path(path).with_suffix('.tmp')
    joblib.dump(value, temporary)
    temporary.replace(path)


def classical_features(records, root, cache_dir=None):
    import joblib
    signature = digest({'extractor': inspect.getsource(classical_image_features),
                        'image': inspect.getsource(full_image)})[:16]
    path = Path(cache_dir) / f'classical_features_{signature}.joblib' if cache_dir else None
    cache = joblib.load(path) if path and path.exists() else {}
    started, added, hits = time.perf_counter(), 0, 0
    result = []
    print(f'Classical features: {len(records)} images', flush=True)
    for i, r in enumerate(records, 1):
        key = r.get('sha256') or hashlib.sha256((Path(root) / r['image_path']).read_bytes()).hexdigest()
        if key not in cache:
            cache[key] = classical_image_features(Path(root) / r['image_path'])
            added += 1
            if path and added % 500 == 0:
                path.parent.mkdir(parents=True, exist_ok=True)
                save_joblib(path, cache)
        else:
            hits += 1
        result.append(cache[key])
        if i % 100 == 0 or i == len(records):
            print(f'  features {i}/{len(records)}, cached={hits}, elapsed={time.perf_counter()-started:.1f}s', flush=True)
    if path and added:
        path.parent.mkdir(parents=True, exist_ok=True)
        save_joblib(path, cache)
    return np.asarray(result, dtype=np.float32)


def fit_classical(x, records, alpha, checkpoint=None, shared=None):
    import joblib
    from sklearn.linear_model import SGDClassifier, Ridge
    from threadpoolctl import threadpool_limits
    signature = digest({'x': hashlib.sha256(x.tobytes()).hexdigest(), 'targets': [r['targets'] for r in records],
                        'alpha': alpha, 'solver': 'sgd-hinge-100-lsqr-100-v1'})
    models = {}
    if checkpoint and Path(checkpoint).exists():
        state = joblib.load(checkpoint)
        if state['signature'] != signature:
            raise ValueError('Classical checkpoint input changed; choose a new run tag.')
        models = state['models']
        print(f'Resumed {len(models)} completed heads (alpha={alpha})', flush=True)

    def persist():
        if checkpoint:
            save_joblib(checkpoint, {'signature': signature, 'models': models})

    def classifier(key, indices, y):
        if key in models:
            return
        if not indices:
            models[key] = -1
        elif len(set(y)) == 1:
            models[key] = int(y[0])
        else:
            y = np.asarray(y)
            _, counts = np.unique(y, return_counts=True)
            weights = {v: float(np.clip(np.sqrt(len(y) / (len(counts) * (y == v).sum())), .3, 3)) for v in set(y)}
            started = time.perf_counter()
            print(f'  fit {key}: n={len(indices)}, classes={len(counts)}', flush=True)
            with threadpool_limits(limits=2):
                models[key] = SGDClassifier(loss='hinge', alpha=alpha, class_weight=weights, max_iter=100,
                                             tol=1e-3, n_iter_no_change=5, average=True,
                                             random_state=423).fit(x[indices], y)
            print(f'  done {key}: {models[key].n_iter_} epochs, {time.perf_counter()-started:.1f}s', flush=True)
        persist()

    for f in CATEGORIES:
        ii = [i for i, r in enumerate(records) if r['targets']['categorical'][f] is not None]
        classifier(f, ii, [records[i]['targets']['categorical'][f] for i in ii])
    for f, labels in MULTILABEL.items():
        ii = [i for i, r in enumerate(records) if r['targets']['multilabel'][f] is not None]
        for j in range(len(labels)):
            classifier((f, j), ii, [records[i]['targets']['multilabel'][f][j] for i in ii])
    for f in FEATURES:
        ii = [i for i, r in enumerate(records) if r['targets']['applicability'][f] is not None]
        classifier(('applicability', f), ii, [records[i]['targets']['applicability'][f] for i in ii])
    ii = [i for i, r in enumerate(records) if r['targets']['color_known']]
    for j in range(3):
        classifier(('present', j), ii, [records[i]['targets']['present'][j] for i in ii])
        key = ('rgb', j)
        if key in models:
            continue
        if shared is not None and key in shared:
            models[key] = shared[key]
        else:
            jj = [i for i in ii if records[i]['targets']['present'][j]]
            print(f'  fit RGB rank {j+1}: n={len(jj)}', flush=True)
            with threadpool_limits(limits=2):
                models[key] = Ridge(alpha=10., solver='lsqr', max_iter=100, tol=1e-3).fit(
                    x[jj], [records[i]['targets']['rgb'][j] for i in jj]) if jj else None
        persist()
    return models


def predict_classical(models, x):
    result = [empty_prediction() for _ in x]

    def predict(key):
        m = models[key]
        return m.predict(x).tolist() if hasattr(m, 'predict') else [m] * len(x)

    for f in CATEGORIES:
        for p, value in zip(result, predict(f)):
            p['categorical'][f] = int(value)
    for f, labels in MULTILABEL.items():
        for j in range(len(labels)):
            for p, value in zip(result, predict((f, j))):
                p['multilabel'][f][j] = int(value == 1)
    for f in FEATURES:
        for p, value in zip(result, predict(('applicability', f))):
            p['applicability'][f] = int(value)
    for j in range(3):
        for p, value in zip(result, predict(('present', j))):
            p['present'][j] = int(value == 1 and (j == 0 or p['present'][j - 1]))
        if models[('rgb', j)] is not None:
            colors = models[('rgb', j)].predict(x).clip(0, 1).tolist()
            for p, rgb in zip(result, colors):
                p['rgb'][j] = rgb
    return result


def train_classical(records, root, run):
    from sklearn.preprocessing import StandardScaler
    from threadpoolctl import threadpool_limits
    started = time.perf_counter()
    scaler = StandardScaler()
    x = scaler.fit_transform(classical_features(records['train'], root, run.parent))
    xv = scaler.transform(classical_features(records['validation'], root, run.parent))
    best, trials = -1., []
    shared = None
    for alpha in (1e-4, 1e-3):
        print(f'Classical SVM/SGD: alpha={alpha}, max_epochs=100', flush=True)
        models = fit_classical(x, records['train'], alpha, checkpoint=run / f'heads_alpha{alpha}.joblib', shared=shared)
        shared = models
        with threadpool_limits(limits=2):
            metrics = score(records['validation'], predict_classical(models, xv), breakdown=False)
        value = metrics['selection_macro_f1']
        if value is None:
            raise ValueError('Validation has no supported classification metrics.')
        trials.append({'alpha': alpha, 'validation_macro_f1': value})
        if value > best:
            best = value
            save_joblib(run / 'classical.joblib', {'scaler': scaler, 'models': models, 'alpha': alpha,
                                                   'solver': 'SGDClassifier_hinge'})
        write_json(run / 'classical_trials.json', trials)
        print(f'alpha={alpha} validation_macro_f1={value:.4f}', flush=True)
    write_json(run / 'training_summary.json', {'solver': 'SGDClassifier_hinge', 'trials': trials, 'best_validation_macro_f1': best,
                                               'seconds_this_session': time.perf_counter() - started})
