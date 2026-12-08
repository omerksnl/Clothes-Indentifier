"""Read-only diagnostics on explicitly matched prediction/reference photo sets."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from sklearn.metrics import precision_recall_fscore_support, multilabel_confusion_matrix

from src.annotation.review import write_csv, write_json
from .experiment_data import CATEGORIES, MULTILABEL, FEATURES
from .experiment_metrics import score


def named_value(feature, value):
    if feature in CATEGORIES:
        return CATEGORIES[feature][value] if 0 <= value < len(CATEGORIES[feature]) else 'abstain_or_not_applicable'
    return [label for label, present in zip(MULTILABEL[feature], value) if present]


def feature_diagnostics(records, predictions, feature):
    field = 'categorical' if feature in CATEGORIES else 'multilabel'
    indices = [i for i, r in enumerate(records) if r['targets'][field][feature] is not None]
    if not indices:
        return {}, []
    truth = np.asarray([records[i]['targets'][field][feature] for i in indices])
    missing = -1 if field == 'categorical' else [0] * len(MULTILABEL[feature])
    predicted = np.asarray([predictions[i][field][feature] if predictions[i]['applicability'][feature] == 1
                            else missing for i in indices])
    supported = sorted(set(truth.tolist())) if field == 'categorical' else np.flatnonzero(truth.sum(axis=0)).tolist()
    values = {}
    for average in ('macro', 'micro'):
        labels = supported if average == 'macro' else ([-1] + list(range(len(CATEGORIES[feature])))
                  if field == 'categorical' else list(range(len(MULTILABEL[feature]))))
        if not labels:continue
        precision, recall, f1, _ = precision_recall_fscore_support(truth, predicted, labels=labels,
                                                                  average=average, zero_division=0)
        values.update({f'precision_{average}': float(precision), f'recall_{average}': float(recall)})
        if average == 'micro':values['micro_f1'] = float(f1)
    matrices = []
    if field == 'multilabel':
        for label, matrix in zip(MULTILABEL[feature], multilabel_confusion_matrix(truth, predicted)):
            for i, actual in enumerate(('absent', 'present')):
                for j, inferred in enumerate(('absent', 'present')):
                    matrices.append({'label': label, 'truth': actual, 'prediction': inferred,
                                     'count': int(matrix[i, j])})
    return values, matrices


def analyze(records, predictions_by_method, output):
    ids = [r['photo_id'] for r in records]
    if not ids or len(set(ids)) != len(ids) or not predictions_by_method:
        raise ValueError('Analysis needs unique reference photos and at least one method.')
    if any(set(predictions) != set(ids) for predictions in predictions_by_method.values()):
        raise ValueError('Every compared method must cover exactly the same photo IDs.')
    output = Path(output)
    summary, features, classes, confusions, errors, photos, groups, coverage = [], [], [], [], [], [], [], []
    for feature in FEATURES:
        for state, count in Counter(r['targets']['states'][feature] for r in records).items():
            coverage.append({'feature': feature, 'state': state, 'count': count,
                             'fraction': count / len(records)})
    all_metrics = {}
    for method, by_id in predictions_by_method.items():
        predictions = [by_id[p] for p in ids]
        metrics = score(records, predictions, breakdown=False)
        all_metrics[method] = metrics
        summary.append({'method': method, 'photos': len(records),
                        'macro_f1': metrics['selection_macro_f1'],
                        'garment_accuracy': metrics['garment_type'].get('accuracy'),
                        'all_known_discrete_exact': metrics['all_known_discrete_exact'],
                        'color_mae_rgb': metrics['color']['mae_rgb_0_255'],
                        'color_presence_micro_f1': metrics['color']['presence_micro_f1'],
                        'review_status': metrics['evaluation_status']})
        for feature in FEATURES:
            result = metrics[feature]
            diagnostic, binary_confusions = feature_diagnostics(records, predictions, feature)
            features.append({'method': method, 'feature': feature, 'count': result['count'],
                             'coverage': result['coverage'], 'accuracy': result.get('accuracy'),
                             'macro_f1': result.get('macro_f1_supported'), 'micro_f1': diagnostic.get('micro_f1'),
                             **{k: diagnostic.get(k) for k in ('precision_macro','recall_macro','precision_micro','recall_micro')},
                             'applicability_accuracy': metrics['applicability'][feature]['accuracy'],
                             'unsupported_classes': json.dumps(result.get('unsupported_classes', []))})
            for label in (CATEGORIES.get(feature) or MULTILABEL[feature]):
                values = result.get('per_class', {}).get(label)
                if values:
                    classes.append({'method': method, 'feature': feature, 'label': label,
                                    'precision': values['precision'], 'recall': values['recall'],
                                    'f1': values['f1-score'], 'support': values['support']})
            if 'confusion' in result:
                for i, truth in enumerate(result['confusion_labels']):
                    for j, predicted in enumerate(result['confusion_labels']):
                        confusions.append({'method': method, 'feature': feature, 'label': '', 'truth': truth,
                                           'prediction': predicted, 'count': result['confusion'][i][j]})
            confusions.extend({'method': method, 'feature': feature, **row} for row in binary_confusions)
        for record, prediction in zip(records, predictions):
            photo = record['photo_id']; target = record['targets']; known = wrong = 0
            for feature in FEATURES:
                applicable = target['applicability'][feature]
                if applicable is None:
                    continue
                if applicable == 0:
                    truth = 'not_applicable'
                    predicted = 'not_applicable' if prediction['applicability'][feature] == 0 else 'applicable_or_abstain'
                else:
                    field = 'categorical' if feature in CATEGORIES else 'multilabel'
                    value = target[field][feature]
                    if value is None:
                        continue
                    truth = named_value(feature, value)
                    predicted = named_value(feature, prediction[field][feature]) if prediction['applicability'][feature] == 1 else 'abstain_or_not_applicable'
                known += 1
                if truth != predicted:
                    wrong += 1
                    errors.append({'method': method, 'photo_id': photo, 'image_path': record['image_path'],
                                   'feature': feature, 'kind': 'discrete', 'truth': json.dumps(truth),
                                   'prediction': json.dumps(predicted), 'error': 1})
            color_errors = []
            if target['color_known']:
                for rank in range(3):
                    if target['present'][rank] != prediction['present'][rank]:
                        errors.append({'method': method, 'photo_id': photo, 'image_path': record['image_path'],
                                       'feature': f'color_{rank + 1}', 'kind': 'color_presence',
                                       'truth': target['present'][rank], 'prediction': prediction['present'][rank], 'error': 1})
                    if target['present'][rank]:
                        truth = np.asarray(target['rgb'][rank]) * 255
                        predicted = np.asarray(prediction['rgb'][rank]) * 255
                        mae = float(np.abs(truth - predicted).mean()); color_errors.append(mae)
                        errors.append({'method': method, 'photo_id': photo, 'image_path': record['image_path'],
                                       'feature': f'color_{rank + 1}', 'kind': 'color_rgb',
                                       'truth': json.dumps(truth.round().astype(int).tolist()),
                                       'prediction': json.dumps(predicted.round().astype(int).tolist()), 'error': mae})
            photos.append({'method': method, 'photo_id': photo, 'image_path': record['image_path'],
                           'known_discrete_features': known, 'wrong_discrete_features': wrong,
                           'discrete_error_fraction': wrong / known if known else None,
                           'mean_color_mae_rgb': float(np.mean(color_errors)) if color_errors else None})
        buckets = defaultdict(list)
        for i, r in enumerate(records):
            values = {'source': r['source'], 'presentation': r['presentation'],
                      'garment_type': r['stratum'][0],
                      'gender': r['stratum'][2] if len(r['stratum']) > 2 else 'unknown'}
            for field, value in values.items():buckets[(field, value)].append(i)
        for (field, value), indices in buckets.items():
            result = score([records[i] for i in indices], [predictions[i] for i in indices], breakdown=False)
            for feature in FEATURES:
                groups.append({'method': method, 'group': field, 'value': value, 'photos': len(indices),
                               'small_sample': len(indices) < 10 or result[feature]['count'] < 10, 'feature': feature,
                               'known_count': result[feature]['count'],
                               'macro_f1': result[feature].get('macro_f1_supported'),
                               'accuracy': result[feature].get('accuracy')})
    tables = {
        'summary': (summary, ['method','photos','macro_f1','garment_accuracy','all_known_discrete_exact','color_mae_rgb','color_presence_micro_f1','review_status']),
        'features': (features, ['method','feature','count','coverage','accuracy','precision_macro','recall_macro','precision_micro','recall_micro','macro_f1','micro_f1','applicability_accuracy','unsupported_classes']),
        'classes': (classes, ['method','feature','label','precision','recall','f1','support']),
        'confusions': (confusions, ['method','feature','label','truth','prediction','count']),
        'errors': (errors, ['method','photo_id','image_path','feature','kind','truth','prediction','error']),
        'photos': (photos, ['method','photo_id','image_path','known_discrete_features','wrong_discrete_features','discrete_error_fraction','mean_color_mae_rgb']),
        'subgroups': (groups, ['method','group','value','photos','small_sample','feature','known_count','macro_f1','accuracy']),
        'coverage': (coverage, ['feature','state','count','fraction']),
    }
    for name, (rows, columns) in tables.items():write_csv(output / f'{name}.csv', columns, rows)
    write_json(output / 'metrics.json', all_metrics)
    write_json(output / 'photo_ids.json', ids)
    (output / 'README.md').write_text(
        '# Experiment diagnostics\n\nAll methods in this directory use exactly the same photo IDs.\n'
        'Unknown/not-visible/conflicting labels are masked, not counted as correct negatives.\n'
        'Discrete decisions and color RGB errors use separate scales. Color MAE is on 0–255 RGB,\n'
        'not a perceptual color distance; ranks are compared in reference order.\n'
        'Macro-F1 uses supported classes; consult class support and coverage before comparing subgroups.\n'
        'Subgroups with fewer than ten photos or known feature references are flagged; diagnostics are descriptive.\n'
        'Held-out test diagnostics are for final reporting, not further model/prompt tuning.\n', encoding='utf-8')
    return tables
