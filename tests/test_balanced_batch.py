"""Acceptance checks for the actual portable annotation round, without services."""
import copy
import hashlib
import io
import json
import tempfile
import unittest
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree

from PIL import Image
from src.annotation.balanced_batch import BATCH, KINDS, SESSION_CLASS, build, reserved, package
from src.annotation.schema import ROOT, label_config, read_csv
from src.annotation.review import export_bundle, write_csv


class BalancedBatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        existing = ROOT / 'data/etiketlenecek' / BATCH
        if not existing.exists():
            existing = ROOT / 'data/etiketli' / BATCH
        if (existing / 'manifest.json').exists():
            cls.folder = existing
            cls.tasks = json.loads((existing / 'tasks.json').read_text(encoding='utf-8'))
            cls.manifest = json.loads((existing / 'manifest.json').read_text(encoding='utf-8'))
            package(ROOT, existing)
            return
        temporary = tempfile.TemporaryDirectory(dir=ROOT / '.cache')
        cls.addClassCleanup(temporary.cleanup)
        cls.folder = Path(temporary.name)
        build(ROOT, cls.folder)
        cls.tasks = json.loads((cls.folder / 'tasks.json').read_text(encoding='utf-8'))
        cls.manifest = json.loads((cls.folder / 'manifest.json').read_text(encoding='utf-8'))

    def test_round_class_quotas_and_gender_balance_without_duplicates(self):
        tasks = self.tasks
        if self.manifest.get('round') == '20261207':
            self.assertEqual(Counter(t['data']['source_snapshot']['scraped_type'] for t in tasks),
                             {k: 120 for k in KINDS if k != 'sweatpants'})
            self.assertEqual(Counter(t['data']['gender'] for t in tasks), {'women': 300, 'men': 300})
        else:
            self.assertEqual(Counter(t['data']['source_snapshot']['scraped_type'] for t in tasks), {k: 100 for k in KINDS})
            self.assertEqual(Counter((t['data']['source_snapshot']['scraped_type'], t['data']['gender']) for t in tasks),
                             {(k, g): 50 for k in KINDS for g in ('women', 'men')})
        self.assertEqual(len({(t['data']['source'], t['data']['product_id']) for t in tasks}), 600)
        self.assertEqual(len({t['data']['photo_id'] for t in tasks}), 600)
        self.assertTrue(all(t['data']['source'] in ('mango', 'lcw') for t in tasks))

    def test_named_selections_do_not_reuse_previous_products_or_images(self):
        seen_products, seen_hashes = set(), set()
        for status, person in [('etiketli', 'omer'), ('etiketli', 'bora'), ('etiketli', 'emir')]:
            path = ROOT / 'data' / status / person / 'selection.csv'
            if not path.exists():
                path = ROOT / 'data/etiketli' / person / 'selection.csv'
            self.assertTrue(path.exists(), str(path))
            rows = read_csv(path)
            products = {(r['source'], r['product_id']) for r in rows}
            hashes = {r['sha256'] for r in rows}
            manifest = json.loads((ROOT / 'data/etiketli' / person / 'manifest.json').read_text(encoding='utf-8'))
            current = manifest.get('current_round') == '20261207'
            self.assertEqual(len(products), 1800 if current else 1200)
            self.assertEqual(len(hashes), 1800 if current else 1200)
            self.assertEqual(Counter(r['garment_type'] for r in rows),
                             {k: (200 if k == 'sweatpants' else 320) if current else 200 for k in KINDS})
            self.assertFalse(seen_products & products)
            self.assertFalse(seen_hashes & hashes)
            seen_products.update(products)
            seen_hashes.update(hashes)

    def test_shared_selection_reserves_all_existing_products(self):
        with tempfile.TemporaryDirectory(dir=ROOT / '.cache') as temp:
            root = Path(temp)
            row = dict(source='lcw', product_id='shared_only', sha256='shared_hash')
            write_csv(root / 'data/etiketli/selection.csv', list(row), [row])
            products, hashes = reserved(root)
            self.assertIn(('lcw', 'shared_only'), products)
            self.assertIn('shared_hash', hashes)

    def test_portable_archive_contains_every_decodable_photo_and_unchanged_form(self):
        self.assertEqual(hashlib.sha256((self.folder / 'tasks.json').read_bytes()).hexdigest(), self.manifest['task_sha256'])
        hashes = set()
        with zipfile.ZipFile(self.folder / (self.manifest['batch_id'] + '.zip')) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(z.read('label_config.xml').decode('utf-8').replace('\r\n', '\n'), label_config())
            ElementTree.fromstring(z.read('label_config.xml'))
            for task in self.tasks:
                data = task['data']
                relative = data['source_snapshot']['image_path']
                self.assertEqual(data['image'], '/data/local-files/?d=' + relative)
                image_bytes = z.read(relative)
                self.assertEqual(image_bytes, (ROOT / relative).read_bytes())
                with Image.open(io.BytesIO(image_bytes)) as image:
                    image.load()
                    self.assertEqual(image.mode, 'RGB')
                    self.assertLessEqual(max(image.size), 512)
                hashes.add(hashlib.sha256(image_bytes).hexdigest())
            self.assertEqual(len(hashes), 600)
            self.assertEqual(sum(name.endswith('.jpg') for name in z.namelist()), 600)

    def test_all_600_submitted_tasks_export_with_the_existing_converter(self):
        exported = copy.deepcopy(self.tasks)
        for task in exported:
            data = task['data']
            result = copy.deepcopy(task['predictions'][0]['result'])
            for feature, value in [('source_colors', data['seed_source_colors']), ('material_composition', data['seed_material_composition'])]:
                result.append(dict(from_name='review_' + feature, type='textarea', value={'text': [value]}))
            for feature, value in [('status', 'needs_review'), ('color_state', 'unknown')]:
                result.append(dict(from_name='review_' + feature, type='choices', value={'choices': [value]}))
            task['annotations'] = [dict(id=1, result=result)]
        with tempfile.TemporaryDirectory(dir=ROOT / '.cache') as temp:
            summary = export_bundle(exported, self.tasks, Path(temp), ROOT, BATCH)
            self.assertEqual(summary['reviewed_photos'], 600)
            self.assertEqual(summary['source_corrections'], 0)

    def test_notebook_compiles_and_registers_selected_brand_storage_without_sync(self):
        notebook = json.loads((self.folder / 'Label_Studio_600_Colab.ipynb').read_text(encoding='utf-8'))
        for i, cell in enumerate(notebook['cells']):
            if cell['cell_type'] == 'code':
                compile(''.join(cell['source']), f'cell_{i}', 'exec')
                self.assertEqual(cell['outputs'], [])
        calls = []
        class BaseSession:
            def _start(self, password, public_url=None): return 42
            def request(self, method, path, **kwargs):
                calls.append((method, path, kwargs))
                return [] if method == 'GET' else {}
            def backup(self): pass
        namespace = dict(BaseSession=BaseSession, BATCH_CONFIG=label_config())
        exec(SESSION_CLASS, namespace)
        session = namespace['Session']()
        session.root = ROOT
        session.tasks = self.tasks
        self.assertEqual(session._start('temporary'), 42)
        registered = [kwargs['json'] for method, path, kwargs in calls if method == 'POST']
        self.assertEqual({Path(r['path']).name for r in registered}, {'mango', 'lcw'})
        self.assertTrue(all(not r['recursive_scan'] for r in registered))
        self.assertFalse(any('/sync' in path or '/import' in path for _, path, _ in calls))


if __name__ == '__main__':
    unittest.main()
