import tempfile
import unittest
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from src.scrapers.image_preprocessing import prepare_image


class ImagePreprocessingTests(unittest.TestCase):
    def setUp(self):
        (Path.cwd()/'.cache').mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=Path.cwd()/'.cache')
        self.addCleanup(self.temp.cleanup)

    def test_preserves_aspect_ratio_and_is_idempotent(self):
        for size, expected in [((1920,2880),(341,512)),((2880,1920),(512,341))]:
            p=Path(self.temp.name)/f'{size[0]}.jpg'
            Image.new('RGB',size,'blue').save(p)
            self.assertTrue(prepare_image(p))
            with Image.open(p) as im:
                self.assertEqual(im.size,expected)
                self.assertEqual(im.mode,'RGB')
            content=p.read_bytes()
            self.assertFalse(prepare_image(p))
            self.assertEqual(p.read_bytes(),content)

    def test_does_not_upscale(self):
        p=Path(self.temp.name)/'small.jpg'
        Image.new('RGB',(100,150),'red').save(p)
        content=p.read_bytes()
        self.assertFalse(prepare_image(p))
        self.assertEqual(p.read_bytes(),content)

    def test_bad_input_is_left_untouched(self):
        p=Path(self.temp.name)/'bad.jpg'
        p.write_bytes(b'not an image')
        with self.assertRaises(UnidentifiedImageError):
            prepare_image(p)
        self.assertEqual(p.read_bytes(),b'not an image')

    def test_transparency_has_white_background(self):
        p=Path(self.temp.name)/'transparent.jpg'
        Image.new('RGBA',(800,1200),(255,0,0,0)).save(p,format='PNG')
        prepare_image(p)
        with Image.open(p) as im:
            self.assertEqual(im.mode,'RGB')
            self.assertTrue(all(v>=250 for v in im.getpixel((0,0))))
