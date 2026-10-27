import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from src.scrapers.zara_pilot import ZaraScraper, leg_shape, resize_image, attribute_text, is_multipack, sleeve_has_conflict, is_shirt
from src.scrapers.attribute_extraction import extract_composition
from src.scrapers.base_scraper import ProductRecord
from src.scrapers.prefill_labels import prefill_labels_from_records


def page(payload, body=''):
    return '<script>window.zara.viewPayload = ' + json.dumps(payload) + ';</script>' + body


class ZaraTests(unittest.TestCase):
    def setUp(self):
        (Path.cwd() / '.cache').mkdir(exist_ok=True)
        self.scraper = ZaraScraper()

    def tearDown(self):
        self.scraper.session.close()

    def test_exact_view_three_and_unique_article(self):
        def card(article, color, view='ZOOM3', pid='123'):
            return f'<li class="product-grid-product--{view}-columns" data-productid="{pid}"><a class="product-link" href="https://www.zara.com/tr/tr/pantolon-p{article}.html"></a><img class="media-image__image" src="https://static.zara.net/a/{article}{color}-f1/{article}{color}-f1.jpg?w=99"></li>'
        html=page({'category':{'id':5}, 'productGroups':[]},
                  card('12345678','800')+card('12345678','500')+card('87654321','800','ZOOM1')+
                  card('87654321','800').replace('pantolon-p87654321.html','pantolon-p00000000.html'))
        stubs=self.scraper.listing_stubs(html,'women_trousers')
        self.assertEqual(len(stubs),1)
        self.assertEqual(stubs[0]['product_id'],'12345678')
        self.assertEqual(stubs[0]['color_id'],'800')
        self.assertIn('w=512',stubs[0]['image_url'])

    def test_color_specific_details_and_shell_only(self):
        payload={'product':{'name':'PANTOLON','detail':{'reference':'12345678-I2026','colors':[
            {'id':'800','name':'Siyah','description':'Daralan paça.'},
            {'id':'500','name':'Yeşil','description':'Geniş paça.'}]}}, 'productMetaData':[
            {'sku':'123-800-2','compositionParts':[{'description':'DIŞ','value':'100% pamuk'},{'description':'ASTAR','value':'100% polyester'}]},
            {'sku':'124-500-2','compositionParts':[{'description':'DIŞ','value':'100% keten'}]}]}
        self.scraper.fetch=lambda _:SimpleNamespace(text=page(payload))
        stub={'product_id':'12345678','color_id':'800','image_url':'https://static.zara.net/image.jpg','product_url':'https://www.zara.com/pantolon.html'}
        record=self.scraper.parse_product(stub)[0]
        self.assertEqual(record.scraped_leg_shape,'tapered')
        self.assertEqual(json.loads(record.material_composition),[{'fiber':'cotton','percent':100}])
        self.assertEqual(json.loads(record.scraped_colors),['siyah'])
        stub['color_id']='999'
        with self.assertRaisesRegex(ValueError,'color'):
            self.scraper.parse_product(stub)

    def test_waistband_does_not_mean_cuffed_ankles(self):
        self.assertEqual(leg_shape('Elastik belli pantolon. Geniş paça.'),'wide')
        self.assertEqual(leg_shape('Normal bel, lastikli paça.'),'cuffed')
        self.assertEqual(leg_shape('Regular fit, elastik bel.'),'unknown')
        self.assertEqual(leg_shape('STRAIGHT FIT JEAN'),'straight')

    def test_zara_turkish_polyester_spelling(self):
        value=extract_composition(attribute_text('62% poliester, 31% viskoz, 7% elastan'))
        self.assertEqual(sum(c['percent'] for c in json.loads(value)),100)
        self.assertEqual(json.loads(value)[0],{'fiber':'polyester','percent':62})
        value=extract_composition(attribute_text('62% poliamit, 31% viskoz, 7% elastan'))
        self.assertEqual(sum(c['percent'] for c in json.loads(value)),100)

    def test_zara_labels_are_manual_seeds(self):
        r=ProductRecord('p','g','zara','url','image',scraped_type='trousers',scraped_leg_shape='wide')
        with patch('src.scrapers.prefill_labels._analyze_image_pixels',side_effect=AssertionError('No guessed regions')):
            rows=prefill_labels_from_records([r])
        shape=next(r for r in rows if r.feature=='leg_shape')
        self.assertEqual((shape.label,shape.coords,shape.status),('wide','null','unreviewed'))
        self.assertTrue(all(r.label=='unknown' for r in rows if r.feature in {'presentation','image_view'}))
        self.assertTrue(all(r.status=='unreviewed' for r in rows))

    def test_successful_product_quota_and_resume(self):
        self.scraper.parse_product_list=lambda category,url,**kw:[{'product_id':category+str(i),'category':category} for i in range(35)]
        self.scraper.parse_product=lambda s: [] if s['product_id'].endswith('0') else [ProductRecord(s['product_id'],s['product_id'],'zara','url','image',scraped_type='trousers')]
        self.scraper.save_csv=lambda:None
        with tempfile.TemporaryDirectory(dir=Path.cwd()/'.cache') as temp, patch('src.scrapers.zara_pilot.PROJECT_ROOT',Path(temp)), patch('src.scrapers.zara_pilot.ZaraBrowser') as browser:
            self.scraper.output_dir=Path(temp)/'raw'
            rows=self.scraper.run(download_images=False)
            self.assertEqual(len(rows),50)
            manifest=json.loads((Path(temp)/'data/interim/zara_trousers_pilot_50.json').read_text(encoding='utf-8'))
            self.assertEqual(sum(p['category']=='women_trousers' for p in manifest['products']),25)
            self.assertEqual(sum(p['category']=='men_trousers' for p in manifest['products']),25)
            browser.reset_mock()
            self.scraper.parse_product_list=lambda *a: self.fail('Already complete')
            self.assertEqual(len(self.scraper.run(download_images=False)),50)
            browser.assert_not_called()

    def test_one_brand_table_merges_without_extra_csvs(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()/'.cache') as temp:
            self.scraper.output_dir=Path(temp)
            self.scraper._records=[ProductRecord('one','g1','zara','url','image',scraped_type='trousers')]
            output=self.scraper.save_csv()
            self.assertEqual(output,Path(temp)/'zara/scraped_products.csv')
            self.scraper._records=[ProductRecord('two','g2','zara','url','image',scraped_type='trousers')]
            self.scraper.save_csv()
            import csv
            with output.open(encoding='utf-8',newline='') as stream:
                rows=list(csv.DictReader(stream))
            self.assertEqual({r['photo_id'] for r in rows},{'one','two'})
            self.assertEqual(list(Path(temp).rglob('*.csv')),[output])
            self.scraper._records=[ProductRecord('bad','g3','hm','url','image')]
            with self.assertRaisesRegex(ValueError,'another retailer'):
                self.scraper.save_csv()

    def test_multipack_names_and_urls(self):
        for text in ['MULTIPACK', '3’LÜ BASIC T-SHIRT PAKETİ /03', "2'li tişört",
                     'https://www.zara.com/tr/tr/basic-tshirt-paketi-p00000001.html', '2-pack T-shirts']:
            with self.subTest(text=text):
                self.assertTrue(is_multipack(text))
        self.assertFalse(is_multipack('REGULAR HEAVYWEIGHT T-SHIRT /03'))

    def test_turkish_decoration_and_spaced_tie_dye(self):
        from src.scrapers.attribute_extraction import extract_decorations,extract_pattern,extract_collar
        self.assertEqual(json.loads(extract_decorations(attribute_text('ÇİZGİLİ YAZILI T-SHIRT'))),['text'])
        self.assertEqual(json.loads(extract_decorations(attribute_text('Ön yazı baskılı. İşleme logolu cep.'))),['logo','text'])
        self.assertEqual(extract_pattern(attribute_text('TIE DYE TEKNİK T-SHIRT')),'patterned_other')
        self.assertEqual(extract_collar(attribute_text('Devrik yaka t-shirt')),'shirt_collar')
        self.assertEqual(extract_pattern(attribute_text('Düz etek ucu.')),'unknown')
        from src.scrapers.zara_pilot import surface_pattern
        self.assertEqual(surface_pattern(attribute_text('İç kısmında çizgili baskı detaylı.')),'unknown')
        self.assertEqual(surface_pattern(attribute_text('ÇİZGİLİ T-SHIRT. İç kısmında çizgili baskı detaylı.')),'striped')

    def test_conflicting_sleeve_requires_review(self):
        self.assertTrue(sleeve_has_conflict('DİRSEK BOY T-SHIRT','Bisiklet yaka ve kısa kollu'))
        self.assertFalse(sleeve_has_conflict('KISA KOLLU T-SHIRT','Bisiklet yaka ve kısa kollu'))
        with tempfile.TemporaryDirectory(dir=Path.cwd()/'.cache') as temp, patch('src.scrapers.prefill_labels.PROJECT_ROOT',Path(temp)):
            p=Path(temp)/'data/interim/label_review_issues.json';p.parent.mkdir(parents=True)
            p.write_text(json.dumps({'p':{'sleeve_length':'Conflicting source'}}),encoding='utf-8')
            rows=prefill_labels_from_records([ProductRecord('p','g','zara','url','image',scraped_type='tshirt',scraped_sleeve='short')])
            sleeve=next(r for r in rows if r.feature=='sleeve_length')
            self.assertEqual((sleeve.label,sleeve.status,sleeve.coords),('unknown','needs_review','null'))

    def test_source_composition_refresh_preserves_human_review(self):
        import csv
        from src.scrapers.prefill_labels import LabelRow,save_prefilled_labels
        with tempfile.TemporaryDirectory(dir=Path.cwd()/'.cache') as temp:
            p=Path(temp)/'labels.csv'
            save_prefilled_labels([LabelRow('p','material_composition','old')],p)
            save_prefilled_labels([LabelRow('p','material_composition','updated')],p)
            with p.open(encoding='utf-8',newline='') as stream:rows=list(csv.DictReader(stream))
            self.assertEqual(rows[0]['label'],'updated')
            rows[0]['status']='verified'
            with p.open('w',encoding='utf-8',newline='') as stream:
                writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
            save_prefilled_labels([LabelRow('p','material_composition','another')],p)
            with p.open(encoding='utf-8',newline='') as stream:rows=list(csv.DictReader(stream))
            self.assertEqual((rows[0]['label'],rows[0]['status']),('updated','verified'))

    def test_tshirt_listing_excludes_pack_and_editorial(self):
        def card(code,slug):
            return f'<li class="product-grid-product--ZOOM3-columns" data-productid="1"><a class="product-link" href="https://www.zara.com/tr/tr/{slug}-p{code}.html"></a><img class="media-image__image" src="https://static.zara.net/a/{code}800-f1/{code}800-f1.jpg"></li>'
        html=page({'category':{'id':5},'productGroups':[]},card('12345678','basic-tshirt-paketi')+card('87654321','regular-t-shirt')+
                  '<li class="product-grid-product--ZOOM3-columns" data-productid="2"><img src="https://static.zara.net/banner.jpg"></li>')
        stubs=ZaraScraper.listing_stubs(html,'men_tshirt')
        self.assertEqual([s['product_id'] for s in stubs],['87654321'])

    def test_tshirt_features_and_second_pack_check(self):
        scraper=ZaraScraper(garment_type='tshirt')
        self.addCleanup(scraper.session.close)
        data={'product':{'name':'BASIC T-SHIRT','familyName':'T-SHIRT','detail':{
            'reference':'12345678-I2026','colors':[{'id':'800','name':'Siyah',
            'description':'Bisiklet yakalı, kısa kollu regular fit tişört.'}]}},'productMetaData':[]}
        scraper.fetch=lambda _:SimpleNamespace(text=page(data))
        stub={'product_id':'12345678','color_id':'800','image_url':'https://static.zara.net/image.jpg','product_url':'https://www.zara.com/t-shirt.html'}
        rec=scraper.parse_product(stub)[0]
        self.assertEqual((rec.scraped_type,rec.scraped_neckline,rec.scraped_sleeve),('tshirt','round_crew','short'))
        labels=prefill_labels_from_records([rec])
        self.assertEqual(next(r.label for r in labels if r.feature=='leg_shape'),'not_applicable')
        data['product']['name']='3’LÜ BASIC T-SHIRT PAKETİ'
        self.assertEqual(scraper.parse_product(stub),[])
        data['product']['name']='UZUN T-SHIRT ELBİSE'
        self.assertEqual(scraper.parse_product(stub),[])

    def test_tshirt_does_not_resume_trousers_checkpoint(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()/'.cache') as temp, patch('src.scrapers.zara_pilot.PROJECT_ROOT',Path(temp)), patch('src.scrapers.zara_pilot.ZaraBrowser'):
            root=Path(temp)/'data/interim';root.mkdir(parents=True)
            old=root/'zara_pilot_50.json'
            old.write_text(json.dumps({'products':[{'record':{'scraped_type':'trousers'}}]}),encoding='utf-8')
            scraper=ZaraScraper(garment_type='tshirt');scraper.output_dir=Path(temp)/'raw';scraper.save_csv=lambda:None
            self.addCleanup(scraper.session.close)
            scraper.parse_product_list=lambda category,url,**kw:[{'product_id':category}]
            scraper.parse_product=lambda s:[ProductRecord(s['product_id'],s['product_id'],'zara','url','image',scraped_type='tshirt')]
            self.assertEqual(len(scraper.run(max_products=2,download_images=False)),2)
            self.assertTrue(old.exists())
            self.assertTrue((root/'zara_tshirt_pilot_2.json').exists())

    def test_shirt_excludes_blouses_tops_and_other_types(self):
        for name in ['POPLİN GÖMLEK','ÇİZGİLİ GÖMLEK','WHITE COTTON SHIRT','mavi-gomlek']:
            self.assertTrue(is_shirt(name),name)
        for name in ['BEYAZ BLUZ','SHIRT BLOUSE','DANTELLİ TOP','GÖMLEK YAKALI TOP','T-SHIRT','GÖMLEK ELBİSE','GÖMLEK CEKET','2-Lİ GÖMLEK PAKETİ']:
            self.assertFalse(is_shirt(name),name)
        from src.scrapers.attribute_extraction import extract_fabric,extract_pattern
        self.assertEqual(extract_fabric(attribute_text('SATEN GÖMLEK')),'shiny_satin_like')
        self.assertEqual(extract_pattern(attribute_text('ÇİÇEK DESENLİ GÖMLEK')),'patterned_other')

    def test_shirt_product_needs_actual_shirt_name(self):
        s=ZaraScraper(garment_type='shirt');self.addCleanup(s.session.close)
        data={'product':{'name':'ÇİZGİLİ POPLİN GÖMLEK','familyName':'SHIRT','detail':{
            'reference':'12345678-I2026','colors':[{'id':'800','name':'Mavi','description':'Gömlek yakalı ve uzun kollu.'}]}},'productMetaData':[]}
        s.fetch=lambda _:SimpleNamespace(text=page(data))
        stub={'product_id':'12345678','color_id':'800','image_url':'https://static.zara.net/image.jpg','product_url':'https://www.zara.com/gomlek.html'}
        r=s.parse_product(stub)[0]
        self.assertEqual((r.scraped_type,r.scraped_collar,r.scraped_sleeve),('shirt','shirt_collar','long'))
        self.assertEqual(json.loads(r.scraped_colors),['mavi'])
        labels=prefill_labels_from_records([r])
        self.assertEqual(next(r.label for r in labels if r.feature=='leg_shape'),'not_applicable')
        for name in ['BEYAZ BLUZ','DANTELLİ TOP']:
            data['product']['name']=name
            self.assertEqual(s.parse_product(stub),[])

    def test_white_shirt_fallback_deduplicates_allowed_sections(self):
        s=ZaraScraper(garment_type='shirt');self.addCleanup(s.session.close)
        s.browser=SimpleNamespace(listing_target=None)
        visited=[]
        def fetch(url):
            visited.append(url)
            return SimpleNamespace(text='html')
        s.fetch=fetch
        with patch.object(ZaraScraper,'listing_stubs',side_effect=[
                [{'product_id':'one'}],[{'product_id':'one'},{'product_id':'two'}]]):
            rows=s.parse_product_list('women_shirt',s.get_category_urls()[0][1],limit_per_category=2)
        self.assertEqual([r['product_id'] for r in rows],['one','two'])
        self.assertIn('gemlekler-gemlekler',visited[0])
        self.assertIn('beyaz-gomlek',visited[1])
        self.assertFalse(any('bluz' in url for url in visited))

    def test_source_color_code_or_pattern_is_not_a_color(self):
        from src.scrapers.zara_pilot import source_colors
        self.assertEqual(source_colors('694'),'unknown')
        self.assertEqual(source_colors('çizgili'),'unknown')
        self.assertEqual(source_colors(None),'unknown')
        self.assertEqual(json.loads(source_colors('Mavi/Beyaz')),['mavi/beyaz'])
