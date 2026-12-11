"""Read-only validation error analysis, majority baselines, crop attribution, and visual gallery."""
from __future__ import annotations

import argparse
import html
import json
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageOps

from src.annotation.review import write_csv, write_json
from src.annotation.schema import ROOT
from .experiment_analysis import analyze, named_value
from .experiment_data import CATEGORIES, FEATURES, MULTILABEL, load_records
from .experiment_metrics import empty_prediction


def majority_baseline_predictions(records):
    """Constant majority-class predictor fitted on the supplied reference records."""
    template = empty_prediction()
    for f in CATEGORIES:
        vals = [r['targets']['categorical'][f] for r in records if r['targets']['categorical'][f] is not None]
        if vals:
            template['categorical'][f] = Counter(vals).most_common(1)[0][0]
    for f, vocab in MULTILABEL.items():
        vals = [r['targets']['multilabel'][f] for r in records if r['targets']['multilabel'][f] is not None]
        if vals:
            n = len(vals)
            template['multilabel'][f] = [int(sum(v[j] for v in vals) >= n / 2) for j in range(len(vocab))]
    for f in FEATURES:
        vals = [r['targets']['applicability'][f] for r in records if r['targets']['applicability'][f] is not None]
        if vals:
            template['applicability'][f] = Counter(vals).most_common(1)[0][0]
    color_records = [r['targets'] for r in records if r['targets']['color_known']]
    if color_records:
        n = len(color_records)
        pres = [int(sum(t['present'][j] for t in color_records) >= n / 2) for j in range(3)]
        for j in range(1, 3):
            if pres[j - 1] == 0:
                pres[j] = 0
        template['present'] = pres
        for j in range(3):
            rgbs = [t['rgb'][j] for t in color_records if t['present'][j]]
            if rgbs:
                template['rgb'][j] = np.mean(rgbs, axis=0).tolist()
    return {r['photo_id']: json.loads(json.dumps(template)) for r in records}


def _discrete_eval(target, prediction):
    wrong = {}
    known = 0
    for feature in FEATURES:
        applicable = target['applicability'][feature]
        if applicable is None:
            continue
        if applicable == 0:
            truth = 'not_applicable'
            pred = 'not_applicable' if prediction['applicability'][feature] == 0 else 'applicable_or_abstain'
        else:
            field = 'categorical' if feature in CATEGORIES else 'multilabel'
            val = target[field][feature]
            if val is None:
                continue
            truth = named_value(feature, val)
            pred = named_value(feature, prediction[field][feature]) if prediction['applicability'][feature] == 1 else 'abstain_or_not_applicable'
        known += 1
        if truth != pred:
            wrong[feature] = (truth, pred)
    return known, wrong


def _rgb_mae(target, prediction):
    if not target['color_known']:
        return None
    errs = [float(np.abs(np.asarray(target['rgb'][j]) - prediction['rgb'][j]).mean() * 255)
            for j, present in enumerate(target['present']) if present]
    return float(np.mean(errs)) if errs else None


def paired_crop_effects(records, full_by_id, crop_by_id, boxes=None):
    """Compare full-image vs cropped predictions on the exact same photos, including fallbacks."""
    entries = (boxes or {}).get('entries', {})
    rows = []
    feature_helped, feature_hurt = Counter(), Counter()
    by_status = {}
    for r in records:
        pid = r['photo_id']
        known, full_wrong = _discrete_eval(r['targets'], full_by_id[pid])
        _, crop_wrong = _discrete_eval(r['targets'], crop_by_id[pid])
        helped = sorted(set(full_wrong) - set(crop_wrong))
        hurt = sorted(set(crop_wrong) - set(full_wrong))
        for f in helped:
            feature_helped[f] += 1
        for f in hurt:
            feature_hurt[f] += 1
        full_mae = _rgb_mae(r['targets'], full_by_id[pid])
        crop_mae = _rgb_mae(r['targets'], crop_by_id[pid])
        mae_delta = None if (full_mae is None or crop_mae is None) else crop_mae - full_mae
        entry = entries.get(pid, {})
        status = entry.get('status', 'unknown')
        gt = r['targets']['categorical']['garment_type']
        row = {
            'photo_id': pid, 'garment_type': CATEGORIES['garment_type'][gt] if gt is not None else 'unknown',
            'source': r['source'], 'presentation': r['presentation'],
            'status': status, 'reason': entry.get('reason', ''),
            'known_features': known, 'full_wrong': len(full_wrong), 'crop_wrong': len(crop_wrong),
            'net_fixed': len(full_wrong) - len(crop_wrong),
            'helped_features': ','.join(helped), 'hurt_features': ','.join(hurt),
            'full_rgb_mae': full_mae, 'crop_rgb_mae': crop_mae, 'rgb_mae_delta': mae_delta,
        }
        rows.append(row)
        bucket = by_status.setdefault(status, {'photos': 0, 'net_helped_photos': 0, 'net_hurt_photos': 0,
                                               'tied_photos': 0, 'feature_helped': 0, 'feature_hurt': 0})
        bucket['photos'] += 1
        bucket['feature_helped'] += len(helped)
        bucket['feature_hurt'] += len(hurt)
        if row['net_fixed'] > 0:
            bucket['net_helped_photos'] += 1
        elif row['net_fixed'] < 0:
            bucket['net_hurt_photos'] += 1
        else:
            bucket['tied_photos'] += 1
    summary = {
        'total_photos': len(rows),
        'net_helped_photos': sum(r['net_fixed'] > 0 for r in rows),
        'net_hurt_photos': sum(r['net_fixed'] < 0 for r in rows),
        'tied_photos': sum(r['net_fixed'] == 0 for r in rows),
        'feature_helped': dict(feature_helped.most_common()),
        'feature_hurt': dict(feature_hurt.most_common()),
        'by_status': by_status,
    }
    return rows, summary


