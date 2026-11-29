"""Collect LC Waikiki adult garments, one colour per model, up to four photos.

python -m src.scrapers.lcw --workers 8
No product cap by default. Existing labels/combined data are never modified.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import html as html_lib
import json
import logging
import re
import shutil
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup
from curl_cffi import requests
from PIL import Image

from . import attribute_extraction as extract
from .image_preprocessing import prepare_image
from .mango import (ROOT, PRODUCT_COLUMNS, PHOTO_COLUMNS, MangoScraper, atomic_json,
                    classify, folded, translated, photo_hints)

SITE = 'https://www.lcw.com'
LOG = logging.getLogger('lcw')
CATEGORIES = [
    ('women', 'tshirt', 'kadin-tisort-t-348'),
    ('women', 'shirt', 'kadin-gomlek-t-176'),
    ('women', 'trousers', 'kadin-pantolon-t-263'),
    ('women', 'trousers', 'kadin-jean-t-196'),
    ('women', 'sweatpants', 'kadin-esofman-alti-t-3528'),
    ('women', 'sweater', 'kadin-kazak-t-202'),
    ('women', 'sweatshirt', 'kadin-sweatshirt-t-303'),
    ('men', 'tshirt', 'erkek-tisort-t-345'),
    ('men', 'shirt', 'erkek-gomlek-t-158'),
    ('men', 'trousers', 'erkek-pantolon-t-260'),
    ('men', 'trousers', 'erkek-jean-t-194'),
    ('men', 'sweatpants', 'erkek-esofman-alti-t-3527'),
    ('men', 'sweater', 'erkek-kazak-t-199'),
    ('men', 'sweatshirt', 'erkek-sweatshirt-t-300'),
]
LIST_FIELDS = ['ModelId', 'OptionId', 'SeoUrl', 'ModelUrl', 'ProductDescription', 'Brand',
               'SupplierId', 'SupplierStoreName', 'OzelKodRenkKod', 'Gender',
               'ProductGroup', 'Category', 'MainColorHexCode', 'Color',
               'DefaultOptionImageUrl', 'OptionImageUrlList', 'OptionImageList']


def listing(html):
    match = re.search(r'\bvar\s+catalogModel\s*=\s*', html)
    if not match:
        raise ValueError('No catalogue data; refusing partial/blocked page.')
    model = json.JSONDecoder().raw_decode(html[match.end():])[0]
    return catalogue_data(model)


def catalogue_data(model):
    data = model['CatalogList']
    items,seen=[],set()
    queue=list(data['Items'])
    cursor=0
    while cursor<len(queue):
        row=queue[cursor]
        cursor+=1
        queue.extend(row.get('GroupOptions') or [])
        key=(row.get('ModelId'),row.get('OptionId'))
        if key in seen:
            continue
        seen.add(key)
        scope=folded(' '.join(str(row.get(k) or '') for k in ['Gender','ProductGroup','Category']))
        name=folded(str(row.get('ProductDescription') or ''))
        child = re.search(r'\b(?:cocuk|bebek|yenidogan)\b',scope) or re.search(
            r'\b(?:kiz|erkek)\s+(?:cocuk|bebek)\b|\b(?:cocuk|bebek)\s+(?:tisort|kazak|gomlek|pantolon|sweatshirt)\b',name)
        if row.get('SupplierId')==1 and not child:
            items.append({k:row.get(k) for k in LIST_FIELDS})
    return dict(page=data['PageIndex'], page_count=data['PageCount'],
                item_count=data['ItemCount'], entry_count=len(data['Items']),
                items=items,group_options_captured=True)


def reference(item):
    code = (item.get('OzelKodRenkKod') or '').split('-')[0]
    return code if re.fullmatch(r'[a-zA-Z0-9]{5,30}', code) else 'model_' + str(item['ModelId'])


def garment_type(name):
    name = name or ''
    if re.search(r"\b[2-9]\s*['’ -]?\s*(?:li|lu)\b|\b(?:ikili|uclu|dortlu|besli|set)\b", folded(name)):
        return None
    normalized = folded(name)
    normalized = re.sub(r'\bhoodie\b','sweatshirt',normalized)
    if re.search(r'\bpantolon(?:u)?\b',normalized):
        normalized = re.sub(r'\btakim elbise\b','',normalized)
    return classify({'name': normalized})


def image_key(url):
    parsed = urlsplit(url)
    return parsed.netloc.lower() + re.sub(r'/mnpadding/\d+/\d+/[^/]+/', '/', parsed.path)


def small_image(url):
    return re.sub(r'(/mnpadding/)\d+/\d+/', r'\g<1>384/512/', url)


def select_images(urls, limit=4):
    unique = {}
    for url in urls:
        if isinstance(url, str) and url.startswith('https://') and 'mncdn.com/' in url:
            unique.setdefault(image_key(url), small_image(url))
    # Include the source's unworn-asset candidate, without turning a filename
    # convention into a trusted presentation label. The remaining order is original.
    result = sorted(unique.values(), key=lambda u: not bool(re.search(r'_u\.[a-z]+$', urlsplit(u).path, re.I)))
    return result[:limit] if limit else result


def product_details(html, option_id, expected_reference):
    products = []
    for match in re.finditer(r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.S | re.I):
        try:
            value = json.loads(match.group(1))
        except ValueError:
            continue
        if isinstance(value, dict) and value.get('@type') == 'Product':
            products.append(value)
    selected = next((p for p in products if re.search(
        rf'-o-{re.escape(str(option_id))}(?:[?#/]|$)', str(p.get('@id', '')))), None)
    if selected is None or (not expected_reference.startswith('model_') and str(selected.get('sku', '')).lower() != expected_reference.lower()):
        raise ValueError('Product identity/colour mismatch; using original listing evidence only.')
    seller = selected.get('offers', {}).get('seller', {})
    if folded(seller.get('name', '')) != 'lc waikiki':
        raise ValueError('Detail seller is not LC Waikiki.')
    properties = {p['name']: p.get('value') for p in selected.get('additionalProperty', []) if p.get('name')}
    # The selected Option constructor contains the selected colour's fabric
    # sections. Read its string literal as data only, never execute JavaScript.
    literal = r"'(?:\\.|[^'\\])*'"
    pattern = rf'new Option\(\s*{re.escape(str(option_id))}\s*,\s*{literal}\s*,\s*{literal}\s*,\s*\x27((?:\\.|[^\x27\\])*)\x27'
    composition_match = re.search(pattern, html)
    sections = []
    if composition_match:
        fragment = html_lib.unescape(composition_match.group(1).replace("\\'", "'"))
        sections = [tag.get_text(' ', strip=True) for tag in BeautifulSoup(fragment, 'html.parser').select('li')]
    technical = re.search(r'<div[^>]*class=["\'][^"\']*product-detail-descriptions[^"\']*["\'][^>]*>(.*?)</div>', html, re.S | re.I)
    description = BeautifulSoup(technical.group(1), 'html.parser').get_text(' ', strip=True) if technical else ''
    images = selected.get('image') or []
    if isinstance(images, str):
        images = [images]
    # Keep only retailer evidence: no customer names/reviews, recommendations,
    # addresses, tracking scripts, prices or unrelated products are persisted.
    return dict(name=selected.get('name'), reference=selected['sku'], option_id=option_id, color=selected.get('color'),
                properties=properties, compositions=sections, description=description,
                images=images, seller=seller.get('name'), identity_verified=True)


def composition(sections):
    main_sections = [s for s in sections if re.match(r'^ana kumas(?:\s+[^:]+)?:',folded(s))]
    if len(main_sections)!=1:
        return 'unknown'
    main = main_sections[0]
    values = []
    for percent, fiber in re.findall(r'%\s*(\d+(?:[.,]\d+)?)\s+([^%,]+)', main):
        value = float(percent.replace(',', '.'))
        fiber = translated(fiber).strip()
        fiber = {'poliester':'polyester','polipropilen':'polypropylene','diger elyaf':'other_fiber',
                 'metalize lif':'metallic_fiber','asetat':'acetate','naylon':'nylon',
                 'poliuretan':'polyurethane','polivinilklorur':'polyvinyl_chloride','viskon':'viscose',
                 'koyun yunu':'wool','metalik iplik':'metallic_fiber','metalik elyaf':'metallic_fiber',
                 'polietilen':'polyethylene','modakrilik':'modacrylic','moher (tiftik)':'mohair',
                 'kenevir':'hemp','rami':'ramie'}.get(fiber,fiber)
        values.append(dict(fiber=fiber, percent=int(value) if value.is_integer() else value))
    if not values or abs(sum(v['percent'] for v in values) - 100) > .01:
        return 'unknown'
    return json.dumps(values, ensure_ascii=False)


def source_text(text):
    raw = folded(text)
    phrases = {'yarim balikci yaka':'mock neck','balikci yaka':'turtleneck',
               'polo yaka':'polo collar','gomlek yaka':'shirt collar',
               'hakim yaka':'stand collar','sal yaka':'shawl collar',
               'yakasiz':'without collar','sifir kol':'sleeveless',
               'uzun kol':'long sleeve','kisa kol':'short sleeve',
               'yazi baskili':'text print','cicek baskili':'floral print',
               'geometrik baskili':'geometric print','logo baskili':'logo print',
               'ekose':'checked','puantiyeli':'polka dot','puantiye':'polka dot',
               'kamuflaj':'camouflage','leopar desenli':'animal print',
               'cicek desenli':'floral pattern','u yaka':'u neck',
               'fitilli kadife':'corduroy','deri gorunumlu':'faux leather','suni deri':'faux leather'}
    result = raw
    for phrase,value in sorted(phrases.items(),key=lambda pair:-len(pair[0])):
        result = re.sub(r'\b'+re.escape(phrase)+r'\b',value,result)
    result = translated(result).replace('kapusonsuz','without hood').replace('penye','jersey').replace('polar','fleece')
    if re.search(r'\bdik yaka\b',raw):
        result += ' stand collar'
    return result


FABRIC_HINTS = {'triko':'knitted','triko gorunumlu':'knitted','interlok':'smooth',
               'dalgic kumasi':'smooth','poplin':'smooth','oxford':'smooth','kanvas':'smooth',
               'penye':'smooth','ribana':'ribbed','kaskorse':'ribbed','kadife':'velvet_like',
               'denim':'denim','denim gorunumlu':'denim','saten':'shiny_satin_like',
               'suni deri':'leather_like','polar':'fleece_fuzzy','pelus':'fleece_fuzzy',
               'havlu kumas':'terry'}


def fabric_hint(name,description,properties):
    raw=folded(name+' '+description+' '+str(properties.get('Kumaş','')))
    if re.search(r'\bfitilli kadife\b',raw):
        return 'corduroy'
    fabric=extract.extract_fabric(source_text(raw))
    declared=FABRIC_HINTS.get(folded(str(properties.get('Kumaş',''))),'unknown')
    if declared=='ribbed' and fabric in ('unknown','knitted'):
        return declared
    return declared if fabric=='unknown' else fabric


def attribute_disagreements(name,description,garment):
    functions={'scraped_pattern':extract.extract_pattern}
    if garment not in ('trousers','sweatpants'):
        functions.update(scraped_neckline=extract.extract_neckline,scraped_collar=extract.extract_collar,
                         scraped_sleeve=extract.extract_sleeve,scraped_hood=extract.extract_hood)
    a,b=source_text(name),source_text(description)
    issues=[]
    for feature,function in functions.items():
        title_value,description_value=function(a),function(b)
        if title_value!='unknown' and description_value!='unknown' and title_value!=description_value:
            issues.append(dict(feature=feature,title_value=title_value,description_value=description_value))
    return issues


def product_row(candidate, details):
    item = candidate['item']
    props = details.get('properties', {})
    name = details.get('name') or item.get('ProductDescription') or ''
    garment = garment_type(name)
    if garment is None:
        return None
    row = dict.fromkeys(PRODUCT_COLUMNS, 'unknown')
    row.update(product_id='lcw_' + candidate['reference'].lower(), source='lcw',
               product_url=urljoin(SITE, item['SeoUrl']), scraped_type=garment)
    color = details.get('color') or item.get('Color')
    if color:
        row['scraped_colors'] = json.dumps([color], ensure_ascii=False)
    text = source_text(name + ' ' + details.get('description', '') + ' ' + ' '.join(str(v) for v in props.values()))
    for field, function in [('neckline', extract.extract_neckline), ('collar', extract.extract_collar),
                            ('sleeve', extract.extract_sleeve), ('pattern', extract.extract_pattern),
                            ('decoration', extract.extract_decorations), ('hood', extract.extract_hood),
                            ('fit', extract.extract_fit), ('fabric', extract.extract_fabric)]:
        row['scraped_' + field] = function(text)
    fit = folded(str(props.get('Kalıp', '')))
    for pattern, label in [('oversize|oversized', 'oversized'), ('loose|bol', 'loose'), ('relax|rahat', 'relaxed'),
                           ('slim|dar|skinny', 'slim'), ('regular|standart', 'regular')]:
        if re.search(r'\b(?:'+pattern+r')\b', fit):
            row['scraped_fit'] = label
            break
    pattern = folded(str(props.get('Desen', '')))
    for term, label in [('duz', 'solid'), ('cizgili', 'striped'), ('kareli|ekose', 'checked'),
                        ('puantiyeli', 'polka_dot'), ('desenli', 'patterned_other')]:
        if re.search(term, pattern):
            row['scraped_pattern'] = label
            break
    # An explicit "plain" upper-garment title is a pattern hint. Never infer it
    # from "straight leg/fit" or the absence of a print in the description.
    if row['scraped_pattern']=='unknown' and garment not in ('trousers','sweatpants'):
        if re.search(r'\bduz\b(?!\s+(?:yaka|kalip|kesim|fit|bel|paca))',folded(name)):
            row['scraped_pattern']='solid'
    row['scraped_fabric']=fabric_hint(name,details.get('description',''),props)
    row['material_composition'] = composition(details.get('compositions', []))
    if garment in ('trousers', 'sweatpants'):
        for key in ['neckline', 'collar', 'sleeve', 'hood']:
            row['scraped_' + key] = 'not_applicable'
        leg = folded(str(props.get('Paça Fiti', '')) + ' ' + name)
        for pattern, label in [('ispanyol|flared|bootcut', 'flared'), ('balon|barrel', 'barrel'),
                               ('genis paca|wideleg|wide leg|bol paca', 'wide'), ('daralan|tapered|havuc', 'tapered'),
                               ('lastikli paca|paca bantli', 'cuffed'), ('duz paca|straight', 'straight')]:
            if re.search(pattern, leg):
                row['scraped_leg_shape'] = label
                break
    else:
        row['scraped_leg_shape'] = 'not_applicable'
    for issue in attribute_disagreements(name,details.get('description',''),garment):
        if issue['feature'] in ('scraped_neckline','scraped_sleeve','scraped_hood'):
            row[issue['feature']]='unknown'
    return row


class LCWScraper(MangoScraper):
    """Reuse normalized table/checkpoint/export logic; all paths are LCW-specific."""
    def __init__(self, root=ROOT, delay=.6, refresh=False, workers=8, image_delay=.1, only_uncollected=False):
        self.root = Path(root)
        self.output = self.root / 'data/raw/lcw'
        self.cache = self.root / '.cache/lcw/collection'
        self.output.mkdir(parents=True, exist_ok=True)
        self.cache.mkdir(parents=True, exist_ok=True)
        self.delay, self.refresh, self.workers = delay, refresh, workers
        self.image_delay = image_delay
        self.only_uncollected = only_uncollected
        self.total_catalogue_candidates = 0
        self.failures = []
        self.local = threading.local()
        self.blocked_hosts = set()
        self.block_lock = threading.Lock()
        self.site_lock = threading.Lock()
        self.next_site_request = 0.0

    def request(self, url, delay=None):
        host = urlsplit(url).hostname
        if host in self.blocked_hosts:
            raise RuntimeError('Host access restricted earlier in this run; no bypass/repeated requests.')
        if not hasattr(self.local, 'session'):
            self.local.session = requests.Session(impersonate='chrome')
        for attempt in range(3):
            time.sleep((self.delay if delay is None else delay) * (attempt + 1))
            if host=='www.lcw.com':
                # Bound HTML request starts independently of static CDN workers.
                with self.site_lock:
                    pause=max(0,self.next_site_request-time.monotonic())
                    if pause:
                        time.sleep(pause)
                    self.next_site_request=time.monotonic()+.3
            if host in self.blocked_hosts:
                raise RuntimeError('Host access restricted earlier in this run.')
            try:
                response = self.local.session.get(url, timeout=40)
                if response.status_code in (401, 403):
                    with self.block_lock:
                        self.blocked_hosts.add(host)
                    raise RuntimeError(f'Access restricted ({response.status_code}); stopping requests to {host}.')
                if response.status_code == 429:
                    pause = response.headers.get('Retry-After', '30')
                    time.sleep(min(60, int(pause) if pause.isdigit() else 30))
                    if attempt < 2:
                        continue
                    with self.block_lock:
                        self.blocked_hosts.add(host)
                if response.status_code >= 500 and attempt < 2:
                    continue
                response.raise_for_status()
                return response.content
            except requests.RequestsError:
                if attempt == 2:
                    raise
        raise RuntimeError('Request failed: ' + url)

    def catalogue_page(self, category, page):
        sex, kind, slug = category
        url = SITE + '/' + slug + (f'?sayfa={page}' if page != 1 else '')
        path = self.cache / ('catalog_v2_' + hashlib.sha256(url.encode()).hexdigest() + '.json')
        if path.exists() and not self.refresh:
            result = json.loads(path.read_text(encoding='utf-8'))
        else:
            # Reuse same-day research snapshots when available.
            research_kind = 'jeans' if '-jean-' in slug else kind
            research = self.root / '.cache/lcw' / (sex + '_' + research_kind + (f'_page{page}' if page != 1 else '') + '.json')
            if research.exists() and not self.refresh:
                original = json.loads(research.read_text(encoding='utf-8'))
                result = catalogue_data(original)
            else:
                result = listing(self.request(url).decode('utf-8'))
            if result['page'] != page:
                raise ValueError(f'Requested page {page} but source returned page {result["page"]}.')
            atomic_json(path, result)
        if result['page'] != page:
            raise ValueError('Cached pagination mismatch')
        return result

    def collect(self, gender=None):
        candidates, reports = {}, []
        categories = [c for c in CATEGORIES if not gender or c[0] == gender]

        def merge(category, data, report):
            report['pages'].append(dict(page=data['page'], items=data['entry_count'], own_items=len(data['items'])))
            report['total_pages'] = max(report['total_pages'], data['page_count'])
            for index, item in enumerate(data['items']):
                if not item.get('SeoUrl'):
                    item['SeoUrl']=item.get('ModelUrl')
                if not item.get('ModelId') or not item.get('SeoUrl') or not item.get('OptionId'):
                    continue
                ref = reference(item)
                rank = (CATEGORIES.index(category), data['page'], index)
                entry = candidates.setdefault(ref, dict(reference=ref, gender=category[0], item=item,
                                                        selection_rank=rank, categories=[]))
                if rank < entry['selection_rank']:
                    entry.update(item=item, gender=category[0], selection_rank=rank)
                url = SITE + '/' + category[2]
                if url not in entry['categories']:
                    entry['categories'].append(url)

        with ThreadPoolExecutor(max_workers=min(4, self.workers)) as pool:
            jobs = {pool.submit(self.catalogue_page, cat, 1): cat for cat in categories}
            for future in as_completed(jobs):
                cat = jobs[future]
                try:
                    data = future.result()
                    report = dict(url=SITE+'/'+cat[2], gender=cat[0], expected_type=cat[1],
                                  total_items=data['item_count'], total_pages=data['page_count'], pages=[])
                    reports.append(report)
                    merge(cat, data, report)
                except Exception as error:
                    self.failures.append(dict(stage='category', url=SITE+'/'+cat[2], error=str(error)))
            by_url = {r['url']:r for r in reports}
            pending = [(cat, n) for cat in categories if SITE+'/'+cat[2] in by_url
                       for n in range(2, by_url[SITE+'/'+cat[2]]['total_pages']+1)]
            attempted = set()
            while pending:
                attempted.update((cat[2],n) for cat,n in pending)
                jobs = {pool.submit(self.catalogue_page, cat, n):(cat,n) for cat,n in pending}
                for future in as_completed(jobs):
                    cat, n = jobs[future]
                    try:
                        data = future.result()
                        merge(cat, data, by_url[SITE+'/'+cat[2]])
                    except Exception as error:
                        self.failures.append(dict(stage='category_page', url=SITE+'/'+cat[2], page=n, error=str(error)))
                        LOG.warning('Category page failed %s %s: %s', cat[2], n, error)
                pending = [(cat,n) for cat in categories if SITE+'/'+cat[2] in by_url
                           for n in range(2, by_url[SITE+'/'+cat[2]]['total_pages']+1)
                           if n not in {p['page'] for p in by_url[SITE+'/'+cat[2]]['pages']}
                           and (cat[2],n) not in attempted]
                # Failed pages are reported, never retried indefinitely.
                if self.blocked_hosts:
                    break
        for report in reports:
            report['pages'].sort(key=lambda p:p['page'])
            report['coverage_complete'] = {p['page'] for p in report['pages']} == set(range(1,report['total_pages']+1))
            LOG.info('Catalogue %s %s: %s/%s pages', report['gender'], report['expected_type'], len(report['pages']), report['total_pages'])
        atomic_json(self.cache/'candidates.json', candidates)
        atomic_json(self.cache/'catalogue_reports.json', reports)
        LOG.info('Found %s unique first-party model references', len(candidates))
        self.total_catalogue_candidates = len(candidates)
        if self.only_uncollected and (self.output/'scraped_products.csv').exists():
            with (self.output/'scraped_products.csv').open(encoding='utf-8',newline='') as stream:
                existing = {row['product_id'] for row in csv.DictReader(stream)}
            candidates = {key:row for key,row in candidates.items() if 'lcw_'+key.lower() not in existing}
            previous_path = self.output/'collection_report.json'
            if previous_path.exists():
                previous = json.loads(previous_path.read_text(encoding='utf-8'))
                self.failures.extend(f for f in previous.get('failures',[])
                                     if f['stage'] in ('detail','image','gallery') and f.get('reference') not in candidates)
            LOG.info('Uncollected-only pass: %s candidate references',len(candidates))
        return candidates, reports

    def details(self, candidate):
        path = self.cache / ('product_' + candidate['reference'] + '.json')
        if path.exists() and not self.refresh:
            cached = json.loads(path.read_text(encoding='utf-8'))
            if cached.get('option_id') == candidate['item']['OptionId']:
                return cached
        item = candidate['item']
        result = product_details(self.request(urljoin(SITE,item['SeoUrl'])).decode('utf-8'),
                                 item['OptionId'],candidate['reference'])
        atomic_json(path,result)
        return result

    def collect_product(self, candidate, max_images, download):
        item = candidate['item']
        if item.get('ProductDescription') and garment_type(item['ProductDescription']) is None:
            return None, dict(reference=candidate['reference'],name=item['ProductDescription'],reason='outside fixed taxonomy or pack')
        try:
            details = self.details(candidate)
        except Exception as error:
            self.failures.append(dict(stage='detail',reference=candidate['reference'],url=urljoin(SITE,item['SeoUrl']),error=str(error)))
            details = {}
        row = product_row(candidate,details)
        if row is None:
            return None, dict(reference=candidate['reference'],name=details.get('name'),reason='detail outside taxonomy')
        urls = details.get('images') or item.get('OptionImageUrlList') or [item.get('DefaultOptionImageUrl')]
        image_metadata = item.get('OptionImageList') or []
        synthetic = {image_key(m.get('LargeImage') or m.get('MediumImage') or '')
                     for m in image_metadata if m.get('IsAiGenerated')}
        selected = select_images([u for u in urls if u and image_key(u) not in synthetic],max_images)
        source = dict(gender=candidate['gender'],name=details.get('name') or item['ProductDescription'],
                      model_id=item['ModelId'],option_id=item['OptionId'],reference=candidate['reference'],
                      selected_color_reference=item.get('OzelKodRenkKod'),brand=item.get('Brand'),supplier_id=1,
                      retailer_color_hex=item.get('MainColorHexCode'),
                      category_urls=candidate['categories'],properties=details.get('properties',{}),
                      compositions=details.get('compositions',[]),description=details.get('description',''),
                      gallery=urls,image_metadata=image_metadata,detail_verified=bool(details),status='scraped_unreviewed')
        photos = []
        for url in selected:
            photo_id = row['product_id']+'_'+hashlib.sha256(image_key(url).encode()).hexdigest()[:10]
            photo = dict.fromkeys(PHOTO_COLUMNS,'unknown')
            photo.update(photo_id=photo_id,source='lcw',product_id=row['product_id'],image_url=url,
                         target_bbox='null',annotator='scraper',model='',image_view_status='needs_review',
                         image_view_reviewer='',presentation_status='needs_review',presentation_reviewer='',
                         source_alt='',download_status='not_requested')
            if download:
                self.download(photo)
            photos.append(photo)
        if not photos:
            self.failures.append(dict(stage='gallery',reference=candidate['reference'],error='No usable gallery URLs'))
        return (row,source,photos),None

    def download(self,row):
        path = self.root/'data/raw/images/lcw'/(row['photo_id']+'.jpg')
        path.parent.mkdir(parents=True,exist_ok=True)
        try:
            if not path.exists():
                content = self.request(row['image_url'],delay=self.image_delay)
                with tempfile.TemporaryDirectory(prefix='lcw-image-') as directory:
                    temporary = Path(directory)/'image.jpg'
                    temporary.write_bytes(content)
                    prepare_image(temporary)
                    with Image.open(temporary) as image:
                        image.verify()
                    incoming = path.with_suffix('.download')
                    try:
                        shutil.copyfile(temporary,incoming)
                        for attempt in range(8):
                            try:
                                incoming.replace(path)
                                break
                            except PermissionError:
                                if attempt==7:
                                    raise
                                time.sleep(.2*(attempt+1))
                    finally:
                        incoming.unlink(missing_ok=True)
            with Image.open(path) as image:
                row['width'],row['height']=image.size
            row.update(image_path=path.relative_to(self.root).as_posix(),download_status='downloaded',
                       sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        except Exception as error:
            row['download_status']='failed'
            self.failures.append(dict(stage='image',url=row['image_url'],error=str(error)))
            LOG.warning('Image failed %s: %s',row['photo_id'],error)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workers',type=int,default=8)
    parser.add_argument('--delay',type=float,default=.6)
    parser.add_argument('--image-delay',type=float,default=.1)
    parser.add_argument('--max-products',type=int,default=None)
    parser.add_argument('--max-images',type=int,default=4)
    parser.add_argument('--gender',choices=['women','men'])
    parser.add_argument('--no-images',action='store_true')
    parser.add_argument('--refresh',action='store_true')
    parser.add_argument('--retry-images',action='store_true')
    parser.add_argument('--only-uncollected',action='store_true',help='Process new model references without rebuilding existing records')
    parser.add_argument('--catalogue-only',action='store_true',help='Discover all model references without product/photo requests')
    args=parser.parse_args()
    if not 1<=args.workers<=16 or min(args.delay,args.image_delay)<0 or args.max_images<0 or args.max_products is not None and args.max_products<=0:
        parser.error('workers must be 1–16; limits must be positive (max-images=0 means all).')
    logging.basicConfig(level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s')
    scraper=LCWScraper(delay=args.delay,refresh=args.refresh,workers=args.workers,image_delay=args.image_delay,
                       only_uncollected=args.only_uncollected)
    if args.catalogue_only:
        candidates,reports=scraper.collect(args.gender)
        print(json.dumps(dict(candidate_models=len(candidates),categories=len(reports)),ensure_ascii=False))
    elif args.retry_images:
        scraper.retry_images(args.workers)
    else:
        scraper.run(args.max_products,args.max_images,args.gender,not args.no_images,args.workers,
                    prune_views=True,checkpoint_every=100)
        if args.only_uncollected:
            path=scraper.output/'collection_report.json'
            report=json.loads(path.read_text(encoding='utf-8'))
            report['pass_candidate_models']=report['candidate_models']
            report['candidate_models']=scraper.total_catalogue_candidates
            atomic_json(path,report)


if __name__=='__main__':
    main()
