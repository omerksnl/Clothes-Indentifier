"""Cross-fitted multilabel threshold diagnostics on reused validation data."""
from __future__ import annotations

import copy

import numpy as np
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedKFold

from .experiment_data import MULTILABEL

GRID=(.2,.3,.4,.5,.6,.7,.8)


def fit_thresholds(records,predictions,probabilities,min_support=10):
    thresholds={f:[.5]*len(v) for f,v in MULTILABEL.items()}
    for f,vocab in MULTILABEL.items():
        known=[r for r in records if r['targets']['multilabel'][f] is not None]
        if not known:continue
        for label in range(len(vocab)):
            truth=np.asarray([r['targets']['multilabel'][f][label] for r in known])
            if min(truth.sum(),len(truth)-truth.sum())<min_support:continue
            scores=np.asarray([probabilities[r['photo_id']][f][label] for r in known])
            applicable=np.asarray([predictions[r['photo_id']]['applicability'][f]==1 for r in known])
            thresholds[f][label]=max(GRID,key=lambda t:(
                f1_score(truth,(scores>=t)&applicable,zero_division=0),-abs(t-.5),-t))
    return thresholds


def apply_thresholds(predictions,probabilities,thresholds):
    result=copy.deepcopy(predictions)
    for photo,prediction in result.items():
        for f in MULTILABEL:
            prediction['multilabel'][f]=[int(p>=t) for p,t in zip(probabilities[photo][f],thresholds[f])]
    return result


def crossfit(records,predictions,probabilities,seed=423,n_splits=5,min_support=10):
    ids=[r['photo_id'] for r in records]
    if len(set(ids))!=len(ids) or set(ids)!=set(predictions) or set(ids)!=set(probabilities):
        raise ValueError('Calibration photo membership must match exactly.')
    for photo in ids:
        for f,vocab in MULTILABEL.items():
            p=probabilities[photo][f]
            if len(p)!=len(vocab) or not all(np.isfinite(v) and 0<=v<=1 for v in p):
                raise ValueError('Invalid multilabel probabilities.')
    splitter=StratifiedKFold(n_splits=n_splits,shuffle=True,random_state=seed)
    truth=[r['targets']['categorical']['garment_type'] for r in records]
    result={};folds=[]
    for train,test in splitter.split(ids,truth):
        fit=[records[i] for i in train];heldout=[records[i] for i in test]
        thresholds=fit_thresholds(fit,predictions,probabilities,min_support)
        selected={r['photo_id']:predictions[r['photo_id']] for r in heldout}
        result.update(apply_thresholds(selected,probabilities,thresholds))
        folds.append(dict(fit_ids=[r['photo_id'] for r in fit],score_ids=[r['photo_id'] for r in heldout],
                          thresholds=thresholds))
    audit=dict(seed=seed,folds=folds,grid=list(GRID),minimum_positive_and_negative_support=min_support,
        deployment_thresholds=fit_thresholds(records,predictions,probabilities,min_support),
        limitation='Thresholds are cross-fitted, but the same validation set was previously used for checkpoint and experiment selection. This is development evidence, not an independent test.')
    return result,audit
