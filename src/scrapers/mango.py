"""Mango Turkey: resumable adult catalogue collection, separate products/photos.

Run ``python -m src.scrapers.mango`` for all configured categories, without a
product limit. No annotation or combined training table is modified.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import logging
import re
import shutil
import tempfile
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin

from curl_cffi import requests
from PIL import Image

from . import attribute_extraction as extract
from .image_preprocessing import prepare_image
from .io_utils import atomic_csv as _atomic_csv, atomic_json as _atomic_json

ROOT = Path(__file__).resolve().parents[2]
SITE = 'https://shop.mango.com'
API = 'https://api.shop.mango.com/cs/product-lists-drive-thru/v2/channels/shop/countries/tr/catalogs/'
LOG = logging.getLogger('mango')
CATEGORIES = [
    ('women', 'tshirt', 'kadin/tisort/8e23bdfb'),
    ('women', 'shirt', 'kadin/gomlekler-ve-bluzlar/gomlek/f738c04a'),
    ('women', 'sweater', 'kadin/kazaklar-ve-hırkalar/kazak/b4bc95e0'),
    ('women', 'sweatshirt', 'kadin/kazaklar-ve-hırkalar/sweatshirtler/6a947b5e'),
    ('women', 'trousers', 'kadin/pantolon/0bf28b3b'),
    ('women', 'trousers', 'kadin/jean/164d8c42'),
    ('men', 'tshirt', 'erkek/tisort/05a59413'),
    ('men', 'shirt', 'erkek/gomlek/85ceefeb'),
    ('men', 'sweater', 'erkek/hırka-ve-kazak/kazak/6f7ace43'),
    ('men', 'sweatshirt', 'erkek/sweatshirt/f0789c5b'),
    ('men', 'trousers', 'erkek/pantolon/b126cc9c'),
    ('men', 'trousers', 'erkek/jean/2402cc2c'),
    ('men', 'sweatpants', 'erkek/pantolon/jogger-tarz/5faaf818'),
]
PRODUCT_COLUMNS = ['product_id', 'source', 'product_url', 'scraped_type',
                   'scraped_colors', 'scraped_neckline', 'scraped_collar',
                   'scraped_sleeve', 'scraped_pattern', 'scraped_decoration',
                   'scraped_hood', 'scraped_fit', 'scraped_fabric',
                   'material_composition', 'scraped_leg_shape']
PHOTO_COLUMNS = ['photo_id', 'source', 'product_id', 'image_url', 'image_path',
                 'width', 'height', 'target_bbox', 'annotator', 'model',
                 'image_view', 'image_view_status', 'image_view_reviewer',
                 'presentation', 'presentation_status', 'presentation_reviewer',
                 'source_alt', 'download_status', 'sha256']


def persist(writer, *args):
    # Windows/OneDrive can briefly deny replacing a file after an otherwise
    # successful write. Keep atomic writes and retry the transient lock.
    for attempt in range(8):
        try:
            return writer(*args)
        except PermissionError:
            if attempt == 7:
                raise
            time.sleep(.2 * (attempt + 1))


def atomic_csv(*args):
    return persist(_atomic_csv, *args)


def atomic_json(*args):
    return persist(_atomic_json, *args)


def folded(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.lower().replace('ı', 'i'))
                   if not unicodedata.combining(c))


def flight_objects(html):
    """Read public Next.js hydration data; ignore module references, never eval JS."""
    for match in re.finditer(r'<script\b[^>]*>(.*?)</script\s*>', html, re.DOTALL | re.IGNORECASE):
        text = match.group(1).strip()
        prefix = 'self.__next_f.push('
        if not text.startswith(prefix):
            continue
        try:
            chunk = json.loads(text[len(prefix):].rstrip(';')[:-1])
        except (ValueError, TypeError):
            continue
        if len(chunk) < 2 or not isinstance(chunk[1], str):
            continue
        for line in chunk[1].splitlines():
            try:
                yield json.loads(line.split(':', 1)[1])
            except (ValueError, IndexError):
                continue


def dictionaries(obj):
    if isinstance(obj, dict):
        yield obj
        for value in obj.values():
            yield from dictionaries(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from dictionaries(value)


def catalogue_info(html):
    for obj in flight_objects(html):
        for data in dictionaries(obj):
            if data.get('catalogId') and isinstance(data.get('pagination'), dict):
                return data['catalogId'], data['pagination']
    raise ValueError('Catalogue ID/pagination not found; refusing to collect only visible cards.')


def product_info(html, reference):
    matches = []
    for obj in flight_objects(html):
        for data in dictionaries(obj):
            if str(data.get('reference')) == reference and isinstance(data.get('colors'), list):
                matches.append(data)
    if not matches:
        raise ValueError(f'Product hydration missing for {reference}')
    # The same page can repeat the product in a larger recommendation payload
    # that lacks PDP descriptions and media. Prefer the actual detailed record.
    return max(matches, key=lambda p: (
        sum(bool(c.get('description')) for c in p['colors']),
        sum(len(look.get('media', [])) for c in p['colors'] for look in c.get('looks', {}).values()),
        len(json.dumps(p))))


def classify(product):
    """Use the garment's name/family, not a mixed retail category or outfit text."""
    local = folded(product.get('name', ''))
    name = folded(product.get('nameEn', ''))
    if re.search(r'\b(pack|multipack|paket)\b|\b[23456789][ -]?(?:li|lu)\b', local + ' ' + name):
        return None
    if re.search(r'\b(bluz|hirka|elbise|etek|sort|ceket|body|tulum)\b', local):
        return None
    # Mango sometimes translates a Turkish "gömlek" as English "blouse".
    # Keep the local store's explicit garment noun authoritative; a shirt collar
    # on a sweater must not change the sweater into a shirt.
    for pattern, garment in [(r'\besofman\b', 'sweatpants'),
                              (r'\bsweatshirt\b', 'sweatshirt'),
                              (r'\btisort\b', 'tshirt'),
                              (r'\b(kazak|kazagi)\b', 'sweater'),
                              (r'\b(gomlek|gomlegi)\b', 'shirt'),
                              (r'\b(pantolon|pantolonu|jean|jeans|jogger)\b', 'trousers')]:
        if re.search(pattern, local):
            return garment
    if re.search(r'\b(cardigan|hirka|blouse|bluz|dress|elbise|skirt|etek|shorts|sort|jacket|ceket)\b', name):
        return None
    if re.search(r'\b(pack|multipack|paket)\b|\b[23456789][ -]?(?:li|lu)\b', name):
        return None
    if re.search(r'\b(sweatpants|tracksuit|esofman)\b', name):
        return 'sweatpants'
    if re.search(r'\b(sweatshirt|hoodie)\b', name):
        return 'sweatshirt'
    if re.search(r'\b(t-shirt|tshirt|tisort|polo|tank top)\b', name):
        return 'tshirt'
    if re.search(r'\b(shirt|overshirt|gomlek)\b', name):
        return 'shirt'
    if re.search(r'\b(sweater|jumper|pullover|kazak)\b', name):
        return 'sweater'
    if re.search(r'\b(trousers|pants|jeans|pantolon|jean|jogger)\b', name):
        # Jogger describes a silhouette; it does not prove sweatshirt fabric.
        return 'trousers'
    return None


