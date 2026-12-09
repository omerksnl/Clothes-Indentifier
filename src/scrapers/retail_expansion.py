"""Collect public Koton, DeFacto and Loft listings into the raw product/photo schema."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import threading
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit

import requests
from bs4 import BeautifulSoup, UnicodeDammit
from PIL import Image

from . import attribute_extraction as extract
from .image_preprocessing import prepare_image
from .mango import ROOT, PRODUCT_COLUMNS, PHOTO_COLUMNS, atomic_csv, atomic_json, classify, folded, translated

SITES = {'koton': 'https://www.koton.com', 'defacto': 'https://www.defacto.com.tr',
         'loft': 'https://www.loft.com.tr'}
PRIORITY = ['sweatpants', 'sweater', 'sweatshirt', 'tshirt', 'shirt', 'trousers']
SLUGS = {'sweatpants': 'esofman-alti', 'sweater': 'kazak', 'sweatshirt': 'sweatshirt',
         'tshirt': 'tisort', 'shirt': 'gomlek', 'trousers': 'pantolon'}


def compact(url):
    if 'ktnimg' in url:
        if '_size' in url:
            return re.sub(r'_size\d+x\d+(?:_cropCenter)?', '_size354x464', url)
        return re.sub(r'\.(jpg|jpeg)(?=\?|$)', r'_size354x464.\1', url, flags=re.I)
    if 'img-loft' in url:
        if '/mnresize/' in url:
            return re.sub(r'/mnresize/\d+/-/', '/mnresize/384/-/', url)
        p = urlsplit(url)
        return urlunsplit((p.scheme, p.netloc, '/mnresize/384/-' + p.path, p.query, ''))
    if 'dfcdn.defacto.com.tr' in url:
        return re.sub(r'(https://dfcdn\.defacto\.com\.tr)/\d+/', r'\1/410/', url)
    return url


def image_key(url):
    p = urlsplit(url)
    path = re.sub(r'/mnresize/\d+/-/', '/', p.path)
    path = re.sub(r'_size\d+x\d+(?:_cropCenter)?', '', path)
    if 'dfcdn.defacto.com.tr' in p.netloc:
        path = re.sub(r'^/\d+/', '/410/', path)
    return urlunsplit((p.scheme, p.netloc, path, '', ''))


class Http:
    def __init__(self):
        self.lock = threading.Lock()
        self.local = threading.local()
        self.next = {}
        self.blocked = set()
        self.server_errors = Counter()

    def get(self, url, image=False):
        host = urlsplit(url).netloc
        with self.lock:
            if host in self.blocked:
                raise RuntimeError('Host stopped after denial, rate limit or repeated server errors: ' + host)
            now = time.monotonic()
            start = max(now, self.next.get(host, now))
            self.next[host] = start + (.05 if image else .3)
        time.sleep(max(0, start - time.monotonic()))
        if not hasattr(self.local, 'session'):
            self.local.session = requests.Session()
        response = self.local.session.get(url, timeout=(10, 10 if image else 25))
        with self.lock:
            if response.status_code >= 500 and not image:
                self.server_errors[host] += 1
            else:
                self.server_errors[host] = 0
            if response.status_code in (401, 403, 429) or (not image and self.server_errors[host] >= 5):
                self.blocked.add(host)
        response.raise_for_status()
        return response

    def html(self, url):
        r = self.get(url)
        return UnicodeDammit(r.content, is_html=True).unicode_markup


def category_urls(brand, home):
    if brand != 'loft':
        return [(gender, kind, SITES[brand] + '/' + prefix + '-' +
                 (slug + '-suveter' if brand == 'koton' and kind == 'sweater' else
                  't-shirt' if brand == 'defacto' and kind == 'tshirt' else slug) +
                 ('/' if brand == 'koton' else ''))
                for kind in PRIORITY for gender, prefix in [('women', 'kadin'), ('men', 'erkek')]
                for slug in [SLUGS[kind]]]
    links = sorted({urljoin(SITES[brand], a['href']) for a in BeautifulSoup(home, 'html.parser').select('a[href]')
                    if '/c/' in a['href'] and '?' not in a['href']})
    result = []
    for kind in PRIORITY:
        for gender, prefix in [('women', 'kadin'), ('men', 'erkek')]:
            for url in links:
                if re.search(r'/(?:outlet-)?' + prefix + '-' + SLUGS[kind] + r'-\d+$', url):
                    result.append((gender, kind, url))
    return result


def parse_cards(brand, html, url):
    soup = BeautifulSoup(html, 'html.parser')
    items = []
    if brand == 'koton':
        for card in soup.select('.product-item[data-url]'):
            info = card.select_one('.js-ga4-product-item')
            if not info:
                continue
            data = json.loads(info.get_text())
            name, code = data['item_name'], data['base_code']
            images = [x.get('data-src') or x.get('src') for x in card.select('.js-images img')]
            items.append(dict(reference=code, name=name, url=urljoin(url, card['data-url']),
                              color=data.get('item_variant', '').split('|')[0], gallery=images,
                              variant=card['data-url'], taxonomy=[data.get('item_category'), data.get('item_category3')]))
    elif brand == 'defacto':
        for card in soup.select('.product-card'):
            a = card.select_one('a[data-productcode]')
            if not a:
                continue
            images = [x.get('data-src') or x.get('src') for x in a.select('img')]
            images = [u for u in images if u and re.search(r'/\d+/[^/]+\.(?:jpg|jpeg|png)', u, re.I)]
            items.append(dict(reference=a['data-productcode'], name=a.get('data-name', ''),
                              url=urljoin(url, a['href']), color=a.get('data-variant', ''), gallery=images,
                              variant=a.get('data-id', a['href']), taxonomy=a.get('data-category', '')))
    else:
        seen = set()
        for a in soup.select('a.product-name.track-link[href]'):
            if a['href'] in seen:
                continue
            seen.add(a['href'])
            items.append(dict(reference='', name=a.get('title', ''), url=urljoin(url, a['href']),
                              color='', gallery=[i.get('src') for i in a.select('img')], variant=a['href']))
    return items


def product_kind(item):
    name = item['name']
    text = folded(name)
    if re.search(r'\b(cocuk|bebek|pijama|takim|takimi|tayt|suveter|bustiyer|atlet)\b', text):
        return None
    return classify({'name': name, 'nameEn': name})


def json_product(html):
    for script in BeautifulSoup(html, 'html.parser').select('script[type="application/ld+json"]'):
        try:
            data = json.loads(script.get_text())
        except ValueError:
            continue
        for item in data if isinstance(data, list) else [data]:
            if isinstance(item, dict) and item.get('@type') == 'Product':
                return item
    raise ValueError('No public product schema')


def loft_detail(c, http, cache):
    detail_file = cache / ('detail_' + hashlib.sha256(c['url'].encode()).hexdigest() + '.json')
    try:
        if detail_file.exists():
            detail = json.loads(detail_file.read_text(encoding='utf-8'))
        else:
            detail = json_product(http.html(c['url']))
            detail = {k: detail.get(k) for k in ['sku', 'name', 'description', 'image']}
            atomic_json(detail_file, detail)
        c = {**c, 'reference': str(detail['sku']).split('_')[0],
             'description': detail.get('description', ''), 'gallery': detail.get('image') or c['gallery'],
             'selected_color_reference': detail['sku']}
        return c, None
    except Exception as error:
        return None, {'url': c['url'], 'stage': 'detail', 'error': str(error)}


def catalogue(brand, http):
    cache = ROOT / '.cache/retail_expansion' / brand
    cache.mkdir(parents=True, exist_ok=True)
    candidates, coverage, failures = {}, [], []
    home = http.html(SITES[brand] + '/') if brand == 'loft' else ''
    for gender, expected, url in category_urls(brand, home):
        seen, pages = set(), []
        page = 1
        while True:
            page_url = url if page == 1 else url + ('?pagenumber=' if brand == 'loft' else '?page=') + str(page)
            saved = cache / (hashlib.sha256(page_url.encode()).hexdigest() + '.json')
            try:
                if saved.exists():
                    result = json.loads(saved.read_text(encoding='utf-8'))
                    cards = result['cards']
                else:
                    html = http.html(page_url)
                    cards = parse_cards(brand, html, page_url)
                    result = {'url': page_url, 'cards': cards}
                    if brand == 'loft':
                        m = re.search(r'totalPages:\s*(\d+)', html)
                        result['total_pages'] = int(m[1]) if m else None
                    atomic_json(saved, result)
                variants = {c['variant'] for c in cards}
                pages.append({'page': page, 'cards': len(cards), 'new_variants': len(variants - seen)})
                if not cards or not variants - seen:
                    break
                seen.update(variants)
                if brand == 'loft':
                    with ThreadPoolExecutor(max_workers=6) as detail_pool:
                        checked = list(detail_pool.map(lambda c: loft_detail(c, http, cache),
                                                       [c for c in cards if product_kind(c)]))
                    failures.extend(error for _, error in checked if error)
                    cards = [c for c, error in checked if c]
                for c in cards:
                    kind = product_kind(c)
                    if not kind:
                        continue
                    key = brand + '_' + c['reference'].lower()
                    if key not in candidates:
                        c.update(product_id=key, gender=gender, source=brand, scraped_type=kind,
                                 category_urls=[url], detail_status='public_schema' if brand == 'loft' else 'listing_only')
                        c['gallery'] = list(dict.fromkeys(u for u in c['gallery'] if u))
                        if c['gallery']:
                            candidates[key] = c
                    elif url not in candidates[key]['category_urls']:
                        candidates[key]['category_urls'].append(url)
                if brand == 'loft' and result.get('total_pages') and page >= result['total_pages']:
                    break
                page += 1
            except Exception as error:
                failures.append({'url': page_url, 'stage': 'catalogue', 'error': str(error)})
                break
        coverage.append({'gender': gender, 'requested_type': expected, 'url': url, 'pages': pages})
        atomic_json(cache / 'catalogue.json', {'candidates': list(candidates.values()), 'coverage': coverage, 'failures': failures})
        print(brand, gender, expected, 'pages', len(pages), 'models', len(candidates), flush=True)
    return list(candidates.values()), coverage, failures


def source_row(c):
    row = dict.fromkeys(PRODUCT_COLUMNS, 'unknown')
    row.update(product_id=c['product_id'], source=c['source'], product_url=c['url'],
               scraped_type=c['scraped_type'], scraped_colors=json.dumps([c['color']] if c['color'] else [], ensure_ascii=False))
    text = translated(c['name'])
    for field, function in [('neckline', extract.extract_neckline), ('collar', extract.extract_collar),
                            ('sleeve', extract.extract_sleeve), ('pattern', extract.extract_pattern),
                            ('decoration', extract.extract_decorations), ('hood', extract.extract_hood),
                            ('fit', extract.extract_fit), ('fabric', extract.extract_fabric)]:
        row['scraped_' + field] = function(text)
    if c['scraped_type'] in ('trousers', 'sweatpants'):
        for f in ('neckline', 'collar', 'sleeve', 'hood'):
            row['scraped_' + f] = 'not_applicable'
    else:
        row['scraped_leg_shape'] = 'not_applicable'
    return row


def enrich_gallery(c, http):
    if c['source'] not in ('koton', 'defacto'):
        return c
    cache = ROOT / '.cache/retail_expansion' / c['source'] / ('detail_' + hashlib.sha256(c['url'].encode()).hexdigest() + '.json')
    if cache.exists():
        detail = json.loads(cache.read_text(encoding='utf-8'))
    else:
        html = http.html(c['url'])
        soup = BeautifulSoup(html, 'html.parser')
        schema = json_product(html)
        images = ([i.get('data-src') or i.get('src') for i in soup.select('.js-gallery-desktop img')]
                  if c['source'] == 'koton' else schema.get('image', []))
        if isinstance(images, str):
            images = [images]
        unique = {}
        for url in images:
            if url and any(host in url for host in ('ktnimg', 'dfcdn.defacto.com.tr')):
                unique.setdefault(image_key(url), url)
        if not unique:
            raise ValueError('No verified selected-colour product gallery')
        listed = {image_key(u) for u in c['gallery']}
        if not listed.intersection(unique):
            raise ValueError('Detail gallery does not contain the selected listing images')
        detail = {'gallery': list(unique.values()), 'color': c['color'], 'detail_color': schema.get('color'),
                  'description': BeautifulSoup(schema.get('description', ''), 'html.parser').get_text(' ', strip=True)}
        atomic_json(cache, detail)
    return {**c, **detail, 'detail_status': 'selected_colour_gallery',
            'photo_selection_policy': 'First catalogue view plus gallery-tail alternatives to retain flat-lay candidates; presentation requires visual review.'}


def preferred_gallery(gallery, max_images):
    if len(gallery) <= max_images:
        return gallery
    indices = [0] + list(range(max(1, len(gallery) - 3), len(gallery)))
    return [gallery[i] for i in indices][:max_images]


def download(c, http, max_images):
    photos, failures, hashes = [], [], set()
    try:
        c = enrich_gallery(c, http)
    except Exception as error:
        failures.append({'url': c['url'], 'product_id': c['product_id'], 'stage': 'gallery', 'error': str(error)})
    selected = preferred_gallery(c['gallery'], max_images)
    for url in selected:
        if len(photos) >= max_images:
            break
        photo_id = c['product_id'] + '_' + hashlib.sha256(image_key(url).encode()).hexdigest()[:10]
        path = ROOT / 'data/raw/images' / c['source'] / (photo_id + '.jpg')
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                data = http.get(compact(url), image=True).content
                with Image.open(io.BytesIO(data)) as im:
                    im.verify()
                temp = path.with_suffix('.download')
                temp.write_bytes(data)
                prepare_image(temp)
                temp.replace(path)
            data = path.read_bytes()
            with Image.open(io.BytesIO(data)) as im:
                im.load()
                width, height = im.size
                if im.format != 'JPEG' or im.mode != 'RGB' or max(im.size) > 512 or min(im.size) < 100:
                    raise ValueError('Invalid compact product image')
            digest = hashlib.sha256(data).hexdigest()
            if digest in hashes:
                continue
            hashes.add(digest)
            row = dict.fromkeys(PHOTO_COLUMNS, '')
            row.update(photo_id=photo_id, source=c['source'], product_id=c['product_id'], image_url=url,
                       image_path=path.relative_to(ROOT).as_posix(), width=width, height=height,
                       target_bbox='null', annotator='scraper', image_view='unknown', image_view_status='needs_review',
                       presentation='unknown', presentation_status='needs_review', source_alt=c['name'],
                       download_status='downloaded', sha256=digest)
            photos.append(row)
        except Exception as error:
            failures.append({'url': url, 'product_id': c['product_id'], 'stage': 'image', 'error': str(error)})
    return c, photos, failures


def refresh_galleries(args):
    http = Http()
    for brand in args.brands:
        folder = ROOT / 'data/raw' / brand
        products = list(csv.DictReader((folder / 'scraped_products.csv').open(encoding='utf-8-sig', newline='')))
        photos = list(csv.DictReader((folder / 'photos.csv').open(encoding='utf-8-sig', newline='')))
        metadata = json.loads((folder / 'source_metadata.json').read_text(encoding='utf-8'))
        report = json.loads((folder / 'collection_report.json').read_text(encoding='utf-8'))
        grouped = {pid: [r for r in photos if r['product_id'] == pid] for pid in metadata}
        done = 0
        def save():
            current = [r for pid in sorted(grouped) for r in grouped[pid]]
            report.update(photos=len(current), gallery_refresh_processed=done,
                          detail_policy='Selected-colour full public gallery; source composition remains unknown.',
                          photo_selection_policy='First view plus gallery-tail alternatives; presentation requires visual review.')
            report.pop('validation', None)
            atomic_csv(folder / 'photos.csv', PHOTO_COLUMNS, current)
            atomic_json(folder / 'source_metadata.json', metadata)
            atomic_json(folder / 'collection_report.json', report)
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(download, c, http, args.max_images) for c in metadata.values()]
            for future in as_completed(futures):
                c, refreshed, errors = future.result()
                report['failures'].extend(errors)
                if refreshed and len(refreshed) >= min(2, len(grouped[c['product_id']])):
                    grouped[c['product_id']] = refreshed
                    metadata[c['product_id']] = c
                done += 1
                if done % 100 == 0:
                    save()
                    print(brand, 'gallery refresh', done, '/', len(products), flush=True)
        save()
        print(brand, 'gallery refresh complete', done, flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--brands', nargs='+', choices=list(SITES), default=list(SITES))
    p.add_argument('--max-products', type=int, required=True)
    p.add_argument('--max-images', type=int, default=4)
    p.add_argument('--workers', type=int, default=8)
    p.add_argument('--catalogue-only', action='store_true')
    p.add_argument('--refresh-galleries', action='store_true')
    args = p.parse_args()
    if args.max_products < 1 or not 1 <= args.max_images <= 4 or not 1 <= args.workers <= 12:
        p.error('Positive product cap; 1-4 images; 1-12 workers required')
    if args.refresh_galleries:
        refresh_galleries(args)
        return
    http = Http()
    results = {}
    with ThreadPoolExecutor(max_workers=len(args.brands)) as pool:
        pending = {pool.submit(catalogue, b, http): b for b in args.brands}
        for future in as_completed(pending):
            brand = pending[future]
            try:
                results[brand] = future.result()
            except Exception as error:
                results[brand] = ([], [], [{'stage': 'catalogue', 'error': str(error)}])
    if args.catalogue_only:
        return
    by_brand = {}
    for b in args.brands:
        folder = ROOT / 'data/raw' / b
        def existing(name):
            path = folder / name
            return list(csv.DictReader(path.open(encoding='utf-8-sig', newline=''))) if path.exists() else []
        meta = folder / 'source_metadata.json'
        old_report = folder / 'collection_report.json'
        previous_failures = json.loads(old_report.read_text(encoding='utf-8')).get('failures', []) if old_report.exists() else []
        by_brand[b] = {'products': existing('scraped_products.csv'), 'photos': existing('photos.csv'),
                       'metadata': json.loads(meta.read_text(encoding='utf-8')) if meta.exists() else {},
                       'failures': previous_failures + list(results[b][2])}
    existing_ids = {r['product_id'] for d in by_brand.values() for r in d['products']}
    all_candidates = sorted([c for b in args.brands for c in results[b][0] if c['product_id'] not in existing_ids],
                            key=lambda c: (PRIORITY.index(c['scraped_type']), c['product_id']))[:max(0, args.max_products - len(existing_ids))]
    def checkpoint():
        for b, data in by_brand.items():
            folder = ROOT / 'data/raw' / b
            atomic_csv(folder / 'scraped_products.csv', PRODUCT_COLUMNS, sorted(data['products'], key=lambda r: r['product_id']))
            atomic_csv(folder / 'photos.csv', PHOTO_COLUMNS, sorted(data['photos'], key=lambda r: r['photo_id']))
            atomic_json(folder / 'source_metadata.json', data['metadata'])
            atomic_json(folder / 'collection_report.json', {
                'collected_on': datetime.now(timezone.utc).isoformat(), 'source': b,
                'status': 'scraped_unreviewed', 'products': len(data['products']), 'photos': len(data['photos']),
                'class_counts': dict(Counter(r['scraped_type'] for r in data['products'])),
                'gender_counts': dict(Counter(r['gender'] for r in data['metadata'].values())),
                'candidate_models': len(results[b][0]), 'selected_candidates': sum(c['source'] == b for c in all_candidates),
                'coverage': results[b][1], 'failures': data['failures'],
                'detail_policy': 'Koton/DeFacto: listing evidence only; no inferred material composition. Loft: public product schema.',
                'deduplication': 'One selected colour per base model; unique bytes within each product; shared frames retained for split grouping.',
                'max_images': args.max_images, 'max_images_per_model': args.max_images,
                'blocked_hosts': sorted(http.blocked)})
    count = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(download, c, http, args.max_images) for c in all_candidates]
        for future in as_completed(futures):
            c, photos, failures = future.result()
            d = by_brand[c['source']]
            d['failures'].extend(failures)
            if photos:
                d['products'].append(source_row(c))
                d['photos'].extend(photos)
                d['metadata'][c['product_id']] = {**c, 'brand': c['source'], 'selected_color': c['color'],
                                                'compositions': [], 'annotation_status': 'scraped_unreviewed'}
            count += 1
            if count % 100 == 0:
                checkpoint()
                print('downloaded', sum(len(d['products']) for d in by_brand.values()),
                      'models;', sum(len(d['photos']) for d in by_brand.values()), 'photos;',
                      count, '/', len(all_candidates), flush=True)
    checkpoint()
    print('COMPLETE', json.dumps({b: {'products': len(d['products']), 'photos': len(d['photos'])}
                                 for b, d in by_brand.items()}), flush=True)


if __name__ == '__main__':
    main()
