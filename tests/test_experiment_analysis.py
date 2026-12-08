import json
import tempfile
import unittest
from pathlib import Path

from src.training.experiment_data import encode_targets
from src.training.experiment_metrics import empty_prediction


class ExperimentAnalysisTests(unittest.TestCase):
    def record(self):
        targets = encode_targets([
            {'feature': f, 'label': v, 'status': 'needs_review'} for f, v in
            [('garment_type', 'shirt'), ('pattern', 'unknown'), ('hood', 'not_applicable'), ('decoration', 'text'),
             ('color', '{"priority":1,"rgb":[20,40,60]}')]])
        return {'photo_id': 'one', 'targets': targets, 'verified': False, 'team_reviewed': True,
                'source': 'shop', 'presentation': 'model', 'stratum': ['shirt', 'shop', 'women'],
                'image_path': 'one.jpg'}

    def test_masks_unknowns_and_separates_color_and_discrete_errors(self):
        from src.training.experiment_analysis import analyze
        from src.annotation.schema import read_csv
        prediction = empty_prediction()
        prediction['categorical']['garment_type'] = 0
        prediction['applicability']['garment_type'] = 1
        prediction['applicability']['hood'] = 1
        with tempfile.TemporaryDirectory() as directory:
            analyze([self.record()], {'model': {'one': prediction}}, Path(directory))
            errors = read_csv(Path(directory) / 'errors.csv')
            self.assertNotIn('pattern', {r['feature'] for r in errors})
            self.assertEqual({r['feature'] for r in errors if r['kind'] == 'discrete'}, {'garment_type', 'hood', 'decoration'})
            self.assertTrue(any(r['kind'] == 'color_rgb' for r in errors))
            coverage = read_csv(Path(directory) / 'coverage.csv')
            self.assertTrue(any(r['feature'] == 'pattern' and r['state'] == 'unknown' for r in coverage))
            self.assertTrue((Path(directory) / 'confusions.csv').exists())
            confusion = read_csv(Path(directory) / 'confusions.csv')
            self.assertTrue(any(r['feature'] == 'decoration' and r.get('label') == 'text'
                                and r['truth'] == 'present' and r['prediction'] == 'absent'
                                and r['count'] == '1' for r in confusion))
            feature = next(r for r in read_csv(Path(directory) / 'features.csv') if r['feature'] == 'garment_type')
            self.assertEqual(float(feature['micro_f1']), 0.)
            self.assertEqual(float(feature['precision_macro']), 0.)

    def test_subgroups_flag_small_known_support_after_masking(self):
        from src.training.experiment_analysis import analyze
        from src.annotation.schema import read_csv
        records = [dict(self.record(), photo_id=str(i)) for i in range(12)]
        with tempfile.TemporaryDirectory() as directory:
            analyze(records, {'model': {r['photo_id']: empty_prediction() for r in records}}, Path(directory))
            rows = read_csv(Path(directory) / 'subgroups.csv')
            pattern = next(r for r in rows if r['feature'] == 'pattern')
            self.assertEqual(pattern['photos'], '12')
            self.assertEqual(pattern['known_count'], '0')
            self.assertEqual(pattern['small_sample'], 'True')

    def test_rejects_different_photo_sets_in_model_comparison(self):
        from src.training.experiment_analysis import analyze
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaisesRegex(ValueError, 'same photo'):
                analyze([self.record()], {'a': {'other': empty_prediction()}}, Path(directory))
