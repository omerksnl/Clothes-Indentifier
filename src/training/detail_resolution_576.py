"""Controlled 576px input-resolution experiment for Final B (ResNet50, V3 loss)."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import statistics
import sys
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageDraw, ImageOps
from sklearn.metrics import precision_recall_fscore_support
from torch import nn
from torch.utils.data import DataLoader, Dataset
from torchvision.transforms import functional as TF

from src.annotation.review import write_json
from . import experiment_models as models
from . import training_v3
from .experiment_data import CATEGORIES, FEATURES, MULTILABEL, digest
from .experiment_metrics import score

IMAGE_SIZE = 576
PAD_COLOR = (128, 128, 128)


def module_sha256() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def crop_and_pad_576(image_path: Path, box: list[int] | None) -> tuple[Image.Image, int, int]:
    with Image.open(image_path) as raw:
        im = ImageOps.exif_transpose(raw).convert('RGB')
        if box is not None:
            x0, y0, x1, y1 = [int(round(v)) for v in box]
            x0 = max(0, min(im.width - 1, x0))
            y0 = max(0, min(im.height - 1, y0))
            x1 = max(x0 + 1, min(im.width, x1))
            y1 = max(y0 + 1, min(im.height, y1))
            im = im.crop((x0, y0, x1, y1))
        cw, ch = im.size
        padded = ImageOps.pad(im, (IMAGE_SIZE, IMAGE_SIZE), method=Image.Resampling.BILINEAR, color=PAD_COLOR)
        return padded, cw, ch


def prepare_576_crops(records_by_split: dict, data_root: Path, boxes_path: Path, crop_cache: Path) -> tuple[dict, dict]:
    boxes_data = json.loads(boxes_path.read_text(encoding='utf-8'))
    entries = boxes_data['entries']
    crop_cache.mkdir(parents=True, exist_ok=True)
    stats = {}
    out_records = {}
    for split in ('train', 'validation'):
        recs = records_by_split[split]
        long_sides, short_sides = [], []
        ge_576_long = 0
        ge_576_short = 0
        split_recs = []
        for idx, r in enumerate(recs):
            pid = r['photo_id']
            if pid not in entries:
                raise KeyError(f'Missing frozen box entry for {pid}')
            box = entries[pid].get('box')
            src_path = data_root / r['image_path']
            dst_path = crop_cache / f'{pid}_576.jpg'
            if not dst_path.is_file():
                padded, cw, ch = crop_and_pad_576(src_path, box)
                padded.save(dst_path, format='JPEG', quality=95, subsampling=0)
            else:
                # Compute native crop dims from box or original image
                if box is not None:
                    cw, ch = max(1, int(round(box[2])) - int(round(box[0]))), max(1, int(round(box[3])) - int(round(box[1])))
                else:
                    with Image.open(src_path) as raw:
                        im = ImageOps.exif_transpose(raw)
                        cw, ch = im.size
            ls, ss = max(cw, ch), min(cw, ch)
            long_sides.append(ls)
            short_sides.append(ss)
            if ls >= IMAGE_SIZE:
                ge_576_long += 1
            if ss >= IMAGE_SIZE:
                ge_576_short += 1
            nr = dict(r)
            nr['crop_576_path'] = str(dst_path)
            split_recs.append(nr)
            if (idx + 1) % 2000 == 0 or (idx + 1) == len(recs):
                print(f'576px crops [{split}]: {idx + 1}/{len(recs)}', flush=True)
        n = len(recs)
        stats[split] = {
            'count': n,
            'native_long_side_ge_576': ge_576_long,
            'native_long_side_ge_576_pct': round(100.0 * ge_576_long / n, 2) if n else 0.0,
            'native_short_side_ge_576': ge_576_short,
            'native_short_side_ge_576_pct': round(100.0 * ge_576_short / n, 2) if n else 0.0,
            'median_long_side': statistics.median(long_sides) if long_sides else 0,
            'mean_long_side': round(statistics.mean(long_sides), 1) if long_sides else 0.0,
            'median_short_side': statistics.median(short_sides) if short_sides else 0,
            'mean_short_side': round(statistics.mean(short_sides), 1) if short_sides else 0.0,
        }
        out_records[split] = split_recs
    return out_records, stats


class Crop576Dataset(Dataset):
    def __init__(self, records, augment: bool = False):
        self.records = records
        self.augment = augment

    def __len__(self):
        return len(self.records)

    def __getitem__(self, i):
        r = self.records[i]
        with Image.open(r['crop_576_path']) as im:
            img = im.convert('RGB')
        if self.augment and random.random() < 0.5:
            img = ImageOps.mirror(img)
        return TF.normalize(TF.to_tensor(img), [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]), i


def predict_records(model, records, device, batch_size=8, threshold=0.5):
    model.eval()
    loader = DataLoader(Crop576Dataset(records, augment=False), batch_size=batch_size, shuffle=False, num_workers=2)
    preds = {}
    with torch.inference_mode():
        for x, indices in loader:
            out = model(x.to(device))
            for j, idx in enumerate(indices.tolist()):
                r = records[idx]
                cat = {f: int(out[f][j].float().argmax().item()) for f in CATEGORIES}
                ml = {f: (out[f][j].float().sigmoid().cpu().numpy() >= threshold).astype(int).tolist() for f in MULTILABEL}
                app = {f: int(out['applicability'][j, k].float().sigmoid().item() >= threshold) for k, f in enumerate(FEATURES)}
                pres = (out['present'][j].float().sigmoid().cpu().numpy() >= threshold).astype(int).tolist()
                rgb = out['rgb'][j].float().reshape(3, 3).sigmoid().cpu().tolist()
                preds[r['photo_id']] = {
                    'categorical': cat,
                    'multilabel': ml,
                    'applicability': app,
                    'present': pres,
                    'rgb': rgb,
                }
    return preds


def cmd_train(args):
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    if (output / 'training_summary.json').exists():
        print('Completed 576px run exists; reusing.', flush=True)
        return

    manifest = json.loads(Path(args.manifest).read_text(encoding='utf-8'))
    records_by_split, res_stats = prepare_576_crops(
        manifest['records'], Path(args.root), Path(args.boxes_from), Path(args.crop_cache)
    )
    write_json(output / 'native_resolution_stats.json', res_stats)
    print('Native resolution stats:', json.dumps(res_stats, indent=2), flush=True)

    seed = 423
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(True, warn_only=True)

    profile = models.gpu_profile(args.micro_batch)
    micro = profile['micro_batch']
    if micro not in (1, 2, 4, 8, 16, 32):
        raise ValueError('Micro-batch must divide 32.')
    device = torch.device(profile['device'])
    write_json(output / 'hardware.json', profile)

    config = {
        'variant': 'detail_resolution_576',
        'method': 'finetune',
        'seed': seed,
        'training_seed': seed,
        'source_seed': seed,
        'image_size': IMAGE_SIZE,
        'preprocessing': 'exif_transpose -> frozen_final_B_box -> ImageOps.pad(576,576,BILINEAR,(128,128,128)) -> ImageNet_norm',
        'augmentation': 'horizontal_flip_only',
        'epochs': 25,
        'patience': 5,
        'micro_batch': micro,
        'effective_batch': 32,
        'head_lr': 1e-3,
        'encoder_lr': 3e-5,
        'weight_decay': 1e-4,
        'warmup_epochs': 2,
        'layer4_until_epoch': 5,
        'dropout': 0.2,
        'threshold': 0.5,
        'dataset_commit': manifest.get('dataset_commit'),
        'train_count': len(records_by_split['train']),
        'validation_count': len(records_by_split['validation']),
        'detail_576_sha256': module_sha256(),
        'training_objective': 'V3 effective-batch masked means /12',
        'python': sys.version,
    }
    run_json = output / 'run.json'
    if run_json.exists():
        old = json.loads(run_json.read_text(encoding='utf-8'))
        for k in ('image_size', 'seed', 'micro_batch', 'detail_576_sha256', 'train_count'):
            if old.get(k) != config[k]:
                raise ValueError(f'Resume config mismatch on {k}: {old.get(k)} != {config[k]}')
    else:
        write_json(run_json, config)

    amp = device.type == 'cuda'
    if amp:
        torch.cuda.reset_peak_memory_stats()
    last = output / 'last.pt'
    model = models.AttributeModel(encoder=True, pretrained=not last.exists()).to(device)
    optimizer = models.neural_optimizer(model, config)
    dtype = torch.bfloat16 if profile['precision'] == 'bfloat16' else torch.float16
    scaler = torch.amp.GradScaler('cuda', enabled=amp and dtype == torch.float16)
    cpu_weights = models.class_weights(records_by_split['train'], torch.device('cpu'))
    weights = {f: v.to(device) for f, v in cpu_weights.items()}

    epoch, best, stale, history, previous_seconds = 0, -1.0, 0, [], 0.0
    if last.exists():
        state = torch.load(last, map_location=device, weights_only=False)
        model.load_state_dict(state['model'])
        optimizer.load_state_dict(state['optimizer'])
        epoch = state['epoch']
        best = state['best']
        stale = state['stale']
        history = state['history']
        previous_seconds = state.get('elapsed_seconds', 0.0)
        print(f'Resumed 576px training from epoch {epoch} (best={best:.4f})', flush=True)

    train_recs = records_by_split['train']
    val_recs = records_by_split['validation']
    started = time.perf_counter()

    while epoch < config['epochs']:
        epoch += 1
        ep_t0 = time.perf_counter()
        # Same unfreeze schedule as Final B / V3
        for p in model.encoder.parameters():
            p.requires_grad = False
        if epoch > config['warmup_epochs']:
            if epoch <= config['layer4_until_epoch']:
                for p in model.encoder.layer4.parameters():
                    p.requires_grad = True
            else:
                for p in model.encoder.parameters():
                    p.requires_grad = True

        # Cosine LR schedule matching training_v3
        progress = (epoch - 1) / max(1, config['epochs'] - 1)
        scale = 0.5 * (1.0 + np.cos(np.pi * progress))
        optimizer.param_groups[0]['lr'] = config['head_lr'] * (0.1 + 0.9 * scale)
        if len(optimizer.param_groups) > 1:
            optimizer.param_groups[1]['lr'] = config['encoder_lr'] * (0.1 + 0.9 * scale)

        model.train()
        order = list(range(len(train_recs)))
        random.Random(seed + epoch).shuffle(order)
        ds = Crop576Dataset([train_recs[i] for i in order], augment=True)
        loader = DataLoader(ds, batch_size=micro, shuffle=False, num_workers=2, pin_memory=amp)

        running_loss = 0.0
        windows = 0
        buf_x, buf_r = [], []
        optimizer.zero_grad(set_to_none=True)
        for x, idx in loader:
            batch_r = [ds.records[i] for i in idx.tolist()]
            buf_x.append(x)
            buf_r.append(batch_r)
            if sum(len(b) for b in buf_r) >= 32:
                flat_r = [r for b in buf_r for r in b]
                norms = training_v3.loss_normalizers(flat_r, weights)
                win_loss = 0.0
                for bx, br in zip(buf_x, buf_r):
                    bx = bx.to(device, non_blocking=amp)
                    with torch.amp.autocast('cuda', dtype=dtype, enabled=amp):
                        out = model(bx)
                        loss = training_v3.loss_for(out, br, weights, norms)
                    scaler.scale(loss).backward()
                    win_loss += float(loss.detach().cpu().item())
                scaler.unscale_(optimizer)
                nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(optimizer)
                scaler.update()
                optimizer.zero_grad(set_to_none=True)
                running_loss += win_loss
                windows += 1
                buf_x, buf_r = [], []
        if buf_r:
            flat_r = [r for b in buf_r for r in b]
            norms = training_v3.loss_normalizers(flat_r, weights)
            win_loss = 0.0
            for bx, br in zip(buf_x, buf_r):
                bx = bx.to(device, non_blocking=amp)
                with torch.amp.autocast('cuda', dtype=dtype, enabled=amp):
                    out = model(bx)
                    loss = training_v3.loss_for(out, br, weights, norms)
                scaler.scale(loss).backward()
                win_loss += float(loss.detach().cpu().item())
            scaler.unscale_(optimizer)
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()
            optimizer.zero_grad(set_to_none=True)
            running_loss += win_loss
            windows += 1

        preds = predict_records(model, val_recs, device, batch_size=max(4, micro * 2), threshold=0.5)
        val_m = score(val_recs, [preds[r['photo_id']] for r in val_recs])
        val_f1 = float(val_m['selection_macro_f1'])
        ep_sec = time.perf_counter() - ep_t0
        avg_loss = running_loss / max(1, windows)
        history.append({
            'epoch': epoch,
            'train_loss': round(avg_loss, 6),
            'validation_macro_f1': val_f1,
            'epoch_seconds': round(ep_sec, 2),
        })
        if val_f1 > best:
            best = val_f1
            stale = 0
            models.save_checkpoint(output / 'best.pt', {'model': model.state_dict(), 'epoch': epoch, 'validation_macro_f1': best, 'image_size': IMAGE_SIZE})
        else:
            stale += 1
        elapsed = previous_seconds + (time.perf_counter() - started)
        models.save_checkpoint(last, {
            'model': model.state_dict(),
            'optimizer': optimizer.state_dict(),
            'epoch': epoch,
            'best': best,
            'stale': stale,
            'history': history,
            'elapsed_seconds': elapsed,
        })
        write_json(output / 'history.json', history)
        print(f'576px epoch {epoch}/{config["epochs"]} loss={avg_loss:.4f} val_macro_f1={val_f1:.6f} best={best:.6f} ({ep_sec:.1f}s)', flush=True)
        if stale >= config['patience']:
            break

    peak_vram = torch.cuda.max_memory_allocated() / (2 ** 30) if amp else 0.0
    summary = {
        'variant': 'detail_resolution_576',
        'image_size': IMAGE_SIZE,
        'epochs_completed': epoch,
        'best_epoch': max(history, key=lambda h: h['validation_macro_f1'])['epoch'],
        'best_validation_macro_f1': best,
        'total_seconds': round(previous_seconds + (time.perf_counter() - started), 2),
        'peak_vram_gib': round(peak_vram, 4),
        'hardware': profile,
        'effective_batch': 32,
        'micro_batch': micro,
    }
    write_json(output / 'training_summary.json', summary)
    print('TRAINING_DONE:', json.dumps(summary, indent=2), flush=True)


def cmd_validate(args):
    output = Path(args.output)
    baseline_run = Path(args.baseline_run)
    manifest = json.loads(Path(args.manifest).read_text(encoding='utf-8'))
    records_by_split, res_stats = prepare_576_crops(
        manifest['records'], Path(args.root), Path(args.boxes_from), Path(args.crop_cache)
    )
    val_recs = records_by_split['validation']
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    ckpt = torch.load(output / 'best.pt', map_location=device, weights_only=False)
    model = models.AttributeModel(encoder=True, pretrained=False).to(device)
    model.load_state_dict(ckpt['model'])
    preds = predict_records(model, val_recs, device, batch_size=8, threshold=0.5)
    val_m = score(val_recs, [preds[r['photo_id']] for r in val_recs])
    write_json(output / 'validation_metrics.json', val_m)
    write_json(output / 'validation_predictions.json', preds)

    # Compare vs Final B
    base_m = json.loads((baseline_run / 'validation_metrics.json').read_text(encoding='utf-8'))
    base_preds_raw = json.loads((baseline_run / 'validation_predictions.json').read_text(encoding='utf-8'))
    base_preds = base_preds_raw if isinstance(base_preds_raw, dict) else {p['photo_id']: p for p in base_preds_raw}

    with open(output / 'comparison.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['model', 'image_size', 'photos', 'macro_f1', 'type_accuracy', 'rgb_mae', 'exact'])
        w.writerow(['final_B', 384, base_m['photos'], base_m['selection_macro_f1'], base_m['garment_type']['accuracy'], base_m['color']['mae_rgb_0_255'], base_m['all_known_discrete_exact']])
        w.writerow(['detail_576', 576, val_m['photos'], val_m['selection_macro_f1'], val_m['garment_type']['accuracy'], val_m['color']['mae_rgb_0_255'], val_m['all_known_discrete_exact']])

    with open(output / 'feature_comparison.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['feature', 'reference_count', 'final_B_f1', 'detail_576_f1', 'delta'])
        for feat in FEATURES:
            bf = base_m[feat]['macro_f1_supported']
            nf = val_m[feat]['macro_f1_supported']
            w.writerow([feat, val_m[feat]['count'], bf, nf, nf - bf])

    # Detailed per-class precision/recall/F1/support for fabric_appearance & decoration
    detail_rows = []
    # 1) fabric_appearance (categorical)
    fab_vocab = CATEGORIES['fabric_appearance']
    fab_recs = [r for r in val_recs if r['targets']['categorical']['fabric_appearance'] is not None]
    y_true_f = [r['targets']['categorical']['fabric_appearance'] for r in fab_recs]
    y_base_f = [base_preds[r['photo_id']]['categorical']['fabric_appearance'] for r in fab_recs]
    y_new_f = [preds[r['photo_id']]['categorical']['fabric_appearance'] for r in fab_recs]
    pb, rb, fb, sb = precision_recall_fscore_support(y_true_f, y_base_f, labels=list(range(len(fab_vocab))), zero_division=0)
    pn, rn, fn_, sn = precision_recall_fscore_support(y_true_f, y_new_f, labels=list(range(len(fab_vocab))), zero_division=0)
    for i, cname in enumerate(fab_vocab):
        detail_rows.append(['fabric_appearance', cname, int(sb[i]), round(float(pb[i]), 4), round(float(rb[i]), 4), round(float(fb[i]), 4), round(float(pn[i]), 4), round(float(rn[i]), 4), round(float(fn_[i]), 4), round(float(fn_[i] - fb[i]), 4)])

    # 2) decoration (multilabel)
    dec_vocab = MULTILABEL['decoration']
    dec_recs = [r for r in val_recs if r['targets']['multilabel']['decoration'] is not None]
    for i, cname in enumerate(dec_vocab):
        yt = [r['targets']['multilabel']['decoration'][i] for r in dec_recs]
        yb = [base_preds[r['photo_id']]['multilabel']['decoration'][i] for r in dec_recs]
        yn = [preds[r['photo_id']]['multilabel']['decoration'][i] for r in dec_recs]
        pb_, rb_, fb_, _ = precision_recall_fscore_support(yt, yb, average='binary', zero_division=0)
        pn_, rn_, fn__, _ = precision_recall_fscore_support(yt, yn, average='binary', zero_division=0)
        detail_rows.append(['decoration', cname, int(sum(yt)), round(float(pb_), 4), round(float(rb_), 4), round(float(fb_), 4), round(float(pn_), 4), round(float(rn_), 4), round(float(fn__), 4), round(float(fn__ - fb_), 4)])

    with open(output / 'detail_class_metrics.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['feature', 'class', 'support', 'base_prec', 'base_rec', 'base_f1', 'new_prec', 'new_rec', 'new_f1', 'delta_f1'])
        w.writerows(detail_rows)

    # Fixed vs newly broken examples on fabric_appearance and decoration
    fixed, broken = [], []
    for r in val_recs:
        pid = r['photo_id']
        # fabric_appearance
        tf = r['targets']['categorical']['fabric_appearance']
        if tf is not None:
            bf = base_preds[pid]['categorical']['fabric_appearance']
            nf = preds[pid]['categorical']['fabric_appearance']
            if bf != tf and nf == tf:
                fixed.append({'photo_id': pid, 'feature': 'fabric_appearance', 'truth': fab_vocab[tf], 'base_pred': fab_vocab[bf], 'new_pred': fab_vocab[nf], 'crop_576_path': r['crop_576_path']})
            elif bf == tf and nf != tf:
                broken.append({'photo_id': pid, 'feature': 'fabric_appearance', 'truth': fab_vocab[tf], 'base_pred': fab_vocab[bf], 'new_pred': fab_vocab[nf], 'crop_576_path': r['crop_576_path']})
        # decoration
        td = r['targets']['multilabel']['decoration']
        if td is not None:
            bd = base_preds[pid]['multilabel']['decoration']
            nd = preds[pid]['multilabel']['decoration']
            if bd != td and nd == td:
                fixed.append({'photo_id': pid, 'feature': 'decoration', 'truth': [dec_vocab[i] for i, v in enumerate(td) if v], 'base_pred': [dec_vocab[i] for i, v in enumerate(bd) if v], 'new_pred': [dec_vocab[i] for i, v in enumerate(nd) if v], 'crop_576_path': r['crop_576_path']})
            elif bd == td and nd != td:
                broken.append({'photo_id': pid, 'feature': 'decoration', 'truth': [dec_vocab[i] for i, v in enumerate(td) if v], 'base_pred': [dec_vocab[i] for i, v in enumerate(bd) if v], 'new_pred': [dec_vocab[i] for i, v in enumerate(nd) if v], 'crop_576_path': r['crop_576_path']})

    write_json(output / 'fixed_vs_broken.json', {
        'fixed_count': len(fixed),
        'broken_count': len(broken),
        'fixed': [{k: v for k, v in x.items() if k != 'crop_576_path'} for x in fixed[:12]],
        'broken': [{k: v for k, v in x.items() if k != 'crop_576_path'} for x in broken[:12]],
    })

    # Render visual gallery (up to 4 fixed + 4 broken)
    samples = [('FIXED', x) for x in fixed[:4]] + [('BROKEN', x) for x in broken[:4]]
    if samples:
        cw, ch = 320, 380
        sheet = Image.new('RGB', (4 * cw, 2 * ch), (250, 250, 252))
        draw = ImageDraw.Draw(sheet)
        for i, (kind, item) in enumerate(samples):
            im = Image.open(item['crop_576_path']).convert('RGB')
            im.thumbnail((cw - 16, ch - 64))
            x0 = (i % 4) * cw + 8
            y0 = (i // 4) * ch + 54
            sheet.paste(im, (x0, y0))
            col = (22, 101, 52) if kind == 'FIXED' else (185, 28, 28)
            draw.text((x0, (i // 4) * ch + 4), f"{kind} [{item['feature']}] {item['photo_id']}", fill=col)
            draw.text((x0, (i // 4) * ch + 20), f"T:{item['truth']} | B:{item['base_pred']}", fill=(30, 30, 30))
            draw.text((x0, (i // 4) * ch + 36), f"576:{item['new_pred']}", fill=col)
        sheet.save(output / 'fixed_vs_broken_gallery.jpg', quality=88)

    print('VALIDATION_DONE:', json.dumps({
        'final_B_macro_f1': base_m['selection_macro_f1'],
        'detail_576_macro_f1': val_m['selection_macro_f1'],
        'delta': val_m['selection_macro_f1'] - base_m['selection_macro_f1'],
        'fixed_count': len(fixed),
        'broken_count': len(broken),
    }, indent=2), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('command', choices=['train', 'validate'])
    p.add_argument('--manifest', required=True)
    p.add_argument('--root', required=True)
    p.add_argument('--boxes-from', required=True)
    p.add_argument('--baseline-run', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--crop-cache', required=True)
    p.add_argument('--micro-batch', type=int, default=4)
    args = p.parse_args()
    if args.command == 'train':
        cmd_train(args)
    else:
        cmd_validate(args)


if __name__ == '__main__':
    main()
