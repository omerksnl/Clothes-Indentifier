import copy
import random
import unittest

import numpy as np
import torch

from src.training.experiment_data import CATEGORIES, MULTILABEL, FEATURES
from src.training.experiment_models import loss_for as old_loss


def fixture(n=7):
    rng=torch.Generator().manual_seed(423)
    sizes={**{f:len(v) for f,v in CATEGORIES.items()},**{f:len(v) for f,v in MULTILABEL.items()},
           'applicability':len(FEATURES),'rgb':9,'present':3}
    output={f:torch.randn(n,k,generator=rng) for f,k in sizes.items()}
    weights={f:torch.linspace(.4,2.,len(v)) for f,v in {**CATEGORIES,**MULTILABEL}.items()}
    rows=[]
    for i in range(n):
        rows.append({'targets':dict(
            categorical={f:(i%len(v) if i%3!=0 else None) for f,v in CATEGORIES.items()},
            multilabel={f:([int(j==i%len(v)) for j in range(len(v))] if i%2 else None) for f,v in MULTILABEL.items()},
            applicability={f:(int(i%2) if i%3 else None) for f in FEATURES},
            color_known=i%3!=0,present=[1,int(i%2),0],rgb=[[.2,.4,.6],[.3,.4,.5],[0,0,0]])})
    return output,rows,weights


class LossV3Tests(unittest.TestCase):
    def test_micro_batches_match_full_window_loss_and_gradients(self):
        from src.training.training_v3 import loss_normalizers,loss_for
        base,rows,weights=fixture()
        whole={f:t.clone().requires_grad_() for f,t in base.items()}
        expected=old_loss(whole,rows,weights);expected.backward()
        norms=loss_normalizers(rows,weights)
        for micro in (1,2,4):
            split={f:t.clone().requires_grad_() for f,t in base.items()}
            loss=sum(loss_for({f:t[i:i+micro] for f,t in split.items()},rows[i:i+micro],weights,norms)
                     for i in range(0,len(rows),micro))
            loss.backward()
            torch.testing.assert_close(loss,expected)
            for f in split:torch.testing.assert_close(split[f].grad,whole[f].grad)

    def test_empty_masks_have_zero_finite_loss(self):
        from src.training.training_v3 import loss_normalizers,loss_for
        output,rows,weights=fixture(1)
        t=rows[0]['targets']
        t['categorical']={f:None for f in CATEGORIES};t['multilabel']={f:None for f in MULTILABEL}
        t['applicability']={f:None for f in FEATURES};t['color_known']=False
        self.assertEqual(float(loss_for(output,rows,weights,loss_normalizers(rows,weights))),0.)

    def test_cache_work_preserves_all_rng_streams(self):
        from src.training.training_v3 import preserve_rng
        random.seed(423);np.random.seed(423);torch.manual_seed(423)
        before=(random.getstate(),np.random.get_state(),torch.get_rng_state().clone())
        with preserve_rng():random.random();np.random.rand();torch.rand(20)
        self.assertEqual(before[0],random.getstate())
        np.testing.assert_array_equal(before[1][1],np.random.get_state()[1])
        self.assertTrue(torch.equal(before[2],torch.get_rng_state()))
