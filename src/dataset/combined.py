"""Read versioned combined tables and expose one joined record per photo."""
from pathlib import Path
from collections import defaultdict

from src.annotation.schema import ROOT, read_csv


def load_combined(root=ROOT):
    folder = Path(root) / 'data/combined'
    products = read_csv(folder / 'products.csv')
    labels = read_csv(folder / 'labels.csv')
    if not (folder / 'photos.csv').exists():
        return products, labels
    by_product = {(row['source'], row['product_id']): row for row in products}
    product_labels = defaultdict(list)
    for row in read_csv(folder / 'product_labels.csv'):
        product_labels[(row['source'], row['product_id'])].append(row)
    records = []
    for photo in read_csv(folder / 'photos.csv'):
        key = (photo['source'], photo['product_id'])
        if key not in by_product:
            raise ValueError(f'Photo has no product: {photo["photo_id"]}')
        records.append({**by_product[key], **photo})
        for row in product_labels[key]:
            if row['feature'] == 'garment_type':
                labels.append({**row, 'photo_id': photo['photo_id']})
    return records, labels
