"""Build a portable, source-seeded 600-product Label Studio review package."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image

from .schema import ROOT, SOURCE, VOCAB, MULTI_FEATURES, TITLES_TR, VALUES_TR, read_csv, label_config
from .review import write_csv, write_json, validate_value

KINDS = ('tshirt', 'shirt', 'trousers', 'sweatpants', 'sweater', 'sweatshirt')
BRANDS = ('mango', 'lcw', 'koton', 'defacto', 'loft')
BATCH = 'bora'


def reserved(root):
    products, hashes = set(), set()
    for status in ('etiketli', 'etiketlenecek'):
        for name in ('dataset_index.csv', 'selection.csv'):
            folder = root / 'data' / status
            paths = list(folder.glob('*/' + name))
            if (folder / name).exists():
                paths.append(folder / name)
            for path in paths:
                for row in read_csv(path):
                    products.add((row['source'], row['product_id']))
                    if row.get('sha256'):
                        hashes.add(row['sha256'])
                    elif row.get('image_path') and (root / row['image_path']).is_file():
                        hashes.add(digest(root / row['image_path']))
    for brand in BRANDS:
        path = root / 'data/raw' / brand / 'photos.csv'
        for photo in read_csv(path) if path.exists() else []:
            if (brand, photo['product_id']) in products and photo.get('sha256'):
                hashes.add(photo['sha256'])
    return products, hashes


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def candidates(root):
    groups = defaultdict(list)
    for brand in BRANDS:
        folder = root / 'data/raw' / brand
        if not all((folder / name).exists() for name in ('source_metadata.json', 'photos.csv', 'scraped_products.csv')):
            continue
        metadata = json.loads((folder / 'source_metadata.json').read_text(encoding='utf-8'))
        photos = defaultdict(list)
        for photo in read_csv(folder / 'photos.csv'):
            if photo['download_status'] == 'downloaded' and (root / photo['image_path']).is_file():
                photos[photo['product_id']].append(photo)
        for product in read_csv(folder / 'scraped_products.csv'):
            meta = metadata.get(product['product_id'], {})
            gender = meta.get('gender')
            kind = product['scraped_type']
            if gender not in ('women', 'men') or kind not in KINDS or not photos[product['product_id']]:
                continue
            urls = [u for u in meta.get('gallery', []) if isinstance(u, str)]
            order = {urlsplit(u).path.rsplit('/', 1)[-1]: i for i, u in enumerate(urls)}
            gallery = sorted(photos[product['product_id']], key=lambda p: (
                {'front': 0, 'unknown': 1, 'side': 2, 'back': 3}.get(p['image_view'], 1),
                order.get(urlsplit(p['image_url']).path.rsplit('/', 1)[-1], len(order))))
            groups[kind, gender, brand].append((product, gallery, meta))
    return groups


def select(root, seed=423, *, pools=None, used_products=None, used_hashes=None):
    pools = candidates(root) if pools is None else pools
    if used_products is None or used_hashes is None:
        used_products, used_hashes = reserved(root)
    pools = {key: [item for item in entries
                   if (key[2], item[0]['product_id']) not in used_products
                   and not ({p['sha256'] for p in item[1]} & used_hashes)]
             for key, entries in pools.items()}
    selected = []
    rng = random.Random(seed)
    for kind in sorted(KINDS, key=lambda k: sum(len(v) for key, v in pools.items() if key[0] == k)):
        sizes = {g: len({item[1][0]['sha256'] for key, entries in pools.items()
                         if key[:2] == (kind, g) for item in entries}) for g in ('women', 'men')}
        if sum(sizes.values()) < 100:
            raise ValueError(f'Cannot select 100 distinct {kind} products.')
        women = max(min(50, sizes['women']), 100 - sizes['men'])
        for gender, quota in [('women', women), ('men', 100 - women)]:
            available = [(key[2], item) for key, entries in pools.items()
                         if key[:2] == (kind, gender) for item in entries]
            rng.shuffle(available)
            covered, brands = Counter(), Counter()
            for _ in range(quota):
                def score(entry):
                    brand, (row, _, _) = entry
                    diversity = sum(1 / (1 + covered[key, value]) for key in SOURCE.values()
                                    if (value := row.get(key)) not in (None, '', 'unknown', 'not_applicable'))
                    return -brands[brand], diversity
                available.sort(key=score, reverse=True)
                chosen = None
                while available:
                    brand, item = available.pop(0)
                    row, gallery, meta = item
                    hashes = {p['sha256'] for p in gallery}
                    if (brand, row['product_id']) in used_products or hashes & used_hashes:
                        continue
                    photo = gallery[0]
                    image = root / photo['image_path']
                    sha = digest(image)
                    if sha != photo['sha256']:
                        raise ValueError(f'Image changed: {image}')
                    with Image.open(image) as im:
                        im.load()
                        if im.mode != 'RGB' or max(im.size) > 512:
                            raise ValueError(f'Unexpected image format: {image}')
                    chosen = (row, gallery, meta, gender, sha)
                    break
                if chosen is None:
                    raise ValueError(f'Cannot fill {kind}/{gender} without shared gallery images.')
                selected.append(chosen)
                used_products.add((brand, row['product_id']))
                used_hashes.update(hashes)
                covered.update((key, value) for key, value in row.items())
                brands[brand] += 1
    return selected


def task_for(product, gallery, metadata, gender):
    photo = gallery[0]
    source = {**product, 'photo_id': photo['photo_id'], 'image_url': photo['image_url'], 'image_path': photo['image_path']}
    if source.get('scraped_colors') in (None, '', '[]'):
        source['scraped_colors'] = 'unknown'
    values = {}
    for feature in VOCAB:
        raw = source.get(SOURCE.get(feature, ''), 'unknown')
        if feature in ('image_view', 'presentation'):
            raw = photo.get(feature, 'unknown')
        if product['scraped_type'] in ('trousers', 'sweatpants'):
            if feature in ('neckline_shape', 'collar_shape', 'sleeve_length', 'hood'):
                raw = 'not_applicable'
        elif feature in ('leg_shape', 'trouser_length', 'waist_closure', 'pleats'):
            raw = 'not_applicable'
        items = json.loads(raw) if feature in MULTI_FEATURES and raw.startswith('[') else [raw]
        if not items or any(v not in VOCAB[feature] for v in items):
            items = ['unknown']
        values[feature] = items
    baseline = [dict(photo_id=photo['photo_id'], feature=f,
                     label=json.dumps(v, separators=(',', ':')) if f in MULTI_FEATURES and v[0] not in ('unknown', 'not_visible', 'not_applicable') else v[0],
                     coords='null', status='unreviewed') for f, v in values.items()]
    baseline += [dict(photo_id=photo['photo_id'], feature=f, label=source.get(f, 'unknown'), coords='null', status='unreviewed')
                 for f in ('material_composition',)]
    baseline.append(dict(photo_id=photo['photo_id'], feature='color', label='unknown', coords='null', status='unreviewed'))
    for f in ('material_composition', 'scraped_colors'):
        validate_value('source_colors' if f == 'scraped_colors' else f, source.get(f, 'unknown'))
    info = [f"Ürün: {metadata.get('name', '')}", f"Kaynak: {product['source']} | {gender}", f"Ürün bağlantısı: {product['product_url']}"]
    info += [f"{TITLES_TR[f]}: {source.get(column, 'unknown')}" for f, column in SOURCE.items()]
    data = dict(image='/data/local-files/?d=' + photo['image_path'],
                identity=f"{VALUES_TR[product['scraped_type']]} | {photo['photo_id']}",
                photo_id=photo['photo_id'], product_id=product['product_id'], source=product['source'],
                gender=gender, batch_id=BATCH, source_info='\n'.join(info),
                seed_source_colors=source['scraped_colors'], seed_material_composition=source['material_composition'],
                source_snapshot=source, label_snapshot=baseline,
                alternative_photos=[{k: p[k] for k in ('photo_id', 'image_path', 'image_url', 'image_view')} for p in gallery])
    result = [dict(from_name='review_' + f, to_name='image', type='choices', value={'choices': v}) for f, v in values.items()]
    return dict(data=data, predictions=[dict(model_version='retailer-seed-unreviewed', result=result)])


def build(root=ROOT, destination=None, name=BATCH):
    root = Path(root)
    if name not in ('omer', 'bora', 'emir'):
        raise ValueError('İsim omer, bora veya emir olmalı.')
    destination = Path(destination or root / 'data/etiketlenecek' / name)
    if (destination / 'manifest.json').exists():
        raise FileExistsError('Batch already exists; use a new output directory to preserve the snapshot.')
    destination.mkdir(parents=True, exist_ok=True)
    selected = select(root)
    tasks = [task_for(*entry[:4]) for entry in selected]
    for task in tasks:
        task['data']['batch_id'] = name
    # Keep snapshot bytes stable across Windows checkout and Colab/Linux.
    (destination / 'tasks.json').write_bytes(json.dumps(tasks, ensure_ascii=False, indent=2).encode('utf-8'))
    (destination / 'label_config.xml').write_text(label_config(), encoding='utf-8')
    selection = [dict(garment_type=p['scraped_type'], gender=g, source=p['source'], product_id=p['product_id'],
                      photo_id=gallery[0]['photo_id'], image_path=gallery[0]['image_path'], sha256=sha,
                      product_url=p['product_url'], alternatives=len(gallery))
                 for p, gallery, _, g, sha in selected]
    write_csv(destination / 'selection.csv', list(selection[0]), selection)
    manifest = dict(batch_id=name, status='etiketlenecek', seed=423, products=len(tasks), photos=len(tasks),
                    class_counts=dict(Counter(r['garment_type'] for r in selection)),
                    counts=dict(sorted(Counter('/'.join((r['garment_type'], r['gender'], r['source'])) for r in selection).items())),
                    source_counts=dict(Counter(r['source'] for r in selection)),
                    gender_counts=dict(Counter(r['gender'] for r in selection)),
                    task_sha256=digest(destination / 'tasks.json'),
                    notes=['One selected photo per distinct product; gallery references retained, not annotated.',
                           'Retailer seeds are unreviewed, not AI labels or human ground truth.',
                           'No Zara products, source tables or existing annotation workspaces were changed.',
                           f'Assigned to {name}; no API call has been made.'])
    write_json(destination / 'manifest.json', manifest)
    notebook = make_notebook(root, name)
    write_json(destination / 'Label_Studio_600_Colab.ipynb', notebook)
    (destination / 'README.txt').write_text(
        '600 ürün: 6 tür × 100; cinsiyet dağılımı manifestte kayıtlıdır.\n'
        'Label_Studio_600_Colab.ipynb dosyasını Colab’a yükle. İlk üç kod hücresini sırayla çalıştır.\n'
        'İkinci hücre bu ZIP’i ister; Drive’da saklar ve 600 fotoğrafı doğrular.\n'
        f'Bu seçimin çalışma klasörü: {name}.\n'
        'Tek kişi sunucuyu açar; ekip aynı bağlantıda çalışır.\n'
        'Her görev seçilen TEK fotoğrafın etiketidir; diğer galeri fotoğrafları etiketlenmiş sayılmaz.\n'
        'Kaynak önerileri fotoğrafa göre düzeltilmeli; bilinmeyen özellikler tahmin edilmemeli.\n'
        'Rehber: docs/etiketleme_rehberi.png. Label Studio formu değiştirilmedi.\n'
        'İnsan ve AI teslimleri ayrı saklanır. Bu paket AI isteği göndermez.\n'
        'İşleyiş: docs/annotation_review_prompt.md. Önce önceki kişinin verisini düzelt, sonra kendi 600’ünü etiketle.\n'
        'Yeni teslimlere eski Zara-only merge komutunu uygulamayın; bu tur ayrı saklanır.\n', encoding='utf-8')
    archive = package(root, destination)
    return manifest, archive


def package(root, destination):
    root, destination = Path(root), Path(destination)
    manifest = json.loads((destination / 'manifest.json').read_text(encoding='utf-8'))
    selection = read_csv(destination / 'selection.csv')
    if len(selection) != 600 or digest(destination / 'tasks.json') != manifest['task_sha256']:
        raise ValueError('Existing package must contain the unchanged 600-task selection.')
    archive = destination / (manifest['batch_id'] + '.zip')
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as z:
        for filename in ('tasks.json', 'selection.csv', 'manifest.json', 'label_config.xml', 'README.txt', 'Label_Studio_600_Colab.ipynb'):
            z.write(destination / filename, filename)
        for row in selection:
            path = (root / row['image_path']).resolve()
            if not path.is_relative_to((root / 'data/raw/images').resolve()) or digest(path) != row['sha256']:
                raise ValueError('Selected image is outside the photo folder or has changed.')
            z.write(path, row['image_path'])
        z.write(root / 'docs/etiketleme_rehberi.png', 'docs/etiketleme_rehberi.png')
    return archive


def make_notebook(root, name=BATCH):
    notebook = json.loads((root / 'notebooks/Label_Studio_Colab.ipynb').read_text(encoding='utf-8'))
    cells = notebook['cells']
    def replace(i, text):
        cells[i]['source'] = text.splitlines(keepends=True)
    replace(0, '# 600 ürün — ortak Label Studio\n\n6 tür × 100 ürün; her türde 50 kadın + 50 erkek. Tek kişi sunucuyu açar, ekip aynı bağlantıda çalışır.\n\nİlk üç kod hücresini çalıştır. İkinci hücrede balanced_600_v1.zip dosyasını yükle. Sonraki açılışlarda paket Drive’dan geri yüklenir. Eski Zara oturumu korunur. Private repo için GITHUB_TOKEN, bağlantı için NGROK_AUTHTOKEN Colab Secrets üzerinden kullanılır.\n\nEtiketler yalnızca gösterilen fotoğrafa aittir. Aynı ürüne ait diğer fotoğrafların koordinatları kopyalanmaz. AI ve insan teslimleri ayrı saklanır.\n')
    replace(2, UPLOAD_CELL)
    startup = ''.join(cells[3]['source'])
    startup = startup.replace('from src.annotation.colab import Session', 'from src.annotation.colab import Session as BaseSession\n' + SESSION_CLASS)
    replace(3, startup)
    replace(6, '## Teslim\n\nAşağıdaki hücre etiketleri, kaynak düzeltmelerini ve manifesti ZIP olarak indirir. Bunlar bu turun **insan** teslimidir; AI çıktıları ayrı tutulur. Teslimi proje sorumlusuna ilet. Eski Zara birleştirme komutu bu yeni kaynaklar için kullanılmaz. Drive sunucu yedekleri ve gizli anahtarlar teslim paketine dahil edilmez.\n')
    export = ''.join(cells[7]['source']).replace('("shared_" + stamp)', '("balanced600_human_" + stamp)').replace('f"data/annotations/submissions/shared/{stamp}/"', 'f"data/annotations/submissions/shared/balanced_600_v1/{stamp}/"')
    replace(7, export)
    replace(10, '## Devam etme\n\nAynı BATCH ve Drive klasörüyle ilk üç kod hücresini çalıştır. Güncel ham JSON indirme hücresi de kalıcı olarak bulunur. İnsan teslimleri ayrı tutulur; AI karşılaştırması yapılacaksa insanlara AI tahminleri gösterilmeden önce insan teslimi dondurulur. Notebook kaydedilmeden önce çıktıları temizle.\n')
    for cell in cells:
        cell['source'] = [line.replace('balanced_600_v1', name)
                          .replace('6 tür × 100 ürün; her türde 50 kadın + 50 erkek.',
                                   '6 tür × 100 ürün; cinsiyet dağılımı manifestte kayıtlıdır.')
                          .replace('balanced600_human_', name + '_human_')
                          .replace('data/annotations/submissions/shared/' + name + '/{stamp}/',
                                   'data/inceleme/' + name + '/{stamp}/')
                          for line in cell['source']]
        if cell['cell_type'] == 'code':
            cell['outputs'] = []
            cell['execution_count'] = None
    return notebook


UPLOAD_CELL = '''# 2 — 600 ürün paketini yükle / Drive’dan geri al
import json, hashlib, zipfile, shutil
from google.colab import drive, files
BATCH = "balanced_600_v1"
drive.mount("/content/drive")
WORKSPACE = Path("/content/drive/MyDrive/CS423_labeling") / BATCH / "shared"
WORKSPACE.mkdir(parents=True, exist_ok=True)
PACKAGE = WORKSPACE / "balanced_600_v1.zip"
if not PACKAGE.exists():
    print("balanced_600_v1.zip dosyasını seç.")
    uploaded = files.upload()
    if len(uploaded) != 1 or "balanced_600_v1.zip" not in uploaded:
        raise ValueError("Yalnızca balanced_600_v1.zip yükle.")
    PACKAGE.write_bytes(uploaded["balanced_600_v1.zip"])
    del uploaded
with zipfile.ZipFile(PACKAGE) as z:
    manifest = json.loads(z.read("manifest.json"))
    tasks_bytes = z.read("tasks.json")
    tasks = json.loads(tasks_bytes)
    assert manifest["batch_id"] == BATCH and len(tasks) == 600
    assert hashlib.sha256(tasks_bytes).hexdigest() == manifest["task_sha256"]
    import csv, io
    selection = list(csv.DictReader(io.StringIO(z.read("selection.csv").decode("utf-8"))))
    by_photo = {r["photo_id"]: r for r in selection}
    assert len(by_photo) == 600
    for task in tasks:
        data = task["data"]
        row = by_photo[data["photo_id"]]
        rel = row["image_path"]
        target = (REPO / rel).resolve()
        assert target.is_relative_to((REPO / "data/raw/images").resolve())
        assert data["source_snapshot"]["image_path"] == rel
        content = z.read(rel)
        assert hashlib.sha256(content).hexdigest() == row["sha256"]
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError("Mevcut fotoğraf farklı; üzerine yazılmadı: " + rel)
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
    BATCH_CONFIG = z.read("label_config.xml").decode("utf-8")
task_file = WORKSPACE / "tasks.json"
if task_file.exists():
    if json.loads(task_file.read_text(encoding="utf-8")) != tasks:
        raise ValueError("Bu Drive klasöründe farklı görevler var; mevcut çalışma korunuyor.")
else:
    task_file.write_bytes(tasks_bytes)
print("Hazır:", manifest["class_counts"], "| Toplam:", len(tasks))
'''

SESSION_CLASS = '''
class Session(BaseSession):
    def _start(self, password, public_url=None):
        project_id = super()._start(password, public_url)
        # Authorize each selected brand directory; do not sync/import other images.
        storages = self.request("GET", f"/api/storages/localfiles/?project={project_id}")
        for directory in sorted({str((self.root / t["data"]["source_snapshot"]["image_path"]).parent) for t in self.tasks}):
            if not any(s.get("path") == directory for s in storages):
                self.request("POST", "/api/storages/localfiles/", json={"project": project_id, "path": directory, "use_blob_urls": True, "recursive_scan": False})
        self.request("PATCH", f"/api/projects/{project_id}/", json={"label_config": BATCH_CONFIG})
        self.backup()
        return project_id
'''


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--name', choices=('omer', 'bora', 'emir'), default=BATCH)
    parser.add_argument('--package-existing', action='store_true')
    args = parser.parse_args()
    if args.package_existing:
        folder = args.output or ROOT / 'data/etiketlenecek' / args.name
        archive = package(ROOT, folder)
        manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
    else:
        manifest, archive = build(destination=args.output, name=args.name)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    print(archive)
