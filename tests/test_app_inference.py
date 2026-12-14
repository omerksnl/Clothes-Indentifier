import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import torch
from PIL import Image

from app import demo
from app.inference import (
    AttributePredictor,
    ModelManager,
    PipelineV2Predictor,
    file_sha256,
    load_rgb_image,
    preprocess_pil,
    validate_run_dir,
)
from src.training.experiment_data import CATEGORIES, FEATURES, MULTILABEL
from src.training.experiment_models import AttributeModel, IMAGE_SIZE, ImageDataset


def _write_synthetic_run(run_dir: Path, method: str = 'finetune', pipeline_meta=None):
    run_dir.mkdir(parents=True, exist_ok=True)
    frozen = method == 'frozen'
    model = AttributeModel(encoder=not frozen, pretrained=False)
    config = {
        'method': method,
        'image_size': IMAGE_SIZE,
        'classes': CATEGORIES,
        'multilabel': MULTILABEL,
    }
    if pipeline_meta is not None:
        config['pipeline'] = pipeline_meta
    (run_dir / 'run.json').write_text(json.dumps(config), encoding='utf-8')
    torch.save({'model': model.state_dict(), 'epoch': 4}, run_dir / 'best.pt')
    return run_dir


class AppInferenceTests(unittest.TestCase):
    def test_preprocessing_matches_training_image_dataset_exactly(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            im_path = root / 'sample.jpg'
            Image.new('RGB', (160, 240), (35, 110, 190)).save(im_path, quality=95)
            ds = ImageDataset([{'image_path': 'sample.jpg', 'sha256': 'x'}], root, augment=False)
            train_tensor, _ = ds[0]
            app_tensor = preprocess_pil(load_rgb_image(im_path))
            self.assertEqual(tuple(app_tensor.shape), (3, IMAGE_SIZE, IMAGE_SIZE))
            self.assertTrue(torch.equal(train_tensor, app_tensor))

    def test_missing_and_incompatible_checkpoints_raise_clear_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            empty = Path(tmp) / 'empty'
            empty.mkdir()
            with self.assertRaises(FileNotFoundError):
                validate_run_dir(empty, expected_mode='full')

            bad_cls = _write_synthetic_run(Path(tmp) / 'bad_classes')
            cfg = json.loads((bad_cls / 'run.json').read_text(encoding='utf-8'))
            cfg['classes']['garment_type'] = ['only_one']
            (bad_cls / 'run.json').write_text(json.dumps(cfg), encoding='utf-8')
            with self.assertRaises(ValueError):
                validate_run_dir(bad_cls, expected_mode='full')

            bad_weights = _write_synthetic_run(Path(tmp) / 'bad_weights')
            torch.save({'model': {'unexpected.weight': torch.zeros(2, 2)}}, bad_weights / 'best.pt')
            with self.assertRaises(ValueError):
                AttributePredictor(bad_weights, device='cpu', expected_mode='full')

        pilot_dir = Path(__file__).resolve().parents[1] / 'models' / 'efficientnetv2s_pilot_v1'
        if pilot_dir.is_dir():
            with self.assertRaises(ValueError):
                validate_run_dir(pilot_dir, expected_mode='full')

    def test_full_and_crop_checkpoints_cannot_be_mixed(self):
        with tempfile.TemporaryDirectory() as tmp:
            full_dir = _write_synthetic_run(Path(tmp) / 'full')
            crop_dir = _write_synthetic_run(Path(tmp) / 'crop', pipeline_meta={'version': 2})
            v3_b_dir = _write_synthetic_run(Path(tmp) / 'v3_b', pipeline_meta={'version': 3, 'v3_policy': 'v2'})
            v3_c_dir = _write_synthetic_run(Path(tmp) / 'v3_c', pipeline_meta={'version': 3, 'v3_policy': 'upper_only'})
            v3_d_dir = _write_synthetic_run(Path(tmp) / 'v3_d', pipeline_meta={'version': 3, 'v3_policy': 'full_image'})
            with self.assertRaises(ValueError):
                validate_run_dir(crop_dir, expected_mode='full')
            with self.assertRaises(ValueError):
                validate_run_dir(v3_b_dir, expected_mode='full')
            with self.assertRaises(ValueError):
                validate_run_dir(full_dir, expected_mode='crop_v2')
            with self.assertRaises(ValueError):
                validate_run_dir(v3_c_dir, expected_mode='crop_v2')
            with self.assertRaises(ValueError):
                validate_run_dir(v3_d_dir, expected_mode='crop_v2')
            # V3 B (v2 crop policy) is accepted in crop_v2 slot
            run, _, cfg = validate_run_dir(v3_b_dir, expected_mode='crop_v2')
            self.assertEqual(cfg['pipeline']['v3_policy'], 'v2')

    def test_finetune_cpu_caching_reload_and_demo_formatting(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_dir = _write_synthetic_run(root / 'finetune_8k', method='finetune')
            im_path = root / 'photo.png'
            Image.new('RGB', (120, 180), (90, 120, 150)).save(im_path)

            manager = ModelManager(full_run_dir=run_dir, device='cpu')
            p1 = manager.get_full_predictor()
            p2 = manager.get_full_predictor()
            self.assertIs(p1, p2)

            res = manager.predict(im_path, mode='full')
            self.assertEqual(res['device'], 'cpu')
            self.assertEqual(res['input_used'], 'Tam görüntü')
            self.assertIn(res['garment_type_code'], CATEGORIES['garment_type'])
            attr_names = {a['feature'] for a in res['attributes']}
            self.assertEqual(attr_names, set(FEATURES) - {'garment_type'})
            self.assertNotIn('fit', attr_names)
            self.assertNotIn('presentation', attr_names)
            self.assertNotIn('material_composition', attr_names)
            self.assertLessEqual(len(res['colors']), 3)

            # Touching checkpoint mtime forces eviction and reload.
            ckpt = run_dir / 'best.pt'
            st = ckpt.stat()
            os.utime(ckpt, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000))
            p3 = manager.get_full_predictor()
            self.assertIsNot(p1, p3)

            # Presentation & FastAPI endpoint checks
            from fastapi.testclient import TestClient
            from app.presentation import color_name, filter_attributes, format_colors

            self.assertEqual(color_name([173, 158, 144]), 'Bej')
            self.assertEqual(color_name([80, 88, 96]), 'Koyu gri')
            self.assertEqual(color_name([64, 24, 40]), 'Bordo')
            self.assertEqual(color_name([100, 120, 145]), 'Mavi')
            self.assertEqual(color_name([80, 96, 118]), 'Mavi')
            self.assertEqual(color_name([145, 162, 180]), 'Açık mavi')
            formatted = format_colors([
                {'rank': 1, 'rgb': [18, 18, 20], 'hex': '#121214'},
                {'rank': 3, 'rgb': [173, 158, 144], 'hex': '#AD9E90'},
            ])
            self.assertEqual([c['rank'] for c in formatted], [1, 2])
            self.assertEqual(formatted[1]['name'], 'Bej')
            visible_attrs = filter_attributes([
                {'feature': 'hood', 'title_tr': 'Kapüşon', 'status': 'applicable', 'value_codes': ['absent'], 'value_tr': 'Yok'},
                {'feature': 'pleats', 'title_tr': 'Pile', 'status': 'not_applicable', 'value_codes': [], 'value_tr': '—'},
                {'feature': 'decoration', 'title_tr': 'Süsleme', 'status': 'applicable', 'value_codes': [], 'value_tr': 'Belirlenemedi (eşik altı)'},
            ])
            self.assertEqual(len(visible_attrs), 1)
            self.assertEqual(visible_attrs[0]['value_tr'], 'Yok')

            client = TestClient(demo.create_app(manager))
            self.assertEqual(client.get('/api/health').status_code, 200)
            with open(im_path, 'rb') as fh:
                det = client.post('/api/detect', files={'file': ('photo.png', fh, 'image/png')})
            self.assertEqual(det.status_code, 200)
            det_body = det.json()
            self.assertTrue(det_body['ticket'])
            ana = client.post('/api/analyze', json={'ticket': det_body['ticket'], 'box': [0, 0, 120, 180]})
            self.assertEqual(ana.status_code, 200)
            ana_body = ana.json()
            self.assertIn(ana_body['garment_type_code'], CATEGORIES['garment_type'])
            self.assertEqual(client.post(f"/api/session/{det_body['ticket']}/cancel").status_code, 200)
            self.assertEqual(client.get(f"/api/session/{det_body['ticket']}/source").status_code, 404)

            # GPU path check when CUDA is available
            if torch.cuda.is_available():
                gpu_mgr = ModelManager(full_run_dir=run_dir, device='cuda')
                gpu_res = gpu_mgr.predict(im_path, mode='full')
                self.assertEqual(gpu_res['device'], 'cuda')

    def test_frozen_model_loads_encoder_and_predicts_on_cpu(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_dir = _write_synthetic_run(root / 'frozen_8k', method='frozen')
            im_path = root / 'photo.png'
            Image.new('RGB', (100, 100), (20, 30, 40)).save(im_path)

            class DummyEncoder(torch.nn.Module):
                def __init__(self):
                    super().__init__()
                    self.fc = torch.nn.Linear(2048, 10)

                def forward(self, x):
                    return torch.zeros((x.shape[0], 2048), device=x.device)

            with patch('torchvision.models.resnet50', return_value=DummyEncoder()):
                predictor = AttributePredictor(run_dir, device='cpu', expected_mode='full')
            res = predictor.predict_pil(load_rgb_image(im_path))
            self.assertEqual(res['model_info']['method'], 'frozen')
            self.assertIn(res['garment_type_code'], CATEGORIES['garment_type'])

    def test_corrupt_and_unsupported_files_raise_clear_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad_ext = root / 'file.txt'
            bad_ext.write_text('hello', encoding='utf-8')
            with self.assertRaises(ValueError):
                load_rgb_image(bad_ext)

            corrupt = root / 'broken.jpg'
            corrupt.write_bytes(b'not a real jpeg')
            with self.assertRaises(ValueError):
                load_rgb_image(corrupt)

    def test_pipeline_v2_predictor_cropped_and_fallback_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source_dir = _write_synthetic_run(root / 'source_8k', method='finetune')
            sha = file_sha256(source_dir / 'best.pt')
            crop_dir = _write_synthetic_run(
                root / 'v3_b_crop',
                method='finetune',
                pipeline_meta={'version': 3, 'v3_policy': 'v2', 'checkpoint_sha256': sha,
                               'parameters': {'padding': 0.15, 'margin': 0.15}},
            )
            im = Image.new('RGB', (200, 200), (100, 100, 100))
            mgr = ModelManager(source_run_dir=source_dir, crop_run_dir=crop_dir, device='cpu')
            v2 = mgr.get_v2_predictor()
            self.assertIs(v2, mgr.get_v2_predictor())

            # Force confident shirt probabilities and one matching detection -> cropped
            shirt_probs = {k: (0.9 if k == 'shirt' else 0.02) for k in CATEGORIES['garment_type']}
            with patch.object(v2.router, 'predict_pil', return_value={
                'garment_probabilities': shirt_probs, 'garment_type_tr': 'Gömlek'
            }), patch.object(v2, '_detect_query', return_value=[
                {'box': [30.0, 20.0, 170.0, 140.0], 'score': 0.85, 'label': 'shirt', 'query_kind': 'shirt'}
            ]):
                res = v2.predict_pil(im)
            self.assertEqual(res['routing']['status'], 'cropped')
            self.assertIn('Kırpılmış', res['input_used'])
            self.assertNotEqual(res['input_image'].size, im.size)

            # Force no detection -> fallback to full image
            with patch.object(v2.router, 'predict_pil', return_value={
                'garment_probabilities': shirt_probs, 'garment_type_tr': 'Gömlek'
            }), patch.object(v2, '_detect_query', return_value=[]):
                res_fb = v2.predict_pil(im)
            self.assertEqual(res_fb['routing']['status'], 'fallback')
            self.assertEqual(res_fb['input_image'].size, im.size)


if __name__ == '__main__':
    unittest.main()
