import unittest

from src.training.experiment_data import MULTILABEL
from src.training.experiment_metrics import empty_prediction


class ThresholdV3Tests(unittest.TestCase):
    def test_crossfit_separates_calibration_and_scoring_photos(self):
        from src.training.thresholds_v3 import crossfit
        records=[];predictions={};probabilities={}
        for i in range(60):
            photo=str(i);truth={f:[int(i%2==0)]+[0]*(len(v)-1) for f,v in MULTILABEL.items()}
            records.append(dict(photo_id=photo,targets=dict(categorical={'garment_type':i%6},multilabel=truth)))
            prediction=empty_prediction();prediction['applicability']={f:1 for f in MULTILABEL}
            predictions[photo]=prediction
            probabilities[photo]={f:[.4 if i%2==0 else .1]+[.1]*(len(v)-1) for f,v in MULTILABEL.items()}
        result,audit=crossfit(records,predictions,probabilities,min_support=5)
        self.assertEqual(set(result),set(predictions))
        scored=[]
        for fold in audit['folds']:
            self.assertFalse(set(fold['fit_ids']) & set(fold['score_ids']))
            scored.extend(fold['score_ids'])
        self.assertEqual(sorted(scored),sorted(predictions))
        for r in records:
            for f in MULTILABEL:self.assertEqual(result[r['photo_id']]['multilabel'][f][0],int(int(r['photo_id'])%2==0))
        for f in MULTILABEL:self.assertTrue(all(t==.5 for t in audit['deployment_thresholds'][f][1:]))
