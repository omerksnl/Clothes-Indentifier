"""Training-only, capped rarity sampling for the Final B experiment."""
from __future__ import annotations

import hashlib
import json
import math
from collections import Counter

FEATURES = ('fabric_appearance', 'decoration', 'leg_shape', 'trouser_length', 'collar_shape')
POLICY = dict(version='attribute-rarity-max-v1', features=list(FEATURES), smoothing=20,
              cap=3, replacement=True, epoch_size='train_count', seed_rule='training_seed + zero_based_epoch')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def labels(record, feature, categories, multilabel):
    target = record['targets']
    if target['applicability'].get(feature) != 1:
        return []
    if feature in categories:
        value = target['categorical'].get(feature)
        return [] if value is None or value < 0 else [categories[feature][value]]
    value = target['multilabel'].get(feature)
    if value is None:
        return []
    return [name for name, positive in zip(multilabel[feature], value) if positive == 1 and name != 'none']


def plan(training_records, categories, multilabel):
    if not training_records:
        raise ValueError('Sampling requires training records.')
    ids = [r['photo_id'] for r in training_records]
    if len(set(ids)) != len(ids):
        raise ValueError('Training IDs must be unique before replacement sampling.')
    counts = {f: Counter(name for r in training_records for name in labels(r, f, categories, multilabel))
              for f in FEATURES}
    rarity = {f: {name: min(3., math.sqrt((max(values.values()) + 20) / (count + 20)))
                  for name, count in values.items()} for f, values in counts.items()}
    weights = [max([1.] + [rarity[f][name] for f in FEATURES
                           for name in labels(r, f, categories, multilabel)]) for r in training_records]
    if not all(math.isfinite(w) and 1 <= w <= 3 for w in weights):
        raise ValueError('Sampling weight outside [1,3].')
    protocol = dict(POLICY, train_count=len(ids), counts=counts, rarity=rarity,
                    weights_sha256=digest(list(zip(ids, weights))))
    protocol['sha256'] = digest(protocol)
    return weights, protocol


def epoch_order(weights, seed, zero_based_epoch):
    import torch
    from torch.utils.data import WeightedRandomSampler
    generator = torch.Generator().manual_seed(seed + zero_based_epoch)
    order = list(WeightedRandomSampler(weights, num_samples=len(weights), replacement=True, generator=generator))
    return order, hashlib.sha256(generator.get_state().numpy().tobytes()).hexdigest()


def epoch_summary(records, order, seed, epoch, categories, multilabel, rng_sha256):
    if len(order) != len(records):
        raise ValueError('An epoch must draw exactly train_count samples.')
    selected = [records[i] for i in order]
    return dict(epoch=epoch + 1, seed=seed + epoch, draws=len(order), unique_photos=len(set(order)),
                duplicate_draws=len(order) - len(set(order)), order_sha256=digest(order),
                sampler_rng_sha256=rng_sha256,
                class_draws={f: dict(Counter(name for r in selected for name in labels(r, f, categories, multilabel)))
                             for f in FEATURES},
                garment_type_draws=dict(Counter(r['targets']['categorical'].get('garment_type') for r in selected)),
                source_draws=dict(Counter(r.get('source', 'unknown') for r in selected)))
