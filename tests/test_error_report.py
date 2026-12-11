import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from src.training.error_report import (
    generate_report,
    majority_baseline_predictions,
    paired_crop_effects,
    summarize_history,
)
from src.training.experiment_data import CATEGORIES, FEATURES, MULTILABEL
from src.training.experiment_metrics import empty_prediction, score


def _make_record(photo_id, image_path, garment_idx, leg_idx=None, rgb=(0.2, 0.4, 0.6)):
    cat = {f: None for f in CATEGORIES}
    cat['garment_type'] = garment_idx
    cat['pattern'] = 0
    if leg_idx is not None:
        cat['leg_shape'] = leg_idx
    multi = {f: None for f in MULTILABEL}
    multi['decoration'] = [0] * (len(MULTILABEL['decoration']) - 1) + [1]
    app = {f: (1 if (cat.get(f) is not None or multi.get(f) is not None) else 0) for f in FEATURES}
    states = {f: ('known' if app[f] == 1 else 'not_applicable') for f in FEATURES}
    targets = {
        'categorical': cat,
        'multilabel': multi,
        'applicability': app,
        'states': states,
        'rgb': [list(rgb), [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]],
        'present': [1, 0, 0],
        'color_known': True,
    }
    return {
        'photo_id': photo_id,
        'image_path': str(image_path),
        'source': 'lcw',
        'presentation': 'model',
        'verified': True,
        'team_reviewed': True,
        'stratum': [CATEGORIES['garment_type'][garment_idx], 'lcw', 'men', 'omer', 'model'],
        'targets': targets,
    }


def _pred_from(record, overrides=None):
    pred = empty_prediction()
    t = record['targets']
    for f in CATEGORIES:
        pred['categorical'][f] = t['categorical'][f] if t['categorical'][f] is not None else 0
    for f in MULTILABEL:
        pred['multilabel'][f] = list(t['multilabel'][f]) if t['multilabel'][f] is not None else [0] * len(MULTILABEL[f])
    pred['applicability'] = {f: t['applicability'][f] for f in FEATURES}
    pred['rgb'] = [list(c) for c in t['rgb']]
    pred['present'] = list(t['present'])
    for f, val in (overrides or {}).items():
        pred['categorical'][f] = val
    return pred


class ErrorReportTests(unittest.TestCase):
    def test_majority_baseline_and_paired_crop_attribution(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            im_path = root / 'p.png'
            Image.new('RGB', (100, 100), (40, 80, 120)).save(im_path)
            records = [
                _make_record('p1', im_path, 0),
                _make_record('p2', im_path, 0),
                _make_record('p3', im_path, 2, leg_idx=1),
            ]
            maj = majority_baseline_predictions(records)
            m = score(records, [maj[r['photo_id']] for r in records], breakdown=False)
            self.assertAlmostEqual(m['garment_type']['accuracy'], 2 / 3)
            self.assertLess(m['garment_type']['macro_f1_supported'], 0.5)

            full_preds = {
                'p1': _pred_from(records[0], {'garment_type': 1}),  # wrong on full
                'p2': _pred_from(records[1]),                        # right on full
                'p3': _pred_from(records[2]),                        # right on full
            }
            crop_preds = {
                'p1': _pred_from(records[0]),                        # fixed by crop
                'p2': _pred_from(records[1]),                        # tied (fallback)
                'p3': _pred_from(records[2], {'leg_shape': 0}),      # hurt by crop
            }
            boxes = {'entries': {
                'p1': {'status': 'cropped', 'reason': 'separate_query_and_crop_agreement', 'raw_box': [10, 10, 80, 80], 'box': [5, 5, 90, 90]},
                'p2': {'status': 'fallback', 'reason': 'uncertain_upper_lower', 'raw_box': None, 'box': [0, 0, 100, 100]},
                'p3': {'status': 'cropped', 'reason': 'separate_query_and_crop_agreement', 'raw_box': [15, 20, 85, 95], 'box': [10, 15, 95, 100]},
            }}
            rows, summary = paired_crop_effects(records, full_preds, crop_preds, boxes)
            self.assertEqual(summary['total_photos'], 3)
            self.assertEqual(summary['net_helped_photos'], 1)
            self.assertEqual(summary['net_hurt_photos'], 1)
            self.assertEqual(summary['by_status']['fallback']['photos'], 1)
            self.assertEqual(summary['feature_helped']['garment_type'], 1)
            self.assertEqual(summary['feature_hurt']['leg_shape'], 1)

            hist = summarize_history([
                {'epoch': 1, 'train_loss': 1.5, 'validation_macro_f1': 0.4, 'gpu': 'RTX4050', 'precision': 'bfloat16', 'micro_batch': 4},
                {'epoch': 2, 'train_loss': 0.9, 'validation_macro_f1': 0.66, 'gpu': 'RTX4050', 'precision': 'bfloat16', 'micro_batch': 4},
                {'epoch': 3, 'train_loss': 0.7, 'validation_macro_f1': 0.64, 'gpu': 'RTX4050', 'precision': 'bfloat16', 'micro_batch': 4},
            ])
            self.assertEqual(hist['best_epoch'], 2)
            self.assertEqual(hist['post_best_epochs'], 1)

            out = root / 'report'
            res = generate_report(records, {'full': full_preds, 'crop': crop_preds}, out, root=root,
                                  boxes=boxes, baseline_name='full', crop_name='crop',
                                  histories={'crop': [{'epoch': 1, 'train_loss': 1.0, 'validation_macro_f1': 0.5}]})
            self.assertEqual(res['gallery_photos'], 2)
            self.assertTrue((out / 'analysis' / 'summary.csv').exists())
            self.assertTrue((out / 'paired_crop_photos.csv').exists())
            self.assertTrue((out / 'history_summary.json').exists())
            self.assertTrue((out / 'gallery.html').exists())
            self.assertTrue((out / 'gallery' / 'p1.png').exists())
            saved = json.loads((out / 'paired_crop_summary.json').read_text(encoding='utf-8'))
            self.assertEqual(saved['total_photos'], 3)


if __name__ == '__main__':
    unittest.main()
