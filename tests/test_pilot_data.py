import unittest

from src.training.pilot_data import CLASSES, color_targets, prepare_dataset, target_for


class PilotDataTests(unittest.TestCase):
    def test_evaluation_is_human_only_and_groups_never_cross_splits(self):
        records, metadata = prepare_dataset()
        groups = {}
        for record in records:
            groups.setdefault(record['group'], set()).add(record['split'])
            if record['split'] != 'train':
                self.assertEqual(record['annotator'], 'human')
        self.assertTrue(all(len(splits) == 1 for splits in groups.values()))
        self.assertEqual(sum(metadata['split_counts'].values()), len(records))
        self.assertEqual(records, prepare_dataset()[0])

    def test_human_only_run_uses_the_same_evaluation_photos(self):
        combined, _ = prepare_dataset()
        human, _ = prepare_dataset(use_ai=False)
        self.assertTrue(all(record['annotator'] == 'human' for record in human))
        for split in ('validation', 'test'):
            self.assertEqual({r['photo_id'] for r in combined if r['split'] == split},
                             {r['photo_id'] for r in human if r['split'] == split})

    def test_uncertain_and_conflicting_targets_are_masked_for_evaluation(self):
        row = {'feature': 'leg_shape', 'label': 'straight', 'status': 'needs_review'}
        self.assertIsNone(target_for([row], 'leg_shape', strict=True))
        self.assertEqual(target_for([row], 'leg_shape', strict=False), CLASSES['leg_shape'].index('straight'))
        conflict = dict(row, label='wide')
        self.assertIsNone(target_for([row, conflict], 'leg_shape', strict=False))
        self.assertIsNone(target_for([dict(row, label='not_applicable')], 'leg_shape', strict=False))

    def test_repeated_color_regions_aggregate_and_missing_rank_is_masked(self):
        rows = [
            {'feature': 'color', 'status': 'verified', 'label': '{"priority":1,"rgb":[0,20,40]}'},
            {'feature': 'color', 'status': 'verified', 'label': '{"priority":1,"rgb":[20,40,60]}'},
        ]
        colors, known = color_targets(rows, strict=True)
        self.assertTrue(known)
        self.assertAlmostEqual(colors[1][0], 10 / 255)
        self.assertEqual(color_targets([dict(rows[0], label='{"priority":2,"rgb":[0,20,40]}')], True), ({}, False))


if __name__ == '__main__':
    unittest.main()
