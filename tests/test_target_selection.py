import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from PIL import Image

from app.inference import PipelineV2Predictor
from app.targeting import add_corner, manual_box
from src.training import pipeline_v2


class TargetSelectionTests(unittest.TestCase):
    def predictor(self):
        predictor = object.__new__(PipelineV2Predictor)
        predictor.padding, predictor.margin = .15, .15
        probabilities = {k: float(k == 'trousers') for k in pipeline_v2.FAMILIES}
        predictor.router = SimpleNamespace(predict_pil=Mock(return_value={
            'garment_type_tr': 'Pantolon', 'garment_probabilities': probabilities}))
        predictor.attribute_model = SimpleNamespace(predict_pil=Mock(return_value={
            'garment_type_code': 'sweater'}))
        return predictor

    def test_manual_selection_bypasses_router_and_keeps_model_prediction(self):
        p = self.predictor()
        p._detect_query = Mock(side_effect=AssertionError('Detector must not run'))
        image = Image.new('RGB', (200, 300), 'navy')
        result = p.predict_pil(image, target_box=[[150, 190], [20, 40]])
        self.assertEqual(result['input_image'].size, (130, 150))
        self.assertEqual(result['routing']['box'], [20, 40, 150, 190])
        self.assertEqual(result['routing']['evaluation_protocol'], 'user_assisted')
        self.assertEqual(result['garment_type_code'], 'sweater')
        p.router.predict_pil.assert_not_called()

    def test_requested_type_controls_query_without_forcing_prediction(self):
        p = self.predictor()
        upper = {k: float(k == 'shirt') for k in pipeline_v2.FAMILIES}
        p.router.predict_pil.side_effect = [p.router.predict_pil.return_value,
            {'garment_probabilities': upper}]
        p._detect_query = Mock(return_value=[dict(box=[30, 20, 170, 140], score=.9,
                                                label='shirt', query_kind='shirt')])
        result = p.predict_pil(Image.new('RGB', (200, 300)), target_kind='shirt')
        self.assertEqual(p._detect_query.call_args.args[1], 'shirt')
        self.assertEqual(result['routing']['status'], 'cropped')
        self.assertEqual(result['garment_type_code'], 'sweater')

    def test_invalid_boxes_and_conflicting_guidance_fail_before_inference(self):
        for points in ([], [[1, 2]], [[0, 0], [2, 3]], [[-1, 0], [100, 100]],
                       [[0, 0], [float('nan'), 100]]):
            with self.subTest(points=points), self.assertRaises(ValueError):
                manual_box(points, (200, 300))
        p = self.predictor()
        with self.assertRaises(ValueError):
            p.predict_pil(Image.new('RGB', (200, 300)), target_kind='shirt',
                          target_box=[[0, 0], [100, 100]])
        p.router.predict_pil.assert_not_called()

    def test_third_click_starts_a_new_box(self):
        self.assertEqual(add_corner([[0, 0], [100, 100]], [20, 30]), [[20, 30]])


if __name__ == '__main__':
    unittest.main()
