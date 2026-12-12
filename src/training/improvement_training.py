"""Matched V3 objectives, staged fine-tuning and optional window-level GradNorm."""
from __future__ import annotations

import math
import random
import time

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader

from src.annotation.review import write_json
from . import experiment_models as models
from .experiment_data import CATEGORIES, FEATURES, MULTILABEL
from .experiment_metrics import score
from .improvement_models import build_model
from .training_v3 import loss_normalizers, loss_for as reference_loss

TASKS = tuple(CATEGORIES) + tuple(MULTILABEL)


def task_losses(output, records, weights, normalizers):
    """Return selection losses and already weighted auxiliary losses, before /12.

    Denominators belong to the entire effective window, including its final partial
    batch. Summing micro-batch results therefore reproduces training_v3.loss_for.
    Missing tasks are omitted rather than treated as negative labels.
    """
    device = output['rgb'].device
    selection, auxiliary = {}, {}
    for f in CATEGORIES:
        ii = [i for i, r in enumerate(records) if r['targets']['categorical'][f] is not None]
        if ii and normalizers[f]:
            y = torch.tensor([records[i]['targets']['categorical'][f] for i in ii], device=device)
            selection[f] = F.cross_entropy(output[f][ii].float(), y, weight=weights[f],
                                          reduction='sum') / normalizers[f]
    for f in MULTILABEL:
        ii = [i for i, r in enumerate(records) if r['targets']['multilabel'][f] is not None]
        if ii and normalizers[f]:
            y = torch.tensor([records[i]['targets']['multilabel'][f] for i in ii],
                             dtype=torch.float32, device=device)
            selection[f] = F.binary_cross_entropy_with_logits(output[f][ii].float(), y,
                pos_weight=weights[f], reduction='sum') / normalizers[f]
    app = torch.tensor([[r['targets']['applicability'][f]
                         if r['targets']['applicability'][f] is not None else -1
                         for f in FEATURES] for r in records], dtype=torch.float32, device=device)
    known = app >= 0
    if known.any() and normalizers['applicability']:
        auxiliary['applicability'] = .2 * F.binary_cross_entropy_with_logits(
            output['applicability'].float()[known], app[known], reduction='sum') / normalizers['applicability']
    ii = [i for i, r in enumerate(records) if r['targets']['color_known']]
    if ii:
        present = torch.tensor([records[i]['targets']['present'] for i in ii], dtype=torch.float32, device=device)
        rgb = torch.tensor([records[i]['targets']['rgb'] for i in ii], dtype=torch.float32, device=device)
        if normalizers['present']:
            auxiliary['present'] = .25 * F.binary_cross_entropy_with_logits(
                output['present'][ii].float(), present, reduction='sum') / normalizers['present']
        if present.bool().any() and normalizers['rgb']:
            predicted = output['rgb'][ii].float().reshape(-1, 3, 3).sigmoid()
            auxiliary['rgb'] = .25 * F.smooth_l1_loss(predicted[present.bool()], rgb[present.bool()],
                                                    reduction='sum') / normalizers['rgb']
    return selection, auxiliary


class GradNorm(nn.Module):
    """First-order GradNorm with independent positive weights for masked tasks.

    Only present tasks are normalized to mean one in each window. Missing tasks
    neither dilute the active objective nor receive optimizer/momentum updates.
    Baselines are captured on each task's first valid balancing window.
    """
    def __init__(self, device, lr):
        super().__init__()
        self.weights = nn.ParameterList([nn.Parameter(torch.ones((), device=device)) for _ in TASKS])
        self.register_buffer('baseline', torch.full((len(TASKS),), float('nan'), device=device))
        self.optimizer = torch.optim.Adam(self.parameters(), lr=lr)

    def normalized(self, active):
        values = torch.stack([self.weights[TASKS.index(f)].clamp_min(1e-6) for f in active])
        return values / values.mean()

    def update(self, active, losses, gradients):
        norms = torch.stack([gradients[f].norm() for f in active])
        current = torch.tensor([losses[f] for f in active], device=norms.device)
        indices = [TASKS.index(f) for f in active]
        with torch.no_grad():
            for i, value in zip(indices, current):
                if torch.isnan(self.baseline[i]):
                    self.baseline[i] = value.clamp_min(1e-8)
        rates = current / self.baseline[indices].clamp_min(1e-8)
        rates = rates / rates.mean().clamp_min(1e-8)
        weighted = self.normalized(active) * norms
        target = weighted.detach().mean() * rates.pow(1.5)
        objective = (weighted - target).abs().sum()
        if not torch.isfinite(objective):
            raise ValueError('Non-finite GradNorm objective; checkpoint preserved.')
        self.optimizer.zero_grad(set_to_none=True)
        objective.backward()
        if any(p.grad is not None and not torch.isfinite(p.grad).all() for p in self.parameters()):
            raise ValueError('Non-finite GradNorm gradients; checkpoint preserved.')
        self.optimizer.step()
        with torch.no_grad():
            normalized = self.normalized(active)
            for f, value in zip(active, normalized):
                self.weights[TASKS.index(f)].copy_(value)
        return dict(zip(active, norms.cpu().tolist())), dict(zip(active, weighted.detach().cpu().tolist()))


