"""Colab/CLI entry point for the four proposal experiments."""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import math
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from src.annotation.schema import ROOT
from src.annotation.review import write_csv, write_json
from .experiment_data import CATEGORIES, MULTILABEL, digest, distribution, prepare, subsets

# Verified identical training modules in 0fb52f2f and f1f1b565.
LEGACY_CODE_SIGNATURES = {
    'd55c380cebb7de91badcaf0ba2eeb4421a2509ec80753598db88ef52bacaba8a':
        'bedb7ff75ea2ea63769e1761aab3a7ab1cb432c2d19f9d2ae8b54965b43d5aff',
    '9b8100fd56c4884dac59d2b302ff2a174cdfa0a0d7ec78e09fcd4015ca7eb269':
        'bedb7ff75ea2ea63769e1761aab3a7ab1cb432c2d19f9d2ae8b54965b43d5aff',
}


def run_path(args):
    if not re.fullmatch(r'[A-Za-z0-9_-]+', args.tag):
        raise ValueError('Tag may contain only letters, digits, _ and -.')
    return args.output / f'{args.method}_train{args.train_size}_seed{args.seed}_{args.tag}'


def dataset_signature(records):
    return digest({s: [{k: r[k] for k in ('photo_id', 'sha256', 'targets', 'verified', 'team_reviewed')} for r in records[s]]
                   for s in ('train', 'validation')})


def code_signature():
    folder = Path(__file__).parent
    return digest({name: (folder / name).read_text(encoding='utf-8') for name in
                   ('experiment_data.py', 'experiment_models.py', 'experiment_metrics.py')})


def compatible_code_signature(previous, current):
    if not all(isinstance(value, str) and re.fullmatch(r'[a-f0-9]{64}', value)
               for value in (previous, current)):
        return False
    return previous == current or LEGACY_CODE_SIGNATURES.get(previous) == current


def config_differences(previous, current, prefix=''):
    changed = {}
    for key in sorted(set(previous) | set(current)):
        path = f'{prefix}.{key}' if prefix else key
        before, after = previous.get(key, '<missing>'), current.get(key, '<missing>')
        if isinstance(before, dict) and isinstance(after, dict):
            changed.update(config_differences(before, after, path))
        elif before != after:
            changed[path] = {'previous': before, 'current': after}
    return changed


def prepare_run_config(run, config):
    run = Path(run)
    path = run / 'run.json'
    metadata = {'run.json', 'photo_ids.json', 'distribution.csv', 'hardware.json', 'run_config_history.json'}
    protected = sorted(p.name for p in run.iterdir() if p.name not in metadata or not p.is_file())
    if path.exists():
        previous = json.loads(path.read_text())
        changes = config_differences(previous, config)
        if not changes:
            return
        details = '\n'.join(f"  {key}: {str(value['previous'])[:120]} -> {str(value['current'])[:120]}"
                            for key, value in changes.items())
        compatible_migration = set(changes) == {'code_sha256'} and compatible_code_signature(
            previous.get('code_sha256'), config.get('code_sha256'))
        if protected and not compatible_migration:
            raise ValueError('Run configuration changed:\n' + details + '\nExisting trained/unknown files are preserved: '
                             + ', '.join(protected) + '. Use a new --tag for a new run.')
        history_path = run / 'run_config_history.json'
        history = json.loads(history_path.read_text()) if history_path.exists() else []
        reason = ('Verified metadata-only code migration; learned state unchanged.' if compatible_migration
                  else 'No learned state exists; reinitializing run metadata.')
        history.append({'time_utc': datetime.now(timezone.utc).isoformat(), 'previous_config': previous,
                        'changed_fields': changes, 'reason': reason})
        write_json(history_path, history)
        print(reason + '\n' + details, flush=True)
    elif protected:
        raise ValueError('Existing trained/unknown files have no run.json; preserve them and use a new --tag.')
    write_json(path, config)


def train(args):
    records = subsets(args.output, args.train_size, args.root, args.allow_unverified_eval, args.max_shortfall)
    actual = len(records['train'])
    if args.train_size != 'all' and actual != args.train_size:
        print(f'Explicit shortfall allowance: requested {args.train_size}, actual {actual}.', flush=True)
    if not 1 <= args.epochs <= 100 or args.patience < 1:
        raise ValueError('Epochs must be 1..100 and patience positive.')
    run = run_path(args)
    run.mkdir(parents=True, exist_ok=True)
    config = {'method': args.method, 'seed': args.seed, 'requested_train_size': args.train_size,
              'actual_train_size': actual, 'epochs': args.epochs, 'patience': args.patience,
              'micro_batch': args.micro_batch, 'effective_batch': 32, 'image_size': 384,
              'head_lr': args.head_lr, 'encoder_lr': args.encoder_lr, 'weight_decay': args.weight_decay,
              'warmup_epochs': 2, 'layer4_until_epoch': 5, 'dropout': .2,
              'threshold': .5, 'allow_unverified_eval': args.allow_unverified_eval,
              'classes': CATEGORIES, 'multilabel': MULTILABEL,
              'dataset_sha256': dataset_signature(records), 'code_sha256': code_signature()}
    config['packages'] = {name: importlib.metadata.version(name) for name in
                          ('torch', 'torchvision', 'numpy', 'scikit-learn', 'Pillow')}
    config['python'] = sys.version
    prepare_run_config(run, config)
    # Test labels are not inspected during model selection.
    report = distribution({s: records[s] for s in ('train', 'validation')})
    write_csv(run / 'distribution.csv', ['split', 'feature', 'label', 'count'], report)
    write_json(run / 'photo_ids.json', {s: [r['photo_id'] for r in members] for s, members in records.items()})
    from .experiment_models import train_classical, train_neural
    print(f"{args.method}: train={actual}, validation={len(records['validation'])}; test is separate.", flush=True)
    if args.method == 'classical':
        if (run / 'classical.joblib').exists() and (run / 'training_summary.json').exists():
            print('Completed classical run exists; reusing. Select a new --tag to repeat.')
        else:
            train_classical(records, args.root, run)
    else:
        train_neural(records, args.root, args.output, run, config)


