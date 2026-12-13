"""Final B trainer with training-only replacement sampling; baseline loss is reused."""
from __future__ import annotations
import random
import time
import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader
from src.annotation.review import write_json
from . import experiment_models as models
from .experiment_data import CATEGORIES,MULTILABEL
from .experiment_metrics import score
from .training_v3 import loss_for,loss_normalizers
from .attribute_sampling import plan,epoch_order,epoch_summary


def train_neural(records,root,output,run,config):
    if (run/'training_summary.json').exists():
        print('Completed V3 run exists; reusing.',flush=True);return
    if not torch.cuda.is_available():raise RuntimeError('Use a Colab CUDA runtime; local CPU training is disabled.')
    sampling_weights,sampling_protocol=plan(records['train'],CATEGORIES,MULTILABEL)
    if sampling_protocol!=config['sampling']:raise ValueError('Training sampling inputs changed.')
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
    if config['method']!='finetune':raise ValueError('Sampling experiment requires the original fine-tuned ResNet50.')
    frozen=False;cache=None
    last=run/'last.pt'
    model=models.AttributeModel(encoder=not frozen,pretrained=not last.exists()).to(device)
    write_json(run/'model_metadata.json',dict(architecture='ResNet50_IMAGENET1K_V2',pooling='global',
        image_size=384,parameter_count=sum(p.numel() for p in model.parameters()),
        sampling_protocol_sha256=sampling_protocol['sha256']))
    optimizer=models.neural_optimizer(model,config)
    dtype=torch.bfloat16 if profile['precision']=='bfloat16' else torch.float16
    scaler=torch.amp.GradScaler('cuda',enabled=amp and dtype==torch.float16)
    cpu_weights=models.class_weights(records['train'],torch.device('cpu'))
    weights={f:v.to(device) for f,v in cpu_weights.items()}
    epoch,best,stale,history,previous_seconds=0,-1.,0,[],0.
    previous_peak=0.
    if last.exists():
        state=torch.load(last,map_location='cpu',weights_only=False)
        if state.get('sampling_protocol_sha256')!=sampling_protocol['sha256']:
            raise ValueError('Checkpoint sampling protocol differs.')
        if state.get('sampler_next_epoch_seed')!=seed+state['epoch']+1:
            raise ValueError('Checkpoint sampler epoch state differs.')
        model.load_state_dict(state['model']);optimizer.load_state_dict(state['optimizer'])
        if scaler.is_enabled() and state['scaler']:scaler.load_state_dict(state['scaler'])
        epoch,best,stale,history=state['epoch']+1,state['best'],state['stale'],state['history']
        previous_seconds=state.get('training_seconds',0.)
        previous_peak=state.get('peak_vram_gib',0.)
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
        order,rng_sha=epoch_order(sampling_weights,seed,ep)
        sampling=epoch_summary(records['train'],order,seed,ep,CATEGORIES,MULTILABEL,rng_sha)
        loader=DataLoader(models.ImageDataset(records['train'],root,augment=True,cache=cache),
                          batch_size=32,sampler=order,generator=generator,num_workers=0,pin_memory=amp)
        print(f'Sampling epoch {ep+1}: {len(order)} draws, {sampling["unique_photos"]} unique photos.',flush=True)
        epoch_started=time.perf_counter();skipped_steps=0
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
            previous_scale=scaler.get_scale()
            scaler.step(optimizer);scaler.update()
            skipped_steps+=int(scaler.is_enabled() and scaler.get_scale()<previous_scale)
            total+=window_loss*len(selected);count+=len(selected)
        predictions=models.predict_neural(model,records['validation'],root,device,micro,cache)
        validation=score(records['validation'],predictions,breakdown=False)
        value=validation['selection_macro_f1']
        if value is None or not np.isfinite(value):raise ValueError('No finite supported validation metrics.')
        improved=value>best+1e-5;best,stale=(value,0) if improved else (best,stale+1)
        history.append(dict(epoch=ep+1,train_loss=total/count,validation_macro_f1=value,
            head_lr=optimizer.param_groups[0]['lr'],precision=profile['precision'],micro_batch=micro,gpu=profile.get('gpu','cpu'),
            encoder_lr=optimizer.param_groups[1]['lr'],epoch_seconds=time.perf_counter()-epoch_started,
            amp_skipped_steps=skipped_steps,sampling=sampling))
        payload=dict(model=model.state_dict(),optimizer=optimizer.state_dict(),scaler=scaler.state_dict(),
            epoch=ep,best=best,stale=stale,history=history,python_rng=random.getstate(),numpy_rng=np.random.get_state(),
            torch_rng=torch.get_rng_state(),cuda_rng=torch.cuda.get_rng_state_all() if amp else None,
            training_seconds=previous_seconds+time.perf_counter()-started,
            sampling_protocol_sha256=sampling_protocol['sha256'],sampler_next_epoch_seed=seed+ep+1,
            peak_vram_gib=max(previous_peak,torch.cuda.max_memory_allocated()/2**30))
        print(dict(epoch=ep+1,peak_vram_gib=torch.cuda.max_memory_allocated()/2**30),flush=True)
        if improved:models.save_checkpoint(run/'best.pt',dict(model=model.state_dict(),epoch=ep,validation=validation))
        models.save_checkpoint(last,payload);write_json(run/'history.json',history)
        print(f'V3 epoch {ep+1}/{config["epochs"]} loss={total/count:.4f} val_macro_f1={value:.4f} best={best:.4f}',flush=True)
    write_json(run/'training_summary.json',dict(epochs_completed=len(history),best_validation_macro_f1=best,
        total_seconds_including_feature_extraction=previous_seconds+time.perf_counter()-started,
        peak_vram_gib=max(previous_peak,torch.cuda.max_memory_allocated()/2**30),
        hardware=profile,sampling_protocol_sha256=sampling_protocol['sha256'],
        objective='effective-batch masked means',effective_batch=32))