TRANSLATIONS = {
    'pamuk': 'cotton', 'viskoz': 'viscose', 'elastan': 'elastane',
    'poliamid': 'polyamide', 'polyamid': 'polyamide', 'keten': 'linen', 'yun': 'wool',
    'ipek': 'silk', 'akrilik': 'acrylic', 'kaśmir': 'cashmere',
    'kasmir': 'cashmere', 'liyosel': 'lyocell',
    'kayik yaka': 'boat neck', 'yuvarlak yaka': 'round neck',
    'bisiklet yaka': 'crew neck', 'v yaka': 'v neck', 'kare yaka': 'square neck',
    'dik yaka': 'high neck', 'uzun kollu': 'long sleeve',
    'kisa kollu': 'short sleeve', 'kolsuz': 'sleeveless',
    'kapusonlu': 'hooded', 'cizgili': 'striped', 'kareli': 'checked',
    'ribana': 'ribbed', 'kadife': 'velvet', 'saten': 'satin',
    'vucuda oturan': 'slim fit', 'duz kesim': 'straight fit',
}


def translated(text):
    text = folded(text)
    for source, target in TRANSLATIONS.items():
        text = re.sub(r'\b' + re.escape(source) + r'\b', target, text)
    return text


def description(color):
    desc = color.get('description', {})
    return ' '.join(desc.get('bullets', []) + [desc.get('long', '')]) if isinstance(desc, dict) else ''


