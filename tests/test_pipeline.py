import tempfile
import unittest
from pathlib import Path

from PIL import Image

from src.training.experiment_data import CATEGORIES


class PipelineTests(unittest.TestCase):
    def test_evaluation_requires_completed_checkpoint(self):
        from src.training.pipeline import require_completed
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            with self.assertRaises(ValueError):require_completed(folder)
            (folder/'best.pt').write_bytes(b'checkpoint')
            with self.assertRaises(ValueError):require_completed(folder)
            (folder/'training_summary.json').write_text('{}')
            require_completed(folder)

    def test_protocol_pins_test_content_separately_from_training(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from src.training.pipeline import protocol
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            (folder/'best.pt').write_bytes(b'checkpoint');(folder/'splits.json').write_text('{}')
            args=SimpleNamespace(source_output=folder,padding=.08,margin=.15)
            records={s:[dict(photo_id=s,sha256=s,targets={'value':1},verified=False,team_reviewed=True)]
                     for s in ('train','validation','test')}
            with patch('src.training.pipeline.importlib.metadata.version',return_value='synthetic'):
                old=protocol(args,records,folder,{'seed':423})
                records['test'][0]['targets']={'value':2}
                new=protocol(args,records,folder,{'seed':423})
            self.assertEqual(old['dataset_sha256'],new['dataset_sha256'])
            self.assertNotEqual(old['heldout_sha256'],new['heldout_sha256'])

    def probabilities(self, name):
        return {k: .9 if k == name else .02 for k in CATEGORIES['garment_type']}

    def test_routing_uses_predicted_type_and_preserves_uncertain_photos(self):
        from src.training.pipeline import select_box
        boxes = [dict(box=[5, 5, 95, 50], score=.8, label='shirt'),
                 dict(box=[5, 50, 95, 99], score=.9, label='trousers')]
        result = select_box(boxes, self.probabilities('shirt'), (100, 100))
        self.assertEqual(result['status'], 'cropped')
        self.assertEqual(result['raw_box'], [5, 5, 95, 50])
        self.assertEqual(select_box([], self.probabilities('shirt'), (100, 100))['status'], 'fallback')
        weak = {k: 1/6 for k in CATEGORIES['garment_type']}
        self.assertEqual(select_box(boxes, weak, (100, 100))['reason'], 'low_type_confidence')

    def test_ambiguous_targets_and_invalid_boxes_fall_back(self):
        from src.training.pipeline import select_box
        boxes = [dict(box=[0, 0, 45, 80], score=.8, label='shirt'),
                 dict(box=[55, 0, 100, 80], score=.79, label='shirt')]
        self.assertEqual(select_box(boxes, self.probabilities('shirt'), (100, 100))['reason'], 'ambiguous_target')
        self.assertEqual(select_box([dict(box=[50, 50, 20, 20], score=.9, label='shirt')],
                                    self.probabilities('shirt'), (100, 100))['status'], 'fallback')

    def test_crop_preserves_pixels_and_rejects_changed_source(self):
        from src.training.pipeline import materialize_crop
        import hashlib
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); image = root / 'original.png'
            Image.new('RGB', (100, 80), (10, 20, 30)).save(image)
            record = dict(photo_id='photo', image_path=str(image), sha256=hashlib.sha256(image.read_bytes()).hexdigest())
            entry = dict(image_sha256=record['sha256'], box=[10, 20, 50, 60], status='cropped')
            cropped = materialize_crop(record, entry, root/'cache')
            with Image.open(cropped['image_path']) as im:
                self.assertEqual(im.size, (40, 40)); self.assertEqual(im.getpixel((0, 0)), (10, 20, 30))
            with self.assertRaises(ValueError):
                materialize_crop(record, dict(entry, image_sha256='changed'), root/'cache')

    def test_cache_protocol_change_is_rejected_without_overwrite(self):
        from src.training.pipeline import open_cache, atomic_json
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'boxes.json'
            cache = open_cache(path, {'model': 'first'})
            atomic_json(path, cache); before = path.read_bytes()
            with self.assertRaises(ValueError):open_cache(path, {'model': 'second'})
            self.assertEqual(path.read_bytes(), before)
