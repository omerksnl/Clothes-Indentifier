import unittest
from src.scrapers.zara_pilot import sweatpants_candidate,is_sweatpants,leg_shape,is_sweater,attribute_text


class RemainingGarmentTests(unittest.TestCase):
    def test_sweatpants_need_more_than_an_elastic_waist(self):
        self.assertTrue(is_sweatpants('BASIC EŞOFMAN ALTI'))
        self.assertTrue(is_sweatpants('BASIC FELPA JOGGER PANTOLON'))
        self.assertTrue(is_sweatpants('TEKNİK JOGGER PANTOLON',subfamily='Tracksuit Pants'))
        self.assertFalse(is_sweatpants('COMFORT JOGGING FIT PANTOLON','Dokuma kumaş. Lastikli bel.'))
        self.assertFalse(is_sweatpants('SUNİ DERİ JOGGER PANTOLON'))
        self.assertFalse(is_sweatpants('BASIC PELÜŞ PANTOLON','Bağcıklı elastik bel. Geniş paça.'))
        self.assertFalse(is_sweatpants('PENYE PANTOLON','Elastik bel. Geniş paça.'))
        self.assertTrue(is_sweatpants('PELÜŞ PANTOLON','Paçası elastik manşetli.'))
        self.assertFalse(sweatpants_candidate('EŞOFMAN TAKIMI'))
        self.assertFalse(sweatpants_candidate('EŞOFMAN ŞORTU'))
        self.assertEqual(leg_shape('Paçaları elastik manşetli.'),'cuffed')
        self.assertEqual(leg_shape('Ribana paçalı.'),'cuffed')
        self.assertEqual(leg_shape('Ribana manşetli paçalar.'),'cuffed')

    def test_sweater_is_not_a_cardigan_or_knit_tshirt(self):
        self.assertTrue(is_sweater('BALIKÇI YAKA KAZAK'))
        self.assertTrue(is_sweater('FERMUARLI DİK YAKA KAZAK'))
        for name in ['TRİKO HIRKA','TRİKO YELEK','KAZAK ELBİSE','YÜNLÜ TRİKO POLO T-SHIRT','BASIC SWEATSHIRT']:
            self.assertFalse(is_sweater(name),name)
        from src.scrapers.attribute_extraction import extract_composition,extract_fabric
        self.assertEqual(extract_fabric(attribute_text('TRİKO KAZAK')),'knitted')
        self.assertIn('cashmere',extract_composition(attribute_text('%100 kaşmir')))

    def test_sweatshirt_excludes_matching_bottoms_and_jackets(self):
        from src.scrapers.zara_pilot import is_sweatshirt
        for name in ['BASIC SWEATSHIRT','BASIC RELAXED FIT KAPÜŞONLU SWEATSHIRT','FERMUARLI İNTERLOK SWEATSHIRT']:
            self.assertTrue(is_sweatshirt(name),name)
        for name in ['EŞOFMAN TAKIMI','SWEATSHIRT VE PANTOLON TAKIMI','KAPÜŞONLU BOMBER CEKET','KAPÜŞONLU KAZAK','SWEATSHIRT ELBİSE','2-PACK HOODIE']:
            self.assertFalse(is_sweatshirt(name),name)
