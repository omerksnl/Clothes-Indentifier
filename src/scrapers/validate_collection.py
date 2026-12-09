"""Validate a finished raw retailer collection without editing its data tables."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from PIL import Image

from src.annotation.schema import VOCAB
from .mango import ROOT, atomic_json


def read_csv(path):
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def validate_collection(root=ROOT, brand='lcw'):
    root = root.resolve()
    folder = root / 'data/raw' / brand
    image_root = (root / 'data/raw/images' / brand).resolve()
    products = read_csv(folder / 'scraped_products.csv')
    photos = read_csv(folder / 'photos.csv')
    metadata = json.loads((folder / 'source_metadata.json').read_text(encoding='utf-8'))
    report_path = folder / 'collection_report.json'
    report = json.loads(report_path.read_text(encoding='utf-8'))
    issues = []
    ids = {r['product_id'] for r in products}
    if len(ids) != len(products):
        issues.append('Repeated product IDs')
    if len({r['photo_id'] for r in photos}) != len(photos):
        issues.append('Repeated photo IDs')
    fields = {'scraped_type':'garment_type','scraped_neckline':'neckline_shape',
              'scraped_collar':'collar_shape','scraped_sleeve':'sleeve_length',
              'scraped_pattern':'pattern','scraped_hood':'hood','scraped_fit':'fit',
              'scraped_fabric':'fabric_appearance','scraped_leg_shape':'leg_shape'}
    for row in products:
        if row['source'] != brand or row['product_id'] not in metadata:
            issues.append(row['product_id'] + ': missing metadata/source mismatch')
        for column, feature in fields.items():
            if row[column] not in VOCAB[feature]:
                issues.append(f'{row["product_id"]}: invalid {column}={row[column]}')
        if row['material_composition'] != 'unknown':
            try:
                materials = json.loads(row['material_composition'])
                if not materials or abs(sum(m['percent'] for m in materials)-100) > .01:
                    raise ValueError('Composition does not sum to 100')
            except (ValueError, TypeError, KeyError) as error:
                issues.append(f'{row["product_id"]}: {error}')
    counts = Counter(r['product_id'] for r in photos)
    limit = report.get('max_images_per_model', 4)
    if limit and any(n > limit for n in counts.values()):
        issues.append('Photo limit exceeded')
    for row in photos:
        if row['product_id'] not in ids or row['source'] != brand:
            issues.append(row['photo_id'] + ': orphan photo/source mismatch')
        for field in ['image_view','presentation']:
            if row[field] not in VOCAB[field]:
                issues.append(row['photo_id'] + ': invalid ' + field)

    def check(row):
        if row['download_status'] != 'downloaded':
            return dict(pending=row['photo_id'])
        try:
            path = (root / row['image_path']).resolve()
            if not path.is_relative_to(image_root):
                raise ValueError('Image path outside the retailer image folder')
            data = path.read_bytes()
            with Image.open(io.BytesIO(data)) as image:
                image.load()
                if image.format != 'JPEG' or image.mode != 'RGB' or max(image.size) > 512:
                    raise ValueError('Image is not RGB JPEG <=512 px')
                if image.size != (int(row['width']),int(row['height'])):
                    raise ValueError('Image dimensions differ from CSV')
            digest = hashlib.sha256(data).hexdigest()
            if digest != row['sha256']:
                raise ValueError('Image hash differs from CSV')
            return dict(size=len(data),digest=digest,photo_id=row['photo_id'],product_id=row['product_id'])
        except Exception as error:
            return dict(error=row['photo_id'] + ': ' + str(error))

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(check, photos))
    issues.extend(r['error'] for r in results if 'error' in r)
    verified = [r for r in results if 'digest' in r]
    by_hash = defaultdict(list)
    for row in verified:
        by_hash[row['digest']].append(dict(photo_id=row['photo_id'],product_id=row['product_id']))
    duplicate_groups = [v for v in by_hash.values() if len(v)>1]
    product_types = {r['product_id']:r['scraped_type'] for r in products}
    target_groups = [v for v in duplicate_groups if len({product_types.get(r['product_id']) for r in v})>1]
    gallery_hashes = defaultdict(set)
    for row in verified:
        gallery_hashes[row['product_id']].add(row['digest'])
    by_gallery = defaultdict(list)
    for product,hashes in gallery_hashes.items():
        by_gallery[tuple(sorted(hashes))].append(product)
    identical_galleries = [v for v in by_gallery.values() if len(v)>1]
    within_product = sum(len(v)-len({r['product_id'] for r in v}) for v in duplicate_groups)
    if within_product:
        issues.append('Exact duplicate photos remain within a product')
    pending = [r['pending'] for r in results if 'pending' in r]
    validation = dict(checked_at=datetime.now(timezone.utc).isoformat(),passed=not issues and not pending,
                      products=len(products),photos=len(photos),verified_images=len(verified),
                      pending_images=len(pending),active_image_bytes=sum(r['size'] for r in verified),
                      max_photos_per_product=max(counts.values(),default=0),
                      products_without_photos=len(ids-set(counts)),
                      composition_known=sum(r['material_composition']!='unknown' for r in products),
                      detail_verified=sum(bool(r.get('detail_verified')) for r in metadata.values()),
                      counts=dict(Counter(r['scraped_type'] for r in products)),
                      all_catalogues_complete=bool(report.get('categories',report.get('coverage'))) and all(
                          r.get('coverage_complete',False) for r in report.get('categories',report.get('coverage',[]))),
                      duplicate_product_photo_bytes=within_product,
                      unique_image_hashes=len(by_hash),shared_image_groups=len(duplicate_groups),
                      shared_frame_type_groups=len(target_groups),identical_gallery_group_count=len(identical_galleries),
                      cross_product_duplicate_groups=duplicate_groups,identical_gallery_groups=identical_galleries,
                      shared_frames_different_garment_types=target_groups,issues=issues[:100],issue_count=len(issues),
                      table_hashes={name:hashlib.sha256((folder/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
                                    for name in ['scraped_products.csv','photos.csv','source_metadata.json']})
    report['validation'] = validation
    report.pop('validation_stale',None)
    atomic_json(report_path, report)
    return validation


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--brand',choices=['lcw','mango','koton','defacto','loft'],default='lcw')
    args=parser.parse_args()
    result=validate_collection(brand=args.brand)
    hidden=['cross_product_duplicate_groups','table_hashes','identical_gallery_groups','shared_frames_different_garment_types']
    print(json.dumps({k:v for k,v in result.items() if k not in hidden},ensure_ascii=False,indent=2))
    raise SystemExit(0 if result['passed'] else 1)


if __name__=='__main__':
    main()
