import hashlib
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw, PngImagePlugin
from src.training.experiment_data import group_records


class ProductGroupTests(unittest.TestCase):
    def test_same_silhouette_is_not_a_duplicate_but_identical_pixels_are(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            records = []
            for name, color in [('red', (110, 25, 25)), ('blue', (25, 25, 110)), ('red_copy', (110, 25, 25))]:
                image = Image.new('RGB', (128, 160), 'white')
                draw = ImageDraw.Draw(image)
                draw.rectangle((28, 20, 100, 58), fill=color)
                draw.rectangle((28, 58, 57, 145), fill=color)
                draw.rectangle((71, 58, 100, 145), fill=color)
                metadata = PngImagePlugin.PngInfo(); metadata.add_text('name', name)
                path = root / (name + '.png'); image.save(path, pnginfo=metadata)
                records.append(dict(photo_id=name, product_id=name, source='shop', image_path=path.name,
                                    sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
            grouped = {r['photo_id']: r for r in group_records(records, root)}
            self.assertNotEqual(grouped['red']['group'], grouped['blue']['group'])
            self.assertEqual(grouped['red']['group'], grouped['red_copy']['group'])
            self.assertNotEqual(grouped['red']['identity_group'], grouped['red_copy']['identity_group'])