def summarize_history(history):
    """Extract convergence, overfitting, and early-stopping indicators from history.json."""
    if not history:
        return {}
    best = max(history, key=lambda row: row['validation_macro_f1'])
    first, last = history[0], history[-1]
    return {
        'epochs_completed': len(history),
        'best_epoch': best['epoch'],
        'best_validation_macro_f1': best['validation_macro_f1'],
        'final_validation_macro_f1': last['validation_macro_f1'],
        'final_minus_best_val_f1': last['validation_macro_f1'] - best['validation_macro_f1'],
        'initial_train_loss': first['train_loss'],
        'best_epoch_train_loss': best['train_loss'],
        'final_train_loss': last['train_loss'],
        'post_best_epochs': last['epoch'] - best['epoch'],
        'hardware': sorted({f"{r.get('gpu', 'unknown')}/{r.get('precision', '?')}/mb{r.get('micro_batch', '?')}" for r in history}),
    }


def render_error_gallery(records, predictions_by_method, output_dir, root=ROOT, boxes=None, max_photos=48):
    """Create side-by-side annotated PNGs and an HTML gallery for worst/divergent validation errors."""
    output_dir = Path(output_dir)
    img_dir = output_dir / 'gallery'
    img_dir.mkdir(parents=True, exist_ok=True)
    entries = (boxes or {}).get('entries', {})
    methods = list(predictions_by_method)
    scored = []
    for r in records:
        pid = r['photo_id']
        per_method = {}
        type_err = False
        max_wrong = 0
        for m in methods:
            _, wrong = _discrete_eval(r['targets'], predictions_by_method[m][pid])
            per_method[m] = wrong
            type_err = type_err or ('garment_type' in wrong)
            max_wrong = max(max_wrong, len(wrong))
        if max_wrong > 0:
            scored.append((int(type_err), max_wrong, pid, r, per_method))
    scored.sort(key=lambda item: (-item[0], -item[1], item[2]))
    cards = []
    for _, _, pid, r, per_method in scored[:max_photos]:
        src_path = Path(r['image_path'])
        if not src_path.is_absolute():
            src_path = Path(root) / src_path
        entry = entries.get(pid, {})
        thumb_name = f'{pid}.png'
        if src_path.is_file():
            with Image.open(src_path) as raw:
                im = ImageOps.exif_transpose(raw).convert('RGB')
            marked = im.copy()
            draw = ImageDraw.Draw(marked)
            if entry.get('raw_box'):
                draw.rectangle(entry['raw_box'], outline='blue', width=2)
            if entry.get('box'):
                draw.rectangle(entry['box'], outline='red', width=3)
            marked.thumbnail((320, 320))
            if entry.get('box') and entry.get('status') == 'cropped':
                cropped = im.crop(entry['box'])
                cropped.thumbnail((320, 320))
                canvas = Image.new('RGB', (marked.width + cropped.width + 8, max(marked.height, cropped.height)), (245, 245, 245))
                canvas.paste(marked, (0, 0))
                canvas.paste(cropped, (marked.width + 8, 0))
                canvas.save(img_dir / thumb_name)
            else:
                marked.save(img_dir / thumb_name)
        gt = r['targets']['categorical']['garment_type']
        gt_name = CATEGORIES['garment_type'][gt] if gt is not None else 'unknown'
        lines = []
        for m in methods:
            diffs = '; '.join(f'{f}: {t} -> {p}' for f, (t, p) in sorted(per_method[m].items()))
            mae = _rgb_mae(r['targets'], predictions_by_method[m][pid])
            mae_str = f'{mae:.1f}' if mae is not None else 'n/a'
            lines.append(f'<li><b>{html.escape(m)}</b> (RGB MAE={mae_str}): {html.escape(diffs or "exact")}</li>')
        status_txt = f"{entry.get('status', 'no_boxes')} ({entry.get('reason', '')})" if entry else 'no_boxes'
        cards.append(
            f'<div style="border:1px solid #ccc;padding:8px;margin:8px 0;">'
            f'<div><b>{html.escape(pid)}</b> | type={html.escape(gt_name)} | {html.escape(r["source"])} | '
            f'{html.escape(r["presentation"])} | box={html.escape(status_txt)}</div>'
            f'<img src="gallery/{html.escape(thumb_name)}" style="max-height:240px;margin:6px 0;"/>'
            f'<ul>{"".join(lines)}</ul></div>'
        )
    page = '<!doctype html><html><meta charset="utf-8"><body><h1>Validation Error Gallery</h1>' + ''.join(cards) + '</body></html>'
    (output_dir / 'gallery.html').write_text(page, encoding='utf-8')
    return len(cards)


