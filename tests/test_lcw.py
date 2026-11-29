import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from src.scrapers.lcw import (LCWScraper, composition, garment_type, image_key,fabric_hint,
                              listing, product_details, product_row, select_images)
from src.scrapers.mango import PRODUCT_COLUMNS, atomic_csv, atomic_json


def product_html(option=10, sku='W6ABCZ8', seller='LC Waikiki'):
    product = {'@type':'Product','@id':f'https://www.lcw.com/shirt-o-{option}',
               'sku':sku,'name':'Uzun Kollu Kadın Gömlek','color':'Pembe',
               'offers':{'seller':{'name':seller}},
               'additionalProperty':[{'name':'Kalıp','value':'Standart & Regular'}],
               'image':['https://img-lcwaikiki.mncdn.com/mnpadding/1020/1360/ffffff/pim/shirt_u.jpg'],
               'review':[{'author':{'name':'Not needed'}}]}
    return '<script type="application/ld+json">'+json.dumps(product)+'</script>'+(
        f"<script>new Option({option},'Pembe','LHK','<ul><li><strong>Ana Kumaş: </strong>%86 Viskoz, %14 Poliamid</li><li>Astar: %100 Pamuk</li></ul>',5);</script>")


class LCWTests(unittest.TestCase):
    def test_listing_keeps_only_first_party_and_actual_pagination(self):
        data = {'CatalogList':{'PageIndex':2,'PageCount':4,'ItemCount':350,
                              'Items':[{'SupplierId':1,'ModelId':11},{'SupplierId':7,'ModelId':22}]}}
        result = listing('<script>var catalogModel = '+json.dumps(data)+';</script>')
        self.assertEqual(result['page'],2)
        self.assertEqual(result['entry_count'],2)
        self.assertEqual([x['ModelId'] for x in result['items']],[11])
        with self.assertRaises(ValueError):
            listing('<h1>Access denied</h1>')

    def test_grouped_options_can_contain_additional_model_references(self):
        child={'SupplierId':1,'ModelId':22,'OptionId':2,'OzelKodRenkKod':'W6XYZ-ZZ'}
        parent={'SupplierId':1,'ModelId':11,'OptionId':1,'GroupOptions':[child]}
        duplicate=dict(parent,GroupOptions=[])
        data={'CatalogList':{'PageIndex':1,'PageCount':1,'ItemCount':2,'Items':[duplicate,parent]}}
        result=listing('<script>var catalogModel = '+json.dumps(data)+';</script>')
        self.assertEqual(result['entry_count'],2)
        self.assertEqual([x['ModelId'] for x in result['items']],[11,22])

    def test_selected_colour_and_seller_must_match(self):
        details = product_details(product_html(),10,'W6ABCZ8')
        self.assertEqual(details['option_id'],10)
        self.assertNotIn('review',details)
        self.assertEqual(json.loads(composition(details['compositions'])),
                         [{'fiber':'viscose','percent':86},{'fiber':'polyamide','percent':14}])
        for option,sku in [(11,'W6ABCZ8'),(10,'WRONGSKU')]:
            with self.assertRaises(ValueError):
                product_details(product_html(),option,sku)
        with self.assertRaises(ValueError):
            product_details(product_html(seller='Other Store'),10,'W6ABCZ8')

    def test_incomplete_composition_stays_unknown(self):
        self.assertEqual(composition(['Ana Kumaş: %50 Pamuk']),'unknown')
        self.assertEqual(composition(['Astar: %100 Pamuk']),'unknown')
        self.assertEqual(json.loads(composition(['Ana Kumaş: %67 Pamuk, %33 Poliester']))[1]['fiber'],'polyester')
        self.assertEqual(json.loads(composition(['Ana Kumaş Pantolon: %100 Pamuk','Ana Malzeme Kemer: %100 Poliester'])),
                         [{'fiber':'cotton','percent':100}])
        self.assertEqual(composition(['Ana Kumaş Ön: %100 Pamuk','Ana Kumaş Arka: %100 Viskoz']),'unknown')

    def test_regular_is_not_dar_and_bottom_has_no_sleeves(self):
        candidate={'reference':'W6ABCZ8','item':{'ProductDescription':'Erkek Eşofman Altı','SeoUrl':'/pants-o-10'}}
        row=product_row(candidate,{'properties':{'Kalıp':'Standart & Regular'}})
        self.assertEqual(row['scraped_fit'],'regular')
        self.assertEqual(row['scraped_type'],'sweatpants')
        self.assertEqual(row['scraped_sleeve'],'not_applicable')

    def test_explicit_turkish_collar_and_sleeve_terms_are_read(self):
        candidate={'reference':'W6ABCZ8','item':{'ProductDescription':'Polo Yaka Kısa Kollu Erkek Tişört','SeoUrl':'/tee-o-10'}}
        row=product_row(candidate,{})
        self.assertEqual(row['scraped_collar'],'polo_collar')
        self.assertEqual(row['scraped_sleeve'],'short')

    def test_packs_and_unrelated_clothes_are_excluded(self):
        for name in ["3'lü Erkek Tişört",'2’li Tişört','Kadın Body','V Yaka Hırka','Kadın Bluz']:
            self.assertIsNone(garment_type(name),name)
        self.assertEqual(garment_type('2 İplik Erkek Sweatshirt'),'sweatshirt')
        self.assertEqual(garment_type('Baskılı Erkek Kalın Hoodie'),'sweatshirt')
        self.assertEqual(garment_type('Slim Fit Erkek Takım Elbise Pantolonu'),'trousers')
        self.assertEqual(garment_type('Gömlek Detaylı Oversize Kalın Hoodie'),'sweatshirt')

    def test_declared_turkish_fabric_is_mapped_without_guessing_from_fiber(self):
        self.assertEqual(fabric_hint('Kadın Kazak','',{'Kumaş':'Triko'}),'knitted')
        self.assertEqual(fabric_hint('Erkek Sweatshirt','',{'Kumaş':'İnterlok'}),'smooth')
        self.assertEqual(fabric_hint('Fitilli Kadife Gömlek','',{'Kumaş':'Kadife'}),'corduroy')
        self.assertEqual(fabric_hint('Pamuklu Tişört','',{'Kumaş':'Pamuk'}),'unknown')

    def test_pattern_translation_does_not_mistake_straight_legs_for_plain(self):
        def row(name):
            return product_row({'reference':'W6ABCZ8','item':{'ProductDescription':name,'SeoUrl':'/item-o-10'}},{})
        self.assertEqual(row('Ekose Erkek Gömlek')['scraped_pattern'],'checked')
        self.assertEqual(row('Puantiyeli Kadın Tişört')['scraped_pattern'],'polka_dot')
        self.assertEqual(row('Düz Erkek Tişört')['scraped_pattern'],'solid')
        self.assertEqual(row('Düz Paça Erkek Pantolon')['scraped_pattern'],'unknown')

    def test_conflicting_sleeve_sources_remain_unknown(self):
        candidate={'reference':'W6ABCZ8','item':{'ProductDescription':'Uzun Kollu Erkek Gömlek','SeoUrl':'/shirt-o-10'}}
        self.assertEqual(product_row(candidate,{'description':'Kısa kollu gömlek'})['scraped_sleeve'],'unknown')
        fibers=json.loads(composition(['Ana Kumaş: %60 Koyun Yünü, %40 Modakrilik']))
        self.assertEqual(fibers,[{'fiber':'wool','percent':60},{'fiber':'modacrylic','percent':40}])

    def test_image_size_is_not_part_of_identity_and_no_label_inferred(self):
        a='https://img-lcwaikiki.mncdn.com/mnpadding/600/800/ffffff/pim/a.jpg'
        b=a.replace('600/800','1020/1360')
        u=a.replace('a.jpg','b_u.jpg')
        selected=select_images([a,b,u],4)
        self.assertEqual(len(selected),2)
        self.assertEqual(image_key(a),image_key(b))
        self.assertIn('/384/512/',selected[0])

    def test_failed_pages_do_not_retry_in_an_infinite_loop(self):
        cat=('women','shirt','kadin-gomlek-t-176')
        with tempfile.TemporaryDirectory() as directory:
            scraper=LCWScraper(Path(directory),delay=0,workers=1)
            calls=[]
            def page(category,n):
                calls.append(n)
                if n==2:raise ValueError('Unavailable')
                return dict(page=n,page_count=2,item_count=100,entry_count=0,items=[])
            scraper.catalogue_page=page
            with patch('src.scrapers.lcw.CATEGORIES',[cat]):
                candidates,reports=scraper.collect()
            self.assertEqual(calls,[1,2])
            self.assertFalse(reports[0]['coverage_complete'])

    def test_colour_choice_does_not_depend_on_request_completion_order(self):
        categories=[('women','tshirt','first'),('women','shirt','second')]
        with tempfile.TemporaryDirectory() as directory:
            scraper=LCWScraper(Path(directory),delay=0,workers=2)
            def page(category,n):
                if category[2]=='first':time.sleep(.02)
                option=10 if category[2]=='first' else 20
                item={'ModelId':1,'OptionId':option,'SeoUrl':f'/tee-o-{option}',
                      'OzelKodRenkKod':'W6ABCZ8-'+str(option)}
                return dict(page=1,page_count=1,item_count=1,entry_count=1,items=[item])
            scraper.catalogue_page=page
            with patch('src.scrapers.lcw.CATEGORIES',categories):
                candidates,reports=scraper.collect()
            self.assertEqual(len(candidates),1)
            self.assertEqual(candidates['W6ABCZ8']['item']['OptionId'],10)
            self.assertEqual(len(candidates['W6ABCZ8']['categories']),2)

    def test_supplement_skips_existing_products_but_keeps_their_detail_issues(self):
        category=('women','tshirt','one')
        with tempfile.TemporaryDirectory() as directory:
            scraper=LCWScraper(Path(directory),delay=0,workers=1,only_uncollected=True)
            old=dict.fromkeys(PRODUCT_COLUMNS,'unknown')
            old['product_id']='lcw_w6oldz8'
            atomic_csv(scraper.output/'scraped_products.csv',PRODUCT_COLUMNS,[old])
            atomic_json(scraper.output/'collection_report.json',{'failures':[
                {'stage':'detail','reference':'W6OLDZ8','error':'Still unverified'},
                {'stage':'detail','reference':'W6NEWZ8','error':'Will be retried'}]})
            items=[{'ModelId':i,'OptionId':i,'SeoUrl':f'/tee-o-{i}',
                    'OzelKodRenkKod':ref+'-01'} for i,ref in [(1,'W6OLDZ8'),(2,'W6NEWZ8')]]
            scraper.catalogue_page=lambda cat,n:dict(page=1,page_count=1,item_count=2,entry_count=2,items=items)
            with patch('src.scrapers.lcw.CATEGORIES',[category]):
                candidates,_=scraper.collect()
            self.assertEqual(set(candidates),{'W6NEWZ8'})
            self.assertEqual(scraper.total_catalogue_candidates,2)
            self.assertEqual([f['reference'] for f in scraper.failures],['W6OLDZ8'])


if __name__=='__main__':
    unittest.main()
