import json
import io
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

from src.scrapers.mango import (
    API, CATEGORIES, SITE, MangoScraper, catalogue_info, classify,
    gallery, photo_hints, product_info, product_row, deduplicate_photos,
)


def hydration(value):
    return '<script>self.__next_f.push(' + json.dumps([1, 'a:' + json.dumps(value) + '\n']) + ')</script>'


class MangoTests(unittest.TestCase):
    def test_catalogue_all_pages_and_cross_category_deduplication(self):
        with tempfile.TemporaryDirectory() as directory:
            scraper = MangoScraper(Path(directory), delay=0)
            calls = []

            def fetch(url):
                calls.append(url)
                if url.startswith(SITE):
                    return hydration({'catalogId': 'real.catalog', 'pagination': {
                        'totalItems': 2, 'totalPages': 2, 'currentPage': 1}})
                return json.dumps({'totalItems': 2, 'items': [{
                    'productId': '12345678', 'colorId': '01' if 'page=1' in url else '02'}]})

            scraper.fetch = fetch
            with patch('src.scrapers.mango.CATEGORIES', CATEGORIES[:2]):
                candidates, reports = scraper.collect()
            self.assertEqual(len(candidates), 1)
            self.assertEqual(len(candidates['12345678']['categories']), 2)
            self.assertEqual(len(reports[0]['pages']), 2)
            self.assertEqual(sum(url.startswith(API) for url in calls), 4)

    def test_missing_pagination_is_not_silent_partial_success(self):
        with self.assertRaises(ValueError):
            catalogue_info('<a href="/product">One visible card</a>')

    def test_detailed_product_beats_larger_recommendation_copy(self):
        detailed = {'reference': '123', 'colors': [{'description': {'long': 'Main fabric'},
                                                 'looks': {'00': {'media': []}}}]}
        recommendation = {'reference': '123', 'padding': 'x' * 1000, 'colors': [{'id': 'TG'}]}
        self.assertEqual(product_info(hydration([recommendation, detailed]), '123'), detailed)

    def test_garment_class_uses_name_not_jogger_category(self):
        for name, expected in [('Satin jogger trousers', 'trousers'),
                               ('Cotton sweatpants', 'sweatpants'),
                               ('Long-sleeved T-shirt', 'tshirt'),
                               ('Cotton shirt', 'shirt'), ('Knitted sweater', 'sweater'),
                               ('Hooded sweatshirt', 'sweatshirt'),
                               ('Knitted cardigan', None), ('Cotton blouse', None),
                               ('Three-pack T-shirt pack', None)]:
            self.assertEqual(classify({'nameEn': name}), expected, name)
        self.assertEqual(classify({'name': 'Gizli düğmeli dökümlü gömlek',
                                   'nameEn': 'Flowy blouse with concealed buttons'}), 'shirt')
        self.assertEqual(classify({'name': 'Gömlek yaka triko kazak',
                                   'nameEn': 'Shirt collar sweater'}), 'sweater')
        self.assertIsNone(classify({'name': 'Dantelli bluz', 'nameEn': 'Lace shirt'}))

    def test_no_view_or_presentation_inferred_from_image_position(self):
        self.assertEqual(photo_hints('Genel plan'), ('unknown', 'unknown'))
        self.assertEqual(photo_hints('Ürünün arkası - Model üzerinde'), ('back', 'model'))
        self.assertEqual(photo_hints('Modelsiz ürün'), ('unknown', 'product_only'))

    def test_selected_color_attributes_and_gallery_remain_separate(self):
        color = {'id': '32', 'label': 'Kahverengi',
                 'description': {'bullets': ['Kayık yaka', 'Uzun kollu']},
                 'compositions': ['Kompozisyon: 65% polyester, 32% viskoz, 3% elastan'],
                 'looks': {'00': {'media': [
                     {'format': 'IMAGE', 'src': 'https://media.mango.com/a', 'alt': 'Genel plan'},
                     {'format': 'IMAGE', 'src': 'https://media.mango.com/b', 'alt': 'Kumaş detayı'},
                     {'format': 'VIDEO', 'src': 'https://media.mango.com/c'}]}}}
        product = {'reference': '12345678', 'nameEn': 'Long-sleeved T-shirt',
                   'url': '/tr/tr/p/kadin/12345678', 'colors': [color]}
        parsed = product_info(hydration({'product': product}), '12345678')
        row = product_row(parsed, color, 'tshirt')
        self.assertEqual(row['scraped_neckline'], 'boat')
        self.assertEqual(row['scraped_sleeve'], 'long')
        self.assertEqual(sum(x['percent'] for x in json.loads(row['material_composition'])), 100)
        self.assertEqual(len(gallery(color)), 1)
        self.assertNotIn('photo_id', row)

    def test_decorative_detail_in_name_does_not_hide_whole_garment(self):
        color = {'looks': {'00': {'media': [
            {'format': 'IMAGE', 'src': 'a', 'type': '002', 'alt': 'Taş detaylı tişört - Genel plan'},
            {'format': 'IMAGE', 'src': 'b', 'type': '900', 'alt': 'Taş detaylı tişört - Modelsiz ürün'},
            {'format': 'IMAGE', 'src': 'c', 'type': '004', 'alt': 'Taş detaylı tişört - Ürün detayı 1'}]}}}
        self.assertEqual([m['src'] for m in gallery(color)], ['b', 'a'])

    def test_download_preserves_aspect_ratio_and_reuses_existing_file(self):
        content = io.BytesIO()
        Image.new('RGB', (800, 1200), 'red').save(content, format='PNG')
        response = SimpleNamespace(content=content.getvalue(), raise_for_status=lambda: None)
        with tempfile.TemporaryDirectory() as directory:
            scraper = MangoScraper(Path(directory), delay=0)
            row = dict(photo_id='mango_example', image_url='https://media.mango.com/example')
            with patch.object(scraper.session, 'get', return_value=response) as get:
                scraper.download(row)
                first_hash = row['sha256']
                scraper.download(row)
            self.assertEqual(get.call_count, 1)
            self.assertEqual(row['download_status'], 'downloaded')
            self.assertEqual((row['width'], row['height']), (341, 512))
            self.assertEqual(row['sha256'], first_hash)
            with Image.open(Path(directory) / row['image_path']) as image:
                self.assertEqual(image.format, 'JPEG')
                self.assertEqual(image.mode, 'RGB')

    def test_identical_bytes_are_deduplicated_only_inside_same_product(self):
        rows = [dict(photo_id='a', product_id='one', sha256='hash', download_status='downloaded'),
                dict(photo_id='b', product_id='one', sha256='hash', download_status='downloaded'),
                dict(photo_id='c', product_id='two', sha256='hash', download_status='downloaded')]
        kept, aliases = deduplicate_photos(rows)
        self.assertEqual([r['photo_id'] for r in kept], ['a', 'c'])
        self.assertEqual(aliases[0]['duplicate_of'], 'a')


if __name__ == '__main__':
    unittest.main()