def _load_predictions(path):
    rows = json.loads(Path(path).read_text(encoding='utf-8'))
    return {r['photo_id']: r['prediction'] for r in rows}


def generate_report(records, predictions_by_method, output_dir, root=ROOT, boxes=None,
                    baseline_name=None, crop_name=None, histories=None, max_gallery=48):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    compared = dict(predictions_by_method)
    compared['majority_baseline'] = majority_baseline_predictions(records)
    analyze(records, compared, output_dir / 'analysis')
    result = {'photos': len(records), 'methods': list(compared)}
    if baseline_name and crop_name and baseline_name in predictions_by_method and crop_name in predictions_by_method:
        rows, summary = paired_crop_effects(records, predictions_by_method[baseline_name],
                                            predictions_by_method[crop_name], boxes)
        write_csv(output_dir / 'paired_crop_photos.csv', list(rows[0]) if rows else ['photo_id'], rows)
        write_json(output_dir / 'paired_crop_summary.json', summary)
        result['paired_crop'] = summary
    if histories:
        hist_summary = {name: summarize_history(hist) for name, hist in histories.items()}
        write_json(output_dir / 'history_summary.json', hist_summary)
        result['histories'] = hist_summary
    result['gallery_photos'] = render_error_gallery(records, predictions_by_method, output_dir,
                                                    root=root, boxes=boxes, max_photos=max_gallery)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--splits', type=Path, required=True, help='Path to splits.json')
    parser.add_argument('--split', choices=['validation', 'test'], default='validation')
    parser.add_argument('--predictions', nargs='+', required=True, help='name=path/to/predictions.json pairs')
    parser.add_argument('--baseline-name', help='Method name for full-image baseline in paired crop attribution')
    parser.add_argument('--crop-name', help='Method name for cropped pipeline in paired crop attribution')
    parser.add_argument('--boxes', type=Path, help='Optional boxes.json for crop status and visual overlay')
    parser.add_argument('--histories', nargs='*', default=[], help='Optional name=path/to/history.json pairs')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--max-gallery', type=int, default=48)
    args = parser.parse_args(argv)
    split = json.loads(args.splits.read_text(encoding='utf-8'))
    by_id = {r['photo_id']: r for r in load_records(args.root)}
    records = [by_id[p] for p, assigned in split['assignments'].items() if assigned == args.split]
    preds = {}
    for item in args.predictions:
        name, path = item.split('=', 1)
        preds[name] = _load_predictions(path)
    boxes = json.loads(args.boxes.read_text(encoding='utf-8')) if args.boxes else None
    histories = {}
    for item in args.histories:
        name, path = item.split('=', 1)
        histories[name] = json.loads(Path(path).read_text(encoding='utf-8'))
    summary = generate_report(records, preds, args.output, root=args.root, boxes=boxes,
                              baseline_name=args.baseline_name, crop_name=args.crop_name,
                              histories=histories, max_gallery=args.max_gallery)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
