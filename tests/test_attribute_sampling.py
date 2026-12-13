import copy
import unittest

from src.training.attribute_sampling import plan, epoch_order, epoch_summary


CATEGORIES = {f: ['common', 'rare'] for f in ('fabric_appearance', 'leg_shape', 'trouser_length', 'collar_shape')}
MULTILABEL = {'decoration': ['logo', 'none']}


def record(i, rare=False):
    return dict(photo_id=str(i), source='fixture', targets=dict(
        categorical={f: int(rare) for f in CATEGORIES},
        multilabel={'decoration': [int(rare), int(not rare)]},
        applicability={f: 1 for f in list(CATEGORIES) + ['decoration']}))


class AttributeSamplingTests(unittest.TestCase):
    def test_train_rarity_and_masking(self):
        records = [record(i) for i in range(200)] + [record(200, True)]
        unknown = record(201, True)
        unknown['targets']['applicability'] = {f: None for f in unknown['targets']['applicability']}
        records.append(unknown)
        before = copy.deepcopy(records)
        weights, protocol = plan(records, CATEGORIES, MULTILABEL)
        self.assertEqual(weights[0], 1.)
        self.assertEqual(weights[200], 3.)
        self.assertEqual(weights[201], 1.)
        self.assertEqual(protocol['counts']['fabric_appearance'], {'common': 200, 'rare': 1})
        self.assertEqual(protocol['counts']['decoration'], {'logo': 1})
        self.assertEqual(records, before)
        changed = copy.deepcopy(records)
        changed[0]['targets']['categorical']['fabric_appearance'] = 1
        self.assertNotEqual(protocol['sha256'], plan(changed, CATEGORIES, MULTILABEL)[1]['sha256'])

    def test_epoch_resume_reproduces_draws_without_consuming_global_rng(self):
        import torch
        records = [record(i, i >= 90) for i in range(100)]
        weights, _ = plan(records, CATEGORIES, MULTILABEL)
        original_rng = torch.get_rng_state().clone()
        first, state = epoch_order(weights, 423, 7)
        resumed, resumed_state = epoch_order(weights, 423, 7)
        self.assertEqual(first, resumed)
        self.assertEqual(state, resumed_state)
        self.assertTrue(torch.equal(original_rng, torch.get_rng_state()))
        self.assertEqual(len(first), 100)
        self.assertLess(len(set(first)), 100)
        self.assertNotEqual(first, epoch_order(weights, 423, 8)[0])
        summary = epoch_summary(records, first, 423, 7, CATEGORIES, MULTILABEL, state)
        self.assertEqual(summary['draws'], 100)
        self.assertEqual(sum(summary['class_draws']['fabric_appearance'].values()), 100)
        self.assertEqual(summary['unique_photos'], len(set(first)))


if __name__ == '__main__':
    unittest.main()
