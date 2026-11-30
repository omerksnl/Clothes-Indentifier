import json
import shutil
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

from PIL import Image

from src.annotation.review import validate_value, write_csv, write_json
from src.annotation.schema import ROOT, read_csv, label_config
from src.dataset.reconcile_guide import (
    CURRENT, FIELDS, apply_review, digest, rebuild_combined, sync_label_studio_reviews,
)


class GuideReconciliationTests(unittest.TestCase):
    def test_waist_choices_allow_only_the_real_combination(self):
        validate_value('waist_closure', '["button_zip","drawstring"]')
        with self.assertRaises(ValueError):
            validate_value('waist_closure', '["pull_on","drawstring"]')
        import xml.etree.ElementTree as ET
        config=ET.fromstring(label_config())
        control=next(c for c in config.iter('Choices') if c.get('name')=='review_waist_closure')
        self.assertEqual(control.get('choice'),'multiple')

    def test_color_points_record_the_actual_pixel_and_origins_stay_separate(self):
        photos={r['photo_id']:r for r in read_csv(ROOT/'data/combined/photos.csv')}
        seen=set()
        for origin in ['human','ai']:
            rows=read_csv(ROOT/CURRENT/f'{origin}_labels.csv')
            ids={r['photo_id'] for r in rows}
            self.assertFalse(ids&seen);seen|=ids
            self.assertTrue(all(r['annotator']==origin for r in rows))
            for r in rows:
                self.assertTrue((ROOT/photos[r['photo_id']]['image_path']).is_file())
                if r['scope']!='region' or r['feature']!='color':continue
                xy=json.loads(r['coords'])['point']
                with Image.open(ROOT/photos[r['photo_id']]['image_path']) as im:
                    x=min(im.width-1,round(xy[0]*im.width/100));y=min(im.height-1,round(xy[1]*im.height/100))
                    self.assertEqual(list(im.convert('RGB').getpixel((x,y))),json.loads(r['label'])['rgb'])
        self.assertEqual(seen,set(photos))

    def fixture(self):
        temp=tempfile.TemporaryDirectory(dir=ROOT/'.cache');self.addCleanup(temp.cleanup);root=Path(temp.name)
        source=read_csv(ROOT/'data/raw/zara/scraped_products.csv')[0];photo=source['photo_id']
        target=root/source['image_path'];target.parent.mkdir(parents=True);shutil.copy2(ROOT/source['image_path'],target)
        write_csv(root/'data/raw/zara/scraped_products.csv',list(source),[source])
        (root/'docs').mkdir();shutil.copy2(ROOT/'docs/etiketleme_rehberi.png',root/'docs/etiketleme_rehberi.png')
        manifest=json.loads((ROOT/CURRENT/'manifest.json').read_text(encoding='utf-8'))
        for origin in ['human','ai']:
            path=root/CURRENT/f'{origin}_labels.csv'
            write_csv(path,FIELDS,[r for r in read_csv(ROOT/CURRENT/f'{origin}_labels.csv') if r['photo_id']==photo])
            manifest['files'][path.name]=digest(path)
        write_json(root/CURRENT/'manifest.json',manifest)
        return root,photo

    def test_rebuild_is_idempotent_and_does_not_require_legacy_handoffs(self):
        root,_=self.fixture();rebuild_combined(root)
        hashes={p.name:digest(p) for p in (root/'data/combined').glob('*')}
        rebuild_combined(root)
        self.assertEqual(hashes,{p.name:digest(p) for p in (root/'data/combined').glob('*')})

    def test_later_team_review_is_not_lost_by_rebuilding(self):
        root,photo=self.fixture();rebuild_combined(root)
        incoming=[{'photo_id':photo,'feature':'pattern','label':'striped','coords':'null','status':'verified'}]
        sync_label_studio_reviews(root,{photo:incoming});rebuild_combined(root)
        row=next(r for r in read_csv(root/'data/combined/labels.csv') if r['feature']=='pattern')
        self.assertEqual(row['label'],'striped');self.assertEqual(row['reviewer'],'label_studio_team_review')
        with self.assertRaisesRegex(ValueError,'Newer Label Studio'):
            apply_review(root)

    def test_guide_or_current_file_tampering_is_detected(self):
        root,_=self.fixture()
        with (root/CURRENT/'human_labels.csv').open('a',encoding='utf-8') as f:f.write('\n')
        with self.assertRaisesRegex(ValueError,'manifest'):
            rebuild_combined(root)


if __name__=='__main__':
    unittest.main()
