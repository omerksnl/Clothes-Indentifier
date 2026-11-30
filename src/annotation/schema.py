"""The shared attribute vocabulary and Label Studio interface."""
from __future__ import annotations
import csv, html, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MISSING = ['unknown', 'not_visible', 'not_applicable']
OPTIONAL_FEATURES = {'trouser_length', 'pleats', 'waist_closure'}
MULTI_FEATURES = {'decoration', 'waist_closure'}
VOCAB = {
 'garment_type': ['tshirt','shirt','trousers','sweatpants','sweater','sweatshirt','unknown'],
 'neckline_shape': ['round_crew','v','scoop_u','square','boat','high_neck','other'] + MISSING,
 'collar_shape': ['collarless','shirt_collar','polo_collar','stand_collar','turtleneck','mock_neck','shawl_collar','other','button_down'] + MISSING,
 'sleeve_length': ['sleeveless','short','elbow','three_quarter','long'] + MISSING,
 'pattern': ['solid','striped','checked','polka_dot','patterned_other','heathered'] + MISSING,
 'decoration': ['text','floral','geometric','graphic_other','logo','none'] + MISSING,
 'hood': ['present','absent'] + MISSING,
 'fit': ['regular','slim','relaxed','oversized','other','unknown','loose'],
 'fabric_appearance': ['denim','knitted','ribbed','fleece_fuzzy','corduroy','velvet_like','leather_like','shiny_satin_like','smooth','terry','other'] + MISSING,
 'leg_shape': ['straight','tapered','wide','flared','barrel','cuffed','other'] + MISSING,
 'image_view': ['front','back','side','unknown'],
 'presentation': ['product_only','flat_lay','hanger','model','mannequin','unknown'],
 'trouser_length': ['full_length', 'cropped'] + MISSING,
 'pleats': ['present', 'absent'] + MISSING,
 'waist_closure': ['button_zip', 'drawstring', 'pull_on', 'other'] + MISSING,
}
SOURCE = {'garment_type':'scraped_type','neckline_shape':'scraped_neckline','collar_shape':'scraped_collar',
 'sleeve_length':'scraped_sleeve','pattern':'scraped_pattern','decoration':'scraped_decoration','hood':'scraped_hood',
 'fit':'scraped_fit','fabric_appearance':'scraped_fabric','leg_shape':'scraped_leg_shape',
 'material_composition':'material_composition','source_colors':'scraped_colors'}
REGIONS = ['neckline_shape','collar_shape','sleeve_length','pattern','decoration','hood','fabric_appearance','leg_shape','waist_closure','pleats']
LABEL_FIELDS = ['photo_id','feature','label','coords','status']
PATCH_FIELDS = ['photo_id','column','old_value','new_value']


TITLES_TR = {
    'garment_type': 'Kıyafet türü', 'neckline_shape': 'Yaka açıklığı',
    'collar_shape': 'Yaka tipi', 'sleeve_length': 'Kol boyu', 'pattern': 'Desen',
    'decoration': 'Baskı ve süsleme', 'hood': 'Kapüşon', 'fit': 'Kalıp',
    'fabric_appearance': 'Kumaş görünümü', 'leg_shape': 'Paça tipi',
    'image_view': 'Fotoğraf açısı', 'presentation': 'Kıyafet nasıl gösterilmiş?',
    'trouser_length': 'Pantolon boyu', 'pleats': 'Ön pile (bel altındaki kumaş katı)',
    'waist_closure': 'Bel tipi',
    'source_colors': 'Mağazanın belirttiği renkler', 'material_composition': 'Kumaş içeriği',
    'color_1': '1. Baskın renk', 'color_2': '2. İkinci renk', 'color_3': '3. Üçüncü renk',
    'product_url': 'Ürün bağlantısı',
}

