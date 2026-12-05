import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.annotation.labeling_v2 import output_schema, normalize_prediction
from src.annotation.schema import ROOT, VOCAB, MULTI_FEATURES, read_csv


def example():
    p = {f: ['unknown'] if f in MULTI_FEATURES else 'unknown' for f in VOCAB if f != 'fit'}
    p.update(garment_type='tshirt', image_view='front', hood='not_visible',
             pattern='solid', decoration=['none'], usable_image=True,
             unusable_reason='', color_points=[{'x':50,'y':50}], notes='')
    p['regions'] = {f: [] for f in ('neckline_shape','collar_shape','sleeve_length','pattern','decoration','hood','fabric_appearance','leg_shape','waist_closure','pleats')}
    p['regions']['pattern'] = [{'bbox':[20,30,20,20]}]
    return p


class LabelingV2Tests(unittest.TestCase):
    def test_schema_does_not_repeat_single_labels_or_allow_decoration_as_pattern(self):
        schema = output_schema()
        regions = schema['properties']['regions']['properties']
        self.assertNotIn('labels', regions['pattern']['items']['properties'])
        self.assertNotIn('fit', schema['properties'])
        self.assertNotIn('floral', schema['properties']['pattern']['enum'])
        self.assertNotIn('not_applicable', schema['properties']['decoration']['items']['enum'])

    def test_invalid_field_does_not_discard_other_features(self):
        p = example(); p['pattern'] = 'floral'; p['hood'] = 'not_applicable'
        result, flags = normalize_prediction(p, {'scraped_fit':'regular'})
        self.assertEqual(result['pattern'], 'unknown')
        self.assertEqual(result['hood'], 'not_visible')
        self.assertEqual(result['garment_type'], 'tshirt')
        self.assertEqual(result['fit'], 'regular')
        self.assertTrue(flags)
        self.assertFalse(any(r['feature']=='pattern' for r in result['regions']))

    def test_bad_geometry_masks_only_its_feature_and_color_is_not_deleted_for_white(self):
        p = example(); p['regions']['pattern'][0]['bbox'] = [95,30,20,20]
        result, flags = normalize_prediction(p, {'scraped_fit':'unknown'})
        self.assertEqual(result['pattern'], 'unknown')
        self.assertEqual(result['color_points'], [{'x':50,'y':50}])
        self.assertTrue(any(f['feature']=='pattern' for f in flags))

    def test_front_hood_absence_is_conservative_and_unusable_photo_rejected(self):
        p = example(); p['hood'] = 'absent'
        result, flags = normalize_prediction(p, {'scraped_fit':'unknown'})
        self.assertEqual(result['hood'], 'not_visible')
        p['usable_image'] = False; p['unusable_reason'] = 'folded stack'
        with self.assertRaisesRegex(ValueError, 'unusable_image'):
            normalize_prediction(p, {'scraped_fit':'unknown'})

    def test_collector_exports_partial_fields_and_keeps_original_reply(self):
        from src.annotation import openai_batch as batch
        from src.annotation.review import write_json
        task = json.loads((ROOT / 'output/balanced_600_v1/tasks.json').read_text(encoding='utf-8'))[0]
        raw = example(); raw['pattern'] = 'floral'
        usage = {'input_tokens':100,'output_tokens':50,'total_tokens':150,'output_tokens_details':{'reasoning_tokens':0}}
        body = {'status':'completed','usage':usage,'output':[{'content':[{'type':'output_text','text':json.dumps(raw)}]}]}
        response = json.dumps({'custom_id':task['data']['photo_id'],'response':{'status_code':200,'body':body}}).encode()
        with tempfile.TemporaryDirectory(dir=ROOT / '.cache') as temp:
            run = Path(temp)
            write_json(run / 'tasks.json', [task]); write_json(run / 'state.json', {'id':'test_batch'})
            plan = {'model':batch.MODEL,'schema_version':2,'schema_sha256':'test','reasoning_effort':'none',
                    'input_sha256':'test','rates_usd_per_million':batch.RATES}
            def api(path, *args, **kwargs):
                return {'id':'test_batch','status':'completed','output_file_id':'test_file'} if path.startswith('/batches/') else response
            with patch.object(batch,'checked_plan',return_value=plan), patch.object(batch,'api',side_effect=api):
                result = batch.collect(run, destination=run / 'delivery')
            self.assertEqual(result['successful_products'],1)
            self.assertEqual(result['failed_products'],0)
            rows = read_csv(run / 'delivery/ai_labels.csv')
            self.assertEqual(next(r['label'] for r in rows if r['feature']=='pattern'),'unknown')
            self.assertTrue(read_csv(run / 'delivery/review_queue.csv'))
            original = json.loads((run / 'delivery/model_predictions.json').read_text(encoding='utf-8'))
            self.assertEqual(original[0]['prediction']['pattern'],'floral')


if __name__ == '__main__':
    unittest.main()
