"""Effective-batch masked objectives and reproducible cache initialization."""
from __future__ import annotations

import contextlib
import random
import time

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader

from src.annotation.review import write_json
from . import experiment_models as models
from .experiment_data import CATEGORIES,FEATURES,MULTILABEL
from .experiment_metrics import score


@contextlib.contextmanager
def preserve_rng():
    python,numpy=random.getstate(),np.random.get_state()
    try:
        with torch.random.fork_rng(devices=list(range(torch.cuda.device_count()))):yield
    finally:random.setstate(python);np.random.set_state(numpy)


def loss_normalizers(records,weights):
    targets=[r['targets'] for r in records]
    cpu={f:w.detach().cpu().tolist() for f,w in weights.items()}
    result={f:sum(cpu[f][t['categorical'][f]] for t in targets if t['categorical'][f] is not None)
            for f in CATEGORIES}
    result.update({f:sum(t['multilabel'][f] is not None for t in targets)*len(v) for f,v in MULTILABEL.items()})
    result['applicability']=sum(t['applicability'][f] is not None for t in targets for f in FEATURES)
    colors=[t for t in targets if t['color_known']]
    result['present']=3*len(colors)
    result['rgb']=3*sum(sum(t['present']) for t in colors)
    return result


def loss_for(output,records,weights,normalizers):
    device=output['rgb'].device;parts=[]
    for f in CATEGORIES:
        indices=[i for i,r in enumerate(records) if r['targets']['categorical'][f] is not None]
        if indices and normalizers[f]:
            y=torch.tensor([records[i]['targets']['categorical'][f] for i in indices],device=device)
            parts.append(F.cross_entropy(output[f][indices].float(),y,weight=weights[f],reduction='sum')/normalizers[f])
    for f in MULTILABEL:
        indices=[i for i,r in enumerate(records) if r['targets']['multilabel'][f] is not None]
        if indices and normalizers[f]:
            y=torch.tensor([records[i]['targets']['multilabel'][f] for i in indices],dtype=torch.float32,device=device)
            parts.append(F.binary_cross_entropy_with_logits(output[f][indices].float(),y,
                pos_weight=weights[f],reduction='sum')/normalizers[f])
    app=torch.tensor([[r['targets']['applicability'][f] if r['targets']['applicability'][f] is not None else -1
                       for f in FEATURES] for r in records],dtype=torch.float32,device=device)
    known=app>=0
    if known.any() and normalizers['applicability']:
        parts.append(.2*F.binary_cross_entropy_with_logits(output['applicability'].float()[known],app[known],
                                                        reduction='sum')/normalizers['applicability'])
    ci=[i for i,r in enumerate(records) if r['targets']['color_known']]
    if ci:
        present=torch.tensor([records[i]['targets']['present'] for i in ci],dtype=torch.float32,device=device)
        rgb=torch.tensor([records[i]['targets']['rgb'] for i in ci],dtype=torch.float32,device=device)
        if normalizers['present']:
            parts.append(.25*F.binary_cross_entropy_with_logits(output['present'][ci].float(),present,
                                                              reduction='sum')/normalizers['present'])
        if present.bool().any() and normalizers['rgb']:
            predicted=output['rgb'][ci].float().reshape(-1,3,3).sigmoid()
            parts.append(.25*F.smooth_l1_loss(predicted[present.bool()],rgb[present.bool()],
                                            reduction='sum')/normalizers['rgb'])
    return torch.stack(parts).sum()/(len(CATEGORIES)+len(MULTILABEL)) if parts else output['rgb'].sum()*0