VALUES_TR = {
    'unknown': 'Belirsiz', 'not_visible': 'Fotoğrafta görünmüyor',
    'not_applicable': 'Bu kıyafete uygulanmaz', 'other': 'Diğer',
    'tshirt': 'Tişört', 'shirt': 'Gömlek', 'trousers': 'Pantolon',
    'sweatpants': 'Eşofman altı', 'sweater': 'Kazak', 'sweatshirt': 'Sweatshirt',
    'round_crew': 'Bisiklet yaka', 'v': 'V yaka', 'scoop_u': 'U yaka',
    'square': 'Kare yaka', 'boat': 'Kayık yaka', 'high_neck': 'Yüksek yaka',
    'collarless': 'Yakasız', 'shirt_collar': 'Gömlek yakası', 'polo_collar': 'Polo yaka',
    'stand_collar': 'Dik yaka', 'turtleneck': 'Balıkçı yaka', 'mock_neck': 'Yarım balıkçı yaka',
    'shawl_collar': 'Şal yaka', 'button_down': 'Düğmeli yaka (button-down)',
    'sleeveless': 'Sıfır kol', 'short': 'Kısa kol', 'elbow': 'Dirsek hizası',
    'three_quarter': 'Truvakar kol', 'long': 'Uzun kol',
    'solid': 'Düz', 'striped': 'Çizgili', 'checked': 'Kareli', 'polka_dot': 'Puantiyeli',
    'patterned_other': 'Diğer desen', 'heathered': 'Melanj (kırçıllı)',
    'text': 'Yazı', 'floral': 'Çiçek', 'geometric': 'Geometrik şekil',
    'graphic_other': 'Diğer grafik', 'logo': 'Logo', 'none': 'Yok',
    'present': 'Var', 'absent': 'Yok', 'regular': 'Normal', 'slim': 'Dar (slim)',
    'relaxed': 'Rahat (relaxed)', 'oversized': 'Oversize', 'loose': 'Bol (loose)',
    'smooth': 'Düz yüzeyli', 'knitted': 'Belirgin örgülü (triko)', 'ribbed': 'Fitilli (ribana)',
    'terry': 'Havlu dokulu',
    'denim': 'Kot görünümlü (denim)', 'fleece_fuzzy': 'Tüylü (polar/pelüş)',
    'corduroy': 'Fitilli kadife görünümü', 'velvet_like': 'Kadife görünümlü',
    'leather_like': 'Deri görünümlü', 'shiny_satin_like': 'Parlak saten görünümlü',
    'straight': 'Düz paça', 'tapered': 'Daralan paça', 'wide': 'Geniş paça',
    'flared': 'İspanyol paça', 'barrel': 'Balon paça (barrel)', 'cuffed': 'Manşetli paça',
    'front': 'Ön', 'back': 'Arka', 'side': 'Yan',
    'product_only': 'Tek ürün görseli', 'flat_lay': 'Serili (flat lay)', 'hanger': 'Askıda',
    'model': 'Kişi üzerinde', 'mannequin': 'Cansız manken üzerinde',
    'full_length': 'Tam boy', 'cropped': 'Kısa boy (crop)',
    'button_zip': 'Düğmeli / fermuarlı', 'drawstring': 'Bağcıklı', 'pull_on': 'Kapamasız',
    'annotated': 'Renk işaretlendi', 'verified': 'Onaylandı',
    'needs_review': 'Tekrar bakılmalı', 'rejected': 'Reddedildi',
}


def option(tag, code, titles):
    # Label Studio displays value and serializes alias in annotation results.
    return f'<{tag} value="{html.escape(titles[code])}" alias="{code}"/>'


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))


def choices(name, values, region=False, radio=False):
    extra = ' perRegion="true"' if region else ''
    multi = 'multiple' if any(name.endswith(f) for f in MULTI_FEATURES) else 'single'
    layout = 'select'
    if radio:
        multi, layout = 'single-radio', 'inline'
        extra += ' required="true"'
    return f'<Choices name="{name}" toName="image" choice="{multi}" layout="{layout}"{extra}>'+''.join(option('Choice', v, VALUES_TR) for v in values)+'</Choices>'


