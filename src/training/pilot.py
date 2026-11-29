"""EfficientNetV2-S multitask training, evaluation and image prediction."""
from __future__ import annotations

import json
import random
from collections import defaultdict
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageOps
from sklearn.metrics import accuracy_score, f1_score, confusion_matrix
from torch import nn
from torch.nn import functional as F
from torch.utils.data import DataLoader, Dataset
from torchvision.models import efficientnet_v2_s, EfficientNet_V2_S_Weights
from torchvision.transforms import functional as TF
from tqdm.auto import tqdm

from src.annotation.review import write_csv, write_json
from src.annotation.schema import ROOT
from .pilot_data import CLASSES, DECORATIONS, FEATURES, coverage, prepare_dataset


def image_tensor(image, size, augment=False):
    image = ImageOps.exif_transpose(image).convert('RGB')
    # Preserve the complete garment, including its neckline, sleeves and hems.
    image = ImageOps.pad(image, (size, size), method=Image.Resampling.BILINEAR, color=(245, 245, 245))
    if augment and random.random() < 0.5:
        image = ImageOps.mirror(image)
    return TF.normalize(TF.to_tensor(image), [0.485, 0.456, 0.406], [0.229, 0.224, 0.225])


class ClothingDataset(Dataset):
    def __init__(self, records, size=384, augment=False, root=ROOT):
        self.records, self.size, self.augment, self.root = records, size, augment, Path(root)

    def __len__(self):
        return len(self.records)

    def __getitem__(self, index):
        record = self.records[index]
        with Image.open(self.root / record['image_path']) as image:
            if record.get('target_bbox'):
                x, y, width, height = record['target_bbox']['bbox']
                image = image.crop((image.width*x/100, image.height*y/100,
                                    image.width*(x+width)/100, image.height*(y+height)/100))
            tensor = image_tensor(image, self.size, self.augment)
        categories = {feature: torch.tensor(record['targets'][feature] if record['targets'][feature] is not None else -100)
                      for feature in FEATURES}
        decoration = record['targets']['decoration']
        colors = record['colors']
        rgb = torch.zeros(3, 3)
        present = torch.zeros(3)
        for priority, color in colors.items():
            rgb[int(priority) - 1] = torch.tensor(color)
            present[int(priority) - 1] = 1
        return {
            'image': tensor, 'categories': categories,
            'weights': {key: torch.tensor(value) for key, value in record['weights'].items()},
            'decoration': torch.tensor(decoration if decoration is not None else [0.] * len(DECORATIONS)),
            'decoration_mask': torch.tensor(decoration is not None),
            'rgb': rgb, 'color_present': present, 'color_known': torch.tensor(record['color_known']),
            'color_weight': torch.tensor(record['color_weight']), 'photo_id': record['photo_id'],
        }


class ClothingModel(nn.Module):
    def __init__(self, pretrained=True, classes=None, decorations=None):
        super().__init__()
        self.backbone = efficientnet_v2_s(weights=EfficientNet_V2_S_Weights.DEFAULT if pretrained else None)
        width = self.backbone.classifier[1].in_features
        self.backbone.classifier = nn.Identity()
        self.dropout = nn.Dropout(0.3)
        self.class_specs = CLASSES if classes is None else classes
        self.decoration_specs = DECORATIONS if decorations is None else decorations
        self.heads = nn.ModuleDict({feature: nn.Linear(width, len(values)) for feature, values in self.class_specs.items()})
        self.heads['decoration'] = nn.Linear(width, len(self.decoration_specs))
        self.heads['rgb'] = nn.Linear(width, 9)
        self.heads['color_present'] = nn.Linear(width, 3)

    def forward(self, image):
        features = self.dropout(self.backbone(image))
        output = {feature: head(features) for feature, head in self.heads.items()}
        output['rgb'] = output['rgb'].reshape(-1, 3, 3).sigmoid()
        return output