def train_neural(records,root,output,run,config):
    if (run/'training_summary.json').exists():
        print('Completed V3 run exists; reusing.',flush=True);return
    started=time.perf_counter();seed=config['seed']
    random.seed(seed);np.random.seed(seed);torch.manual_seed(seed)
    if torch.cuda.is_available():torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark=False
    torch.use_deterministic_algorithms(True,warn_only=True)
    profile=models.gpu_profile(config.get('micro_batch'));micro=profile['micro_batch']
    if micro not in (1,2,4,8,16,32):raise ValueError('Micro-batch must divide 32.')
    device=torch.device(profile['device']);models.prepare_hardware(run,profile)
    print(dict(profile,loss='effective-batch masked means'),flush=True)
    amp=device.type=='cuda'
    if amp:torch.cuda.reset_peak_memory_stats()
    frozen=config['method']=='frozen';cache=None
    if frozen:
        with preserve_rng():
            cache=models.frozen_features(records['train']+records['validation'],root,output,device,micro)
    last=run/'last.pt'
    model=models.AttributeModel(encoder=not frozen,pretrained=not last.exists()).to(device)
    optimizer=models.neural_optimizer(model,config)
    dtype=torch.bfloat16 if profile['precision']=='bfloat16' else torch.float16
    scaler=torch.amp.GradScaler('cuda',enabled=amp and dtype==torch.float16)
    cpu_weights=models.class_weights(records['train'],torch.device('cpu'))
    weights={f:v.to(device) for f,v in cpu_weights.items()}
    epoch,best,stale,history,previous_seconds=0,-1.,0,[],0.
    if last.exists():
        state=torch.load(last,map_location='cpu',weights_only=False)
        model.load_state_dict(state['model']);optimizer.load_state_dict(state['optimizer'])
        if scaler.is_enabled() and state['scaler']:scaler.load_state_dict(state['scaler'])
        epoch,best,stale,history=state['epoch']+1,state['best'],state['stale'],state['history']
        previous_seconds=state.get('training_seconds',0.)
        random.setstate(state['python_rng']);np.random.set_state(state['numpy_rng']);torch.set_rng_state(state['torch_rng'])
        if amp and state.get('cuda_rng') is not None:torch.cuda.set_rng_state_all(state['cuda_rng'])
        print(f'Resuming V3 at epoch {epoch+1}; best={best:.4f}.',flush=True)
    for ep in range(epoch,config['epochs']):
        if not frozen and ep in (2,5):stale=0
        if stale>=config['patience'] and (frozen or ep>=5):break
        model.train()
        if not frozen:
            for name,p in model.encoder.named_parameters():p.requires_grad_(ep>=5 or (ep>=2 and name.startswith('layer4.')))
            for layer in model.encoder.modules():
                if isinstance(layer,nn.BatchNorm2d):layer.eval()
        models.schedule_learning_rates(optimizer,config,ep)
        generator=torch.Generator().manual_seed(seed+ep)
        loader=DataLoader(models.ImageDataset(records['train'],root,augment=True,cache=cache),
                          batch_size=32,shuffle=True,generator=generator,num_workers=0,pin_memory=amp)
        total,count=0.,0
        for x,indices in loader:
            selected=[records['train'][i] for i in indices.tolist()]
            normalizers=loss_normalizers(selected,cpu_weights)
            optimizer.zero_grad(set_to_none=True);window_loss=0.
            for start in range(0,len(selected),micro):
                with torch.autocast(device_type=device.type,dtype=dtype,enabled=amp):
                    prediction=model(x[start:start+micro].to(device))
                    loss=loss_for(prediction,selected[start:start+micro],weights,normalizers)
                if not torch.isfinite(loss):raise ValueError('Non-finite V3 loss; checkpoint preserved.')
                scaler.scale(loss).backward();window_loss+=float(loss.detach())
            scaler.unscale_(optimizer);nn.utils.clip_grad_norm_(model.parameters(),1.)
            scaler.step(optimizer);scaler.update()
            total+=window_loss*len(selected);count+=len(selected)
        predictions=models.predict_neural(model,records['validation'],root,device,micro,cache)
        validation=score(records['validation'],predictions,breakdown=False)
        value=validation['selection_macro_f1']
        if value is None:raise ValueError('No supported validation metrics.')
        improved=value>best+1e-5;best,stale=(value,0) if improved else (best,stale+1)
        history.append(dict(epoch=ep+1,train_loss=total/count,validation_macro_f1=value,
            head_lr=optimizer.param_groups[0]['lr'],precision=profile['precision'],micro_batch=micro,gpu=profile.get('gpu','cpu')))
        payload=dict(model=model.state_dict(),optimizer=optimizer.state_dict(),scaler=scaler.state_dict(),
            epoch=ep,best=best,stale=stale,history=history,python_rng=random.getstate(),numpy_rng=np.random.get_state(),
            torch_rng=torch.get_rng_state(),cuda_rng=torch.cuda.get_rng_state_all() if amp else None,
            training_seconds=previous_seconds+time.perf_counter()-started)
        if improved:models.save_checkpoint(run/'best.pt',dict(model=model.state_dict(),epoch=ep,validation=validation))
        models.save_checkpoint(last,payload);write_json(run/'history.json',history)
        print(f'V3 epoch {ep+1}/{config["epochs"]} loss={total/count:.4f} val_macro_f1={value:.4f} best={best:.4f}',flush=True)
    write_json(run/'training_summary.json',dict(epochs_completed=len(history),best_validation_macro_f1=best,
        total_seconds_including_feature_extraction=previous_seconds+time.perf_counter()-started,
        peak_vram_gib=torch.cuda.max_memory_allocated()/2**30 if amp else None,
        objective='effective-batch masked means',effective_batch=32))
