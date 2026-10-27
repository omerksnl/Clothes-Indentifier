"""Zara TR garment pilots: one actual View 3 listing photo per distinct product."""
from __future__ import annotations

import json
import csv
import logging
import re
import time
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from bs4 import BeautifulSoup

from .base_scraper import BaseScraper, ProductRecord, PROJECT_ROOT
from .attribute_extraction import extract_composition, extract_fit, extract_fabric, extract_pattern, extract_decorations, normalize_colors, extract_neckline, extract_collar, extract_sleeve, extract_hood
from .image_preprocessing import MAX_IMAGE_EDGE, prepare_image
from .io_utils import atomic_json

logger = logging.getLogger(__name__)


class ZaraAccessDenied(RuntimeError):
    pass


def view_payload(html: str) -> dict:
    soup = BeautifulSoup(html, 'lxml')
    for script in soup.find_all('script'):
        text = script.get_text()
        match = re.search(r'window\.zara\.viewPayload\s*=\s*', text)
        if match:
            return json.JSONDecoder().raw_decode(text[match.end():])[0]
    raise ValueError('Zara public page data not found; no generic image fallback.')


def walk_products(obj):
    if isinstance(obj, dict):
        if obj.get('type') == 'Product' and obj.get('detail'):
            yield obj
        else:
            for value in obj.values():
                yield from walk_products(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from walk_products(value)


def resize_image(url: str) -> str:
    parts = urlparse(url)
    query = dict(parse_qsl(parts.query))
    query['w'] = str(MAX_IMAGE_EDGE)
    return urlunparse(parts._replace(query=urlencode(query)))


def attribute_text(text: str) -> str:
    text = text.casefold().replace('ı', 'i').replace('i\u0307', 'i')
    translations = {
        'çiçek desenli': 'floral pattern', 'çiçek işlemeli': 'floral embroidery',
        'bisiklet yakalı': 'crew neck', 'bisiklet yaka': 'crew neck',
        'yuvarlak yakalı': 'round neck', 'yuvarlak yaka': 'round neck',
        'kayık yakalı': 'boat neck', 'kayık yaka': 'boat neck',
        'yüksek yakalı': 'high neck', 'yüksek yaka': 'high neck',
        'v yakalı': 'v neck', 'v yaka': 'v neck',
        'polo yakalı': 'polo collar', 'polo yaka': 'polo collar',
        'gömlek yakalı': 'shirt collar', 'gömlek yaka': 'shirt collar',
        'devrik yakalı': 'turn-down collar', 'devrik yaka': 'turn-down collar',
        'balıkçı yakalı': 'turtleneck', 'balıkçı yaka': 'turtleneck',
        'dik yakalı': 'stand collar', 'dik yaka': 'stand collar',
        'kısa kollu': 'short sleeves', 'kısa kol': 'short sleeves',
        'uzun kollu': 'long sleeves', 'uzun kol': 'long sleeves',
        'kolsuz': 'sleeveless', 'kapüşonlu': 'hooded',
        'fitilli kadife': 'corduroy', 'kadife': 'velvet', 'saten': 'satin', 'düz renkli': 'solid', 'düz renk': 'solid',
        'çizgili': 'striped', 'kareli': 'checked', 'puantiyeli': 'polka dot',
        'desenli': 'patterned', 'baskılı': 'printed', 'örgü': 'knitted', 'triko': 'knitted', 'örme': 'knitted',
        'kaşmir': 'cashmere', 'alpaka': 'alpaca', 'tiftik': 'mohair',
        'pamuk': 'cotton', 'keten': 'linen', 'viskoz': 'viscose',
        'poliester': 'polyester', 'poliamit': 'polyamide', 'poliamid': 'polyamide', 'elastan': 'elastane', 'yün': 'wool',
        'liyosel': 'lyocell', 'liocel': 'lyocell',
        'ipek': 'silk', 'akrilik': 'acrylic',
        'rahat kesim': 'relaxed fit', 'normal kesim': 'regular fit',
    }
    for key, value in translations.items():
        text = re.sub(r'\b' + re.escape(key.replace('ı', 'i')) + r'\b', value, text)
    text = re.sub(r'\btie\s+dye\b', 'tie-dye', text)
    text = re.sub(r'\byazili\b|\byazi\s+(?:printed|baski(?:li|si)?|detay(?:li|i)?)\b', 'text print', text)
    text = re.sub(r'\blogolu\b|\blogo\s+detay(?:li|i)?\b', 'logo print', text)
    return re.sub(r'%\s*(\d{1,3})', r'\1%', text)


def sleeve_has_conflict(name: str, description: str) -> bool:
    title_elbow = bool(re.search(r'dirsek\s+boy', attribute_text(name)))
    return title_elbow and extract_sleeve(attribute_text(description)) in {'short', 'long', 'sleeveless'}


def surface_pattern(text: str) -> str:
    # An inner print is not evidence for the garment's overall exterior pattern.
    text = re.sub(r'\biç\s+(?:kisminda|tarafta)\b[^.!?\n]*', '', text)
    return extract_pattern(text)


def is_multipack(text: str) -> bool:
    text = attribute_text(text).replace('’', "'").replace('‘', "'")
    return bool(re.search(
        r'\bmulti[\s-]?pack\b|\bpack(?:s)?\b|\bpaket(?:i|ler|leri)?\b|'
        r'\b[2-9]\d*\s*[-\s]?\s*(?:adet|parça|pieces?|[\'\"]?\s*l[uiü])\b|'
        r'\b(ikili|üçlü|dörtlü|beşli|altılı)\b', text))


def image_article_color(url: str):
    return re.search(r'/(\d{8})(\d{3})-(?:\d{3}-)?(?:f\d+|e\d+|p|a\d+)(?:/|\.)', url)


def is_shirt(text: str) -> bool:
    text = attribute_text(text)
    if is_multipack(text) or re.search(r'bluz|blouse|kazak|sweater|\btop\b|t[\s-]?shirt|tişört|tisort|tishert|elbise|dress|body|tulum|ceket|jacket|overshirt', text):
        return False
    return bool(re.search(r'gömlek|gomlek|gemlek|\bshirt\b', text))


def source_colors(name) -> str:
    if not name:
        return 'unknown'
    name = str(name).strip()
    normalized = attribute_text(name)
    if re.fullmatch(r'[\d\s/#-]+', name) or normalized in {'striped', 'checked', 'patterned', 'unknown', 'none'}:
        return 'unknown'
    return normalize_colors([name])


def sweatpants_candidate(name: str) -> bool:
    text = attribute_text(name)
    if is_multipack(text) or re.search(r'tayt|leggings?|şort|shorts?|sweatshirt|takim|\bset\b|jean|denim|chino|deri|leather|triko|knitted', text):
        return False
    return bool(re.search(r'eşofman|esofman|jogger|jogging|pantolon|sweatpants|sweat[ -]pants', text))


def is_sweatpants(name: str, description='', subfamily='') -> bool:
    if not sweatpants_candidate(name):
        return False
    title = attribute_text(name)
    text = title + ' ' + attribute_text(description)
    if re.search(r'eşofman|esofman|\bsweat\b|sweatpants|sweat[ -]pants', title):
        return True
    if 'tracksuit pants' in str(subfamily).lower():
        return True
    material = bool(re.search(r'felpa|pel[üu]ş|pelus|penye|sweatshirt\s+kumaş|fleece|french\s+terry|havlu\s+dokuma', text))
    # Soft fabric + elastic waist alone remains trousers (user's class boundary).
    return material and (bool(re.search(r'jogger|jogging', title)) or leg_shape(text) == 'cuffed')


def is_sweater(name: str, description='', subfamily='') -> bool:
    text = attribute_text(name)
    if is_multipack(text) or re.search(r'hirka|cardigan|yelek|\bvest\b|elbise|dress|t[\s-]?shirt|tişört|tisort|sweatshirt|ceket|jacket|\btop\b', text):
        return False
    return bool(re.search(r'kazak|\bsweater\b|\bjumper\b|\bpullover\b', text))


def is_sweatshirt(name: str, description='', subfamily='') -> bool:
    text = attribute_text(name)
    if is_multipack(text) or re.search(r'pantolon|trousers|sweatpants|sweat[ -]pants|eşofman|esofman|takim|tracksuit|\bset\b|kazak|sweater|hirka|cardigan|yelek|\bvest\b|elbise|dress|ceket|jacket|mont|coat', text):
        return False
    return bool(re.search(r'\bsweatshirt\b|\bhoodie\b', text))


def leg_shape(text: str) -> str:
    text = attribute_text(text)
    patterns = [
        (r'\b(lastikli|ribana(?:li)?)\s+paça|ribana(?:li)?\s+manşetli\s+paça|elastik\s+manşetli\s+paça|paça(?:lari|lar|si)?\s+(?:elastik|lastikli|ribanali)(?:\s+manşetli)?|elasticated\s+(?:cuffs|ankles)', 'cuffed'),
        (r'\b(barrel|balon)\b', 'barrel'),
        (r'ispanyol|çan\s+(?:paça|kesim)|\b(flared?|bootcut)\b', 'flared'),
        (r'(geniş|bol)\s+paça|\bwide[ -]leg\b', 'wide'),
        (r'daralan\s+paça|\b(tapered|carrot)\b', 'tapered'),
        (r'düz\s+paça|\bstraight(?:[ -](?:fit|leg))?\b', 'straight'),
    ]
    return next((value for pattern, value in patterns if re.search(pattern, text)), 'unknown')


class ZaraBrowser:
    def __init__(self):
        from playwright.sync_api import sync_playwright
        self.engine = sync_playwright().start()
        try:
            self.context = self.engine.chromium.launch_persistent_context(
                str(PROJECT_ROOT / '.cache/zara-browser'), channel='chrome', headless=False, locale='tr-TR')
        except Exception:
            self.engine.stop()
            raise
        self.page = self.context.pages[0] if self.context.pages else self.context.new_page()
        self.blocked = False
        self.listing_target = None

    def fetch(self, url: str):
        if urlparse(url).hostname == 'static.zara.net':
            response = self.context.request.get(url, timeout=30000)
            if response.status in (403, 429):
                self.blocked = True
                raise ZaraAccessDenied(f'Zara CDN HTTP {response.status}; collection stopped.')
            if not response.ok:
                raise RuntimeError(f'Zara image HTTP {response.status}')
            return SimpleNamespace(content=response.body())
        response = self.page.goto(url, wait_until='domcontentloaded', timeout=60000)
        if (response and response.status in (403, 429)) or 'access denied' in self.page.title().lower():
            self.blocked = True
            raise ZaraAccessDenied('Zara refused access; collection stopped without automatic retry.')
        self.page.wait_for_function('() => Boolean(window.zara && window.zara.viewPayload)', timeout=20000)
        if not re.search(r'-p\d+\.html', url):
            views = self.page.locator('[data-qa-action="view-option-selector-button"]')
            third = views.filter(has_text=re.compile(r'^3$'))
            if third.count() != 1:
                raise RuntimeError('Zara View 3 selector unavailable; refusing other listing views.')
            third.click(timeout=15000)
            self.page.wait_for_selector('.product-grid-product--ZOOM3-columns', timeout=15000)
            stable = 0
            previous = -1
            for step in range(1000):
                self.page.mouse.wheel(0, 1200)
                self.page.wait_for_timeout(500)
                if step % 5 != 4:
                    continue
                category, target = self.listing_target or ('', None)
                count = len(ZaraScraper.listing_stubs(self.page.content(), category))
                logger.info('Zara listing: %d eligible products loaded (target %s)', count, target)
                if target is not None and count >= target:
                    break
                bottom = self.page.evaluate('() => window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 50')
                stable = stable + 1 if bottom and count == previous else 0
                if stable >= 3:
                    break
                previous = count
        html = self.page.content()
        cache = PROJECT_ROOT / '.cache/zara-pages'
        cache.mkdir(parents=True, exist_ok=True)
        name = re.search(r'-p(\d+)\.html', url)
        if name:
            (cache / (name.group(1) + '.html')).write_text(html, encoding='utf-8')
        return SimpleNamespace(text=html)

    def close(self):
        try:
            self.context.close()
        finally:
            self.engine.stop()


class ZaraScraper(BaseScraper):
    SOURCE_NAME = 'zara'
    BASE_URL = 'https://www.zara.com'

    def __init__(self, *, garment_type='trousers', prefill_labels=False, allow_partial=False, **kwargs):
        super().__init__(**kwargs)
        if garment_type not in {'trousers', 'tshirt', 'shirt', 'sweatpants', 'sweater', 'sweatshirt'}:
            raise ValueError('Unsupported Zara garment type.')
        self.garment_type = garment_type
        self.prefill_labels = prefill_labels
        self.allow_partial = allow_partial
        self.browser = None

    def get_category_urls(self):
        if self.garment_type == 'sweatshirt':
            return [
                ('women_sweatshirt', self.BASE_URL + '/tr/tr/kadin-sweatshirtler-l1320.html'),
                ('men_sweatshirt', self.BASE_URL + '/tr/tr/erkek-sweatshirtler-l821.html'),
            ]
        if self.garment_type == 'sweater':
            return [
                ('women_sweater', self.BASE_URL + '/tr/tr/kadin-erge-giyim-kazaklar-l1165.html'),
                ('men_sweater', self.BASE_URL + '/tr/tr/erkek-erge-giyim-l681.html'),
            ]
        if self.garment_type == 'sweatpants':
            return [
                ('women_sweatpants', self.BASE_URL + '/tr/tr/kadin-pantolonlar-joggers-l1346.html'),
                ('men_sweatpants', self.BASE_URL + '/tr/tr/man-sweatpants-l19246.html'),
            ]
        if self.garment_type == 'shirt':
            return [
                ('women_shirt', self.BASE_URL + '/tr/tr/kadin-gemlekler-gemlekler-l1244.html'),
                ('men_shirt', self.BASE_URL + '/tr/tr/erkek-gemlekler-l737.html?v1=2431994'),
            ]
        if self.garment_type == 'tshirt':
            return [
                ('women_tshirt', self.BASE_URL + '/tr/tr/kadin-tishertler-l1362.html?v1=2420417'),
                ('men_tshirt', self.BASE_URL + '/tr/tr/erkek-tishertler-l855.html?v1=2432042'),
            ]
        return [
            ('women_trousers', self.BASE_URL + '/tr/tr/kadin-pantolonlar-l1335.html?v1=2420795'),
            ('men_trousers', self.BASE_URL + '/tr/tr/erkek-pantolonlar-l838.html'),
        ]

    def fetch(self, url, **kwargs):
        self._rate_limit()
        if self.browser is None:
            raise RuntimeError('Zara collection requires its normal browser session; use run().')
        return self.browser.fetch(url)

    def parse_product_list(self, category, url, limit_per_category=None):
        self.browser.listing_target = (category, limit_per_category)
        stubs = self.listing_stubs(self.fetch(url).text, category, limit_per_category)
        if self.garment_type == 'sweatpants' and (limit_per_category is None or len(stubs) < limit_per_category):
            # Sports and general trouser pages contain additional track pants,
            # but each product still needs positive sweatpants evidence.
            more = ('/tr/tr/erkek-pantolonlar-l838.html' if category.startswith('men')
                    else '/tr/tr/kadin-pantolonlar-l1335.html')
            extra = self.listing_stubs(self.fetch(self.BASE_URL + more).text, category)
            seen = {s['product_id'] for s in stubs}
            for stub in extra:
                if not re.search(r'eşofman|esofman|sweat|jogger|jogging|felpa|pel[üu]ş|pelus', attribute_text(stub.get('name', ''))):
                    continue
                if stub['product_id'] not in seen:
                    stubs.append(stub)
                    seen.add(stub['product_id'])
                if limit_per_category and len(stubs) >= limit_per_category:
                    break
        if self.garment_type == 'sweatshirt' and (limit_per_category is None or len(stubs) < limit_per_category):
            hoodies = ('/tr/tr/erkek-sweatshirt-kapuson-l1525.html' if category.startswith('men')
                       else '/tr/tr/kadin-kapusonlu-sweatshirt-l2227.html')
            extra = self.listing_stubs(self.fetch(self.BASE_URL + hoodies).text, category)
            seen = {s['product_id'] for s in stubs}
            for stub in extra:
                if stub['product_id'] not in seen:
                    stubs.append(stub)
                    seen.add(stub['product_id'])
                if limit_per_category and len(stubs) >= limit_per_category:
                    break
        if category == 'women_shirt'  and (limit_per_category is None or len(stubs) < limit_per_category):
            # White is an allowed section too, but overlaps the main SHIRT section.
            white = self.BASE_URL + '/tr/tr/kadin-beyaz-gomlek-l2208.html'
            extra = self.listing_stubs(self.fetch(white).text, category)
            seen = {s['product_id'] for s in stubs}
            for stub in extra:
                if stub['product_id'] not in seen:
                    stubs.append(stub)
                    seen.add(stub['product_id'])
                if limit_per_category and len(stubs) >= limit_per_category:
                    break
        return stubs

    def download_image(self, image_url, photo_id):
        result = super().download_image(image_url, photo_id)
        if result != 'unknown':
            prepare_image(PROJECT_ROOT / result)
        return result

    @staticmethod
    def listing_stubs(html, category, limit=None):
        data = view_payload(html)
        source = {str(p['id']): p for p in walk_products(data.get('productGroups', []))}
        soup = BeautifulSoup(html, 'lxml')
        stubs, seen = [], set()
        for card in soup.select('.product-grid-product--ZOOM3-columns[data-productid]'):
            raw = source.get(card.get('data-productid'))
            link = card.select_one('a.product-link[href]')
            image = card.select_one('img.media-image__image[src]')
            if not link or not image:
                continue
            # Later listing pages are lazy-loaded into the DOM; the original
            # embedded payload covers only the first batch. Their visible link
            # and image still supply a candidate, checked against the detail page.
            name = str(raw.get('name', '')) if raw else urlparse(link['href']).path
            title = name + ' ' + link['href']
            tshirt = category.endswith('_tshirt')
            shirt = category.endswith('_shirt')
            sweatpants = category.endswith('_sweatpants')
            sweater = category.endswith('_sweater')
            sweatshirt = category.endswith('_sweatshirt')
            if sweatshirt:
                if not is_sweatshirt(title):
                    continue
            elif sweater:
                if not is_sweater(title):
                    continue
            elif sweatpants:
                if not sweatpants_candidate(title):
                    continue
            elif shirt:
                # Zara's SHIRT family also contains blouses and tops. Require an
                # actual shirt name/link instead of accepting the family alone.
                if not is_shirt(title):
                    continue
            elif tshirt:
                family = str(raw.get('familyName', '')) if raw else ''
                if is_multipack(title + ' ' + str(image.get('alt', ''))):
                    continue
                if not re.search(r't[\s-]?shirt|tişört|tisort|tishert', title + ' ' + family, re.I):
                    continue
                if re.search(r'sweatshirt|kazak|body|bodysuit|tulum|elbise|dress|etek|skirt', name, re.I):
                    continue
            elif not re.search(r'pantolon|jean|chino', name, re.I) or re.search(r'tayt|tulum|şort|etek|eşofman', name, re.I):
                continue
            image_url = image['src']
            # View 3 can also include editorial/spacer cards: accept only product photos.
            code = image_article_color(image_url)
            if not code or urlparse(image_url).hostname != 'static.zara.net':
                continue
            if not (tshirt or shirt or sweater or sweatshirt) and not re.search(r'-(?:f\d+|e\d+)(?:/|\.)', image_url):
                continue
            article, color = code.groups()
            link_article = re.search(r'-p(\d{8})\.html', link['href'])
            if link_article is None or link_article.group(1) != article:
                continue
            if article in seen:
                continue
            variants = raw.get('detail', {}).get('colors', []) if raw else []
            matching = next((c for c in variants if str(c.get('id')) == color), None)
            seen.add(article)
            pid = str(matching.get('productId') if matching else card['data-productid'])
            base = link['href'].split('?', 1)[0]
            product_url = base + '?' + urlencode({'v1': pid, 'v2': data.get('category', {}).get('id', '')})
            stubs.append({'product_id': article, 'color_id': color, 'product_url': product_url,
                          'image_url': resize_image(image_url), 'category': category, 'name': name})
            if limit and len(stubs) >= limit:
                break
        return stubs

    def parse_product(self, stub):
        cache = PROJECT_ROOT / '.cache/zara-pages' / f"{stub['product_id']}.html"
        data = None
        if cache.exists() and time.time() - cache.stat().st_mtime < 86400:
            try:
                cached = view_payload(cache.read_text(encoding='utf-8'))
                cached_product = cached.get('product', {})
                cached_detail = cached_product.get('detail', {})
                if (str(cached_detail.get('reference', '')).split('-')[0] == stub['product_id']
                        and any(str(c.get('id')) == stub['color_id'] for c in cached_detail.get('colors', []))):
                    data = cached
            except (ValueError, OSError):
                pass
        if data is None:
            data = view_payload(self.fetch(stub['product_url']).text)
        product = data.get('product', {})
        detail = product.get('detail', {})
        actual = str(detail.get('reference', '')).split('-')[0]
        if actual != stub['product_id']:
            raise ValueError(f'Zara article mismatch: expected {stub["product_id"]}, got {actual}')
        variant = next((c for c in detail.get('colors', []) if str(c.get('id')) == stub['color_id']), None)
        if variant is None:
            raise ValueError('Zara listing color is absent from product details; no default-color substitution.')
        name = str(product.get('name', ''))
        description = str(variant.get('description', ''))
        text = attribute_text(name + ' ' + description)
        if self.garment_type == 'sweatshirt':
            if not is_sweatshirt(name, description, product.get('subfamilyName', '')):
                return []
        elif self.garment_type == 'sweater':
            if not is_sweater(name, description, product.get('subfamilyName', '')):
                return []
        elif self.garment_type == 'sweatpants':
            if not is_sweatpants(name, description, product.get('subfamilyName', '')):
                return []
        elif self.garment_type == 'shirt':
            if not is_shirt(name) or is_multipack(description):
                return []
        elif self.garment_type == 'tshirt':
            if is_multipack(name + ' ' + description + ' ' + stub['product_url']):
                return []
            if not re.search(r't[\s-]?shirt|tişört|tisort|tishert', name + ' ' + str(product.get('familyName', '')), re.I):
                return []
            if re.search(r'sweatshirt|kazak|body|bodysuit|tulum|elbise|dress|etek|skirt', name, re.I):
                return []
        elif re.search(r'tayt|leggings|tulum|jumpsuit|şort|shorts|etek|skirt|eşofman', text):
            return []
        # Select metadata for the same color, never another variant's composition.
        meta = next((m for m in data.get('productMetaData', []) if
                     len(str(m.get('sku', '')).split('-')) >= 3 and str(m['sku']).split('-')[-2] == stub['color_id']), {})
        parts = meta.get('compositionParts', [])
        shells = [p for p in parts if attribute_text(str(p.get('description', ''))).strip() in {'diş', 'dış', 'outer shell', 'shell', 'exterior'}]
        composition = extract_composition(attribute_text(str(shells[0].get('value', '')))) if len(shells) == 1 else 'unknown'
        if composition != 'unknown' and sum(c['percent'] for c in json.loads(composition)) != 100:
            logger.warning('Zara %s: incomplete material parsing; keeping composition unknown', stub['product_id'])
            composition = 'unknown'
        key = f"{stub['color_id']}:{self.canonicalize_image_key(stub['image_url'])}"
        photo_id = self.make_photo_id('zara', stub['product_id'], key)
        upper = self.garment_type in {'tshirt', 'shirt', 'sweater', 'sweatshirt'}
        if upper and sleeve_has_conflict(name, description):
            path = PROJECT_ROOT / 'data/interim/label_review_issues.json'
            issues = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
            issues.setdefault(photo_id, {})['sleeve_length'] = 'Product title says elbow length; description states a different sleeve length.'
            path.parent.mkdir(parents=True, exist_ok=True)
            atomic_json(path, issues)
        return [ProductRecord(
            photo_id=photo_id,
            product_id=self.make_product_id('zara', stub['product_id']), source='zara',
            product_url=stub['product_url'], image_url=stub['image_url'], scraped_type=self.garment_type,
            scraped_neckline=extract_neckline(text) if upper else 'unknown',
            scraped_collar=extract_collar(text) if upper else 'unknown',
            scraped_sleeve=extract_sleeve(text) if upper and not sleeve_has_conflict(name, description) else 'unknown',
            scraped_hood=extract_hood(text) if upper else 'unknown',
            scraped_colors=source_colors(variant.get('name')),
            scraped_pattern=surface_pattern(text), scraped_decoration=extract_decorations(text),
            scraped_fit=extract_fit(text), scraped_fabric=extract_fabric(text),
            material_composition=composition, scraped_leg_shape=leg_shape(text) if self.garment_type in {'trousers', 'sweatpants'} else 'unknown',
        )]

    def run(self, *, download_images=True, max_products=50):
        total = 50 if max_products is None else max_products
        if total < 2 or total % 2:
            raise ValueError('Zara requires an even product limit of at least 2 (default 50).')
        quota = total // 2
        checkpoint = PROJECT_ROOT / 'data/interim' / f'zara_{self.garment_type}_pilot_{total}.json'
        legacy = PROJECT_ROOT / 'data/interim' / f'zara_pilot_{total}.json'
        if self.garment_type == 'trousers' and not checkpoint.exists() and legacy.exists():
            saved = json.loads(legacy.read_text(encoding='utf-8'))
            if all(p['record'].get('scraped_type') == 'trousers' for p in saved['products']):
                legacy.replace(checkpoint)
        completed = {}
        # Reuse previous successful runs when increasing the requested quota.
        candidates = sorted(checkpoint.parent.glob(f'zara_{self.garment_type}_pilot_*.json'),
                            key=lambda p: (p == checkpoint, p.stat().st_mtime))
        for candidate in candidates:
            for p in json.loads(candidate.read_text(encoding='utf-8'))['products']:
                rec = ProductRecord(**p['record'])
                if rec.scraped_type != self.garment_type or p['category'] not in dict(self.get_category_urls()):
                    raise ValueError('Zara checkpoint contains a different garment category.')
                if rec.material_composition != 'unknown' and sum(c['percent'] for c in json.loads(rec.material_composition)) != 100:
                    continue
                if p['article'] not in completed and sum(x['category'] == p['category'] for x in completed.values()) >= quota:
                    continue
                if not download_images or (rec.image_path != 'unknown' and self._verify_image_file(PROJECT_ROOT / rec.image_path)):
                    if download_images:
                        prepare_image(PROJECT_ROOT / rec.image_path)
                    completed[p['article']] = {'category': p['category'], 'record': rec}
        self._records = [p['record'] for p in completed.values()]
        existing_types = {}
        existing_records = {}
        source_csv = self.output_dir / self.SOURCE_NAME / 'scraped_products.csv'
        if source_csv.exists():
            with source_csv.open(encoding='utf-8', newline='') as stream:
                for row in csv.DictReader(stream):
                    existing_types[row['product_id']] = row['scraped_type']
                    existing_records[row['product_id']] = row

        def persist(force=False):
            checkpoint.parent.mkdir(parents=True, exist_ok=True)
            payload = {'target_products': total, 'products': [
                {'article': key, 'category': p['category'], 'record': asdict(p['record'])} for key, p in completed.items()]}
            atomic_json(checkpoint, payload)
            # Every product is checkpointed; larger CSV/label tables flush in batches.
            if not force and len(completed) % 10:
                return
            self.save_csv()
            if self.prefill_labels:
                from .prefill_labels import prefill_labels_from_records, save_prefilled_labels
                labels = prefill_labels_from_records(self._records)
                for filename in ['labels.csv', 'labels_prefilled_zara.csv']:
                    save_prefilled_labels(labels, PROJECT_ROOT / 'data/annotations' / filename)

        try:
            for category, url in self.get_category_urls():
                count = sum(p['category'] == category for p in completed.values())
                if count >= quota:
                    continue
                if self.browser is None:
                    self.browser = ZaraBrowser()
                candidate_limit = quota * 3 if self.garment_type == 'sweatpants' else quota + max(10, quota // 4)
                stubs = self.parse_product_list(category, url, limit_per_category=candidate_limit)
                logger.info('Zara %s: %d distinct View 3 candidates', category, len(stubs))
                for stub in stubs:
                    if count >= quota:
                        break
                    if stub['product_id'] in completed:
                        continue
                    product_key = self.make_product_id(self.SOURCE_NAME, stub['product_id'])
                    if product_key in existing_types and existing_types[product_key] != self.garment_type:
                        logger.info('Already collected %s as %s; no second fetch', product_key, existing_types[product_key])
                        continue
                    previous = existing_records.get(product_key)
                    if previous is not None and (not download_images or self._verify_image_file(PROJECT_ROOT / previous['image_path'])):
                        rec = ProductRecord(**previous)
                        completed[stub['product_id']] = {'category': category, 'record': rec}
                        self._records.append(rec)
                        count += 1
                        persist()
                        continue
                    try:
                        records = self.parse_product(stub)
                        if not records:
                            continue
                        rec = records[0]
                        if rec.product_id in existing_types and existing_types[rec.product_id] != self.garment_type:
                            logger.warning('Skipping %s: already collected as %s', rec.product_id, existing_types[rec.product_id])
                            continue
                        if download_images:
                            rec.image_path = self.download_image(rec.image_url, rec.photo_id)
                            if self.browser.blocked:
                                raise ZaraAccessDenied('Zara image access refused; stopped.')
                            if rec.image_path == 'unknown':
                                continue
                    except ZaraAccessDenied:
                        raise
                    except OSError:
                        raise
                    except Exception:
                        logger.exception('Zara %s failed; product not counted', stub['product_id'])
                        continue
                    completed[stub['product_id']] = {'category': category, 'record': rec}
                    self._records.append(rec)
                    count += 1
                    persist()
                    logger.info('Zara %s: %d/%d products saved', category, count, quota)
                if count < quota:
                    message = f'Zara {category}: {count}/{quota} saved; quota incomplete. Partial results preserved.'
                    if self.allow_partial:
                        logger.warning(message)
                    else:
                        raise RuntimeError(message)
        finally:
            try:
                if completed:
                    persist(force=True)
            finally:
                if self.browser is not None:
                    self.browser.close()
                    self.browser = None
        return self._records