def move_batch(batch, device):
    return {key: move_batch(value, device) if isinstance(value, dict) else value.to(device) if torch.is_tensor(value) else value
            for key, value in batch.items()}


def multitask_loss(prediction, batch):
    losses = []
    for feature in FEATURES:
        target = batch['categories'][feature]
        valid = target != -100
        if valid.any():
            loss = F.cross_entropy(prediction[feature][valid], target[valid], reduction='none', label_smoothing=0.05)
            losses.append((loss * batch['weights'][feature][valid]).mean())
    valid = batch['decoration_mask']
    if valid.any():
        loss = F.binary_cross_entropy_with_logits(prediction['decoration'][valid], batch['decoration'][valid], reduction='none').mean(1)
        losses.append((loss * batch['weights']['decoration'][valid]).mean())
    valid = batch['color_known']
    if valid.any():
        loss = F.binary_cross_entropy_with_logits(prediction['color_present'][valid], batch['color_present'][valid], reduction='none').mean(1)
        losses.append(0.25 * (loss * batch['color_weight'][valid]).mean())
        rgb_valid = batch['color_present'].bool() & valid[:, None]
        loss = F.smooth_l1_loss(prediction['rgb'][rgb_valid], batch['rgb'][rgb_valid], reduction='none').mean(1)
        weight = batch['color_weight'][:, None].expand_as(batch['color_present'])[rgb_valid]
        losses.append(0.25 * (loss * weight).mean())
    return torch.stack(losses).mean() if losses else prediction['rgb'].sum() * 0


@torch.no_grad()
def evaluate(model, loader, device):
    model.eval()
    truth, predicted = defaultdict(list), defaultdict(list)
    decoration_truth, decoration_predicted, errors, presence_truth, presence_predicted = [], [], [], [], []
    for raw in loader:
        batch = move_batch(raw, device)
        output = model(batch['image'])
        for feature in FEATURES:
            target = batch['categories'][feature]
            valid = target != -100
            truth[feature].extend(target[valid].cpu().tolist())
            predicted[feature].extend(output[feature][valid].argmax(1).cpu().tolist())
        valid = batch['decoration_mask']
        decoration_truth.extend(batch['decoration'][valid].cpu().tolist())
        decoration_predicted.extend((output['decoration'][valid].sigmoid() >= 0.5).int().cpu().tolist())
        valid = batch['color_known']
        presence_truth.extend(batch['color_present'][valid].cpu().tolist())
        presence_predicted.extend((output['color_present'][valid].sigmoid() >= 0.5).int().cpu().tolist())
        rgb_valid = batch['color_present'].bool() & valid[:, None]
        errors.extend(((output['rgb'][rgb_valid] - batch['rgb'][rgb_valid]).abs().mean(1) * 255).cpu().tolist())
    metrics, scores = {}, []
    for feature in FEATURES:
        actual, guess = truth[feature], predicted[feature]
        present = sorted(set(actual))
        if actual:
            score = f1_score(actual, guess, labels=present, average='macro', zero_division=0)
            if len(present) >= 2:
                scores.append(float(score))
            metrics[feature] = {
                'count': len(actual), 'accuracy': float(accuracy_score(actual, guess)),
                'macro_f1_observed_classes': float(score),
                'included_in_selection': len(present) >= 2,
                'observed_classes': [CLASSES[feature][i] for i in present],
                'unrepresented_classes': [label for i, label in enumerate(CLASSES[feature]) if i not in present],
            }
        else:
            metrics[feature] = {'count': 0, 'accuracy': None, 'macro_f1_observed_classes': None, 'included_in_selection': False}
    metrics['selection_macro_f1'] = float(np.mean(scores)) if scores else None
    metrics['selection_features'] = [feature for feature in FEATURES if metrics[feature]['included_in_selection']]
    metrics['decoration'] = {'count': len(decoration_truth), 'micro_f1': float(f1_score(
        decoration_truth, decoration_predicted, average='micro', zero_division=0)) if decoration_truth else None}
    metrics['color'] = {'rgb_samples': len(errors), 'mae_rgb_0_255': float(np.mean(errors)) if errors else None,
                        'presence_micro_f1': float(f1_score(presence_truth, presence_predicted, average='micro', zero_division=0)) if presence_truth else None}
    categories = list(range(len(CLASSES['garment_type'])))
    metrics['garment_confusion_matrix'] = confusion_matrix(
        truth['garment_type'], predicted['garment_type'], labels=categories).tolist() if truth['garment_type'] else np.zeros(
            (len(categories), len(categories)), dtype=int).tolist()
    return metrics


