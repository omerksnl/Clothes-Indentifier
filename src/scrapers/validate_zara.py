"""Check the bundled Zara pilot locally, without contacting Zara."""
from __future__ import annotations
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
FEATURES = {'garment_type', 'neckline_shape', 'collar_shape', 'sleeve_length',
            'pattern', 'decoration', 'hood', 'fit', 'fabric_appearance',
            'material_composition', 'leg_shape', 'color', 'image_view', 'presentation'}


def validate(root: Path = ROOT) -> dict:
    with (root / 'data/raw/zara/scraped_products.csv').open(encoding='utf-8', newline='') as f:
        records = list(csv.DictReader(f))
    if not records:
        raise ValueError('Zara source table is empty.')
    seen_photos, seen_products, seen_hashes = set(), set(), set()
    for row in records:
        photo, product = row['photo_id'], row['product_id']
        if row['source'] != 'zara' or photo in seen_photos or product in seen_products:
            raise ValueError(f'Duplicate or invalid source identity: {photo}')
        seen_photos.add(photo); seen_products.add(product)
        if urlparse(row['product_url']).hostname != 'www.zara.com' or product.removeprefix('zara_') not in urlparse(row['product_url']).path:
            raise ValueError(f'Product link does not match {product}')
        path = (root / row['image_path']).resolve()
        if not path.is_relative_to((root / 'data/raw/images/zara').resolve()):
            raise ValueError(f'Image path is outside the Zara image folder: {photo}')
        if path.stem != photo:
            raise ValueError(f'Image filename does not match {photo}')
        with Image.open(path) as image:
            if image.mode != 'RGB' or image.format != 'JPEG' or max(image.size) > 512:
                raise ValueError(f'Unexpected image format or dimensions: {photo}')
            image.verify()
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in seen_hashes:
            raise ValueError(f'Duplicate image content: {photo}')
        seen_hashes.add(digest)
        if row['material_composition'] != 'unknown':
            parts = json.loads(row['material_composition'])
            if sum(p['percent'] for p in parts) != 100:
                raise ValueError(f'Incomplete material composition: {photo}')
    with (root / 'data/annotations/labels.csv').open(encoding='utf-8', newline='') as f:
        labels = [r for r in csv.DictReader(f) if r['photo_id'] in seen_photos]
    features = {photo: set() for photo in seen_photos}
    seen_rows = set()
    for row in labels:
        key = tuple(row.values())
        if key in seen_rows:
            raise ValueError(f'Duplicate annotation row: {row["photo_id"]}')
        seen_rows.add(key)
        if row['status'] not in {'unreviewed', 'needs_review', 'verified', 'rejected'}:
            raise ValueError(f'Invalid review status: {row["photo_id"]}')
        json.loads(row['coords'])
        features[row['photo_id']].add(row['feature'])
    for photo, found in features.items():
        if found != FEATURES:
            raise ValueError(f'Missing or unexpected features for {photo}: {found ^ FEATURES}')
    return {'products': len(records), 'photos': len(seen_photos), 'unique_image_hashes': len(seen_hashes),
            'types': dict(Counter(r['scraped_type'] for r in records)), 'label_rows': len(labels),
            'review_status': dict(Counter(r['status'] for r in labels)),
            'image_bytes': sum((root / r['image_path']).stat().st_size for r in records)}


if __name__ == '__main__':
    print(json.dumps(validate(), indent=2))
