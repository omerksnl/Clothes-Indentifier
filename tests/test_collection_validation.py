import hashlib
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from src.scrapers.mango import PRODUCT_COLUMNS, PHOTO_COLUMNS, atomic_csv, atomic_json
from src.scrapers.validate_collection import validate_collection


class CollectionValidationTests(unittest.TestCase):
    def test_valid_image_and_tables_pass_but_changed_image_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            folder=root/'data/raw/lcw'
            path=root/'data/raw/images/lcw/example.jpg'
            path.parent.mkdir(parents=True)
            Image.new('RGB',(160,240),'red').save(path,format='JPEG')
            product=dict.fromkeys(PRODUCT_COLUMNS,'unknown')
            product.update(product_id='lcw_example',source='lcw',scraped_type='shirt')
            photo=dict.fromkeys(PHOTO_COLUMNS,'unknown')
            photo.update(photo_id='example',source='lcw',product_id='lcw_example',
                         image_path=path.relative_to(root).as_posix(),width=160,height=240,
                         sha256=hashlib.sha256(path.read_bytes()).hexdigest(),download_status='downloaded')
            atomic_csv(folder/'scraped_products.csv',PRODUCT_COLUMNS,[product])
            atomic_csv(folder/'photos.csv',PHOTO_COLUMNS,[photo])
            atomic_json(folder/'source_metadata.json',{'lcw_example':{'detail_verified':True}})
            atomic_json(folder/'collection_report.json',{'categories':[{'coverage_complete':True}]})
            result=validate_collection(root,'lcw')
            self.assertTrue(result['passed'])
            self.assertEqual(result['verified_images'],1)
            Image.new('RGB',(160,240),'blue').save(path,format='JPEG')
            result=validate_collection(root,'lcw')
            self.assertFalse(result['passed'])
            self.assertIn('hash',result['issues'][0])


if __name__=='__main__':
    unittest.main()