def save_checkpoint(path, payload):
    path = Path(path)
    staged = path.with_suffix('.tmp')
    torch.save(payload, staged)
    staged.replace(path)


def train(output, config, root=ROOT):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    seed = config['seed']
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    records, metadata = prepare_dataset(root, seed, config['use_ai'], config['ai_weight'])
    signature = {'config': config, 'metadata': metadata}
    config_path = output / 'run.json'
    if config_path.exists() and json.loads(config_path.read_text(encoding='utf-8')) != signature:
        raise ValueError('Run settings or dataset changed. Select a new RUN_NAME to keep results reproducible.')
    write_json(config_path, signature)
    write_json(output / 'records.json', records)
    write_csv(output / 'splits.csv', ['photo_id', 'product_id', 'group', 'split', 'annotator'],
              [{key: record[key] for key in ('photo_id', 'product_id', 'group', 'split', 'annotator')} for record in records])
    report = coverage(records)
    write_csv(output / 'class_coverage.csv', list(report[0]), report)
    generator = torch.Generator().manual_seed(seed)
    loaders = {}
    for split in ('train', 'validation', 'test'):
        subset = [record for record in records if record['split'] == split]
        if not subset:
            raise ValueError(f'Empty {split} split.')
        loaders[split] = DataLoader(ClothingDataset(subset, config['image_size'], split == 'train', root),
                                   batch_size=config['batch_size'], shuffle=split == 'train', generator=generator,
                                   num_workers=0, pin_memory=device.type == 'cuda')
    resume = (output / 'last.pt').exists()
    model = ClothingModel(pretrained=not resume).to(device)
    optimizer = torch.optim.AdamW([
        {'params': model.backbone.parameters(), 'lr': config['backbone_lr']},
        {'params': model.heads.parameters(), 'lr': config['head_lr']},
    ], weight_decay=0.01)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=config['epochs'])
    scaler = torch.amp.GradScaler('cuda', enabled=device.type == 'cuda')
    start, best, stale, history = 0, -1.0, 0, []
    if resume:
        state = torch.load(output / 'last.pt', map_location=device, weights_only=False)
        model.load_state_dict(state['model'])
        optimizer.load_state_dict(state['optimizer'])
        scheduler.load_state_dict(state['scheduler'])
        scaler.load_state_dict(state['scaler'])
        start, best, stale, history = state['epoch'] + 1, state['best'], state['stale'], state['history']
        random.setstate(state['python_rng'])
        np.random.set_state(state['numpy_rng'])
        torch.set_rng_state(state['torch_rng'].cpu())
        generator.set_state(state['loader_rng'].cpu())
        if device.type == 'cuda' and state.get('cuda_rng'):
            torch.cuda.set_rng_state_all([value.cpu() for value in state['cuda_rng']])
    print('Device', device, '| splits', metadata['split_counts'], '| resume epoch', start)
    for epoch in range(start, config['epochs']):
        if stale >= config['patience']:
            break
        frozen = epoch < config['frozen_epochs']
        for parameter in model.backbone.parameters():
            parameter.requires_grad = not frozen
        model.train()
        if frozen:
            model.backbone.eval()
        # Small pilot batches should not rewrite the pretrained BatchNorm statistics.
        for module in model.modules():
            if isinstance(module, nn.BatchNorm2d):
                module.eval()
        total, count = 0.0, 0
        for raw in tqdm(loaders['train'], desc=f'Epoch {epoch + 1}/{config["epochs"]}'):
            batch = move_batch(raw, device)
            optimizer.zero_grad(set_to_none=True)
            with torch.autocast(device_type=device.type, dtype=torch.float16, enabled=device.type == 'cuda'):
                loss = multitask_loss(model(batch['image']), batch)
            if not torch.isfinite(loss):
                raise ValueError('Non-finite training loss.')
            scaler.scale(loss).backward()
            scaler.unscale_(optimizer)
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(optimizer)
            scaler.update()
            total += float(loss.detach()) * len(batch['image'])
            count += len(batch['image'])
        validation = evaluate(model, loaders['validation'], device)
        score = validation['selection_macro_f1']
        if score is None:
            raise ValueError('No verified human validation targets.')
        history.append({'epoch': epoch + 1, 'train_loss': total / count, 'validation_macro_f1': score})
        if score > best:
            best, stale = score, 0
            save_checkpoint(output / 'best.pt', {'model': model.state_dict(), 'config': config, 'metadata': metadata})
        else:
            stale += 1
        scheduler.step()
        save_checkpoint(output / 'last.pt', {
            'model': model.state_dict(), 'optimizer': optimizer.state_dict(), 'scheduler': scheduler.state_dict(),
            'scaler': scaler.state_dict(), 'epoch': epoch, 'best': best, 'stale': stale, 'history': history,
            'python_rng': random.getstate(), 'numpy_rng': np.random.get_state(), 'torch_rng': torch.get_rng_state(),
            'loader_rng': generator.get_state(), 'cuda_rng': torch.cuda.get_rng_state_all() if device.type == 'cuda' else [],
        })
        write_json(output / 'history.json', history)
        print(history[-1])
    best_state = torch.load(output / 'best.pt', map_location=device, weights_only=False)
    model.load_state_dict(best_state['model'])
    validation = evaluate(model, loaders['validation'], device)
    test = evaluate(model, loaders['test'], device)
    write_json(output / 'validation_metrics.json', validation)
    write_json(output / 'test_metrics.json', test)
    return model, history, test


