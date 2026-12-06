"""One scoring contract for all four approaches."""
from __future__ import annotations

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score

from .experiment_data import CATEGORIES, MULTILABEL, FEATURES, review_status


def empty_prediction():
    return {'categorical': {f: -1 for f in CATEGORIES},
            'multilabel': {f: [0] * len(v) for f, v in MULTILABEL.items()},
            'applicability': {f: -1 for f in FEATURES},
            'rgb': [[0., 0., 0.] for _ in range(3)], 'present': [0, 0, 0]}


def score(records, predictions, breakdown=True):
    if not records or len(records) != len(predictions):
        raise ValueError('Predictions must cover the exact evaluated image set.')
    metrics, selection = {}, []
    exact = [[] for _ in records]
    for f, vocab in CATEGORIES.items():
        indices = [i for i, r in enumerate(records) if r['targets']['categorical'][f] is not None]
        y = [records[i]['targets']['categorical'][f] for i in indices]
        p = [predictions[i]['categorical'][f] if predictions[i]['applicability'][f] == 1 else -1 for i in indices]
        labels = list(range(len(vocab)))
        supported = sorted(set(y))
        metrics[f] = {'count': len(y), 'coverage': len(y) / len(records),
                      'unsupported_classes': [v for i, v in enumerate(vocab) if i not in supported]}
        if y:
            supported_f1 = float(f1_score(y, p, labels=supported, average='macro', zero_division=0))
            metrics[f].update(accuracy=float(accuracy_score(y, p)), macro_f1_supported=supported_f1,
                              macro_f1_all=float(f1_score(y, p, labels=labels, average='macro', zero_division=0)),
                              per_class=classification_report(y, p, labels=labels, target_names=vocab,
                                                              output_dict=True, zero_division=0),
                              confusion_labels=['abstain_or_not_applicable'] + vocab,
                              confusion=confusion_matrix(y, p, labels=[-1] + labels).tolist())
            if len(supported) >= 2:
                selection.append(supported_f1)
            for i, truth, pred in zip(indices, y, p):
                exact[i].append(truth == pred)
    for f, vocab in MULTILABEL.items():
        indices = [i for i, r in enumerate(records) if r['targets']['multilabel'][f] is not None]
        y = np.array([records[i]['targets']['multilabel'][f] for i in indices])
        p = np.array([predictions[i]['multilabel'][f] if predictions[i]['applicability'][f] == 1
                      else [0] * len(vocab) for i in indices])
        metrics[f] = {'count': len(indices), 'coverage': len(indices) / len(records)}
        if len(indices):
            supported = np.flatnonzero(y.sum(axis=0) > 0).tolist()
            mf1 = float(f1_score(y, p, labels=supported, average='macro', zero_division=0)) if supported else 0.
            metrics[f].update(micro_f1=float(f1_score(y, p, average='micro', zero_division=0)),
                              macro_f1_supported=mf1,
                              per_class=classification_report(y, p, target_names=vocab, output_dict=True, zero_division=0))
            if len(supported) >= 2:
                selection.append(mf1)
            for i, truth, pred in zip(indices, y, p):
                exact[i].append(bool(np.array_equal(truth, pred)))
    metrics['applicability'] = {}
    for f in FEATURES:
        indices = [i for i, r in enumerate(records) if r['targets']['applicability'][f] is not None]
        y = [records[i]['targets']['applicability'][f] for i in indices]
        p = [predictions[i]['applicability'][f] for i in indices]
        metrics['applicability'][f] = {'count': len(y), 'accuracy': float(accuracy_score(y, p)) if y else None,
                                       'not_applicable_count': y.count(0)}
        for i, a, b in zip(indices, y, p):
            exact[i].append(a == b)
    indices = [i for i, r in enumerate(records) if r['targets']['color_known']]
    errors, present_y, present_p = [], [], []
    for i in indices:
        target, prediction = records[i]['targets'], predictions[i]
        present_y.append(target['present'])
        present_p.append(prediction['present'])
        for j, known in enumerate(target['present']):
            if known:
                errors.append(float(np.abs(np.asarray(target['rgb'][j]) - prediction['rgb'][j]).mean() * 255))
    metrics['color'] = {'count': len(indices), 'rgb_samples': len(errors),
                        'mae_rgb_0_255': float(np.mean(errors)) if errors else None,
                        'presence_micro_f1': float(f1_score(present_y, present_p, average='micro', zero_division=0)) if indices else None}
    eligible = [x for x in exact if x]
    metrics['all_known_discrete_exact'] = float(np.mean([all(x) for x in eligible])) if eligible else None
    metrics['selection_macro_f1'] = float(np.mean(selection)) if selection else None
    metrics['photos'] = len(records)
    metrics['evaluation_status'] = review_status(records)
    if breakdown:
        metrics['breakdown'] = {}
        for field in ('source', 'presentation'):
            for value in sorted({r[field] for r in records}):
                ii = [i for i, r in enumerate(records) if r[field] == value]
                result = score([records[i] for i in ii], [predictions[i] for i in ii], False)
                metrics['breakdown'][f'{field}={value}'] = {k: result[k] for k in ('photos', 'selection_macro_f1', 'all_known_discrete_exact')}
    return metrics
