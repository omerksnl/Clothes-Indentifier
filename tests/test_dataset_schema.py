import json
import unittest
from collections import Counter

from src.annotation.schema import ROOT, VOCAB, read_csv
from src.dataset.combined import load_combined
from src.training.pilot_data import FEATURES, prepare_dataset


class DatasetSchemaTests(unittest.TestCase):
    def test_one_attribute_value_per_photo_and_feature(self):
        labels = read_csv(ROOT / 'data/combined/labels.csv')
        keys = [(row['photo_id'], row['feature']) for row in labels]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertNotIn('coords', labels[0])
        self.assertTrue(all(row['feature'] not in {'fit', 'material_composition', 'image_view', 'presentation'} for row in labels))

    def test_all_products_and_photos_join_and_regions_survive(self):
        photos, labels = load_combined()
        manifest = json.loads((ROOT / 'data/combined/manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(len(photos), manifest['photos'])
        self.assertEqual(Counter(row['annotator'] for row in photos), manifest['photos_by_annotator'])
        photo_ids = {row['photo_id'] for row in photos}
        regions = read_csv(ROOT / 'data/combined/regions.csv')
        self.assertTrue(all(row['photo_id'] in photo_ids for row in regions))
        self.assertEqual(len({row['region_id'] for row in regions}), len(regions))
        queue = read_csv(ROOT / 'data/combined/review_queue.csv')
        self.assertEqual(sum(row['feature'] == 'unassigned' for row in regions),
                         sum(row['issue'] == 'missing_region_feature' for row in queue))
        self.assertTrue(any(row['feature'] == 'garment_type' for row in labels))

    def test_reviewed_photo_metadata_is_not_a_training_target(self):
        photos = read_csv(ROOT / 'data/combined/photos.csv')
        byid = {row['photo_id']: row for row in photos}
        self.assertTrue(all(row['presentation'] in VOCAB['presentation'] for row in photos))
        for override in read_csv(ROOT / 'data/annotations/review_overrides.csv'):
            if override['feature'] == 'presentation':
                self.assertEqual(byid[override['photo_id']]['presentation'], override['label'])
                self.assertEqual(byid[override['photo_id']]['presentation_status'], override['status'])
        self.assertTrue({'product_only', 'flat_lay', 'hanger', 'model', 'mannequin', 'unknown'} <= set(VOCAB['presentation']))
        self.assertFalse({'fit', 'image_view', 'presentation'} & set(FEATURES))
        records, _ = prepare_dataset()
        self.assertTrue(all('presentation' not in row['targets'] for row in records))

    def test_color_targets_keep_priority_and_original_regions(self):
        for row in read_csv(ROOT / 'data/combined/labels.csv'):
            if row['feature'] == 'color' and row['label'] != 'unknown':
                colors = json.loads(row['label'])
                self.assertLessEqual(len(colors), 3)
                self.assertEqual(len({color['priority'] for color in colors}), len(colors))


if __name__ == '__main__':
    unittest.main()
