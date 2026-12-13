"""Controlled leg_shape-only improvement experiments on frozen Final B encoder and non-leg heads.

All non-leg heads and the ResNet50 encoder are loaded from the verified Final B
checkpoint and frozen permanently (including BatchNorm running statistics).
Only the leg_shape branch is trained and evaluated.

Supports:
- Baseline checkpoint reproduction on the frozen 300 validation crops.
- Verified training-only 41-photo leg_shape label revision (apply_training_patch.py --features leg_shape).
- Verified training-only 257-photo full-image crop repair (apply_training_crop_revision.py).
- Control linear leg head vs. global residual MLP head vs. automatic regional vertical-profile leg branch.
"""
from __future__ import annotations

import argparse
import copy
import importlib.metadata
import json
import math
import random
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader

from src.annotation.review import write_csv, write_json
from . import experiment_models as models
from .experiment import dataset_signature
from .experiment_data import CATEGORIES, FEATURES, MULTILABEL, digest
from .experiment_metrics import score
from .improvement_experiments import DATA_COMMIT, HELDOUT_SHA, inputs as validate_baseline_inputs, read
from .pipeline import atomic_json, file_sha
from .pipeline_resume import stable_input

LEG_VOCAB = CATEGORIES['leg_shape']
NON_LEG_CATS = tuple(f for f in CATEGORIES if f != 'leg_shape')
NON_LEG_HEADS = NON_LEG_CATS + tuple(MULTILABEL) + ('applicability', 'rgb', 'present')
STW_INDICES = {LEG_VOCAB.index('straight'), LEG_VOCAB.index('tapered'), LEG_VOCAB.index('wide')}


class GlobalMLPLegBranch(nn.Module):
    """Zero-init residual MLP over frozen 2048-d global features added to Final B leg_shape head."""

    def __init__(self, base_head: nn.Linear, in_dim: int = 2048, hidden_dim: int = 256, num_classes: int = 7):
        super().__init__()
        self.base_head = nn.Linear(in_dim, num_classes)
        self.base_head.load_state_dict(base_head.state_dict())
        self.dropout = nn.Dropout(0.25)
        self.residual = nn.Sequential(
            nn.LayerNorm(in_dim),
            nn.Linear(in_dim, hidden_dim),
            nn.ReLU(inplace=True),
            nn.Dropout(0.3),
            nn.Linear(hidden_dim, num_classes),
        )
        nn.init.zeros_(self.residual[-1].weight)
        nn.init.zeros_(self.residual[-1].bias)

    def forward(self, fmap: torch.Tensor, global_feat: torch.Tensor) -> torch.Tensor:
        g = global_feat.float()
        return self.base_head(self.dropout(g)) + self.residual(g)


