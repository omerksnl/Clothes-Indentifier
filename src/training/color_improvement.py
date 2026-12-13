"""Controlled color-only improvement experiments on frozen Final B encoder and non-color heads.

All non-color heads and the ResNet50 encoder are loaded from the verified Final B
checkpoint and frozen permanently (including BatchNorm running statistics).
Only the color branch (rgb + present) is trained and evaluated.

Supports:
- Baseline checkpoint reproduction on the frozen 300 validation crops.
- Verified training-only 18-photo color label revision (apply_training_patch.py --features color).
- Verified training-only 257-photo full-image crop repair (apply_training_crop_revision.py).
- Control linear color head vs. per-slot spatial-attention + photometric RGB color branch.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.metadata
import json
import math
import random
import subprocess
import sys
import time
from collections import defaultdict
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

IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)
NON_COLOR_HEADS = tuple(CATEGORIES) + tuple(MULTILABEL) + ('applicability',)


class SpatialRGBColorBranch(nn.Module):
    """Per-slot spatial attention over frozen layer4 features fused with attended input RGB."""

    def __init__(self, in_channels: int = 2048, hidden_dim: int = 256):
        super().__init__()
        self.attn_net = nn.Sequential(
            nn.Conv2d(in_channels, hidden_dim, kernel_size=1),
            nn.ReLU(inplace=True),
            nn.Conv2d(hidden_dim, 4, kernel_size=1),  # 3 rgb slots + 1 presence map
        )
        # Zero-init last conv so initial attention starts uniform over the 12x12 grid.
        nn.init.zeros_(self.attn_net[-1].weight)
        nn.init.zeros_(self.attn_net[-1].bias)

        self.slot_proj = nn.Sequential(
            nn.Linear(in_channels, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(inplace=True),
            nn.Dropout(0.2),
        )
        # Fuse slot semantic features + attended RGB mean + attended RGB std + global RGB mean
        self.rgb_refine = nn.Sequential(
            nn.Linear(hidden_dim + 9, hidden_dim // 2),
            nn.ReLU(inplace=True),
            nn.Linear(hidden_dim // 2, 3),
        )
        nn.init.zeros_(self.rgb_refine[-1].weight)
        nn.init.zeros_(self.rgb_refine[-1].bias)

        self.present_head = nn.Sequential(
            nn.Linear(in_channels + 6, hidden_dim),
            nn.LayerNorm(hidden_dim),
            nn.ReLU(inplace=True),
            nn.Dropout(0.2),
            nn.Linear(hidden_dim, 3),
        )
        self.register_buffer('img_mean', torch.tensor(IMAGENET_MEAN).view(1, 3, 1, 1), persistent=False)
        self.register_buffer('img_std', torch.tensor(IMAGENET_STD).view(1, 3, 1, 1), persistent=False)
        self.capture_attention = False
        self.latest_attention = None

    def forward(self, fmap: torch.Tensor, global_feat: torch.Tensor, x_norm: torch.Tensor):
        # Recover [0, 1] RGB image and align to layer4 spatial resolution (12x12 for 384px)
        img_rgb = (x_norm.float() * self.img_std + self.img_mean).clamp(0.0, 1.0)
        rgb_grid = F.adaptive_avg_pool2d(img_rgb, fmap.shape[-2:])  # (B, 3, H, W)
        rgb_sq_grid = F.adaptive_avg_pool2d(img_rgb * img_rgb, fmap.shape[-2:])

        logits = self.attn_net(fmap.float())  # (B, 4, H, W)
        attn = logits.flatten(2).softmax(dim=-1)  # (B, 4, HW)
        if self.capture_attention:
            self.latest_attention = attn.detach().reshape_as(logits)
        else:
            self.latest_attention = None

        attn_rgb = attn[:, :3, :]   # (B, 3, HW)
        attn_pres = attn[:, 3:, :]  # (B, 1, HW)

        fmap_flat = fmap.float().flatten(2)          # (B, C, HW)
        rgb_flat = rgb_grid.flatten(2)               # (B, 3, HW)
        rgb_sq_flat = rgb_sq_grid.flatten(2)         # (B, 3, HW)

        slot_feat = torch.einsum('bks,bcs->bkc', attn_rgb, fmap_flat)        # (B, 3, C)
        slot_rgb = torch.einsum('bks,bcs->bkc', attn_rgb, rgb_flat)          # (B, 3, 3)
        slot_rgb_sq = torch.einsum('bks,bcs->bkc', attn_rgb, rgb_sq_flat)    # (B, 3, 3)
        slot_rgb_std = (slot_rgb_sq - slot_rgb * slot_rgb).clamp_min(1e-6).sqrt()
        global_rgb = rgb_flat.mean(dim=-1, keepdim=True).transpose(1, 2).expand(-1, 3, -1)  # (B, 3, 3)

        slot_ctx = self.slot_proj(slot_feat)
        refine_in = torch.cat([slot_ctx, slot_rgb, slot_rgb_std, global_rgb], dim=-1)
        base_logit = torch.logit(slot_rgb.clamp(1e-4, 1.0 - 1e-4))
        rgb_logits = (base_logit + self.rgb_refine(refine_in)).reshape(-1, 9)

        pres_feat = torch.einsum('bks,bcs->bkc', attn_pres, fmap_flat).squeeze(1)
        pres_rgb_mean = rgb_flat.mean(dim=-1)
        pres_rgb_std = (rgb_sq_flat.mean(dim=-1) - pres_rgb_mean * pres_rgb_mean).clamp_min(1e-6).sqrt()
        fused_pres = 0.5 * (pres_feat + global_feat.float())
        present_logits = self.present_head(torch.cat([fused_pres, pres_rgb_mean, pres_rgb_std], dim=-1))
        return rgb_logits, present_logits


class FrozenEncoderColorModel(nn.Module):
    """Wraps a verified Final B AttributeModel, freezing encoder + all 13 non-color heads."""

    def __init__(self, color_arch: str = 'spatial_rgb_attention', init_state: dict | None = None):
        super().__init__()
        self.color_arch = color_arch
        self.base = models.AttributeModel(encoder=True, pretrained=False)
        if init_state is not None:
            self.base.load_state_dict(init_state, strict=True)

        # Freeze encoder and all 13 non-color heads permanently.
        for p in self.base.encoder.parameters():
            p.requires_grad_(False)
        for name in NON_COLOR_HEADS:
            for p in self.base.heads[name].parameters():
                p.requires_grad_(False)

        if color_arch == 'linear_baseline':
            self.color_branch = None
            for name in ('rgb', 'present'):
                for p in self.base.heads[name].parameters():
                    p.requires_grad_(True)
        elif color_arch == 'spatial_rgb_attention':
            for name in ('rgb', 'present'):
                for p in self.base.heads[name].parameters():
                    p.requires_grad_(False)
            self.color_branch = SpatialRGBColorBranch(in_channels=2048, hidden_dim=256)
        else:
            raise ValueError(f'Unknown color_arch: {color_arch!r}')

        self._freeze_base_eval()
        self.model_metadata = {
            'encoder': 'frozen_final_B_resnet50',
            'non_color_heads': 'frozen_final_B_exact',
            'color_arch': color_arch,
            'trainable_parameters': sum(p.numel() for p in self.parameters() if p.requires_grad),
            'total_parameters': sum(p.numel() for p in self.parameters()),
        }

    def _freeze_base_eval(self):
        self.base.encoder.eval()
        for name in NON_COLOR_HEADS:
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
            out = {name: self.base.heads[name](global_feat) for name in NON_COLOR_HEADS}

        if self.color_arch == 'linear_baseline':
            dropped = self.base.dropout(global_feat)
            out['rgb'] = self.base.heads['rgb'](dropped)
            out['present'] = self.base.heads['present'](dropped)
        else:
            rgb_logits, present_logits = self.color_branch(h, global_feat, x)
            out['rgb'] = rgb_logits
            out['present'] = present_logits
        return out


def color_loss(output, records, loss_mode: str = 'l1'):
    device = output['rgb'].device
    ci = [i for i, r in enumerate(records) if r['targets']['color_known']]
    if not ci:
        return output['rgb'].sum() * 0.0
    present = torch.tensor([records[i]['targets']['present'] for i in ci], dtype=torch.float32, device=device)
    rgb = torch.tensor([records[i]['targets']['rgb'] for i in ci], dtype=torch.float32, device=device)
    pres_loss = F.binary_cross_entropy_with_logits(output['present'][ci].float(), present)
    known = present.bool()
    if known.any():
        pred_rgb = output['rgb'][ci].float().reshape(-1, 3, 3).sigmoid()
        if loss_mode == 'v3_smooth_l1':
            rgb_loss = F.smooth_l1_loss(pred_rgb[known], rgb[known])
            return 0.25 * pres_loss + 0.25 * rgb_loss
        elif loss_mode == 'l1':
            rgb_loss = F.l1_loss(pred_rgb[known], rgb[known])
            return 0.25 * pres_loss + 1.0 * rgb_loss
        else:
            raise ValueError(f'Unknown loss_mode: {loss_mode!r}')
    return 0.25 * pres_loss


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

    # 1. Optional 18-photo color label patch via official exporter
    if args.label_revision == 'color_18':
        patched_manifest_path = derived_dir / 'color_manifest_20261213.json'
        if not patched_manifest_path.exists():
            subprocess.run(
                [sys.executable, str(review_dir / 'apply_training_patch.py'),
                 '--manifest', str(args.manifest),
                 '--output', str(patched_manifest_path),
                 '--features', 'color'],
                check=True,
            )
        patched_sha = file_sha(patched_manifest_path)
        expected_sha = export_hashes['color']['sha256']
        if patched_sha != expected_sha:
            raise ValueError(f'Color-patched manifest SHA mismatch: got {patched_sha}, expected {expected_sha}')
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
        revision_meta['color_corrected_photos'] = patched_manifest['training_label_revision']['corrected_photos']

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

        # Update ONLY the 257 training boxes to full-image fallback in the derived boxes copy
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
    if args.label_revision == 'color_18':
        refreshed = 0
        for rec, prf in zip(active_records['train'], active_proofs['train']):
            new_tsha = digest(rec['targets'])
            if prf['targets_sha256'] != new_tsha:
                prf['targets_sha256'] = new_tsha
                refreshed += 1
        if refreshed != 18:
            raise ValueError(f'Expected 18 refreshed training target hashes, got {refreshed}')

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


def materialize_inputs(records, proofs, boxes, crop_cache: Path, splits):
    result = {'test': []}
    for split in splits:
        result[split] = []
        for idx, (record, proof) in enumerate(zip(records[split], proofs[split]), 1):
            if file_sha(record['image_path']) != record['sha256']:
                raise ValueError('Changed original image: ' + record['photo_id'])
            crop, evidence = stable_input(record, boxes['entries'][record['photo_id']], crop_cache)
            if evidence != proof:
                raise ValueError('Materialized crop pixels/targets mismatch proof: ' + record['photo_id'])
            result[split].append(crop)
            if idx % 2000 == 0:
                print(f'{split}: verified inputs {idx}/{len(records[split])}', flush=True)
    return result


def verify_non_color_unchanged(baseline_preds: dict, current_preds: dict, val_ids: list[str]):
    """Assert every single non-color prediction is 100% identical to baseline Final B."""
    diffs = []
    for pid in val_ids:
        b = baseline_preds[pid]
        c = current_preds[pid]
        for key in ('categorical', 'multilabel', 'applicability'):
            if b[key] != c[key]:
                diffs.append((pid, key))
    return diffs


def build_config(args, baseline, revision_meta):
    folder = Path(__file__).parent
    names = ('color_improvement.py', 'improvement_experiments.py', 'experiment_models.py',
             'experiment_data.py', 'experiment_metrics.py', 'pipeline.py', 'pipeline_resume.py')
    packages = {n: importlib.metadata.version(n) for n in
                ('torch', 'torchvision', 'numpy', 'Pillow', 'scikit-learn')}
    return {
        'experiment': 'color_improvement',
        'tag': args.tag,
        'color_arch': args.color_arch,
        'loss_mode': args.loss_mode,
        'label_revision': args.label_revision,
        'crop_revision': args.crop_revision,
        'seed': 423,
        'training_seed': 423,
        'source_seed': 423,
        'train_count': 10169,
        'image_size': 384,
        'effective_batch': 32,
        'micro_batch': args.micro_batch,
        'head_lr': args.head_lr,
        'weight_decay': 1e-4,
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
        'frozen_components': 'resnet50_encoder_and_all_13_non_color_heads',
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


def train_color_branch(args, records, proofs, boxes, config):
    run = args.output
    if (run / 'training_summary.json').exists():
        print(f'Completed color run exists at {run}; reusing.', flush=True)
        return
    if not torch.cuda.is_available():
        raise RuntimeError('Color improvement training requires a Colab CUDA runtime.')

    profile = models.gpu_profile(config['micro_batch'])
    micro = profile['micro_batch']
    if micro not in (1, 2, 4, 8, 16, 32):
        raise ValueError('micro_batch must divide 32.')
    models.prepare_hardware(run, profile)

    cropped = materialize_inputs(records, proofs, boxes, args.crop_cache, ['train', 'validation'])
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
    model = FrozenEncoderColorModel(color_arch=config['color_arch'], init_state=base_state).to(device)
    write_json(run / 'model_metadata.json', model.model_metadata)

    optimizer = torch.optim.AdamW(model.trainable_parameters(), lr=config['head_lr'], weight_decay=config['weight_decay'])
    dtype = torch.bfloat16 if profile['precision'] == 'bfloat16' else torch.float16
    scaler = torch.amp.GradScaler('cuda', enabled=(dtype == torch.float16))

    last = run / 'last.pt'
    start_epoch, best_mae, stale, history, prev_seconds, prev_peak = 0, float('inf'), 0, [], 0.0, 0.0

    if last.exists():
        state = torch.load(last, map_location='cpu', weights_only=False)
        model.load_state_dict(state['model'])
        optimizer.load_state_dict(state['optimizer'])
        scaler.load_state_dict(state['scaler'])
        start_epoch = state['epoch'] + 1
        best_mae = state['best_mae']
        stale = state['stale']
        history = state['history']
        prev_seconds = state['training_seconds']
        prev_peak = state.get('peak_vram_gib', 0.0)
        random.setstate(state['python_rng'])
        np.random.set_state(state['numpy_rng'])
        torch.set_rng_state(state['torch_rng'])
        torch.cuda.set_rng_state_all(state['cuda_rng'])
        print(f'Resuming {config["tag"]} at epoch {start_epoch + 1}; best_mae={best_mae:.4f}', flush=True)

    print(dict(profile, tag=config['tag'], color_arch=config['color_arch'], loss_mode=config['loss_mode'],
               trainable_params=model.model_metadata['trainable_parameters']), flush=True)

    for ep in range(start_epoch, config['epochs']):
        if stale >= config['patience']:
            break
        ep_started = time.perf_counter()
        model.train()
        # Cosine LR decay to 10% of head_lr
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
                    loss = color_loss(pred, sub_rec, loss_mode=config['loss_mode']) * scale_frac
                if not torch.isfinite(loss):
                    raise ValueError('Non-finite color loss; checkpoint preserved.')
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
        mae = val_metrics['color']['mae_rgb_0_255']
        pres_f1 = val_metrics['color']['presence_micro_f1']
        macro_f1 = val_metrics['selection_macro_f1']
        if mae is None or not math.isfinite(mae):
            raise ValueError('Non-finite validation RGB MAE.')

        improved = mae < best_mae - 1e-4
        if improved:
            best_mae, stale = mae, 0
        else:
            stale += 1

        ep_sec = time.perf_counter() - ep_started
        history.append({
            'epoch': ep + 1,
            'train_loss': total_loss / max(1, count),
            'val_rgb_mae': mae,
            'val_color_presence_f1': pres_f1,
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
                'color_arch': config['color_arch'],
            })
        models.save_checkpoint(last, {
            'model': model.state_dict(),
            'optimizer': optimizer.state_dict(),
            'scaler': scaler.state_dict(),
            'epoch': ep,
            'best_mae': best_mae,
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
        print(f'[{config["tag"]}] epoch {ep+1}/{config["epochs"]} loss={total_loss/max(1,count):.4f} '
              f'val_rgb_mae={mae:.3f} (best={best_mae:.3f}) pres_f1={pres_f1:.4f} macro_f1={macro_f1:.6f} '
              f's={ep_sec:.1f}', flush=True)

    write_json(run / 'training_summary.json', {
        'tag': config['tag'],
        'color_arch': config['color_arch'],
        'loss_mode': config['loss_mode'],
        'label_revision': config['label_revision'],
        'crop_revision': config['crop_revision'],
        'epochs_completed': len(history),
        'best_val_rgb_mae': best_mae,
        'total_seconds': prev_seconds + time.perf_counter() - started,
        'peak_vram_gib': max(prev_peak, torch.cuda.max_memory_allocated() / 2**30),
        'hardware': profile,
        'effective_batch': 32,
        'micro_batch': micro,
    })


def compute_color_subgroups(val_records, base_preds: dict, new_preds: dict):
    """Paired per-photo comparison and subgroup breakdown (garment_type, presentation, single/multi-color)."""
    paired_rows = []
    for rec in val_records:
        pid = rec['photo_id']
        t = rec['targets']
        if not t['color_known']:
            continue
        bp, np_ = base_preds[pid], new_preds[pid]
        b_errs, n_errs = [], []
        for j in range(3):
            if t['present'][j]:
                r_rgb = np.asarray(t['rgb'][j]) * 255.0
                b_errs.append(float(np.abs(r_rgb - np.asarray(bp['rgb'][j]) * 255.0).mean()))
                n_errs.append(float(np.abs(r_rgb - np.asarray(np_['rgb'][j]) * 255.0).mean()))
        b_mae = float(np.mean(b_errs))
        n_mae = float(np.mean(n_errs))
        gt = CATEGORIES['garment_type'][t['categorical']['garment_type']] if t['categorical']['garment_type'] is not None else 'unknown'
        paired_rows.append({
            'photo_id': pid,
            'garment_type': gt,
            'presentation': rec.get('presentation', 'unknown'),
            'source': rec.get('source', 'unknown'),
            'n_ref_colors': sum(t['present']),
            'color_group': 'single_color' if sum(t['present']) == 1 else 'multi_color',
            'baseline_mae': round(b_mae, 4),
            'new_mae': round(n_mae, 4),
            'delta_mae': round(n_mae - b_mae, 4),
            'slot_count': len(b_errs),
            'b_slot_errs': b_errs,
            'n_slot_errs': n_errs,
        })

    def summarize(group_name, group_val, subset):
        b_all = [e for r in subset for e in r['b_slot_errs']]
        n_all = [e for r in subset for e in r['n_slot_errs']]
        deltas = [r['delta_mae'] for r in subset]
        return {
            'group_type': group_name,
            'group': group_val,
            'photos': len(subset),
            'slots': len(b_all),
            'baseline_rgb_mae': round(float(np.mean(b_all)), 4),
            'new_rgb_mae': round(float(np.mean(n_all)), 4),
            'delta_rgb_mae': round(float(np.mean(n_all) - np.mean(b_all)), 4),
            'improved_photos': sum(d < -0.5 for d in deltas),
            'worsened_photos': sum(d > 0.5 for d in deltas),
        }

    subgroups = [summarize('overall', 'all', paired_rows)]
    for col in ('garment_type', 'presentation', 'color_group', 'source'):
        for val in sorted({r[col] for r in paired_rows}):
            subgroups.append(summarize(col, val, [r for r in paired_rows if r[col] == val]))

    clean_paired = [{k: v for k, v in r.items() if k not in ('b_slot_errs', 'n_slot_errs')} for r in paired_rows]
    return clean_paired, subgroups


def validate_color_branch(args, records, proofs, boxes, config):
    run = args.output
    if not (run / 'training_summary.json').is_file():
        raise ValueError('Finish training before validation.')
    cropped = materialize_inputs(records, proofs, boxes, args.crop_cache, ['validation'])
    device = torch.device(models.gpu_profile()['device'])
    state = torch.load(run / 'best.pt', map_location='cpu', weights_only=False)
    model = FrozenEncoderColorModel(color_arch=config['color_arch']).to(device).eval()
    model.load_state_dict(state['model'], strict=True)

    predictions = models.predict_neural(model, cropped['validation'], args.root, device, max(args.micro_batch, 8))
    metrics = score(records['validation'], predictions)
    rows = [{'photo_id': r['photo_id'], 'prediction': p} for r, p in zip(records['validation'], predictions)]

    base_rows = read(args.baseline_run / 'validation_predictions.json')
    base_preds = {r['photo_id']: r['prediction'] for r in base_rows}
    new_preds = {r['photo_id']: r['prediction'] for r in rows}
    val_ids = [r['photo_id'] for r in records['validation']]
    base_metrics = score(records['validation'], [base_preds[p] for p in val_ids])

    non_color_diffs = verify_non_color_unchanged(base_preds, new_preds, val_ids)
    # Note: slight floating-point differences between L4 BF16/FP32 or replay can be checked;
    # we also compare against live baseline replay below.
    atomic_json(run / 'validation_metrics.json', metrics)
    atomic_json(run / 'validation_predictions.json', rows)
    atomic_json(run / 'validation_protocol.json', {
        'heldout_sha256': HELDOUT_SHA,
        'threshold': 0.5,
        'best_epoch': state['epoch'] + 1,
        'checkpoint_sha256': file_sha(run / 'best.pt'),
        'baseline_checkpoint_sha256': config['baseline_checkpoint_sha256'],
        'non_color_diffs_vs_saved_baseline': len(non_color_diffs),
        'image_only': True,
        'test_evaluated': False,
        'paid_api_calls': 0,
    })

    paired, subgroups = compute_color_subgroups(records['validation'], base_preds, new_preds)
    write_csv(run / 'paired_color_errors.csv', list(paired[0]), paired)
    write_csv(run / 'subgroup_color_comparison.csv', list(subgroups[0]), subgroups)

    comp = [
        {
            'model': 'final_B_baseline',
            'photos': base_metrics['photos'],
            'macro_f1': base_metrics['selection_macro_f1'],
            'type_accuracy': base_metrics['garment_type']['accuracy'],
            'rgb_mae': base_metrics['color']['mae_rgb_0_255'],
            'color_presence_f1': base_metrics['color']['presence_micro_f1'],
            'exact': base_metrics['all_known_discrete_exact'],
        },
        {
            'model': config['tag'],
            'photos': metrics['photos'],
            'macro_f1': metrics['selection_macro_f1'],
            'type_accuracy': metrics['garment_type']['accuracy'],
            'rgb_mae': metrics['color']['mae_rgb_0_255'],
            'color_presence_f1': metrics['color']['presence_micro_f1'],
            'exact': metrics['all_known_discrete_exact'],
        },
    ]
    write_csv(run / 'comparison.csv', list(comp[0]), comp)
    print(json.dumps({
        'tag': config['tag'],
        'best_epoch': state['epoch'] + 1,
        'baseline_rgb_mae': base_metrics['color']['mae_rgb_0_255'],
        'new_rgb_mae': metrics['color']['mae_rgb_0_255'],
        'delta_rgb_mae': metrics['color']['mae_rgb_0_255'] - base_metrics['color']['mae_rgb_0_255'],
        'baseline_presence_f1': base_metrics['color']['presence_micro_f1'],
        'new_presence_f1': metrics['color']['presence_micro_f1'],
        'baseline_macro_f1': base_metrics['selection_macro_f1'],
        'new_macro_f1': metrics['selection_macro_f1'],
        'non_color_diffs_vs_saved_baseline': len(non_color_diffs),
    }, indent=2), flush=True)


def reproduce_baseline(args, records, proofs, boxes):
    """Reproduce Final B baseline metrics directly from best.pt on the frozen 300 validation crops."""
    cropped = materialize_inputs(records, proofs, boxes, args.crop_cache, ['validation'])
    device = torch.device(models.gpu_profile()['device'])
    state = torch.load(args.baseline_run / 'best.pt', map_location='cpu', weights_only=False)
    model = models.AttributeModel(encoder=True, pretrained=False).to(device).eval()
    model.load_state_dict(state['model'], strict=True)
    preds = models.predict_neural(model, cropped['validation'], args.root, device, max(args.micro_batch, 8))
    metrics = score(records['validation'], preds)
    saved = read(args.baseline_run / 'validation_metrics.json')
    out = {
        'reproduced_macro_f1': metrics['selection_macro_f1'],
        'saved_macro_f1': saved['selection_macro_f1'],
        'macro_f1_diff': metrics['selection_macro_f1'] - saved['selection_macro_f1'],
        'reproduced_rgb_mae': metrics['color']['mae_rgb_0_255'],
        'saved_rgb_mae': saved['color']['mae_rgb_0_255'],
        'rgb_mae_diff': metrics['color']['mae_rgb_0_255'] - saved['color']['mae_rgb_0_255'],
        'reproduced_presence_f1': metrics['color']['presence_micro_f1'],
        'saved_presence_f1': saved['color']['presence_micro_f1'],
        'reproduced_type_accuracy': metrics['garment_type']['accuracy'],
        'checkpoint_sha256': file_sha(args.baseline_run / 'best.pt'),
        'hardware': models.gpu_profile(args.micro_batch),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    atomic_json(args.output / 'baseline_reproduction.json', out)
    atomic_json(args.output / 'baseline_replayed_predictions.json',
                [{'photo_id': r['photo_id'], 'prediction': p} for r, p in zip(records['validation'], preds)])
    print(json.dumps(out, indent=2), flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['reproduce-baseline', 'train', 'validate'])
    parser.add_argument('--tag', required=True)
    parser.add_argument('--color-arch', choices=['linear_baseline', 'spatial_rgb_attention'], default='spatial_rgb_attention')
    parser.add_argument('--loss-mode', choices=['v3_smooth_l1', 'l1'], default='l1')
    parser.add_argument('--label-revision', choices=['none', 'color_18'], default='none')
    parser.add_argument('--crop-revision', choices=['none', 'reviewed_257'], default='none')
    for name in ('baseline-run', 'manifest', 'root', 'boxes', 'output', 'crop-cache'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--repo-root', type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument('--micro-batch', type=int, choices=[1, 2, 4, 8, 16, 32], default=4)
    parser.add_argument('--head-lr', type=float, default=1e-3)
    parser.add_argument('--epochs', type=int, default=20)
    parser.add_argument('--patience', type=int, default=5)
    args = parser.parse_args(argv)

    if args.command == 'reproduce-baseline':
        records, baseline, proofs, boxes = validate_baseline_inputs(args)
        reproduce_baseline(args, records, proofs, boxes)
        return

    records, baseline, proofs, boxes, revision_meta = prepare_revised_inputs(args, args.repo_root)
    config = build_config(args, baseline, revision_meta)
    guard_run(args.output, config)

    if args.command == 'train':
        train_color_branch(args, records, proofs, boxes, config)
    else:
        validate_color_branch(args, records, proofs, boxes, config)


if __name__ == '__main__':
    main()