def label_config():
    parts=['<View><Header value="$identity"/><View style="display:flex;gap:20px;align-items:flex-start;flex-wrap:wrap">',
      '<View style="flex:1;min-width:340px;position:sticky;top:0"><Image name="image" value="$image" zoom="true" zoomControl="true"/>',
      '<Header value="Önce özelliği seç, sonra fotoğrafta bölgeyi çiz. Baskın renk, kıyafette en çok alan kaplayan renktir."/>',
      '<Labels name="region_feature" toName="image">']
    for feature in REGIONS+['color_1','color_2','color_3']:parts.append(option('Label', feature, TITLES_TR))
    parts+=['</Labels><Rectangle name="box" toName="image"/><Polygon name="polygon" toName="image"/><Ellipse name="ellipse" toName="image"/><KeyPoint name="point" toName="image"/>']
    for feature in REGIONS:
        parts += [f'<View visibleWhen="region-selected" whenLabelValue="{TITLES_TR[feature]}"><Header value="Seçili bölgenin etiketi · {TITLES_TR[feature]} (isteğe bağlı)"/>',choices('region_'+feature,VOCAB[feature],True),'</View>']
    parts+=['</View><View style="flex:1;min-width:320px;max-width:600px"><Header value="Mağazadan alınan bilgiler"/>',
      '<View style="max-height:180px;overflow:auto;font-size:13px"><Text name="source_info" value="$source_info"/></View><Header value="Fotoğrafa göre kontrol edilen özellikler"/>']
    for feature,values in VOCAB.items():parts += [f'<Header size="5" value="{TITLES_TR[feature]}"/>',choices('review_'+feature,values)]
    parts += ['<Header value="Pantolonlarda bölge çizmek için Paça tipi seç. Bileğe doğru daralan carrot kesimde Daralan paça kullan."/>',
              '<Header value="Ön pile bel bandının altındaki kumaş katıdır. Ütü çizgisi tek başına pile sayılmaz. Kumaş görünümünü ana yüzeye göre seç."/>']
    for field in ['source_colors','material_composition']:
        parts += [f'<Header value="{TITLES_TR[field]} (JSON biçiminde veya unknown)"/>',f'<TextArea name="review_{field}" toName="image" value="$seed_{field}" editable="true" transcription="true" rows="2" maxSubmissions="1"/>']
    parts += ['<Header value="Kıyafet renklerini kapladıkları alana göre sırala. Arka planı dahil etme. Nokta bir pikseli, alan ise bölgenin ortanca RGB değerini alır."/>',
      '<Header value="Renk işaretleme durumu"/>', choices('review_color_state', ['annotated', 'unknown', 'not_visible'], radio=True),
      '<Header value="İnceleme durumu"/>', choices('review_status', ['verified', 'needs_review', 'rejected'], radio=True),
      '<Header value="İnceleme notu"/>',
      '<TextArea name="review_notes" toName="image" placeholder="Belirsizliği veya reddetme nedenini yaz" rows="2" editable="true"/>',
      '</View></View></View>']
    return '\n'.join(parts)


def prepare_tasks(root=ROOT):
    source=read_csv(Path(root)/'data/raw/zara/scraped_products.csv')
    labels=read_csv(Path(root)/'data/annotations/labels.csv')
    current={}
    for row in labels:
        if row['coords']=='null':current[(row['photo_id'],row['feature'])]=row['label']
    photo_metadata = {}
    if (Path(root)/'data/combined/photos.csv').exists():
        from src.dataset.combined import load_combined
        joined, curated = load_combined(root)
        photo_metadata = {row['photo_id']: row for row in joined}
        for row in curated:
            current[(row['photo_id'],row['feature'])] = row['label']
    source_titles = {column: TITLES_TR[feature] for feature, column in SOURCE.items()}
    source_titles['product_url'] = TITLES_TR['product_url']
    tasks=[]
    for row in source:
        seed={}
        for feature in VOCAB:
            value=current.get((row['photo_id'],feature),row.get(SOURCE.get(feature,''),'unknown'))
            if feature in {'image_view', 'presentation'} and row['photo_id'] in photo_metadata:
                value = photo_metadata[row['photo_id']][feature]
            if feature in OPTIONAL_FEATURES and value == 'unknown':
                continue
            values=json.loads(value) if feature in MULTI_FEATURES and value.startswith('[') else [value]
            seed[feature]=values if all(v in VOCAB[feature] for v in values) else ['unknown']
        result=[{'from_name':'review_'+f,'to_name':'image','type':'choices','value':{'choices':values}} for f,values in seed.items()]
        data={'image':'/data/local-files/?d='+row['image_path'],'identity':row['photo_id']+' | '+row['product_id'],
          'photo_id':row['photo_id'],'product_id':row['product_id'],'source_info':'\n'.join(f'{title}: {VALUES_TR.get(row[column], row[column])}' for column,title in source_titles.items()),
          'seed_source_colors':row['scraped_colors'],'seed_material_composition':row['material_composition'],
          'source_snapshot':row,'label_snapshot':[r for r in labels if r['photo_id']==row['photo_id']]}
        tasks.append({'data':data,'predictions':[{'model_version':'source-seed-v1','result':result}]})
    return tasks