def train_neural(records, root, output, run, config):
    if (run / 'training_summary.json').exists():
        print('Completed improvement run exists; reusing.', flush=True)
        return
    if not torch.cuda.is_available():
        raise RuntimeError('Improvement training requires a Colab CUDA runtime.')
    if not records['train'] or not records['validation']:
        raise ValueError('Training and validation splits must both be nonempty.')
    profile = models.gpu_profile(config.get('micro_batch'))
    micro = profile['micro_batch']
    if micro not in (1, 2, 4, 8, 16, 32) or config.get('effective_batch', 32) != 32:
        raise ValueError('Effective batch must be 32; micro-batch must divide 32.')
    models.prepare_hardware(run, profile)  # Reject incompatible resumes before model/data work.
    started = time.perf_counter()
    seed = config['seed']
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(True, warn_only=True)
    device = torch.device('cuda')
    torch.cuda.reset_peak_memory_stats()
    last = run / 'last.pt'
    model = build_model(config, pretrained=not last.exists()).to(device)
    write_json(run / 'model_metadata.json', dict(model.model_metadata,
        parameter_count=sum(p.numel() for p in model.parameters())))
    encoder_ids = {id(p) for p in model.encoder.parameters()}
    optimizer = torch.optim.AdamW([
        {'params': [p for p in model.parameters() if id(p) not in encoder_ids and p.requires_grad], 'lr': config['head_lr']},
        {'params': list(model.encoder.parameters()), 'lr': config['encoder_lr']},
    ], weight_decay=config['weight_decay'])
    dtype = torch.bfloat16 if profile['precision'] == 'bfloat16' else torch.float16
    scaler = torch.amp.GradScaler('cuda', enabled=dtype == torch.float16)
    balancer = GradNorm(device, config.get('gradnorm_lr', .001)) if config['variant'] == 'gradnorm' else None
    cpu_weights = models.class_weights(records['train'], torch.device('cpu'))
    weights = {f: v.to(device) for f, v in cpu_weights.items()}
    epoch, best, stale, history, previous_seconds, previous_peak = 0, -1., 0, [], 0., 0.
    if last.exists():
        state = torch.load(last, map_location='cpu', weights_only=False)
        model.load_state_dict(state['model'])
        optimizer.load_state_dict(state['optimizer'])
        scaler.load_state_dict(state['scaler'])
        if balancer is not None:
            balancer.load_state_dict(state['balancer'])
            balancer.optimizer.load_state_dict(state['balancer_optimizer'])
        epoch, best, stale, history = state['epoch'] + 1, state['best'], state['stale'], state['history']
        previous_seconds, previous_peak = state['training_seconds'], state.get('peak_vram_gib', 0.)
        random.setstate(state['python_rng'])
        np.random.set_state(state['numpy_rng'])
        torch.set_rng_state(state['torch_rng'])
        torch.cuda.set_rng_state_all(state['cuda_rng'])
        print(f'Resuming improvement at epoch {epoch + 1}; best={best:.4f}.', flush=True)
    print(dict(profile, objective='effective-window masked means /12', variant=config['variant']), flush=True)
    first_step = True
    for ep in range(epoch, config['epochs']):
        if ep in (2, 5):
            stale = 0
        if stale >= config['patience'] and ep >= 5:
            break
        epoch_started = time.perf_counter()
        model.train()
        model.set_stage(ep)
        models.schedule_learning_rates(optimizer, config, ep)
        loader = DataLoader(models.ImageDataset(records['train'], root, augment=True), batch_size=32,
            shuffle=True, generator=torch.Generator().manual_seed(seed + ep), num_workers=0, pin_memory=True)
        total, count, balance_log, skipped_steps = 0., 0, [], 0
        for x, indices in loader:
            selected = [records['train'][i] for i in indices.tolist()]
            normalizers = loss_normalizers(selected, cpu_weights)
            active = [f for f in TASKS if normalizers[f] > 0]
            probe = model.gradnorm_probe() if balancer is not None else None
            balancing = probe is not None and probe.requires_grad and bool(active)
            task_weights = dict(zip(active, balancer.normalized(active).detach())) if balancing else {}
            gradients, losses = {}, {f: 0. for f in active}
            optimizer.zero_grad(set_to_none=True)
            window_loss = 0.
            for start in range(0, len(selected), micro):
                with torch.autocast(device_type='cuda', dtype=dtype):
                    prediction = model(x[start:start + micro].to(device))
                    tasks, auxiliary = task_losses(prediction, selected[start:start + micro], weights, normalizers)
                    terms = [value * task_weights.get(f, 1.) for f, value in tasks.items()] + list(auxiliary.values())
                    loss = torch.stack(terms).sum() / len(TASKS) if terms else prediction['rgb'].sum() * 0
                if not torch.isfinite(loss):
                    raise ValueError('Non-finite improvement loss; checkpoint preserved.')
                if first_step and start == 0:
                    with torch.no_grad():
                        unweighted = torch.stack(list(tasks.values()) + list(auxiliary.values())).sum() / len(TASKS)
                        reference = reference_loss(prediction, selected[:micro], weights, normalizers)
                        if not torch.allclose(unweighted, reference, rtol=1e-5, atol=1e-7):
                            raise ValueError('Unweighted task loss differs from the V3 baseline.')
                    print('V3 masked-loss parity checked on the actual first micro-batch.', flush=True)
                if balancing:
                    for f, value in tasks.items():
                        # Scale only for FP16 numerical range, then immediately unscale.
                        probe_scale = min(scaler.get_scale(), 1024.)
                        gradient, = torch.autograd.grad(value * probe_scale, probe, retain_graph=True,
                                                        create_graph=False, allow_unused=False)
                        gradient = gradient.detach().float() / probe_scale
                        if not torch.isfinite(gradient).all():
                            raise ValueError('Non-finite task probe gradient; checkpoint preserved.')
                        if f in gradients:
                            gradients[f].add_(gradient)
                        else:
                            gradients[f] = gradient.clone()
                        losses[f] += float(value.detach())
                scaler.scale(loss).backward()
                window_loss += float(loss.detach())
            scaler.unscale_(optimizer)
            nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=not scaler.is_enabled())
            previous_scale = scaler.get_scale()
            scaler.step(optimizer)
            scaler.update()
            skipped = scaler.is_enabled() and scaler.get_scale() < previous_scale
            skipped_steps += int(skipped)
            if balancing and not skipped:
                norms, weighted_norms = balancer.update(active, losses, gradients)
                balance_log.append(dict(task_weights={f: float(task_weights[f]) for f in active},
                                        gradient_norms=norms, weighted_gradient_norms=weighted_norms))
            if first_step or (count == 0 and ep in (2, 5)):
                torch.cuda.synchronize()
                print(dict(epoch=ep+1, first_stage_step_vram_gib=torch.cuda.memory_allocated() / 2**30,
                           peak_vram_gib=torch.cuda.max_memory_allocated() / 2**30), flush=True)
                first_step = False
            total += window_loss * len(selected)
            count += len(selected)
        predictions = models.predict_neural(model, records['validation'], root, device, micro)
        validation = score(records['validation'], predictions, breakdown=False)
        value = validation['selection_macro_f1']
        if value is None or not math.isfinite(value):
            raise ValueError('No finite supported validation metric; checkpoint preserved.')
        improved = value > best + 1e-5
        best, stale = (value, 0) if improved else (best, stale + 1)
        history.append(dict(epoch=ep + 1, train_loss=total / count, validation_macro_f1=value,
            head_lr=optimizer.param_groups[0]['lr'], encoder_lr=optimizer.param_groups[1]['lr'],
            precision=profile['precision'], micro_batch=micro, gpu=profile['gpu'],
            epoch_seconds=time.perf_counter() - epoch_started, amp_skipped_steps=skipped_steps, gradnorm=balance_log))
        elapsed = previous_seconds + time.perf_counter() - started
        peak = max(previous_peak, torch.cuda.max_memory_allocated() / 2**30)
        payload = dict(model=model.state_dict(), optimizer=optimizer.state_dict(), scaler=scaler.state_dict(),
            epoch=ep, best=best, stale=stale, history=history, config=dict(config), hardware=profile,
            python_rng=random.getstate(), numpy_rng=np.random.get_state(), torch_rng=torch.get_rng_state(),
            cuda_rng=torch.cuda.get_rng_state_all(), training_seconds=elapsed, peak_vram_gib=peak,
            balancer=balancer.state_dict() if balancer is not None else None,
            balancer_optimizer=balancer.optimizer.state_dict() if balancer is not None else None)
        if improved:
            models.save_checkpoint(run / 'best.pt', dict(model=model.state_dict(), epoch=ep, validation=validation))
        models.save_checkpoint(last, payload)
        write_json(run / 'history.json', history)
        print(f'Improvement epoch {ep + 1}/{config["epochs"]} loss={total/count:.4f} '
              f'val_macro_f1={value:.4f} best={best:.4f} '
              f'epoch_s={history[-1]["epoch_seconds"]:.1f}', flush=True)
    write_json(run / 'training_summary.json', dict(epochs_completed=len(history), best_validation_macro_f1=best,
        total_seconds_including_feature_extraction=previous_seconds + time.perf_counter() - started,
        peak_vram_gib=max(previous_peak, torch.cuda.max_memory_allocated() / 2**30), hardware=profile,
        objective='GradNorm selection + fixed auxiliaries /12' if balancer is not None else 'V3 effective-window masked means /12',
        variant=config['variant'], effective_batch=32, micro_batch=micro))
