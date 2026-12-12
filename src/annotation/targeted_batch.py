"""Reserve new annotation tasks using training-only coverage and source hints."""
from __future__ import annotations

import argparse
import json
import math
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

from .balanced_batch import candidates, digest, make_notebook, reserved, task_for, KINDS
from .review import write_csv, write_json
from .schema import ROOT, SOURCE, VOCAB, MULTI_FEATURES, label_config, read_csv
from src.scrapers.mango import folded
from src.training.experiment_data import group_records

PEOPLE = ('omer', 'bora', 'emir')
MISSING = {'unknown', 'not_visible', 'not_applicable'}
FEATURES = set(VOCAB) - {'fit', 'presentation', 'image_view'}
RULES = {
    ('pattern', 'polka_dot'): r'puanti|polka',
    ('pattern', 'checked'): r'kareli|ekose|gingham|checked',
    ('pattern', 'heathered'): r'melanj|heather',
    ('decoration', 'floral'): r'cicek|floral',
    ('decoration', 'geometric'): r'geometr',
    ('neckline_shape', 'square'): r'kare yaka|square neck',
    ('neckline_shape', 'scoop_u'): r'u yaka|havuz yaka|scoop',
    ('collar_shape', 'shawl_collar'): r'sal yaka|shawl collar',
    ('collar_shape', 'turtleneck'): r'balikci yaka|turtleneck',
    ('collar_shape', 'button_down'): r'dugmeli yaka|button.down collar',
    ('sleeve_length', 'three_quarter'): r'truvakar|3/4 kol|three.quarter',
    ('sleeve_length', 'elbow'): r'dirsek|elbow',
    ('fabric_appearance', 'corduroy'): r'fitilli kadife|corduroy',
    ('fabric_appearance', 'velvet_like'): r'kadife|velvet',
    ('fabric_appearance', 'leather_like'): r'suni deri|deri gorunum|faux leather',
    ('fabric_appearance', 'shiny_satin_like'): r'saten|satin',
    ('fabric_appearance', 'fleece_fuzzy'): r'pelus|polar|sherpa|fleece',
    ('fabric_appearance', 'terry'): r'havlu|terry',
    ('hood', 'present'): r'kapusonlu|hooded',
    ('leg_shape', 'barrel'): r'barrel|fici paca',
    ('trouser_length', 'cropped'): r'cropped|kisa paca|bilek boy',
    ('pleats', 'present'): r'pileli|pleated',
}


def coverage(root, split):
    train = set(split['train_order'])
    by_photo = defaultdict(lambda: defaultdict(set))
    for row in read_csv(root / 'data/etiketli/labels.csv'):
        if row['photo_id'] not in train or row['status'] == 'rejected':
            continue
        if row['feature'] not in VOCAB:
            continue
        raw = row['label']
        values = json.loads(raw) if row['feature'] in MULTI_FEATURES and raw.startswith('[') else [raw]
        by_photo[row['photo_id']][row['feature']].update(values)
    counts = defaultdict(Counter)
    for features in by_photo.values():
        for feature, values in features.items():
            counts[feature].update(values)
    return counts, len(by_photo)


def hints(product, metadata):
    found = set()
    for feature, column in SOURCE.items():
        value = product.get(column, 'unknown')
        if feature not in FEATURES or not value or value in MISSING:
            continue
        values = json.loads(value) if value.startswith('[') else [value]
        found.update((feature, v) for v in values if v in VOCAB[feature] and v not in MISSING)
    text = folded(' '.join(str(metadata.get(k, '')) for k in ('name', 'name_en')))
    found.update(key for key, pattern in RULES.items() if re.search(pattern, text))
    if ('fabric_appearance', 'corduroy') in found:
        found.discard(('fabric_appearance', 'velvet_like'))
    return sorted(found)


def quotas(counts, available):
    result = Counter()
    for _ in range(1800):
        possible = [kind for kind in KINDS if result[kind] < available[kind]]
        if not possible:
            raise ValueError('Fewer than 1800 unused eligible products.')
        kind = min(possible, key=lambda k: ((counts['garment_type'][k] + result[k]) * (result[k] + 1), k))
        result[kind] += 1
    return result