def product_row(product, color, garment):
    text = translated(product.get('nameEn', '') + ' ' + description(color))
    row = dict.fromkeys(PRODUCT_COLUMNS, 'unknown')
    row.update(product_id='mango_' + str(product['reference']), source='mango',
               product_url=urljoin(SITE, product['url']) + '/' + color['id'] + '/00',
               scraped_type=garment, scraped_colors=json.dumps([color['label']], ensure_ascii=False))
    for field, function in [('neckline', extract.extract_neckline), ('collar', extract.extract_collar),
                            ('sleeve', extract.extract_sleeve), ('pattern', extract.extract_pattern),
                            ('decoration', extract.extract_decorations), ('hood', extract.extract_hood),
                            ('fit', extract.extract_fit), ('fabric', extract.extract_fabric)]:
        row['scraped_' + field] = function(text)
    # The first composition is the outer/main fabric; keep all sections in source metadata.
    compositions = color.get('compositions', [])
    row['material_composition'] = extract.extract_composition(translated(compositions[0])) if compositions else 'unknown'
    if row['material_composition'] != 'unknown':
        parsed = json.loads(row['material_composition'])
        if sum(item['percent'] for item in parsed) != 100:
            # Partial or multiple fabric sections are not a complete main composition.
            row['material_composition'] = 'unknown'
    if garment in ('trousers', 'sweatpants'):
        for field in ('neckline', 'collar', 'sleeve', 'hood'):
            row['scraped_' + field] = 'not_applicable'
        for pattern, value in [(r'\b(barrel|balon)\b', 'barrel'),
                               (r'\b(flared|bootcut|ispanyol)\b', 'flared'),
                               (r'\b(wide.leg|genis paca)\b', 'wide'),
                               (r'\b(tapered|daralan paca)\b', 'tapered'),
                               (r'\b(straight|duz paca)\b', 'straight')]:
            if re.search(pattern, text):
                row['scraped_leg_shape'] = value
                break
    else:
        row['scraped_leg_shape'] = 'not_applicable'
    return row


def photo_hints(alt):
    text = folded(alt)
    view = 'back' if re.search(r'arkadan|arkasi|back view|rear view', text) else 'unknown'
    if re.search(r'onden|on gorunum|front view', text):
        view = 'front'
    elif re.search(r'yandan|yan gorunum|side view', text):
        view = 'side'
    presentation = 'unknown'
    if 'modelsiz' in text or 'unworn' in text:
        presentation = 'product_only'
    elif 'model uzerinde' in text or 'on model' in text:
        presentation = 'model'
    elif 'askida' in text or 'on hanger' in text:
        presentation = 'hanger'
    return view, presentation


def all_media(color):
    images = {}
    for look in color.get('looks', {}).values():
        for media in look.get('media', []):
            if media.get('format') == 'IMAGE' and media.get('src'):
                images.setdefault(media['src'], media)
        if not look.get('media'):
            for code, media in look.get('images', {}).items():
                if media.get('img'):
                    url = urljoin('https://media.mango.com', media['img'])
                    images.setdefault(url, dict(src=url, alt=media.get('alt', ''),
                                                type=code, format='IMAGE'))
    return list(images.values())


def gallery(color):
    # Explicit close-ups are retained in cached source data but not whole-garment samples.
    eligible = [m for m in all_media(color) if not re.search(
        r'yakin cekim|urun detayi|kumas detayi|close.up|detail shot|texture detail|portrait|portre',
        folded(m.get('alt', '')))]
    # Mango's 900 asset is useful to include as a candidate, not a trusted label:
    # its alt text may describe a back view or an unworn garment. Review decides.
    return sorted(eligible, key=lambda m: (0 if 'modelsiz' in folded(m.get('alt', '')) else
                                          1 if m.get('type') == '900' else 2))


def deduplicate_photos(rows):
    """Different asset URLs can serve identical bytes; keep one per model."""
    kept, seen, dropped = [], {}, []
    for row in sorted(rows, key=lambda r: (r['product_id'],
                     r.get('image_view', 'unknown') == 'unknown',
                     r.get('presentation', 'unknown') == 'unknown', r['photo_id'])):
        digest = row.get('sha256')
        key = (row['product_id'], digest)
        if row.get('download_status') == 'downloaded' and digest and digest != 'unknown':
            if key in seen:
                dropped.append(dict(photo_id=row['photo_id'], duplicate_of=seen[key], product_id=row['product_id']))
                continue
            seen[key] = row['photo_id']
        kept.append(row)
    return kept, dropped


