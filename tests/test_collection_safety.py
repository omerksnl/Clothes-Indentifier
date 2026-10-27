import csv
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch,MagicMock

from src.scrapers.io_utils import atomic_csv
from src.scrapers.base_scraper import ProductRecord
from src.scrapers.zara_pilot import ZaraScraper, ZaraBrowser, ZaraAccessDenied
from src.scrapers.prefill_labels import LabelRow, save_prefilled_labels


class CollectionSafetyTests(unittest.TestCase):
    def setUp(self):
        (Path.cwd()/'.cache').mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=Path.cwd()/'.cache')
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)

    def test_failed_write_preserves_previous_csv(self):
        p=self.root/'data.csv'
        atomic_csv(p,['id'],[{'id':'original'}])
        original=p.read_bytes()
        with self.assertRaises(ValueError):
            atomic_csv(p,['id'],[{'id':'first'},{'unexpected':'bad row'}])
        self.assertEqual(p.read_bytes(),original)
        with patch('src.scrapers.io_utils.os.replace',side_effect=PermissionError('file locked')):
            with self.assertRaises(PermissionError):atomic_csv(p,['id'],[{'id':'replacement'}])
        self.assertEqual(p.read_bytes(),original)
        self.assertEqual(list(self.root.glob('*.tmp')),[])

    def test_auto_seeds_refresh_but_manual_edits_survive(self):
        p=self.root/'labels.csv'
        save_prefilled_labels([LabelRow('p','pattern','solid')],p)
        save_prefilled_labels([LabelRow('p','pattern','striped')],p)
        def read():
            with p.open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
        self.assertEqual(read()[0]['label'],'striped')
        save_prefilled_labels([LabelRow('p','pattern','unknown')],p)
        self.assertEqual(read()[0]['label'],'unknown')
        save_prefilled_labels([LabelRow('p','pattern','striped')],p)
        rows=read();rows[0]['label']='checked'
        atomic_csv(p,list(rows[0]),rows)
        save_prefilled_labels([LabelRow('p','pattern','patterned_other')],p)
        self.assertEqual(read()[0]['label'],'checked')

    def test_interrupted_run_saves_partial_csv_and_labels(self):
        with patch('src.scrapers.zara_pilot.PROJECT_ROOT',self.root), patch('src.scrapers.prefill_labels.PROJECT_ROOT',self.root), patch('src.scrapers.zara_pilot.ZaraBrowser'):
            s=ZaraScraper(garment_type='tshirt',prefill_labels=True)
            self.addCleanup(s.session.close)
            s.output_dir=self.root/'raw'
            s.parse_product_list=lambda category,url,**kw:[{'product_id':category}]
            def parse(stub):
                if stub['product_id'].startswith('men'):raise ZaraAccessDenied('blocked')
                return [ProductRecord('one','one','zara','url','image',scraped_type='tshirt')]
            s.parse_product=parse
            with self.assertRaises(ZaraAccessDenied):s.run(max_products=2,download_images=False)
            self.assertTrue((self.root/'raw/zara/scraped_products.csv').exists())
            with (self.root/'data/annotations/labels.csv').open(encoding='utf-8',newline='') as f:
                self.assertEqual(len(list(csv.DictReader(f))),14)

    def test_increased_limit_reuses_previous_successes(self):
        with patch('src.scrapers.zara_pilot.PROJECT_ROOT',self.root), patch('src.scrapers.zara_pilot.ZaraBrowser'):
            s=ZaraScraper();self.addCleanup(s.session.close);s.output_dir=self.root/'raw'
            s.parse_product_list=lambda category,url,**kw:[{'product_id':category+str(i),'category':category} for i in range(55)]
            calls=[]
            def parse(stub):
                calls.append(stub['product_id'])
                return [ProductRecord(stub['product_id'],stub['product_id'],'zara','url','image',scraped_type='trousers')]
            s.parse_product=parse
            self.assertEqual(len(s.run(max_products=2,download_images=False)),2)
            calls.clear()
            self.assertEqual(len(s.run(max_products=100,download_images=False)),100)
            self.assertEqual(len(calls),98)

    def test_listing_scrolls_until_target(self):
        browser=ZaraBrowser.__new__(ZaraBrowser)
        browser.page=MagicMock();browser.blocked=False;browser.listing_target=('women_tshirt',2)
        browser.page.goto.return_value.status=200
        browser.page.title.return_value='T-shirts'
        browser.page.content.return_value='<html></html>'
        browser.page.locator.return_value.filter.return_value.count.return_value=1
        browser.page.evaluate.return_value=True
        with patch('src.scrapers.zara_pilot.PROJECT_ROOT',self.root),patch.object(ZaraScraper,'listing_stubs',side_effect=[[1],[1,2]]):
            browser.fetch('https://www.zara.com/tr/tr/kadin-tishertler-l1362.html')
        self.assertEqual(browser.page.mouse.wheel.call_count,10)

    def test_listing_stops_at_exhausted_catalog(self):
        browser=ZaraBrowser.__new__(ZaraBrowser)
        browser.page=MagicMock();browser.blocked=False;browser.listing_target=('women_tshirt',1000)
        browser.page.goto.return_value.status=200
        browser.page.title.return_value='T-shirts'
        browser.page.content.return_value='<html></html>'
        browser.page.locator.return_value.filter.return_value.count.return_value=1
        browser.page.evaluate.return_value=True
        with patch('src.scrapers.zara_pilot.PROJECT_ROOT',self.root),patch.object(ZaraScraper,'listing_stubs',return_value=[]):
            browser.fetch('https://www.zara.com/tr/tr/kadin-tishertler-l1362.html')
        self.assertEqual(browser.page.mouse.wheel.call_count,20)

    def test_other_category_product_is_not_fetched_twice(self):
        with patch('src.scrapers.zara_pilot.PROJECT_ROOT',self.root),patch('src.scrapers.zara_pilot.ZaraBrowser'):
            s=ZaraScraper(garment_type='sweatpants');self.addCleanup(s.session.close)
            s.output_dir=self.root/'raw'
            atomic_csv(self.root/'raw/zara/scraped_products.csv',
                       ['photo_id','product_id','source','scraped_type'],
                       [{'photo_id':'p','product_id':'zara_12345678','source':'zara','scraped_type':'trousers'}])
            s.parse_product_list=lambda *a,**kw:[{'product_id':'12345678'}]
            s.parse_product=MagicMock(side_effect=AssertionError('Must not fetch an existing article'))
            with self.assertRaisesRegex(RuntimeError,'quota incomplete'):
                s.run(max_products=2,download_images=False)
            s.parse_product.assert_not_called()

    def test_partial_catalog_continues_to_other_gender(self):
        with patch('src.scrapers.zara_pilot.PROJECT_ROOT',self.root),patch('src.scrapers.zara_pilot.ZaraBrowser'):
            s=ZaraScraper(garment_type='sweatpants',allow_partial=True)
            self.addCleanup(s.session.close);s.output_dir=self.root/'raw'
            seen=[]
            def listing(category,url,**kw):
                seen.append(category)
                return [] if category.startswith('women') else [{'product_id':'12345678'}]
            s.parse_product_list=listing
            s.parse_product=lambda stub:[ProductRecord('p','zara_12345678','zara','url','image',scraped_type='sweatpants')]
            records=s.run(max_products=50,download_images=False)
            self.assertEqual(seen,['women_sweatpants','men_sweatpants'])
            self.assertEqual(len(records),1)
            self.assertTrue((self.root/'raw/zara/scraped_products.csv').exists())
