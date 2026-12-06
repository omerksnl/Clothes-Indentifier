import tempfile
import unittest
from pathlib import Path

from src.training.experiment_data import encode_targets, make_split, text_sha256, team_review_matches
from src.training.api_evaluation import reserve_request


class ExperimentSafetyTests(unittest.TestCase):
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


if __name__ == '__main__':
    unittest.main()