def choose(entries, counts, target, banned, seed):
    rng = random.Random(seed)
    remaining = [entry for entry in entries if entry['product']['product_id'] not in banned]
    rng.shuffle(remaining)
    selected, taken, seen, brands, genders, gallery_hashes = [], Counter(), Counter(), Counter(), Counter(), set()
    while len(selected) < 1800:
        best, best_score = None, -1
        for entry in remaining:
            product = entry['product']
            kind, brand = product['scraped_type'], product['source']
            if taken[kind] >= target[kind] or entry['hashes'] & gallery_hashes:
                continue
            rare = sum(1 / math.sqrt(10 + counts[f][v] + 3 * seen[f, v])
                       for f, v in entry['hints'] if f != 'garment_type' and counts[f][v] < 200)
            score = (1 + 5 * rare) / (1 + brands[kind, brand] / 30 + genders[kind, entry['gender']] / 80)
            if score > best_score:
                best, best_score = entry, score
        if best is None:
            raise ValueError('Cannot fill coverage quotas after duplicate exclusions.')
        remaining.remove(best)
        selected.append(best)
        kind, brand = best['product']['scraped_type'], best['product']['source']
        taken[kind] += 1
        seen.update(best['hints'])
        brands[kind, brand] += 1
        genders[kind, best['gender']] += 1
        gallery_hashes.update(best['hashes'])
    return selected


def record(entry):
    product, photo = entry['product'], entry['gallery'][0]
    return {**{k: photo[k] for k in ('photo_id', 'image_path', 'sha256')},
            **{k: product[k] for k in ('product_id', 'source')}}


