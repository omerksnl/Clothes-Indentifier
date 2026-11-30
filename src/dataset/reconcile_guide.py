"""Apply explicit, photo-specific guide reviews and rebuild current annotation tables.

Original team/API deliveries and frozen training snapshots are immutable evidence.
No image inference, network request or coordinate template is run by this module.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

from src.annotation.review import validate_coords, validate_value, write_csv, write_json
from src.annotation.schema import ROOT, VOCAB, read_csv

CURRENT = 'data/annotations/current'
FIELDS = ['photo_id', 'source', 'product_id', 'scope', 'feature', 'label', 'coords',
          'status', 'annotator', 'model', 'reviewer']
ATTR_FIELDS = ['photo_id', 'feature', 'label', 'status', 'annotator', 'model', 'reviewer']
PRODUCT_FEATURES = {'garment_type', 'fit', 'material_composition'}
PHOTO_FEATURES = {'image_view', 'presentation'}
LOWER_ONLY = {'leg_shape', 'trouser_length', 'pleats', 'waist_closure'}
UPPER_ONLY = {'neckline_shape', 'collar_shape', 'sleeve_length', 'hood'}
MISSING = {'unknown', 'not_visible', 'not_applicable'}
REVIEWER = 'codex_visual_guide_20261130'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_color(label):
    colors = json.loads(label)
    if not isinstance(colors, list) or len(colors) > 3:
        raise ValueError('At most three ranked main colours are allowed.')
    if [c['priority'] for c in colors] != list(range(1, len(colors) + 1)):
        raise ValueError('Colour priorities must be consecutive.')
    for c in colors:
        if len(c['rgb']) != 3 or any(type(v) is not int or not 0 <= v <= 255 for v in c['rgb']):
            raise ValueError('Invalid RGB value.')


def rebuild_combined(root=ROOT):
    """Build training tables from scope-aware human/AI current tables only."""
    root = Path(root)
    folder = root / CURRENT
    meta = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
    if digest(root / 'docs/etiketleme_rehberi.png') != meta['guide_sha256']:
        raise ValueError('The labeling guide changed; review the annotations against the new guide first.')
    rows = []
    for origin in ['human', 'ai']:
        path = folder / f'{origin}_labels.csv'
        if digest(path) != meta['files'][path.name]:
            raise ValueError('Current annotation table changed without updating its manifest.')
        selected = read_csv(path)
        if any(r['annotator'] != origin for r in selected):
            raise ValueError('Human and AI origins must stay separate.')
        rows.extend(selected)
    source = read_csv(root / 'data/raw/zara/scraped_products.csv')
    byid = {r['photo_id']: r for r in source}
    if {r['photo_id'] for r in rows} != set(byid):
        raise ValueError('Current annotations and collected source photos differ.')
    products, photos, labels, regions, product_labels = {}, {}, [], [], {}
    scope_keys = set()
    for row in rows:
        photo = row['photo_id']
        original = byid[photo]
        if (row['source'], row['product_id']) != (original['source'], original['product_id']):
            raise ValueError('Annotation identity does not match its photo.')
        if not (root / original['image_path']).is_file():
            raise ValueError('A current annotation has no image.')
        key = (row['source'], row['product_id'])
        products[key] = {k: v for k, v in original.items() if k not in {'photo_id', 'image_url', 'image_path'}}
        if photo not in photos:
            from PIL import Image
            with Image.open(root / original['image_path']) as im:
                width, height = im.size
            photos[photo] = {k: original[k] for k in ['photo_id', 'source', 'product_id', 'image_url', 'image_path']}
            photos[photo].update(width=width, height=height, target_bbox='null',
                                 annotator=row['annotator'], model=row['model'])
        feature = row['feature']
        if row['scope'] != 'region':
            marker = (photo, feature)
            if marker in scope_keys:
                raise ValueError('Repeated current feature value.')
            scope_keys.add(marker)
        if row['scope'] == 'product':
            new = {'source': key[0], 'product_id': key[1],
                   **{k: row[k] for k in ATTR_FIELDS if k != 'photo_id'}}
            pkey = (*key, feature)
            if pkey in product_labels and product_labels[pkey] != new:
                raise ValueError('Conflicting shared product information.')
            product_labels[pkey] = new
        elif row['scope'] == 'photo':
            photos[photo][feature] = row['label']
            photos[photo][feature + '_status'] = row['status']
            photos[photo][feature + '_reviewer'] = row['reviewer']
        elif row['scope'] == 'attribute':
            if feature == 'color':
                validate_color(row['label'])
            else:
                validate_value(feature, row['label'])
            labels.append({k: row[k] for k in ATTR_FIELDS})
        elif row['scope'] == 'region':
            coords = json.loads(row['coords'])
            validate_coords(coords)
            if row['label'] in MISSING | {'none', 'absent', 'collarless', 'sleeveless', '["none"]'}:
                raise ValueError('Missing or absent features cannot have evidence regions.')
            fingerprint = json.dumps({k: row[k] for k in ['photo_id', 'feature', 'label', 'coords']}, sort_keys=True)
            regions.append({'region_id': hashlib.sha256(fingerprint.encode()).hexdigest()[:16],
                            **{k: row[k] for k in ATTR_FIELDS}, 'coords': row['coords']})
        else:
            raise ValueError('Unknown annotation scope.')
    attrs = {(r['photo_id'], r['feature']): r['label'] for r in labels}
    for region in regions:
        value = attrs[region['photo_id'], region['feature']]
        if region['feature'] == 'color':
            if json.loads(region['label'])['priority'] not in {c['priority'] for c in json.loads(value)}:
                raise ValueError('Colour sample and ranked colour target disagree.')
        elif region['label'] != value:
            raise ValueError('Region evidence and attribute label disagree.')
    queue = [{'photo_id': r['photo_id'], 'feature': r['feature'], 'issue': 'uncertain_after_guide_review',
              'details': 'Value remains masked; the reference does not justify guessing hidden information.'}
             for r in labels if r['label'] in {'unknown', 'not_visible'}]
    out = root / 'data/combined'
    for name, values, fields in [
        ('products', list(products.values()), None), ('photos', list(photos.values()), None),
        ('product_labels', list(product_labels.values()), None), ('labels', labels, ATTR_FIELDS),
        ('regions', regions, ['region_id', *ATTR_FIELDS, 'coords']),
        ('review_queue', queue, ['photo_id', 'feature', 'issue', 'details']),
        ('corrections', meta['corrections'], ['photo_id', 'feature', 'old_label', 'new_label', 'reason', 'reviewer']),
    ]:
        write_csv(out / (name + '.csv'), fields or list(values[0]), values)
    manifest = {
        'schema_version': 3, 'created_date': '2026-11-30', 'products': len(products), 'photos': len(photos),
        'visual_attribute_rows': len(labels), 'product_label_rows': len(product_labels), 'regions': len(regions),
        'review_queue_rows': len(queue), 'corrections': len(meta['corrections']),
        'photos_by_annotator': dict(Counter(r['annotator'] for r in photos.values())),
        'sources': [CURRENT + '/human_labels.csv', CURRENT + '/ai_labels.csv'],
        'photo_metadata_review': 'data/annotations/review_overrides.csv',
        'legacy_pilot_snapshot': 'data/snapshots/pilot_v1',
        'presentation_values': VOCAB['presentation'], 'image_view_values': VOCAB['image_view'],
        'guide': 'docs/etiketleme_rehberi.png', 'guide_sha256': meta['guide_sha256'],
        'review_decisions': 'data/annotations/guide_review.json',
        'geometry_review': 'AI-reviewed reference boxes, not segmentation masks or new human gold labels.',
    }
    write_json(out / 'manifest.json', manifest)
    return manifest


def apply_review(root=ROOT):
    """Use checked per-photo decisions; keep original annotation submissions intact."""
    root = Path(root)
    current_manifest=root / CURRENT / 'manifest.json'
    if current_manifest.exists() and json.loads(current_manifest.read_text(encoding='utf-8')).get('later_reviews'):
        raise ValueError('Newer Label Studio reviews exist; rebuild current tables instead of reapplying the old guide migration.')
    decisions = json.loads((root / 'data/annotations/guide_review.json').read_text(encoding='utf-8'))
    source = {r['photo_id']: r for r in read_csv(root / 'data/raw/zara/scraped_products.csv')}
    baseline = root / '.cache/guide_migration_baseline'
    if not baseline.exists():
        import shutil
        baseline.mkdir(parents=True)
        for name in ['photos', 'products', 'product_labels', 'labels', 'regions', 'manifest']:
            suffix = '.json' if name == 'manifest' else '.csv'
            shutil.copy2(root / 'data/combined' / (name + suffix), baseline / (name + suffix))
    if len({r['photo_id'] for r in decisions}) != len(decisions) or {r['photo_id'] for r in decisions} != set(source):
        raise ValueError('Review must cover each current photo exactly once.')
    outputs = {'human': [], 'ai': []}
    changes = []
    for decision in decisions:
        photo = decision['photo_id']
        original = source[photo]
        if decision['review_status'] != 'visual_checked' or digest(root / original['image_path']) != decision['image_sha256']:
            raise ValueError('Unreviewed decision or changed photo: ' + photo)
        meta = decision['photo_metadata']
        origin, model = meta['annotator'], meta['model']
        def row(scope, feature, label, coords='null', status='ai_checked', reviewer=REVIEWER):
            return dict(zip(FIELDS, [photo, original['source'], original['product_id'], scope, feature,
                                    label, coords, status, origin, model, reviewer]))
        for p in decision['product_metadata']:
            outputs[origin].append(row('product', p['feature'], p['label'], status=p['status'], reviewer=p['reviewer']))
        for f in sorted(PHOTO_FEATURES):
            outputs[origin].append(row('photo', f, meta[f], status=meta[f + '_status'], reviewer=meta[f + '_reviewer']))
        kind = next(p['label'] for p in decision['product_metadata'] if p['feature'] == 'garment_type')
        for feature, label in decision['values'].items():
            if feature == 'color':
                validate_color(label)
            else:
                validate_value(feature, label)
            if kind in {'trousers', 'sweatpants'} and feature in UPPER_ONLY and label != 'not_applicable':
                raise ValueError('Upper-only label on a bottom garment.')
            if kind not in {'trousers', 'sweatpants'} and feature in LOWER_ONLY and label != 'not_applicable':
                raise ValueError('Lower-only label on an upper garment.')
            old = decision['baseline_attributes'].get(feature, {'label': 'unknown', 'status': 'needs_review'})
            status = 'needs_review' if label in {'unknown','not_visible'} else (
                'verified' if old['label']==label and old['status']=='verified' else 'ai_checked')
            outputs[origin].append(row('attribute', feature, label, status=status))
            if old['label'] != label:
                changes.append({'photo_id': photo, 'feature': feature, 'old_label': old['label'], 'new_label': label,
                                'reason': 'Photo-specific reconciliation to the approved PNG reference.', 'reviewer': REVIEWER})
        for region in decision['regions']:
            validate_coords(region['coords'])
            outputs[origin].append(row('region', region['feature'], region['label'],
                                       json.dumps(region['coords'], separators=(',', ':'))))
    folder = root / CURRENT
    for origin, rows in outputs.items():
        write_csv(folder / f'{origin}_labels.csv', FIELDS, rows)
    write_json(folder / 'manifest.json', {
        'guide_sha256': digest(root / 'docs/etiketleme_rehberi.png'),
        'files': {origin + '_labels.csv': digest(folder / f'{origin}_labels.csv') for origin in outputs},
        'corrections': changes,
        'original_deliveries': ['data/annotations/submissions/shared/team_20261105',
                                'data/annotations/submissions/openai/openai-labeling-v2'],
        'reviewer': REVIEWER,
        'notes': 'annotator identifies original origin; new coordinates and changed values are AI-reviewed, not human gold.',
    })
    # Legacy Label Studio seeds consume one label per region, otherwise its global value.
    legacy = []
    for rows in outputs.values():
        regional = {(r['photo_id'], r['feature']) for r in rows if r['scope'] == 'region'}
        for r in rows:
            if r['scope'] != 'region' and (r['photo_id'], r['feature']) in regional:
                continue
            legacy.append({k: r[k] for k in ['photo_id', 'feature', 'label', 'coords', 'status']})
    write_csv(root / 'data/annotations/labels.csv', ['photo_id', 'feature', 'label', 'coords', 'status'], legacy)
    return rebuild_combined(root)


def sync_label_studio_reviews(root, updates):
    """Keep later team submissions authoritative after the one-time migration."""
    root=Path(root);folder=root/CURRENT;path=folder/'manifest.json'
    if not path.exists():return
    manifest=json.loads(path.read_text(encoding='utf-8'))
    current=[]
    for origin in ['human','ai']:current.extend(read_csv(folder/f'{origin}_labels.csv'))
    identities={r['photo_id']:r for r in current}
    replacements=[];remove=set()
    for photo,incoming in updates.items():
        identity=identities[photo];by_feature=defaultdict(list)
        for r in incoming:by_feature[r['feature']].append(r)
        for feature,selected in by_feature.items():
            remove.add((photo,feature));status='verified' if all(r['status']=='verified' for r in selected) else 'needs_review'
            if feature=='color':
                from statistics import median
                ranks=defaultdict(list)
                for r in selected:
                    if r['label'].startswith('{'):
                        c=json.loads(r['label']);ranks[c['priority']].append(c['rgb'])
                colors=[{'priority':rank,'rgb':[round(median(rgb[i] for rgb in samples)) for i in range(3)]}
                        for rank,samples in sorted(ranks.items())]
                validate_color(json.dumps(colors));value=json.dumps(colors,separators=(',',':'))
            else:
                values={r['label'] for r in selected};value=next(iter(values)) if len(values)==1 else 'unknown'
                if len(values)>1:status='needs_review'
            scope='product' if feature in PRODUCT_FEATURES else 'photo' if feature in PHOTO_FEATURES else 'attribute'
            new={**identity,'scope':scope,'feature':feature,'label':value,'coords':'null',
                 'status':status,'reviewer':'label_studio_team_review'}
            replacements.append(new)
            for r in selected:
                if r['coords']=='null' or value in MISSING:continue
                label=r['label']
                replacements.append({**new,'scope':'region','label':label,'coords':r['coords']})
    current=[r for r in current if (r['photo_id'],r['feature']) not in remove]+replacements
    for origin in ['human','ai']:
        file=folder/f'{origin}_labels.csv';write_csv(file,FIELDS,[r for r in current if r['annotator']==origin])
        manifest['files'][file.name]=digest(file)
    manifest['later_reviews']=sorted(set(manifest.get('later_reviews',[]))|set(updates))
    write_json(path,manifest)
    rebuild_combined(root)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true', help='Apply the checked, versioned review decisions.')
    args = parser.parse_args()
    result = apply_review() if args.apply else rebuild_combined()
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