@torch.no_grad()
def predict(model, path, size=384):
    device = next(model.parameters()).device
    with Image.open(path) as image:
        tensor = image_tensor(image, size).unsqueeze(0).to(device)
    model.eval()
    output = model(tensor)
    result = {}
    for feature, values in model.class_specs.items():
        probability, index = output[feature].softmax(1)[0].max(0)
        result[feature] = {'label': values[int(index)], 'probability': round(float(probability), 3)}
    garment = result['garment_type']['label']
    excluded = ['neckline_shape', 'collar_shape', 'sleeve_length', 'hood'] if garment in {'trousers', 'sweatpants'} else ['leg_shape', 'trouser_length', 'pleats']
    for feature in excluded:
        result[feature] = {'label': 'not_applicable', 'probability': None}
    decorations = [value for value, probability in zip(model.decoration_specs, output['decoration'][0].sigmoid()) if probability >= 0.5]
    if len(decorations) > 1 and 'none' in decorations:
        decorations.remove('none')
    result['decoration'] = decorations or ['unknown']
    present = output['color_present'][0].sigmoid() >= 0.5
    result['colors'] = [{'priority': index + 1, 'rgb': [round(float(value) * 255) for value in rgb]}
                        for index, rgb in enumerate(output['rgb'][0]) if present[:index + 1].all()]
    return result


def load_model(path, device='cpu'):
    """Use the checkpoint's original heads, including archived pilot-v1 models."""
    state = torch.load(path, map_location=device, weights_only=True)
    model = ClothingModel(pretrained=False, classes=state['metadata']['classes'],
                          decorations=state['metadata']['decorations']).to(device)
    model.load_state_dict(state['model'], strict=True)
    model.eval()
    return model, state['config']