def build(root, split_path, round_id, seed):
    root = root.resolve()
    report = root / 'reports' / ('data_expansion_' + round_id)
    destinations = {p: root / 'data/etiketlenecek' / p for p in PEOPLE}
    if report.exists() or any((d / 'manifest.json').exists() for d in destinations.values()):
        raise FileExistsError('Round report or pending batch exists; preserve it instead of overwriting.')
    split = json.loads(split_path.read_text(encoding='utf-8'))
    counts, train_labeled = coverage(root, split)
    protected = {root / 'data/etiketli' / name for name in ('selection.csv', 'labels.csv', 'dataset_index.csv', 'manifest.json', 'review_status.json')}
    before = {p: digest(p) for p in protected}
    used, used_hashes = reserved(root)
    old = read_csv(root / 'data/etiketli/selection.csv')
    entries = []
    for (_, gender, brand), pool in candidates(root).items():
        for product, gallery, metadata in pool:
            hashes = {p['sha256'] for p in gallery}
            if (brand, product['product_id']) in used or hashes & used_hashes:
                continue
            entries.append(dict(product=product, gallery=gallery, metadata=metadata, gender=gender,
                                hashes=hashes, hints=hints(product, metadata)))
    entries.sort(key=lambda e: (-sum(1 / math.sqrt(10 + counts[f][v]) for f, v in e['hints']
                                    if f != 'garment_type' and counts[f][v] < 200), e['product']['product_id']))
    unique, hashes_seen, families_seen = [], set(), set()
    old_families = {(r['source'], '_'.join(r['product_id'].lower().split('_')[:2])) for r in old}
    exact_rejects = 0
    for entry in entries:
        product = entry['product']
        family = (product['source'], '_'.join(product['product_id'].lower().split('_')[:2]))
        if entry['hashes'] & hashes_seen or family in families_seen or family in old_families:
            exact_rejects += 1
            continue
        unique.append(entry)
        hashes_seen.update(entry['hashes'])
        families_seen.add(family)
    entries = unique
    available = Counter(e['product']['scraped_type'] for e in entries)
    banned = set()
    for attempt in range(6):
        eligible = Counter(e['product']['scraped_type'] for e in entries if e['product']['product_id'] not in banned)
        target = quotas(counts, eligible)
        selected = choose(entries, counts, target, banned, seed)
        grouped = group_records(old + [record(e) for e in selected], root)
        old_ids = {r['photo_id'] for r in old}
        groups = defaultdict(list)
        for row in grouped:
            groups[row['group']].append(row)
        reject = set()
        for members in groups.values():
            new = sorted((r for r in members if r['photo_id'] not in old_ids), key=lambda r: r['photo_id'])
            if not new:
                continue
            if any(r['photo_id'] in old_ids for r in members):
                reject.update(r['product_id'] for r in new)
            else:
                reject.update(r['product_id'] for r in new[1:])
        print(f'Pass {attempt+1}: selected={len(selected)}, related/near-duplicate rejects={len(reject)}', flush=True)
        if not reject:
            break
        banned.update(reject)
    else:
        raise ValueError('Duplicate filter did not converge; no tasks were written.')
    owners = {person: [] for person in PEOPLE}
    distribution = {p: Counter() for p in PEOPLE}
    for entry in selected:
        kind = entry['product']['scraped_type']
        person = min((p for p in PEOPLE if len(owners[p]) < 600),
                     key=lambda p: (distribution[p][kind], len(owners[p]), PEOPLE.index(p)))
        owners[person].append(entry)
        distribution[person][kind] += 1
    assert all(len(v) == 600 for v in owners.values())
    for entry in selected:
        for photo in entry['gallery']:
            path = root / photo['image_path']
            if digest(path) != photo['sha256']:
                raise ValueError(f'Image changed: {path}')
        with Image.open(root / entry['gallery'][0]['image_path']) as im:
            im.load()
            if im.mode != 'RGB' or min(im.size) < 100:
                raise ValueError('Invalid selected image format or dimensions.')
    existing_index = read_csv(root / 'data/etiketli/dataset_index.csv')
    summary = dict(round=round_id, seed=seed, existing_selected=len(old),
                   existing_labeled=sum(r['status'] not in ('excluded', 'pending') for r in existing_index),
                   split_sha256=digest(split_path), training_split_ids=len(split['train_order']),
                   training_ids_with_current_labels=train_labeled, unused_eligible=len(entries),
                   available_by_type=dict(available), selected=1800, source_type_quotas=dict(target),
                   duplicate_products_rejected=len(banned), duplicate_gallery_or_family_candidates_removed=exact_rejects, pending_labeled=0,
                   leakage_control='Existing product families, every reserved gallery SHA256, and selected-image pHash plus close RGB-pixel agreement.',
                   coverage_scope='Current labels restricted to the existing training IDs; no validation/test labels or errors used.',
                   selection_scope='Source type and rare attribute hints; no new visual annotation or presentation claim.',
                   original_file_sha256={str(p.relative_to(root)): value for p, value in before.items()})
    coverage_rows = [dict(feature=f, value=v, train_photos=counts[f][v], priority='rare' if counts[f][v] < 200 else 'covered')
                     for f in sorted(FEATURES) for v in VOCAB[f] if v not in MISSING]
    write_csv(report / 'training_coverage.csv', list(coverage_rows[0]), coverage_rows)
    hint_rows = []
    for person, own in owners.items():
        destination = destinations[person]
        tasks, selection = [], []
        for entry in own:
            product, gallery, meta, gender = (entry[k] for k in ('product', 'gallery', 'metadata', 'gender'))
            task = task_for(product, gallery, meta, gender)
            task['data'].update(batch_id=person+'_'+round_id, round_id=round_id, annotation_status='pending')
            tasks.append(task)
            row = dict(garment_type=product['scraped_type'], gender=gender, source=product['source'],
                       product_id=product['product_id'], photo_id=gallery[0]['photo_id'], image_path=gallery[0]['image_path'],
                       sha256=gallery[0]['sha256'], product_url=product['product_url'], alternatives=len(gallery), labeler=person)
            selection.append(row)
            hint_rows.append(dict(owner=person, photo_id=row['photo_id'], source_type=row['garment_type'],
                                  selection_hints=json.dumps(entry['hints'], ensure_ascii=False), evidence='source_metadata_unverified'))
        write_csv(destination / 'selection.csv', list(selection[0]), selection)
        (destination / 'tasks.json').write_bytes(json.dumps(tasks, ensure_ascii=False, indent=2).encode('utf-8'))
        selection_path = destination / 'selection.csv'
        selection_path.write_bytes(selection_path.read_bytes().replace(b'\r\n', b'\n'))
        (destination / 'label_config.xml').write_text(label_config(), encoding='utf-8')
        manifest = dict(batch_id=person+'_'+round_id, owner=person, round=round_id, products=600, photos=600,
                        status='pending', labeled_photos=0,
                        cumulative_reserved=sum(r['labeler'] == person for r in old) + 600,
                        class_counts=dict(distribution[person]), gender_counts=dict(Counter(r['gender'] for r in selection)),
                        source_counts=dict(Counter(r['source'] for r in selection)), task_sha256=digest(destination / 'tasks.json'),
                        selection_sha256=digest(destination / 'selection.csv'),
                        notes=['Standalone pending batch; current 9000-task annotations and frozen training splits unchanged.',
                               'Source hints and retailer predictions are not visual labels. No new photo is reviewed yet.',
                               'One selected photo per new product; gallery alternatives are not additional labeled examples.',
                               'Presentation remains unknown unless visually verified. Never infer flat lay from gallery order.'])
        write_json(destination / 'manifest.json', manifest)
        notebook = make_notebook(root, manifest['batch_id'])
        notebook['cells'][0]['source'] = [f'# {person} — {round_id}: hedefli yeni 600\n',
            '\nTür dağılımı eşit değildir; manifesti okuyun. Kaynak ipuçları görsel etiket değildir.\n',
            f'\nPaket: {manifest["batch_id"]}.zip. Önceki 3000 görev ayrı kalır; bu paket yalnız yeni 600 üründür.\n']
        write_json(destination / 'Label_Studio_600_Colab.ipynb', notebook)
        (destination / 'README.txt').write_text(
            f'{person} — {round_id}: yeni 600 ürün. Tür dağılımı manifest.json içinde.\n'
            'Önceki 3000 görev korunur. Toplam ayrılmış ürün: 3600; yeni 600 henüz etiketli değildir.\n'
            'Her görevi yalnız seçilmiş fotoğrafa göre etiketle. Alternatif görselleri ayrı örnek sayma.\n'
            'Kaynak önerilerini ve nadir özellik ipuçlarını doğru kabul etme; görünmeyen özelliği tahmin etme.\n'
            'Kıyafet türünü kotayı korumak için değiştirme. Flat lay / tek ürün / kişi üzerindeki ayrımını görselden yap.\n'
            'Renkleri hedef kıyafetten al; geometri seçilen fotoğrafa ait olmalı.\n'
            'İlk AI teslimini ai_labels_'+round_id+'.csv adıyla sakla; çapraz inceleme henüz yapılmış sayılmaz.\n'
            'Ortak etiketli dosyaları bu kaynak tahminleriyle değiştirme. Rehber: docs/data_labeling.md.\n', encoding='utf-8')
        summary[person] = manifest
    write_csv(report / 'selection_hints.csv', list(hint_rows[0]), hint_rows)
    summary['selected_source_hints'] = {f'{f}:{v}': n for (f, v), n in Counter(h for e in selected for h in e['hints']).items()}
    summary['selected_by_source'] = dict(Counter(e['product']['source'] for e in selected))
    write_json(report / 'allocation.json', summary)
    assert all(digest(p) == value for p, value in before.items())
    print(json.dumps({k: summary[k] for k in ('selected', 'source_type_quotas', 'selected_by_source', 'duplicate_products_rejected')}, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--split', required=True, type=Path)
    parser.add_argument('--round', required=True)
    parser.add_argument('--seed', type=int, default=20261212)
    args = parser.parse_args()
    if not re.fullmatch(r'\d{8}', args.round):
        parser.error('Round must be YYYYMMDD.')
    build(ROOT, args.split, args.round, args.seed)
