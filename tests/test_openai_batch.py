import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.annotation import openai_batch as batch
from src.annotation.schema import ROOT, VOCAB, MULTI_FEATURES, read_csv
from src.annotation.review import write_json


def prediction_for(task):
    values = {f: ['unknown'] if f in MULTI_FEATURES else 'unknown' for f in VOCAB}
    values.update(garment_type=task['data']['source_snapshot']['scraped_type'],
                  fit=task['data']['source_snapshot']['scraped_fit'],
                  image_view='front', presentation='model', regions=[],
                  color_points=[{'x': 50, 'y': 50}], notes='Synthetic offline test')
    lower = values['garment_type'] in {'trousers', 'sweatpants'}
    excluded = {'neckline_shape', 'collar_shape', 'sleeve_length', 'hood'} if lower else {'leg_shape', 'trouser_length', 'waist_closure', 'pleats'}
    for f in excluded:
        values[f] = ['not_applicable'] if f in MULTI_FEATURES else 'not_applicable'
    if lower:
        values.update(leg_shape='straight', waist_closure=['button_zip', 'drawstring'], pleats='absent')
        values['regions'] = [
            {'feature': 'leg_shape', 'labels': ['straight'], 'bbox': {'x': 10, 'y': 70, 'width': 30, 'height': 25}},
            {'feature': 'waist_closure', 'labels': ['button_zip', 'drawstring'], 'bbox': {'x': 20, 'y': 10, 'width': 20, 'height': 15}},
        ]
    else:
        values.update(sleeve_length='short', decoration=['logo', 'text'])
        values['regions'] = [
            {'feature': 'sleeve_length', 'labels': ['short'], 'bbox': {'x': 10, 'y': 15, 'width': 10, 'height': 65}},
            {'feature': 'decoration', 'labels': ['logo'], 'bbox': {'x': 30, 'y': 30, 'width': 5, 'height': 5}},
            {'feature': 'decoration', 'labels': ['text'], 'bbox': {'x': 30, 'y': 40, 'width': 20, 'height': 10}},
        ]
    return values


class OpenAIBatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(dir=ROOT / '.cache')
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.folder = Path(cls.temporary.name)
        cls.snapshot = ROOT / 'output/balanced_600_v1/tasks.json'
        cls.tasks = batch.load_balanced_tasks(cls.snapshot)
        cls.run_dir = cls.folder / 'prepared'
        with patch.object(batch, 'api', side_effect=AssertionError('Preparation must be offline')):
            cls.plan = batch.prepare(cls.run_dir, cls.snapshot)

    def test_preparation_uses_exact_balanced_snapshot_and_current_team_rules(self):
        self.assertEqual(self.plan['requests'], 600)
        self.assertTrue(all(v == 100 for v in self.plan['class_counts'].values()))
        self.assertEqual(self.plan['guide_png_sha256'], batch.sha(ROOT / 'docs/etiketleme_rehberi.png'))
        self.assertLess(self.plan['request_bytes'], 200_000_000)
        count = 0
        with (self.run_dir / 'requests.jsonl').open(encoding='utf-8') as f:
            for line in f:
                request = json.loads(line); body = request['body']; count += 1
                self.assertEqual(body['model'], batch.MODEL)
                self.assertEqual(body['reasoning']['effort'], 'none')
                self.assertIn('LONG VERTICAL REFERENCE BOX', body['instructions'])
                self.assertIn('Waist closure', body['instructions'])
                self.assertEqual(body['input'][0]['content'][1]['detail'], 'high')
                self.assertNotIn('annotations', body['input'][0]['content'][0]['text'])
        self.assertEqual(count, 600)
        self.assertEqual(batch.prepare(self.run_dir, self.snapshot), self.plan)

    def test_schema_and_prediction_support_multilabel_closures_and_region_labels(self):
        for f in MULTI_FEATURES:
            self.assertEqual(batch.output_schema()['properties'][f]['type'], 'array')
        for kind in self.plan['class_counts']:
            task = next(t for t in self.tasks if t['data']['source_snapshot']['scraped_type'] == kind)
            prediction = prediction_for(task)
            batch.validate_prediction(prediction)
            converted = batch.to_task(task, prediction)
            rows, *_ = batch.convert_task(converted, task['data']['source_snapshot'], ROOT)
            self.assertTrue(all(r['status'] == 'needs_review' for r in rows))
            if kind == 'trousers':
                self.assertEqual(json.loads(next(r['label'] for r in rows if r['feature'] == 'waist_closure')), ['button_zip', 'drawstring'])
            if kind == 'tshirt':
                self.assertEqual({r['label'] for r in rows if r['feature'] == 'decoration'}, {'["logo"]', '["text"]'})

    def test_bad_coordinates_uncertainty_boxes_and_conflicting_closures_rejected(self):
        task = next(t for t in self.tasks if t['data']['source_snapshot']['scraped_type'] == 'trousers')
        for change in ('pixels', 'overflow', 'nan', 'absent_box', 'closure_mix'):
            p = prediction_for(task)
            if change == 'pixels': p['regions'][0]['bbox']['x'] = 170
            if change == 'overflow': p['regions'][0]['bbox']['height'] = 80
            if change == 'nan': p['color_points'][0]['x'] = float('nan')
            if change == 'absent_box': p['regions'].append({'feature':'pleats','labels':['absent'],'bbox':{'x':10,'y':10,'width':10,'height':10}})
            if change == 'closure_mix': p['waist_closure'] = ['pull_on', 'drawstring']
            with self.subTest(change=change), self.assertRaises(ValueError):
                batch.validate_prediction(p)

    def copy_run(self, name):
        import shutil
        target = self.folder / name
        shutil.copytree(self.run_dir, target)
        return target

    def test_submit_is_idempotent_and_uncertain_creation_never_retries(self):
        run = self.copy_run('submit')
        with patch.object(batch, 'api', side_effect=[{'id':'file_test'}, {'id':'batch_test','status':'validating'}]) as api:
            self.assertEqual(batch.submit(run)['id'], 'batch_test')
            self.assertTrue(batch.submit(run)['already_submitted'])
            self.assertEqual(api.call_count, 2)
        uncertain = self.copy_run('uncertain')
        with patch.object(batch, 'api', side_effect=[{'id':'file_unknown'}, TimeoutError()]):
            with self.assertRaises(TimeoutError): batch.submit(uncertain)
        with patch.object(batch, 'api') as api:
            with self.assertRaisesRegex(ValueError, 'uncertain'): batch.submit(uncertain)
            api.assert_not_called()

    def test_collect_keeps_valid_results_counts_invalid_usage_and_repeats_without_double_cost(self):
        run = self.copy_run('collect')
        write_json(run / 'plan.json', {**self.plan, 'schema_version':1})
        write_json(run / 'state.json', {'id':'batch_result'})
        chosen = [next(t for t in self.tasks if t['data']['source_snapshot']['scraped_type'] == kind) for kind in self.plan['class_counts']]
        bad_task = self.tasks[1]
        usage = {'input_tokens':1000,'output_tokens':200,'total_tokens':1200,'input_tokens_details':{'cached_tokens':400}}
        entries = []
        for task in chosen + [bad_task]:
            prediction = prediction_for(task)
            if task is bad_task: prediction['color_points'][0]['x'] = 400
            entries.append({'custom_id':task['data']['photo_id'],'response':{'status_code':200,'body':{'status':'completed','model':batch.MODEL,'usage':usage,'output':[{'content':[{'type':'output_text','text':json.dumps(prediction)}]}]}}})
        content = '\n'.join(json.dumps(entry) for entry in reversed(entries)).encode()
        def api(path, *args, **kwargs):
            return {'id':'batch_result','status':'completed','output_file_id':'file_result'} if path.startswith('/batches/') else content
        delivery = self.folder / 'delivery'
        with patch.object(batch, 'api', side_effect=api):
            first = batch.collect(run, destination=delivery)
            second = batch.collect(run, destination=delivery)
        self.assertEqual(first, second)
        self.assertEqual(first['successful_products'], 6)
        self.assertEqual(first['failed_products'], 1)
        self.assertAlmostEqual(first['usage_cost_usd'], 7 * batch.usage_cost(usage, batch.RATES))
        self.assertEqual(first['missing_products'], 593)
        rows = read_csv(delivery / 'ai_labels.csv')
        self.assertTrue(rows)
        self.assertTrue(all(r['annotator'] == 'ai' and r['status'] == 'needs_review' for r in rows))
        imported = json.loads((delivery / 'label_studio_predictions.json').read_text(encoding='utf-8'))
        self.assertTrue(all('predictions' in t and 'annotations' not in t for t in imported))
        self.assertEqual(len(read_csv(delivery / 'failures.csv')), 594)

    def test_prepared_input_tampering_is_detected_before_network(self):
        run = self.copy_run('tampered')
        (run / 'schema.json').write_text('{}', encoding='utf-8')
        with patch.object(batch, 'api') as api:
            with self.assertRaisesRegex(ValueError, 'changed'): batch.submit(run)
            api.assert_not_called()

    def test_recorded_review_exclusions_are_skipped_without_replacing_products(self):
        run = self.folder / 'review_exclusions'
        exclusions = ROOT / 'data/annotations/reviews/balanced600_v1/ai_review/excluded_photos.csv'
        with patch.object(batch, 'api', side_effect=AssertionError('Preparation is offline')):
            plan = batch.prepare(run, self.snapshot, excluded_photos=exclusions)
        self.assertEqual(plan['selected_products'], 600)
        self.assertEqual(plan['excluded_products'], 17)
        self.assertEqual(plan['requests'], 583)
        skipped = {r['photo_id'] for r in read_csv(exclusions)}
        pending = json.loads((run / 'tasks.json').read_text(encoding='utf-8'))
        self.assertFalse(skipped & {t['data']['photo_id'] for t in pending})

    def test_notebook_has_no_outputs_and_all_code_compiles(self):
        nb = json.loads((ROOT / 'notebooks/OpenAI_Labeling_Colab.ipynb').read_text(encoding='utf-8'))
        for i, cell in enumerate(nb['cells']):
            if cell['cell_type'] == 'code':
                compile(''.join(cell['source']), f'cell_{i}', 'exec')
                self.assertEqual(cell['outputs'], [])

    def test_notebook_preserves_turkish_and_explains_stale_helper(self):
        import ast
        from types import SimpleNamespace
        nb = json.loads((ROOT / 'notebooks/OpenAI_Labeling_Colab.ipynb').read_text(encoding='utf-8'))
        text = '\n'.join(''.join(c['source']) for c in nb['cells'])
        self.assertIn('600 ürün etiketleme', text)
        self.assertIn('Ücretsiz hazırlık', text)
        self.assertIn('Türler:', text)
        self.assertNotIn('?', text.replace('?pricing=batch', ''))
        source = ''.join(nb['cells'][1]['source'])
        tree = ast.parse(source)
        function = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'check_labeling_version')
        namespace = {}
        exec(compile(ast.Module(body=[function], type_ignores=[]), 'version_check', 'exec'), namespace)
        namespace['check_labeling_version'](batch)
        with self.assertRaisesRegex(RuntimeError, 'git push origin main'):
            namespace['check_labeling_version'](SimpleNamespace())

    def test_background_key_loading_and_blank_key_cannot_submit(self):
        from src.annotation import run_labeling
        env_path = self.folder / 'empty.env'
        env_path.write_text('OPENAI_API_KEY=\n', encoding='utf-8')
        run = self.folder / 'background'
        with patch.object(run_labeling.labeling, 'prepare', return_value={'requests':600,'estimated_usd':5.4}), patch.object(run_labeling.labeling, 'submit') as submit:
            with self.assertRaisesRegex(RuntimeError, 'empty'):
                run_labeling.execute(env_path, run=run)
            submit.assert_not_called()
        self.assertFalse((run / 'worker.lock').exists())

    def test_notebook_preserves_turkish_text_and_checks_helper_version(self):
        nb = json.loads((ROOT / 'notebooks/OpenAI_Labeling_Colab.ipynb').read_text(encoding='utf-8'))
        self.assertIn('600 ürün', ''.join(nb['cells'][0]['source']))
        self.assertIn('Ücretsiz hazırlık', ''.join(nb['cells'][3]['source']))
        self.assertIn('Türler:', ''.join(nb['cells'][2]['source']))
        self.assertIn('NOTEBOOK_API_VERSION', ''.join(nb['cells'][1]['source']))
        self.assertIn('git push origin main', ''.join(nb['cells'][1]['source']))
        for cell in nb['cells']:
            text = ''.join(cell['source']).replace('?pricing=batch', '')
            self.assertNotIn('?', text)
            self.assertNotIn('\ufffd', text)


if __name__ == '__main__':
    unittest.main()