def test(args):
    import torch
    from .experiment_models import (AttributeModel, gpu_profile, frozen_features, predict_neural,
                                    classical_features, predict_classical)
    from .experiment_metrics import score
    run = run_path(args)
    config = json.loads((run / 'run.json').read_text())
    records = subsets(args.output, args.train_size, args.root, args.allow_unverified_eval, args.max_shortfall)
    if (dataset_signature(records) != config['dataset_sha256']
            or not compatible_code_signature(config['code_sha256'], code_signature())
            or config['classes'] != CATEGORIES or config['multilabel'] != MULTILABEL):
        raise ValueError('Training/validation data or code changed since this run; test comparison would not be reproducible.')
    ids = json.loads((run / 'photo_ids.json').read_text())
    if ids['test'] != [r['photo_id'] for r in records['test']]:
        raise ValueError('Test membership changed.')
    profile = gpu_profile(args.micro_batch)
    device = torch.device(profile['device'])
    if device.type == 'cuda':
        torch.cuda.reset_peak_memory_stats()
        torch.cuda.synchronize()
    start = time.perf_counter()
    if args.method == 'classical':
        import joblib
        state = joblib.load(run / 'classical.joblib')
        x = state['scaler'].transform(classical_features(records['test'], args.root, args.output))
        predictions = predict_classical(state['models'], x)
    else:
        frozen = args.method == 'frozen'
        cache = frozen_features(records['test'], args.root, args.output, device, profile['micro_batch']) if frozen else None
        model = AttributeModel(encoder=not frozen, pretrained=False).to(device)
        state = torch.load(run / 'best.pt', map_location='cpu', weights_only=False)
        model.load_state_dict(state['model'])
        predictions = predict_neural(model, records['test'], args.root, device, profile['micro_batch'], cache)
    if device.type == 'cuda':
        torch.cuda.synchronize()
    metrics = score(records['test'], predictions)
    metrics.update(seconds_including_feature_extraction=time.perf_counter() - start,
                   actual_train_size=len(records['train']), seed=args.seed,
                   test_target_sha256=digest([r['targets'] for r in records['test']]),
                   peak_vram_gib=torch.cuda.max_memory_allocated() / 2**30 if device.type == 'cuda' else None)
    write_json(run / 'test_predictions.json', [dict(photo_id=r['photo_id'], prediction=p) for r, p in zip(records['test'], predictions)])
    write_json(run / 'test_metrics.json', metrics)
    report = distribution({'test': records['test']})
    write_csv(run / 'test_distribution.csv', ['split', 'feature', 'label', 'count'], report)
    print(json.dumps({k: metrics[k] for k in ('photos', 'actual_train_size', 'evaluation_status', 'selection_macro_f1')}, indent=2))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['prepare', 'train', 'test', 'api'])
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path, default=ROOT / 'runs/clothing')
    parser.add_argument('--method', choices=['classical', 'frozen', 'finetune'], default='frozen')
    parser.add_argument('--train-size', type=lambda v: v if v == 'all' else int(v),
                        choices=[3000, 5000, 6000, 9000, 'all'], default=3000)
    parser.add_argument('--seed', type=int, default=423)
    parser.add_argument('--tag', default='v1')
    parser.add_argument('--epochs', type=int, default=25)
    parser.add_argument('--patience', type=int, default=5)
    parser.add_argument('--micro-batch', type=int)
    parser.add_argument('--head-lr', type=float, default=1e-3)
    parser.add_argument('--encoder-lr', type=float, default=1e-5)
    parser.add_argument('--weight-decay', type=float, default=1e-4)
    parser.add_argument('--max-shortfall', type=int, default=5)
    parser.add_argument('--allow-unreviewed-eval', '--allow-unverified-eval', dest='allow_unverified_eval', action='store_true')
    parser.add_argument('--split', choices=['validation', 'test'], default='test')
    parser.add_argument('--execute', action='store_true', help='Explicitly permit paid API requests.')
    parser.add_argument('--max-usd', type=float, default=1.)
    parser.add_argument('--limit', type=int)
    parser.add_argument('--api-cache-output', type=Path,
                        help='Reuse the API ledger/cache under this experiment root; write new metrics to --output.')
    args = parser.parse_args(argv)
    for name in ('head_lr', 'encoder_lr', 'weight_decay'):
        value = getattr(args, name)
        if not math.isfinite(value) or value < 0 or (name != 'weight_decay' and value == 0):
            parser.error(f'--{name.replace("_", "-")} must be finite and ' +
                         ('nonnegative.' if name == 'weight_decay' else 'positive.'))
    args.root, args.output = args.root.resolve(), args.output.resolve()
    if args.max_shortfall < 0:
        parser.error('--max-shortfall cannot be negative.')
    if args.command == 'prepare':
        prepare(args.output, args.root)
    elif args.command == 'train':
        train(args)
    elif args.command == 'test':
        test(args)
    else:
        from .api_evaluation import evaluate_api
        records = subsets(args.output, args.train_size, args.root,
                          args.allow_unverified_eval or not args.execute, args.max_shortfall)
        evaluate_api(records[args.split], args.root, args.output, args.execute, args.max_usd, args.limit,
                     args.split, cache_output=args.api_cache_output)


if __name__ == '__main__':
    main()