class MangoScraper:
    def __init__(self, root=ROOT, delay=1.0, refresh=False):
        self.root = Path(root)
        self.output = self.root / 'data/raw/mango'
        self.cache = self.root / '.cache/mango/responses'
        self.cache.mkdir(parents=True, exist_ok=True)
        self.output.mkdir(parents=True, exist_ok=True)
        self.delay, self.refresh = delay, refresh
        self.session = requests.Session(impersonate='chrome')
        self.failures = []

    def fetch(self, url):
        key = self.cache / (hashlib.sha256(url.encode()).hexdigest() + '.txt')
        if key.exists() and not self.refresh:
            return key.read_text(encoding='utf-8')
        for attempt in range(3):
            time.sleep(self.delay * (attempt + 1))
            response = self.session.get(url, timeout=45)
            if response.status_code in (403, 429):
                raise RuntimeError(f'Access restricted ({response.status_code}); stopping this request, no bypass.')
            if response.status_code >= 500 and attempt < 2:
                continue
            response.raise_for_status()
            # All source pages are UTF-8, independent of terminal code page.
            text = response.content.decode('utf-8')
            key.write_text(text, encoding='utf-8')
            return text
        raise RuntimeError('Request failed: ' + url)

    def collect(self, gender=None):
        candidates, categories = {}, []
        for sex, expected, path in CATEGORIES:
            if gender and sex != gender:
                continue
            url = SITE + '/tr/tr/c/' + path
            try:
                catalog, pagination = catalogue_info(self.fetch(url))
                report = dict(url=url, gender=sex, expected_type=expected, catalog=catalog,
                              ssr_total_items=pagination['totalItems'], total_items=pagination['totalItems'],
                              total_pages=pagination['totalPages'], pages=[])
                categories.append(report)
                page = 1
                while page <= report['total_pages']:
                    payload = json.loads(self.fetch(API + catalog + f'?languageIso=tr&page={page}'))
                    # Availability can change between SSR and the live catalogue API.
                    report['total_pages'] = payload.get('totalPages', report['total_pages'])
                    report['total_items'] = payload.get('totalItems', report['total_items'])
                    items = payload.get('items', [])
                    if not isinstance(items, list) or not items and payload.get('totalItems', 0):
                        raise ValueError('Nonempty catalogue returned no items')
                    report['pages'].append(dict(page=page, items=len(items)))
                    for item in items:
                        if not item.get('productId') or not item.get('colorId'):
                            continue
                        reference = str(item['productId'])
                        candidate = candidates.setdefault(reference, dict(reference=reference, gender=sex,
                            color=str(item['colorId']), categories=[]))
                        if url not in candidate['categories']:
                            candidate['categories'].append(url)
                    page += 1
                report['coverage_complete'] = sum(p['items'] for p in report['pages']) == report['total_items']
                LOG.info('Catalogue %s %s: %s pages, %s listed variants', sex, expected,
                         len(report['pages']), sum(p['items'] for p in report['pages']))
            except Exception as error:
                self.failures.append(dict(stage='category', url=url, error=str(error)))
                LOG.exception('Category failed: %s', url)
        return candidates, categories

    def download(self, row):
        path = self.root / 'data/raw/images/mango' / (row['photo_id'] + '.jpg')
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            if not path.exists():
                time.sleep(self.delay)
                response = self.session.get(row['image_url'] + '?wid=512', timeout=45)
                response.raise_for_status()
                # Preprocess outside OneDrive: its synchronizer can temporarily lock
                # the intermediate file while Pillow atomically replaces it.
                with tempfile.TemporaryDirectory(prefix='mango-image-') as directory:
                    temporary = Path(directory) / 'image.jpg'
                    temporary.write_bytes(response.content)
                    prepare_image(temporary)
                    with Image.open(temporary) as image:
                        image.verify()
                    incoming = path.with_suffix('.download')
                    try:
                        shutil.copyfile(temporary, incoming)
                        for attempt in range(5):
                            try:
                                incoming.replace(path)
                                break
                            except PermissionError:
                                if attempt == 4:
                                    raise
                                time.sleep(.2 * (attempt + 1))
                    finally:
                        incoming.unlink(missing_ok=True)
            with Image.open(path) as image:
                row['width'], row['height'] = image.size
            row.update(image_path=path.relative_to(self.root).as_posix(), download_status='downloaded',
                       sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        except Exception as error:
            row['download_status'] = 'failed'
            self.failures.append(dict(stage='image', url=row['image_url'], error=str(error)))
            LOG.warning('Image failed: %s: %s', row['photo_id'], error)

    def retry_images(self, workers=4):
        """Retry missing images without fetching catalogues or rebuilding records."""
        path = self.output / 'photos.csv'
        with path.open(encoding='utf-8', newline='') as stream:
            photos = list(csv.DictReader(stream))
        pending = [r for r in photos if r['download_status'] != 'downloaded'
                   or not (self.root / r['image_path']).is_file()]
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(self.download, pending))
        photos, duplicate_aliases = deduplicate_photos(photos)
        atomic_csv(path, PHOTO_COLUMNS, photos)
        report_path = self.output / 'collection_report.json'
        report = json.loads(report_path.read_text(encoding='utf-8'))
        report['downloaded'] = sum(r['download_status']=='downloaded' for r in photos)
        report['photos'] = len(photos)
        aliases = {item['photo_id']: item for item in report.get('duplicate_photo_aliases', [])}
        aliases.update((item['photo_id'], item) for item in duplicate_aliases)
        report['duplicate_photo_aliases'] = list(aliases.values())
        remaining = {r['image_url'] for r in photos if r['download_status'] != 'downloaded'}
        report['failures'] = [f for f in report['failures']
                              if f['stage'] != 'image' or f['url'] in remaining]
        report['image_retry'] = dict(attempted=len(pending), remaining=len(remaining))
        atomic_json(report_path, report)
        LOG.info('Image retry: %s attempted, %s remaining', len(pending), len(remaining))

    def collect_product(self, candidate, max_images, download):
        reference = candidate['reference']
        sex = 'kadin' if candidate['gender']=='women' else 'erkek'
        url = f'{SITE}/tr/tr/p/{sex}/{reference}/{candidate["color"]}/00'
        try:
            product = product_info(self.fetch(url), reference)
            garment = classify(product)
            if garment is None:
                return None, dict(reference=reference, name=product.get('name'), reason='outside fixed taxonomy or multipack')
            color = next((c for c in product['colors'] if str(c['id'])==candidate['color']), None)
            if color is None:
                raise ValueError('Requested product color missing; refusing mismatched images/metadata')
            row = product_row(product, color, garment)
            selected = gallery(color)
            if max_images:
                selected = selected[:max_images]
            if not selected:
                # Product metadata/links still have value even when no usable
                # whole-garment photo exists; never invent a photo or discard it.
                self.failures.append(dict(stage='gallery', reference=reference, url=url,
                                          error='No whole-garment gallery images found'))
            source = dict(gender=candidate['gender'],
                name=product.get('name'), name_en=product.get('nameEn'), color_id=color['id'],
                color_label=color.get('label'), retailer_rgb=color.get('rgb'),
                description=color.get('description'), compositions=color.get('compositions', []),
                category_urls=candidate['categories'], gallery=all_media(color),
                status='scraped_unreviewed')
            rows = []
            for media in selected:
                image_url = media['src'].split('?')[0]
                photo_id = row['product_id'] + '_' + hashlib.sha256(image_url.encode()).hexdigest()[:10]
                photo = dict.fromkeys(PHOTO_COLUMNS, 'unknown')
                view, presentation = photo_hints(media.get('alt', ''))
                photo.update(photo_id=photo_id, source='mango', product_id=row['product_id'],
                    image_url=image_url, target_bbox='null', annotator='scraper', model='',
                    image_view=view, image_view_status='needs_review', image_view_reviewer='',
                    presentation=presentation, presentation_status='needs_review', presentation_reviewer='',
                    source_alt=media.get('alt', ''), download_status='not_requested')
                if download:
                    self.download(photo)
                rows.append(photo)
            return (row, source, rows), None
        except Exception as error:
            self.failures.append(dict(stage='product', reference=reference, url=url, error=str(error)))
            LOG.warning('Product failed %s: %s', reference, error)
            return None, None

    def run(self, max_products=None, max_images=4, gender=None, download=True, workers=4, prune_views=False, checkpoint_every=5):
        candidates, category_reports = self.collect(gender)
        products, photos, provenance, skipped = {}, {}, {}, []
        # Merge existing records on limited runs; never wipe other collected categories.
        for filename, target, key in [('scraped_products.csv', products, 'product_id'),
                                      ('photos.csv', photos, 'photo_id')]:
            path = self.output / filename
            if path.exists():
                with path.open(encoding='utf-8', newline='') as stream:
                    target.update((r[key], r) for r in csv.DictReader(stream))
        source_path = self.output / 'source_metadata.json'
        if source_path.exists():
            provenance = json.loads(source_path.read_text(encoding='utf-8'))
        duplicate_aliases = {}
        previous_report = self.output / 'collection_report.json'
        if previous_report.exists():
            duplicate_aliases.update((item['photo_id'], item) for item in
                json.loads(previous_report.read_text(encoding='utf-8')).get('duplicate_photo_aliases', []))

        def checkpoint():
            unique, aliases = deduplicate_photos(photos.values())
            photos.clear()
            photos.update((r['photo_id'], r) for r in unique)
            duplicate_aliases.update((item['photo_id'], item) for item in aliases)
            atomic_csv(self.output / 'scraped_products.csv', PRODUCT_COLUMNS, sorted(products.values(), key=lambda r:r['product_id']))
            atomic_csv(self.output / 'photos.csv', PHOTO_COLUMNS, sorted(photos.values(), key=lambda r:r['photo_id']))
            atomic_json(source_path, provenance)
            atomic_json(self.output / 'collection_report.json', dict(
                collected_at=datetime.now(timezone.utc).isoformat(), candidate_models=len(candidates),
                products=len(products), photos=len(photos), downloaded=sum(r['download_status']=='downloaded' for r in photos.values()),
                counts=dict(Counter(provenance[r['product_id']]['gender'] + '/' + r['scraped_type'] for r in products.values())),
                categories=category_reports, skipped=skipped, failures=self.failures,
                duplicate_photo_aliases=list(duplicate_aliases.values()),
                max_images_per_model=max_images, max_products=max_products))

        todo = list(candidates.values())
        if max_products is not None:
            # A deterministic candidate cap: exclusions may make the accepted count smaller.
            todo = todo[:max_products]
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(self.collect_product, candidate, max_images, download) for candidate in todo]
            for index, future in enumerate(as_completed(futures), 1):
                result, exclusion = future.result()
                if exclusion:
                    skipped.append(exclusion)
                if result:
                    row, source, photo_rows = result
                    products[row['product_id']] = row
                    provenance[row['product_id']] = source
                    if prune_views:
                        selected_ids = {photo['photo_id'] for photo in photo_rows}
                        for photo_id in list(photos):
                            if photos[photo_id]['product_id'] == row['product_id'] and photo_id not in selected_ids:
                                del photos[photo_id]
                    for photo in photo_rows:
                        # A link-only rerun must not erase an existing downloaded image.
                        old = photos.get(photo['photo_id'])
                        if old and old['download_status']=='downloaded' and not download:
                            for key in ('image_path','width','height','sha256','download_status'):
                                photo[key] = old[key]
                        photos[photo['photo_id']] = photo
                    LOG.info('%s/%s %s %s %s (%s photos)', index, len(todo), row['product_id'],
                             source['gender'], row['scraped_type'], len(photo_rows))
                if index % checkpoint_every == 0 or index == 1:
                    checkpoint()
        checkpoint()
        LOG.info('Finished: %s products, %s photos, %s failures', len(products), len(photos), len(self.failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--max-products', type=int, default=None, help='Default: no product cap')
    parser.add_argument('--max-images', type=int, default=4, help='Per model, 0 means all non-detail gallery photos')
    parser.add_argument('--gender', choices=['women', 'men'])
    parser.add_argument('--no-images', action='store_true')
    parser.add_argument('--refresh', action='store_true', help='Refresh cached HTML/catalogue responses')
    parser.add_argument('--retry-images', action='store_true', help='Only retry missing photo downloads')
    parser.add_argument('--prune-views', action='store_true', help='Remove older extra photo rows for reprocessed products')
    parser.add_argument('--delay', type=float, default=1.0)
    parser.add_argument('--workers', type=int, default=4, help='Bounded concurrent product requests (1-8)')
    args = parser.parse_args()
    if args.max_products is not None and args.max_products <= 0 or args.max_images < 0 or args.delay < 0:
        parser.error('Limits must be positive; max-images=0 means all.')
    if not 1 <= args.workers <= 8:
        parser.error('workers must be between 1 and 8')
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    scraper = MangoScraper(delay=args.delay, refresh=args.refresh)
    if args.retry_images:
        scraper.retry_images(args.workers)
    else:
        scraper.run(args.max_products, args.max_images, args.gender, not args.no_images, args.workers, args.prune_views)


if __name__ == '__main__':
    main()