class RegionalLegBranch(nn.Module):
    """Automatic lower-leg & vertical-profile regional branch over frozen layer4 (2048x12x12).

    Preserves vertical geometry (upper thigh -> middle knee/calf -> lower ankle/hem)
    plus explicit vertical contrast (lower - upper, lower - mid) and 2-head positional
    spatial attention, fused as a zero-init residual on top of Final B's global leg_shape head.
    No manual boxes, no external detector, image-only automatic inference.
    """

    def __init__(self, base_head: nn.Linear, in_channels: int = 2048, proj_dim: int = 128,
                 hidden_dim: int = 256, num_classes: int = 7):
        super().__init__()
        self.base_head = nn.Linear(in_channels, num_classes)
        self.base_head.load_state_dict(base_head.state_dict())
        self.global_dropout = nn.Dropout(0.2)

        self.reduce = nn.Sequential(
            nn.Conv2d(in_channels, proj_dim, kernel_size=1, bias=False),
            nn.GroupNorm(16, proj_dim),
            nn.ReLU(inplace=True),
            nn.Dropout2d(0.2),
        )
        # 2-head spatial attention with normalized (y, x) coordinate channels
        self.attn_net = nn.Sequential(
            nn.Conv2d(proj_dim + 2, 32, kernel_size=1),
            nn.ReLU(inplace=True),
            nn.Conv2d(32, 2, kernel_size=1),
        )
        nn.init.zeros_(self.attn_net[-1].weight)
        nn.init.zeros_(self.attn_net[-1].bias)

        # Features: 3 bands * (avg + max) = 6 * proj_dim
        #         + 2 vertical diffs (lower-upper, lower-mid) = 2 * proj_dim
        #         + 2 spatial attention heads = 2 * proj_dim
        # Total = 10 * proj_dim = 1280
        fused_dim = 10 * proj_dim
        self.regional_head = nn.Sequential(
            nn.LayerNorm(fused_dim),
            nn.Linear(fused_dim, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(inplace=True),
            nn.Dropout(0.35),
            nn.Linear(hidden_dim, num_classes),
        )
        nn.init.zeros_(self.regional_head[-1].weight)
        nn.init.zeros_(self.regional_head[-1].bias)

        self.capture_attention = False
        self.latest_attention = None

    def _coord_grid(self, h: int, w: int, device: torch.device, dtype: torch.dtype) -> torch.Tensor:
        ys = torch.linspace(-1.0, 1.0, h, device=device, dtype=dtype).view(1, 1, h, 1).expand(1, 1, h, w)
        xs = torch.linspace(-1.0, 1.0, w, device=device, dtype=dtype).view(1, 1, 1, w).expand(1, 1, h, w)
        return torch.cat([ys, xs], dim=1)

    def forward(self, fmap: torch.Tensor, global_feat: torch.Tensor) -> torch.Tensor:
        x = self.reduce(fmap.float())  # (B, C, H, W)
        b, c, h, w = x.shape

        # Vertical strip pyramid (top/thigh, middle/knee, bottom/ankle-hem)
        h1 = max(1, h // 3)
        h2 = max(h1 + 1, (2 * h) // 3)
        bands = (x[:, :, :h1, :], x[:, :, h1:h2, :], x[:, :, h2:, :])
        band_means = [band.mean(dim=(2, 3)) for band in bands]
        band_maxs = [band.amax(dim=(2, 3)) for band in bands]

        diff_low_up = band_means[2] - band_means[0]
        diff_low_mid = band_means[2] - band_means[1]

        # Positional 2-head spatial attention over HxW
        coords = self._coord_grid(h, w, x.device, x.dtype).expand(b, -1, -1, -1)
        attn_logits = self.attn_net(torch.cat([x, coords], dim=1))  # (B, 2, H, W)
        attn = attn_logits.flatten(2).softmax(dim=-1)  # (B, 2, HW)
        if self.capture_attention:
            self.latest_attention = attn.detach().reshape(b, 2, h, w)
        else:
            self.latest_attention = None
        x_flat = x.flatten(2)  # (B, C, HW)
        attn_feat = torch.einsum('bks,bcs->bkc', attn, x_flat).reshape(b, 2 * c)

        regional = torch.cat(band_means + band_maxs + [diff_low_up, diff_low_mid, attn_feat], dim=-1)
        base_logits = self.base_head(self.global_dropout(global_feat.float()))
        return base_logits + self.regional_head(regional)


class FrozenEncoderLegModel(nn.Module):
    """Wraps a verified Final B AttributeModel, freezing encoder + all 14 non-leg heads."""

    def __init__(self, leg_arch: str = 'regional_vertical_branch', init_state: dict | None = None):
        super().__init__()
        self.leg_arch = leg_arch
        self.base = models.AttributeModel(encoder=True, pretrained=False)
        if init_state is not None:
            self.base.load_state_dict(init_state, strict=True)

        # Freeze encoder and all 14 non-leg heads permanently.
        for p in self.base.encoder.parameters():
            p.requires_grad_(False)
        for name in NON_LEG_HEADS:
            for p in self.base.heads[name].parameters():
                p.requires_grad_(False)

        if leg_arch == 'linear_baseline':
            self.leg_branch = None
            for p in self.base.heads['leg_shape'].parameters():
                p.requires_grad_(True)
        elif leg_arch == 'global_mlp_residual':
            for p in self.base.heads['leg_shape'].parameters():
                p.requires_grad_(False)
            self.leg_branch = GlobalMLPLegBranch(self.base.heads['leg_shape'], num_classes=len(LEG_VOCAB))
        elif leg_arch == 'regional_vertical_branch':
            for p in self.base.heads['leg_shape'].parameters():
                p.requires_grad_(False)
            self.leg_branch = RegionalLegBranch(self.base.heads['leg_shape'], num_classes=len(LEG_VOCAB))
        else:
            raise ValueError(f'Unknown leg_arch: {leg_arch!r}')

        self._freeze_base_eval()
        self.model_metadata = {
            'encoder': 'frozen_final_B_resnet50',
            'non_leg_heads': 'frozen_final_B_exact',
            'leg_arch': leg_arch,
            'trainable_parameters': sum(p.numel() for p in self.parameters() if p.requires_grad),
            'total_parameters': sum(p.numel() for p in self.parameters()),
        }

    def _freeze_base_eval(self):
        self.base.encoder.eval()
        for name in NON_LEG_HEADS:
            self.base.heads[name].eval()

    def train(self, mode: bool = True):
        super().train(mode)
        self._freeze_base_eval()
        return self

    def trainable_parameters(self):
        return [p for p in self.parameters() if p.requires_grad]

    def forward(self, x: torch.Tensor):
        enc = self.base.encoder
        with torch.no_grad():
            h = enc.maxpool(enc.relu(enc.bn1(enc.conv1(x))))
            h = enc.layer4(enc.layer3(enc.layer2(enc.layer1(h))))
            pooled = enc.avgpool(h)
            global_feat = torch.flatten(pooled, 1)
            out = {name: self.base.heads[name](global_feat) for name in NON_LEG_HEADS}

        if self.leg_arch == 'linear_baseline':
            dropped = self.base.dropout(global_feat)
            out['leg_shape'] = self.base.heads['leg_shape'](dropped)
        else:
            out['leg_shape'] = self.leg_branch(h, global_feat)
        return out


def leg_class_weights(train_records, device):
    values = [r['targets']['categorical']['leg_shape'] for r in train_records
              if r['targets']['categorical']['leg_shape'] is not None]
    counts = np.bincount(values, minlength=len(LEG_VOCAB)).astype(float)
    present = counts > 0
    w = np.ones(len(LEG_VOCAB))
    if present.any():
        w[present] = np.sqrt(counts[present].sum() / (present.sum() * counts[present]))
    return torch.tensor(np.clip(w, 0.3, 3.0), dtype=torch.float32, device=device)


def leg_loss(output, records, class_w: torch.Tensor, loss_mode: str = 'v3_ce'):
    device = output['leg_shape'].device
    y = torch.tensor(
        [r['targets']['categorical']['leg_shape'] if r['targets']['categorical']['leg_shape'] is not None else -100
         for r in records],
        dtype=torch.long, device=device,
    )
    known = y != -100
    if not known.any():
        return output['leg_shape'].sum() * 0.0
    logits = output['leg_shape'][known].float()
    targets = y[known]
    if loss_mode == 'v3_ce':
        return F.cross_entropy(logits, targets, weight=class_w)
    if loss_mode == 'smooth_ce':
        return F.cross_entropy(logits, targets, weight=class_w, label_smoothing=0.05)
    if loss_mode == 'confusion_ce':
        # Per-sample class-weighted smooth CE with mild emphasis on confused straight/tapered/wide classes
        per_sample = F.cross_entropy(logits, targets, weight=class_w, label_smoothing=0.05, reduction='none')
        stw_mask = torch.isin(targets, torch.tensor(sorted(STW_INDICES), device=device))
        sample_w = torch.where(stw_mask, torch.tensor(1.25, device=device), torch.tensor(1.0, device=device))
        return (per_sample * sample_w).sum() / sample_w.sum()
    raise ValueError(f'Unknown loss_mode: {loss_mode!r}')


def prepare_revised_inputs(args, repo_root: Path):
    """Validate original Final B baseline first, then apply optional verified training-only revisions."""
    records, baseline, proofs, boxes = validate_baseline_inputs(args)
    derived_dir = args.output / 'derived_inputs'
    derived_dir.mkdir(parents=True, exist_ok=True)
    review_dir = repo_root / 'data/inceleme/color_leg_20261213'
    export_hashes = read(review_dir / 'export_hashes.json')

    revision_meta = {
        'label_revision': args.label_revision,
        'crop_revision': args.crop_revision,
        'baseline_manifest_sha256': baseline['pipeline']['final_manifest_sha256'],
        'baseline_input_manifest_sha256': baseline['input_manifest_sha256'],
        'baseline_dataset_sha256': baseline['dataset_sha256'],
    }

    active_records = copy.deepcopy(records)
    active_proofs = copy.deepcopy(proofs)
    active_boxes = copy.deepcopy(boxes)

    # 1. Optional 41-photo leg_shape label patch via official exporter
    if args.label_revision == 'leg_41':
        patched_manifest_path = derived_dir / 'leg_manifest_20261213.json'
        if not patched_manifest_path.exists():
            subprocess.run(
                [sys.executable, str(review_dir / 'apply_training_patch.py'),
                 '--manifest', str(args.manifest),
                 '--output', str(patched_manifest_path),
                 '--features', 'leg_shape'],
                check=True,
            )
        patched_sha = file_sha(patched_manifest_path)
        expected_sha = export_hashes['leg']['sha256']
        if patched_sha != expected_sha:
            raise ValueError(f'Leg-patched manifest SHA mismatch: got {patched_sha}, expected {expected_sha}')
        patched_manifest = read(patched_manifest_path)
        heldout_check = {s: [{k: r[k] for k in ('photo_id', 'sha256', 'targets')} for r in patched_manifest['records'][s]]
                         for s in ('validation', 'test')}
        if digest(heldout_check) != HELDOUT_SHA:
            raise ValueError('Patched manifest altered heldout records!')
        root = args.root.resolve()
        for r in patched_manifest['records']['train']:
            r['image_path'] = str((root / r['image_path']).resolve())
        for r in patched_manifest['records']['validation']:
            r['image_path'] = str((root / r['image_path']).resolve())
        active_records['train'] = patched_manifest['records']['train']
        revision_meta['patched_manifest_sha256'] = patched_sha
        revision_meta['leg_corrected_photos'] = patched_manifest['training_label_revision']['corrected_photos']

    # 2. Optional 257-photo training crop repair via official exporter
    if args.crop_revision == 'reviewed_257':
        reviewed_proof_path = derived_dir / 'reviewed_crop_input_manifest.json'
        if not reviewed_proof_path.exists():
            subprocess.run(
                [sys.executable, str(review_dir / 'apply_training_crop_revision.py'),
                 '--manifest', str(args.manifest),
                 '--input-manifest', str(args.baseline_run / 'input_manifest.json'),
                 '--root', str(args.root),
                 '--output', str(reviewed_proof_path)],
                check=True,
            )
        reviewed_proof_sha = file_sha(reviewed_proof_path)
        if reviewed_proof_sha != export_hashes['reviewed_crops']['sha256']:
            raise ValueError('Reviewed crop proof SHA mismatch.')
        active_proofs = read(reviewed_proof_path)
        if digest(active_proofs) != export_hashes['reviewed_crops']['proof_digest']:
            raise ValueError('Reviewed crop proof digest mismatch.')

        crop_rev = read(review_dir / 'training_crop_revision.json')
        for ov in crop_rev['overrides']:
            pid = ov['photo_id']
            active_boxes['entries'][pid] = {
                'status': 'fallback',
                'reason': 'reviewed_training_crop_repair_20261213',
                'box': ov['new_box'],
                'raw_box': None,
                'image_sha256': ov['source_sha256'],
            }
        revision_meta['reviewed_crop_proof_sha256'] = reviewed_proof_sha
        revision_meta['reviewed_crop_proof_digest'] = export_hashes['reviewed_crops']['proof_digest']
        revision_meta['repaired_training_crops'] = len(crop_rev['overrides'])

    # Refresh targets_sha256 ONLY in derived training proofs when label_revision is active
    if args.label_revision == 'leg_41':
        refreshed = 0
        for rec, prf in zip(active_records['train'], active_proofs['train']):
            new_tsha = digest(rec['targets'])
            if prf['targets_sha256'] != new_tsha:
                prf['targets_sha256'] = new_tsha
                refreshed += 1
        if refreshed != 41:
            raise ValueError(f'Expected 41 refreshed training target hashes, got {refreshed}')

    # Verify validation proofs remain 100% identical to baseline
    if active_proofs['validation'] != proofs['validation']:
        raise ValueError('Validation proofs must remain strictly identical to baseline.')

    virtual = {
        split: [dict(rec, sha256=prf['rgb_sha256']) for rec, prf in zip(active_records[split], active_proofs[split])]
        for split in ('train', 'validation')
    }
    revision_meta['derived_input_manifest_sha256'] = digest(active_proofs)
    revision_meta['derived_dataset_sha256'] = dataset_signature(virtual)
    return active_records, baseline, active_proofs, active_boxes, revision_meta


def materialize_inputs(records, proofs, boxes, crop_cache: Path, splits, train_leg_only: bool = True):
    result = {'test': []}
    for split in splits:
        result[split] = []
        pairs = list(zip(records[split], proofs[split]))
        if split == 'train' and train_leg_only:
            pairs = [(r, p) for r, p in pairs if r['targets']['categorical']['leg_shape'] is not None]
        for idx, (record, proof) in enumerate(pairs, 1):
            if file_sha(record['image_path']) != record['sha256']:
                raise ValueError('Changed original image: ' + record['photo_id'])
            crop, evidence = stable_input(record, boxes['entries'][record['photo_id']], crop_cache)
            if evidence != proof:
                raise ValueError('Materialized crop pixels/targets mismatch proof: ' + record['photo_id'])
            result[split].append(crop)
            if idx % 1000 == 0:
                print(f'{split}: verified inputs {idx}/{len(pairs)}', flush=True)
    return result


def verify_non_leg_unchanged(baseline_preds: dict, current_preds: dict, val_ids: list[str]):
    """Assert every single non-leg prediction is 100% identical to baseline Final B."""
    diffs = []
    for pid in val_ids:
        b = baseline_preds[pid]
        c = current_preds[pid]
        for f in NON_LEG_CATS:
            if b['categorical'][f] != c['categorical'][f]:
                diffs.append((pid, f'categorical.{f}'))
        if b['multilabel'] != c['multilabel']:
            diffs.append((pid, 'multilabel'))
        if b['applicability'] != c['applicability']:
            diffs.append((pid, 'applicability'))
        if b['present'] != c['present']:
            diffs.append((pid, 'present'))
        if not np.allclose(b['rgb'], c['rgb'], atol=1e-4):
            diffs.append((pid, 'rgb'))
    return diffs


def build_config(args, baseline, revision_meta, known_leg_train_count: int):
    folder = Path(__file__).parent
    names = ('leg_shape_improvement.py', 'improvement_experiments.py', 'experiment_models.py',
             'experiment_data.py', 'experiment_metrics.py', 'pipeline.py', 'pipeline_resume.py')
    packages = {n: importlib.metadata.version(n) for n in
                ('torch', 'torchvision', 'numpy', 'Pillow', 'scikit-learn')}
    return {
        'experiment': 'leg_shape_improvement',
        'tag': args.tag,
        'leg_arch': args.leg_arch,
        'loss_mode': args.loss_mode,
        'label_revision': args.label_revision,
        'crop_revision': args.crop_revision,
        'seed': 423,
        'training_seed': 423,
        'source_seed': 423,
        'train_count_total': 10169,
        'train_count_leg_known': known_leg_train_count,
        'image_size': 384,
        'effective_batch': 32,
        'micro_batch': args.micro_batch,
        'head_lr': args.head_lr,
        'weight_decay': args.weight_decay,
        'epochs': args.epochs,
        'patience': args.patience,
        'classes': CATEGORIES,
        'multilabel': MULTILABEL,
        'pipeline': baseline['pipeline'],
        'baseline_config_sha256': file_sha(args.baseline_run / 'run.json'),
        'baseline_checkpoint_sha256': file_sha(args.baseline_run / 'best.pt'),
        'revision_meta': revision_meta,
        'code_sha256': digest({n: (folder / n).read_text(encoding='utf-8') for n in names}),
        'packages': packages,
        'baseline_packages': baseline['packages'],
        'python': sys.version,
        'augmentation': 'horizontal_flip_probability_0.5_only',
        'preprocessing': '384_ImageOps_pad_bilinear_imagenet_mean_std',
        'frozen_components': 'resnet50_encoder_and_all_14_non_leg_heads',
    }


def guard_run(output: Path, config: dict):
    output.mkdir(parents=True, exist_ok=True)
    path = output / 'run.json'
    if path.exists():
        previous = read(path)
        if previous != config:
            changed = sorted(k for k in set(config) | set(previous) if config.get(k) != previous.get(k))
            raise ValueError('Existing run differs in ' + ', '.join(changed) + '. Use a new output/tag.')
    else:
        atomic_json(path, config)


def train_leg_branch(args, records, proofs, boxes, config):
    run = args.output
    if (run / 'training_summary.json').exists():
        print(f'Completed leg_shape run exists at {run}; reusing.', flush=True)
        return
    if not torch.cuda.is_available():
        raise RuntimeError('Leg-shape improvement training requires a Colab CUDA runtime.')

    profile = models.gpu_profile(config['micro_batch'])
    micro = profile['micro_batch']
    if micro not in (1, 2, 4, 8, 16, 32):
        raise ValueError('micro_batch must divide 32.')
    models.prepare_hardware(run, profile)

    cropped = materialize_inputs(records, proofs, boxes, args.crop_cache, ['train', 'validation'], train_leg_only=True)
    atomic_json(run / 'input_manifest.json', proofs)
    atomic_json(run / 'photo_ids.json', {s: [r['photo_id'] for r in members] for s, members in records.items()})

    started = time.perf_counter()
    seed = config['seed']
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(True, warn_only=True)

    device = torch.device('cuda')
    torch.cuda.reset_peak_memory_stats()

    base_state = torch.load(args.baseline_run / 'best.pt', map_location='cpu', weights_only=False)['model']
    model = FrozenEncoderLegModel(leg_arch=config['leg_arch'], init_state=base_state).to(device)
    write_json(run / 'model_metadata.json', model.model_metadata)

    class_w = leg_class_weights(cropped['train'], device)
    optimizer = torch.optim.AdamW(model.trainable_parameters(), lr=config['head_lr'], weight_decay=config['weight_decay'])
    dtype = torch.bfloat16 if profile['precision'] == 'bfloat16' else torch.float16
    scaler = torch.amp.GradScaler('cuda', enabled=(dtype == torch.float16))

    last = run / 'last.pt'
    start_epoch, best_score, best_acc, stale, history, prev_seconds, prev_peak = 0, -1.0, -1.0, 0, [], 0.0, 0.0

    if last.exists():
        state = torch.load(last, map_location='cpu', weights_only=False)
        model.load_state_dict(state['model'])
        optimizer.load_state_dict(state['optimizer'])
        scaler.load_state_dict(state['scaler'])
        start_epoch = state['epoch'] + 1
        best_score = state['best_leg_f1']
        best_acc = state.get('best_leg_acc', -1.0)
        stale = state['stale']
        history = state['history']
        prev_seconds = state['training_seconds']
        prev_peak = state.get('peak_vram_gib', 0.0)
        random.setstate(state['python_rng'])
        np.random.set_state(state['numpy_rng'])
        torch.set_rng_state(state['torch_rng'])
        torch.cuda.set_rng_state_all(state['cuda_rng'])
        print(f'Resuming {config["tag"]} at epoch {start_epoch + 1}; best_leg_f1={best_score:.4f}', flush=True)

    print(dict(profile, tag=config['tag'], leg_arch=config['leg_arch'], loss_mode=config['loss_mode'],
               train_leg_known=len(cropped['train']),
               trainable_params=model.model_metadata['trainable_parameters']), flush=True)

    for ep in range(start_epoch, config['epochs']):
        if stale >= config['patience']:
            break
        ep_started = time.perf_counter()
        model.train()
        factor = 0.1 + 0.9 * (1.0 + math.cos(math.pi * ep / config['epochs'])) / 2.0
        for g in optimizer.param_groups:
            g['lr'] = config['head_lr'] * factor

        loader = DataLoader(
            models.ImageDataset(cropped['train'], args.root, augment=True),
            batch_size=32, shuffle=True,
            generator=torch.Generator().manual_seed(seed + ep),
            num_workers=0, pin_memory=True,
        )
        total_loss, count, skipped_steps = 0.0, 0, 0
        for x, indices in loader:
            selected = [cropped['train'][i] for i in indices.tolist()]
            optimizer.zero_grad(set_to_none=True)
            window_loss = 0.0
            n_sel = len(selected)
            for start in range(0, n_sel, micro):
                sub_x = x[start:start + micro].to(device, non_blocking=True)
                sub_rec = selected[start:start + micro]
                scale_frac = len(sub_rec) / n_sel
                with torch.autocast(device_type='cuda', dtype=dtype):
                    pred = model(sub_x)
                    loss = leg_loss(pred, sub_rec, class_w, loss_mode=config['loss_mode']) * scale_frac
                if not torch.isfinite(loss):
                    raise ValueError('Non-finite leg_shape loss; checkpoint preserved.')
                scaler.scale(loss).backward()
                window_loss += float(loss.detach())
            scaler.unscale_(optimizer)
            nn.utils.clip_grad_norm_(model.trainable_parameters(), 1.0, error_if_nonfinite=not scaler.is_enabled())
            prev_scale = scaler.get_scale()
            scaler.step(optimizer)
            scaler.update()
            if scaler.is_enabled() and scaler.get_scale() < prev_scale:
                skipped_steps += 1
            total_loss += window_loss * n_sel
            count += n_sel

        val_preds = models.predict_neural(model, cropped['validation'], args.root, device, max(micro, 8))
        val_metrics = score(records['validation'], val_preds, breakdown=False)
        leg_f1 = val_metrics['leg_shape']['macro_f1_supported']
        leg_acc = val_metrics['leg_shape']['accuracy']
        macro_f1 = val_metrics['selection_macro_f1']
        pc = val_metrics['leg_shape']['per_class']
        if leg_f1 is None or not math.isfinite(leg_f1):
            raise ValueError('Non-finite validation leg_shape F1.')

        improved = (leg_f1 > best_score + 1e-5) or (abs(leg_f1 - best_score) <= 1e-5 and leg_acc > best_acc + 1e-5)
        if improved:
            best_score, best_acc, stale = leg_f1, leg_acc, 0
        else:
            stale += 1

        ep_sec = time.perf_counter() - ep_started
        history.append({
            'epoch': ep + 1,
            'train_loss': total_loss / max(1, count),
            'val_leg_macro_f1': leg_f1,
            'val_leg_accuracy': leg_acc,
            'val_straight_f1': pc['straight']['f1-score'],
            'val_tapered_f1': pc['tapered']['f1-score'],
            'val_wide_f1': pc['wide']['f1-score'],
            'val_cuffed_f1': pc['cuffed']['f1-score'],
            'val_selection_macro_f1': macro_f1,
            'head_lr': optimizer.param_groups[0]['lr'],
            'precision': profile['precision'],
            'micro_batch': micro,
            'gpu': profile['gpu'],
            'epoch_seconds': ep_sec,
            'amp_skipped_steps': skipped_steps,
        })
        elapsed = prev_seconds + time.perf_counter() - started
        peak = max(prev_peak, torch.cuda.max_memory_allocated() / 2**30)
        if improved:
            models.save_checkpoint(run / 'best.pt', {
                'model': model.state_dict(),
                'epoch': ep,
                'validation': val_metrics,
                'leg_arch': config['leg_arch'],
            })
        models.save_checkpoint(last, {
            'model': model.state_dict(),
            'optimizer': optimizer.state_dict(),
            'scaler': scaler.state_dict(),
            'epoch': ep,
            'best_leg_f1': best_score,
            'best_leg_acc': best_acc,
            'stale': stale,
            'history': history,
            'config': config,
            'hardware': profile,
            'python_rng': random.getstate(),
            'numpy_rng': np.random.get_state(),
            'torch_rng': torch.get_rng_state(),
            'cuda_rng': torch.cuda.get_rng_state_all(),
            'training_seconds': elapsed,
            'peak_vram_gib': peak,
        })
        write_json(run / 'history.json', history)
        print(f'[{config["tag"]}] ep {ep+1}/{config["epochs"]} loss={total_loss/max(1,count):.4f} '
              f'leg_f1={leg_f1:.4f} (best={best_score:.4f}) acc={leg_acc:.3f} '
              f'str={pc["straight"]["f1-score"]:.3f} tap={pc["tapered"]["f1-score"]:.3f} '
              f'wid={pc["wide"]["f1-score"]:.3f} cuf={pc["cuffed"]["f1-score"]:.3f} '
              f'macro={macro_f1:.5f} s={ep_sec:.1f}', flush=True)

    write_json(run / 'training_summary.json', {
        'tag': config['tag'],
        'leg_arch': config['leg_arch'],
        'loss_mode': config['loss_mode'],
        'label_revision': config['label_revision'],
        'crop_revision': config['crop_revision'],
        'epochs_completed': len(history),
        'best_val_leg_macro_f1': best_score,
        'best_val_leg_accuracy': best_acc,
        'total_seconds': prev_seconds + time.perf_counter() - started,
        'peak_vram_gib': max(prev_peak, torch.cuda.max_memory_allocated() / 2**30),
        'hardware': profile,
        'effective_batch': 32,
        'micro_batch': micro,
    })


def compute_leg_analysis(val_records, base_preds: dict, new_preds: dict):
    paired_rows = []
    for rec in val_records:
        pid = rec['photo_id']
        t = rec['targets']
        true_idx = t['categorical']['leg_shape']
        if true_idx is None:
            continue
        true_lbl = LEG_VOCAB[true_idx]
        bp, np_ = base_preds[pid], new_preds[pid]
        b_app = bp['applicability']['leg_shape']
        n_app = np_['applicability']['leg_shape']
        b_pred = LEG_VOCAB[bp['categorical']['leg_shape']] if b_app == 1 else 'abstain'
        n_pred = LEG_VOCAB[np_['categorical']['leg_shape']] if n_app == 1 else 'abstain'
        gt = CATEGORIES['garment_type'][t['categorical']['garment_type']] if t['categorical']['garment_type'] is not None else 'unknown'
        tl_idx = t['categorical']['trouser_length']
        tlen = CATEGORIES['trouser_length'][tl_idx] if tl_idx is not None else t['states'].get('trouser_length', 'missing')
        b_ok = int(b_pred == true_lbl)
        n_ok = int(n_pred == true_lbl)
        status = 'both_correct' if (b_ok and n_ok) else 'fixed' if (not b_ok and n_ok) else 'broken' if (b_ok and not n_ok) else 'both_wrong'
        paired_rows.append({
            'photo_id': pid,
            'garment_type': gt,
            'presentation': rec.get('presentation', 'unknown'),
            'source': rec.get('source', 'unknown'),
            'trouser_length': tlen,
            'true_leg': true_lbl,
            'baseline_pred': b_pred,
            'new_pred': n_pred,
            'baseline_correct': b_ok,
            'new_correct': n_ok,
            'status': status,
        })

    def summarize(group_type, group_val, subset):
        n = len(subset)
        b_c = sum(r['baseline_correct'] for r in subset)
        n_c = sum(r['new_correct'] for r in subset)
        return {
            'group_type': group_type,
            'group': group_val,
            'photos': n,
            'baseline_correct': b_c,
            'new_correct': n_c,
            'baseline_acc': round(b_c / max(1, n), 4),
            'new_acc': round(n_c / max(1, n), 4),
            'delta_acc': round((n_c - b_c) / max(1, n), 4),
            'fixed': sum(r['status'] == 'fixed' for r in subset),
            'broken': sum(r['status'] == 'broken' for r in subset),
        }

    subgroups = [summarize('overall', 'all', paired_rows)]
    for col in ('garment_type', 'presentation', 'source', 'trouser_length', 'true_leg'):
        for val in sorted({r[col] for r in paired_rows}):
            subgroups.append(summarize(col, val, [r for r in paired_rows if r[col] == val]))
    return paired_rows, subgroups


def validate_leg_branch(args, records, proofs, boxes, config):
    run = args.output
    if not (run / 'training_summary.json').is_file():
        raise ValueError('Finish training before validation.')
    cropped = materialize_inputs(records, proofs, boxes, args.crop_cache, ['validation'], train_leg_only=True)
    device = torch.device(models.gpu_profile()['device'])
    state = torch.load(run / 'best.pt', map_location='cpu', weights_only=False)
    model = FrozenEncoderLegModel(leg_arch=config['leg_arch']).to(device).eval()
    model.load_state_dict(state['model'], strict=True)

    predictions = models.predict_neural(model, cropped['validation'], args.root, device, max(args.micro_batch, 8))
    metrics = score(records['validation'], predictions)
    rows = [{'photo_id': r['photo_id'], 'prediction': p} for r, p in zip(records['validation'], predictions)]

    base_rows = read(args.baseline_run / 'validation_predictions.json')
    base_preds = {r['photo_id']: r['prediction'] for r in base_rows}
    new_preds = {r['photo_id']: r['prediction'] for r in rows}
    val_ids = [r['photo_id'] for r in records['validation']]
    base_metrics = score(records['validation'], [base_preds[p] for p in val_ids])

    non_leg_diffs = verify_non_leg_unchanged(base_preds, new_preds, val_ids)

    atomic_json(run / 'validation_metrics.json', metrics)
    atomic_json(run / 'validation_predictions.json', rows)
    atomic_json(run / 'validation_protocol.json', {
        'heldout_sha256': HELDOUT_SHA,
        'threshold': 0.5,
        'best_epoch': state['epoch'] + 1,
        'checkpoint_sha256': file_sha(run / 'best.pt'),
        'baseline_checkpoint_sha256': config['baseline_checkpoint_sha256'],
        'non_leg_diffs_vs_saved_baseline': len(non_leg_diffs),
        'image_only': True,
        'test_evaluated': False,
        'paid_api_calls': 0,
    })

    # Per-class comparison CSV
    class_rows = []
    b_pc = base_metrics['leg_shape']['per_class']
    n_pc = metrics['leg_shape']['per_class']
    for cls in LEG_VOCAB:
        class_rows.append({
            'class': cls,
            'support': int(b_pc[cls]['support']),
            'baseline_precision': round(b_pc[cls]['precision'], 4),
            'baseline_recall': round(b_pc[cls]['recall'], 4),
            'baseline_f1': round(b_pc[cls]['f1-score'], 4),
            'new_precision': round(n_pc[cls]['precision'], 4),
            'new_recall': round(n_pc[cls]['recall'], 4),
            'new_f1': round(n_pc[cls]['f1-score'], 4),
            'delta_f1': round(n_pc[cls]['f1-score'] - b_pc[cls]['f1-score'], 4),
        })
    write_csv(run / 'leg_class_comparison.csv', list(class_rows[0]), class_rows)

    # Confusion matrix CSV
    cm_labels = metrics['leg_shape']['confusion_labels']
    cm_rows = []
    for lbl, row_vals in zip(cm_labels, metrics['leg_shape']['confusion']):
        cm_rows.append({'true_label': lbl, **dict(zip(cm_labels, row_vals))})
    write_csv(run / 'leg_confusion_matrix.csv', list(cm_rows[0]), cm_rows)

    paired, subgroups = compute_leg_analysis(records['validation'], base_preds, new_preds)
    write_csv(run / 'paired_leg_errors.csv', list(paired[0]), paired)
    write_csv(run / 'subgroup_leg_comparison.csv', list(subgroups[0]), subgroups)

    def row_summary(name, m):
        pc = m['leg_shape']['per_class']
        return {
            'model': name,
            'photos': m['photos'],
            'leg_macro_f1': round(m['leg_shape']['macro_f1_supported'], 6),
            'leg_accuracy': round(m['leg_shape']['accuracy'], 4),
            'straight_f1': round(pc['straight']['f1-score'], 4),
            'tapered_f1': round(pc['tapered']['f1-score'], 4),
            'wide_f1': round(pc['wide']['f1-score'], 4),
            'cuffed_f1': round(pc['cuffed']['f1-score'], 4),
            'flared_f1': round(pc['flared']['f1-score'], 4),
            'barrel_f1': round(pc['barrel']['f1-score'], 4),
            'selection_macro_f1': round(m['selection_macro_f1'], 6),
            'type_accuracy': round(m['garment_type']['accuracy'], 4),
            'rgb_mae': round(m['color']['mae_rgb_0_255'], 4),
            'exact': round(m['all_known_discrete_exact'], 4),
        }

    comp = [row_summary('final_B_baseline', base_metrics), row_summary(config['tag'], metrics)]
    write_csv(run / 'comparison.csv', list(comp[0]), comp)
    print(json.dumps({
        'tag': config['tag'],
        'baseline_leg_f1': base_metrics['leg_shape']['macro_f1_supported'],
        'new_leg_f1': metrics['leg_shape']['macro_f1_supported'],
        'delta_leg_f1': metrics['leg_shape']['macro_f1_supported'] - base_metrics['leg_shape']['macro_f1_supported'],
        'baseline_macro_f1': base_metrics['selection_macro_f1'],
        'new_macro_f1': metrics['selection_macro_f1'],
        'non_leg_diffs_vs_saved_baseline': len(non_leg_diffs),
        'fixed_photos': sum(r['status'] == 'fixed' for r in paired),
        'broken_photos': sum(r['status'] == 'broken' for r in paired),
    }, indent=2), flush=True)


def reproduce_baseline(args, records, proofs, boxes):
    """Run Final B best.pt directly on frozen 300 validation crops to verify exact baseline reproduction."""
    cropped = materialize_inputs(records, proofs, boxes, args.crop_cache, ['validation'], train_leg_only=True)
    device = torch.device(models.gpu_profile()['device'])
    state = torch.load(args.baseline_run / 'best.pt', map_location='cpu', weights_only=False)
    model = FrozenEncoderLegModel(leg_arch='linear_baseline', init_state=state['model']).to(device).eval()
    predictions = models.predict_neural(model, cropped['validation'], args.root, device, max(args.micro_batch, 8))
    metrics = score(records['validation'], predictions)
    saved_metrics = read(args.baseline_run / 'validation_metrics.json')
    out = {
        'saved_leg_macro_f1': saved_metrics['leg_shape']['macro_f1_supported'],
        'reproduced_leg_macro_f1': metrics['leg_shape']['macro_f1_supported'],
        'leg_f1_diff': metrics['leg_shape']['macro_f1_supported'] - saved_metrics['leg_shape']['macro_f1_supported'],
        'saved_leg_accuracy': saved_metrics['leg_shape']['accuracy'],
        'reproduced_leg_accuracy': metrics['leg_shape']['accuracy'],
        'saved_macro_f1': saved_metrics['selection_macro_f1'],
        'reproduced_macro_f1': metrics['selection_macro_f1'],
        'macro_f1_diff': metrics['selection_macro_f1'] - saved_metrics['selection_macro_f1'],
        'hardware': models.gpu_profile(args.micro_batch),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    atomic_json(args.output / 'baseline_reproduction.json', out)
    print(json.dumps(out, indent=2), flush=True)


def parse_args():
    p = argparse.ArgumentParser(description='Controlled leg_shape-only improvement on frozen Final B.')
    p.add_argument('command', choices=('reproduce-baseline', 'train', 'validate'))
    p.add_argument('--tag', required=True)
    p.add_argument('--leg-arch', default='regional_vertical_branch',
                   choices=('linear_baseline', 'global_mlp_residual', 'regional_vertical_branch'))
    p.add_argument('--loss-mode', default='smooth_ce', choices=('v3_ce', 'smooth_ce', 'confusion_ce'))
    p.add_argument('--label-revision', default='none', choices=('none', 'leg_41'))
    p.add_argument('--crop-revision', default='none', choices=('none', 'reviewed_257'))
    p.add_argument('--baseline-run', required=True, type=Path)
    p.add_argument('--manifest', required=True, type=Path)
    p.add_argument('--root', required=True, type=Path)
    p.add_argument('--boxes', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--crop-cache', required=True, type=Path)
    p.add_argument('--repo-root', type=Path, default=Path(__file__).resolve().parents[2])
    p.add_argument('--micro-batch', type=int, default=8)
    p.add_argument('--epochs', type=int, default=25)
    p.add_argument('--patience', type=int, default=8)
    p.add_argument('--head-lr', type=float, default=5e-4)
    p.add_argument('--weight-decay', type=float, default=1e-4)
    return p.parse_args()


def main():
    args = parse_args()
    records, baseline, proofs, boxes, revision_meta = prepare_revised_inputs(args, args.repo_root)
    if args.command == 'reproduce-baseline':
        reproduce_baseline(args, records, proofs, boxes)
        return
    known_leg = sum(1 for r in records['train'] if r['targets']['categorical']['leg_shape'] is not None)
    config = build_config(args, baseline, revision_meta, known_leg)
    guard_run(args.output, config)
    if args.command == 'train':
        train_leg_branch(args, records, proofs, boxes, config)
    elif args.command == 'validate':
        validate_leg_branch(args, records, proofs, boxes, config)


if __name__ == '__main__':
    main()
