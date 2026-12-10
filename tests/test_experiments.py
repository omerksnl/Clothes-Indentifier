import tempfile
import unittest
from pathlib import Path

from src.training.experiment_data import encode_targets, make_split, text_sha256, team_review_matches
from src.training.api_evaluation import reserve_request


class ExperimentSafetyTests(unittest.TestCase):
    def test_verified_metadata_only_code_change_preserves_completed_model(self):
        import json
        from src.training.experiment import prepare_run_config, code_signature
        old = {'code_sha256': 'd55c380cebb7de91badcaf0ba2eeb4421a2509ec80753598db88ef52bacaba8a',
               'dataset_sha256': 'same-data', 'epochs': 25}
        current = dict(old, code_sha256='bedb7ff75ea2ea63769e1761aab3a7ab1cb432c2d19f9d2ae8b54965b43d5aff')
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / 'run.json').write_text(json.dumps(old))
            (folder / 'best.pt').write_bytes(b'keep-completed-model')
            (folder / 'training_summary.json').write_text('{}')
            prepare_run_config(folder, current)
            self.assertEqual((folder / 'best.pt').read_bytes(), b'keep-completed-model')
            self.assertEqual(json.loads((folder / 'run.json').read_text()), current)
            history = json.loads((folder / 'run_config_history.json').read_text())
            self.assertEqual(history[-1]['previous_config'], old)
            for changed in (dict(current, dataset_sha256='different-data'), dict(current, epochs=26)):
                with self.assertRaises(ValueError):prepare_run_config(folder, changed)

    def test_legacy_code_compatibility_requires_exact_verified_algorithm(self):
        from src.training.experiment import code_signature, compatible_code_signature
        old = '9b8100fd56c4884dac59d2b302ff2a174cdfa0a0d7ec78e09fcd4015ca7eb269'
        verified = 'bedb7ff75ea2ea63769e1761aab3a7ab1cb432c2d19f9d2ae8b54965b43d5aff'
        self.assertTrue(compatible_code_signature(old, verified))
        if code_signature() != verified:
            self.assertFalse(compatible_code_signature(old, code_signature()))
        self.assertFalse(compatible_code_signature(old, 'different-training-algorithm'))
        self.assertFalse(compatible_code_signature('unknown-old-code', code_signature()))

    def test_unstarted_run_refreshes_metadata_and_keeps_previous_config(self):
        import json
        from src.training.experiment import prepare_run_config
        before = {'code_sha256': 'old', 'packages': {'torch': 'cpu'}}
        current = {'code_sha256': 'new', 'packages': {'torch': 'cuda'}}
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            (folder / 'run.json').write_text(json.dumps(before))
            (folder / 'photo_ids.json').write_text('{}')
            (folder / 'distribution.csv').write_text('split,feature,label,count\n')
            prepare_run_config(folder, current)
            self.assertEqual(json.loads((folder / 'run.json').read_text()), current)
            history = json.loads((folder / 'run_config_history.json').read_text())
            self.assertEqual(history[0]['previous_config'], before)
            self.assertIn('packages.torch', history[0]['changed_fields'])

    def test_changed_config_never_overwrites_trained_or_unknown_state(self):
        import json
        from src.training.experiment import prepare_run_config
        before = {'packages': {'torch': 'cpu'}}
        current = {'packages': {'torch': 'cuda'}}
        for artifact in ('classical.joblib', 'heads_alpha0.0001.joblib', 'last.pt',
                         'training_summary.json', 'unrecognized.bin'):
            with self.subTest(artifact=artifact), tempfile.TemporaryDirectory() as directory:
                folder = Path(directory)
                (folder / 'run.json').write_text(json.dumps(before))
                (folder / artifact).write_bytes(b'keep')
                with self.assertRaisesRegex(ValueError, 'packages.torch'):
                    prepare_run_config(folder, current)
                self.assertEqual(json.loads((folder / 'run.json').read_text()), before)
                self.assertEqual((folder / artifact).read_bytes(), b'keep')

    def test_all_training_pool_keeps_fixed_holdouts(self):
        import json
        from unittest.mock import patch
        from src.training.experiment_data import subsets
        records = [{'photo_id': p, 'sha256': p, 'team_reviewed': True, 'verified': False}
                   for p in ('a', 'b', 'validation', 'test')]
        split = {'inventory_sha256': 'inventory', 'images': {r['photo_id']: r['sha256'] for r in records},
                 'train_order': ['a', 'b'],
                 'assignments': {'a': 'pool', 'b': 'pool', 'validation': 'validation', 'test': 'test'}}
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / 'splits.json').write_text(json.dumps(split))
            with patch('src.training.experiment_data.load_records', return_value=records), \
                 patch('src.training.experiment_data.inventory_signature', return_value='inventory'):
                result = subsets(directory, 'all')
        self.assertEqual([r['photo_id'] for r in result['train']], ['a', 'b'])
        self.assertEqual([r['photo_id'] for r in result['test']], ['test'])

    def test_shared_api_cache_is_read_without_overwriting_old_results(self):
        import json
        from unittest.mock import patch
        from src.training.api_evaluation import evaluate_api
        records = [{'photo_id': 'photo'}]
        with tempfile.TemporaryDirectory() as directory:
            old, new = Path(directory) / 'old', Path(directory) / 'new'
            folder = old / 'api/v2'; folder.mkdir(parents=True)
            ledger = {'entries': {'cached': {'state': 'done', 'reserved_usd': .2,
                                            'charged_usd': .1, 'prediction': {'cached': True}}}}
            (folder / 'ledger.json').write_text(json.dumps(ledger))
            (folder / 'test_metrics.json').write_text('historical')
            before = (folder / 'ledger.json').read_bytes()
            with patch('src.training.api_evaluation.balanced_order', return_value=['photo']), \
                 patch('src.training.api_evaluation.request_plan', return_value=('cached', b'', .2)), \
                 patch('src.training.experiment_metrics.score', return_value={'photos': 1}), \
                 patch('openai.OpenAI', side_effect=AssertionError('Cached evaluation sent an API request')):
                result = evaluate_api(records, Path(directory), new, cache_output=old)
            self.assertEqual(result['failed_or_unresolved'], 0)
            self.assertEqual((folder / 'ledger.json').read_bytes(), before)
            self.assertEqual((folder / 'test_metrics.json').read_text(), 'historical')
            self.assertTrue((new / 'api/v2/test_metrics.json').exists())

    def test_old_photo_review_survives_new_deliveries_without_approving_them(self):
        from src.training.experiment_data import digest, photo_team_reviewed
        target = {'known': 'shirt'}
        evidence = {'review_type': 'team_ai_cross_review', 'photo_fingerprints': {
            'old': digest({'image_sha256': 'original', 'targets': target})}}
        self.assertTrue(photo_team_reviewed(evidence, 'old', 'original', target))
        self.assertFalse(photo_team_reviewed(evidence, 'new', 'original', target))
        self.assertFalse(photo_team_reviewed(evidence, 'old', 'changed', target))
        self.assertFalse(photo_team_reviewed(evidence, 'old', 'original', {'known': 'trousers'}))

    def test_v2_pattern_schema_and_normalization(self):
        from src.training.api_evaluation import response_schema, normalize_response
        from src.training.experiment_data import CATEGORIES, MULTILABEL
        self.assertNotIn('not_applicable', response_schema()['properties']['pattern']['enum'])
        self.assertIn('not_applicable', response_schema('v1')['properties']['pattern']['enum'])
        value = {f: 'unknown' for f in CATEGORIES}
        value.update({f: ['unknown'] for f in MULTILABEL})
        value['colors'] = None
        value['pattern'] = 'solid'
        self.assertEqual(normalize_response(value)['categorical']['pattern'], CATEGORIES['pattern'].index('solid'))
        value['pattern'] = 'not_applicable'
        with self.assertRaises(ValueError):
            normalize_response(value)

    def test_classical_feature_cache_reuses_images_and_preserves_order(self):
        import numpy as np
        from unittest.mock import patch
        from src.training.experiment_models import classical_features
        calls = []

        def extract(path):
            calls.append(path.name)
            return np.array([ord(path.name[0]), 1.], dtype='float32')

        records = [{'image_path': 'a.png', 'sha256': 'a'}, {'image_path': 'b.png', 'sha256': 'b'}]
        with tempfile.TemporaryDirectory() as directory:
            with patch('src.training.experiment_models.classical_image_features', new=extract):
                first = classical_features(records, Path(directory), Path(directory))
                second = classical_features(records[::-1], Path(directory), Path(directory))
            self.assertEqual(calls, ['a.png', 'b.png'])
            np.testing.assert_array_equal(second, first[::-1])

    def test_fast_classical_solver_resumes_completed_heads(self):
        import numpy as np
        from sklearn.linear_model import SGDClassifier
        from src.training.experiment_models import fit_classical
        from unittest.mock import patch
        x = np.random.default_rng(423).normal(size=(40, 12)).astype('float32')
        records = [{'targets': encode_targets([
            {'feature': 'garment_type', 'label': 'shirt' if i % 2 else 'tshirt', 'status': 'needs_review'},
            {'feature': 'color', 'label': '{"priority":1,"rgb":[20,40,60]}', 'status': 'needs_review'},
        ])} for i in range(len(x))]
        with tempfile.TemporaryDirectory() as directory:
            checkpoint = Path(directory) / 'heads.joblib'
            models = fit_classical(x, records, 1e-4, checkpoint=checkpoint)
            self.assertIsInstance(models['garment_type'], SGDClassifier)
            self.assertLessEqual(models['garment_type'].n_iter_, 100)
            self.assertEqual(models[('rgb', 0)].solver, 'lsqr')
            with patch.object(SGDClassifier, 'fit', side_effect=AssertionError('Completed head retrained')):
                resumed = fit_classical(x, records, 1e-4, checkpoint=checkpoint)
            np.testing.assert_array_equal(models['garment_type'].predict(x), resumed['garment_type'].predict(x))

    def test_team_review_applies_only_to_confirmed_dataset_snapshot(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            for name in ('selection.csv', 'labels.csv'):
                (folder / name).write_text('snapshot\n', encoding='utf-8')
            evidence = {'review_type': 'team_ai_cross_review',
                        'files': {name: text_sha256(folder / name) for name in ('selection.csv', 'labels.csv')}}
            (folder / 'review_status.json').write_text(json.dumps(evidence), encoding='utf-8')
            self.assertTrue(team_review_matches(folder))
            (folder / 'labels.csv').write_text('new unreviewed delivery\n', encoding='utf-8')
            self.assertFalse(team_review_matches(folder))

    def test_missing_na_conflicts_and_multilabel_union(self):
        def row(feature, label):
            return {'feature': feature, 'label': label, 'status': 'needs_review'}
        targets = encode_targets([
            row('neckline_shape', 'unknown'), row('leg_shape', 'not_applicable'),
            row('sleeve_length', 'short'), row('sleeve_length', 'long'),
            row('decoration', 'text'), row('decoration', 'logo'),
        ])
        self.assertIsNone(targets['categorical']['neckline_shape'])
        self.assertEqual(targets['applicability']['leg_shape'], 0)
        self.assertIsNone(targets['categorical']['sleeve_length'])
        self.assertEqual(sum(targets['multilabel']['decoration']), 2)
        self.assertFalse(targets['color_known'])

    def test_fixed_holdout_and_nested_training_survive_extension(self):
        def record(i):
            return {'photo_id': str(i), 'group': str(i), 'sha256': str(i),
                    'stratum': [str(i % 6), 'shop', 'women', 'omer', 'model']}
        records = [record(i) for i in range(60)]
        first = make_split(records, validation_size=6, test_size=6)
        later = make_split(records + [record(i) for i in range(60, 90)], previous=first)
        self.assertEqual(first['assignments'], {k: later['assignments'][k] for k in first['assignments']})
        self.assertEqual(first['train_order'], later['train_order'][:len(first['train_order'])])
        held = {p for p, s in later['assignments'].items() if s != 'pool'}
        self.assertTrue(held.isdisjoint(later['train_order']))
        held_id = next(p for p, s in first['assignments'].items() if s == 'test')
        pool_id = first['train_order'][0]
        broken = [dict(r, group=held_id) if r['photo_id'] in (held_id, pool_id) else r for r in records]
        with self.assertRaises(ValueError):
            make_split(broken, previous=first)

    def test_budget_reserves_before_call_and_never_retries_unknown_result(self):
        ledger = {'entries': {}}
        reserve_request(ledger, 'request-1', 0.4, 0.5)
        with self.assertRaises(ValueError):
            reserve_request(ledger, 'request-2', 0.2, 0.5)
        with self.assertRaises(ValueError):
            reserve_request(ledger, 'request-1', 0.4, 1)
        self.assertEqual(ledger['entries']['request-1']['state'], 'pending')

    def test_auth_rejection_can_resume_without_repeating_unknown_requests(self):
        ledger = {'entries': {'rejected': {'state': 'rejected', 'error_status': 401, 'charged_usd': 0., 'reserved_usd': .4}}}
        reserve_request(ledger, 'rejected', .4, .5)
        self.assertEqual(ledger['entries']['rejected']['previous_auth_rejections'], 1)
        with self.assertRaises(ValueError):
            reserve_request(ledger, 'rejected', .4, 1.)


if __name__ == '__main__':
    unittest.main()
