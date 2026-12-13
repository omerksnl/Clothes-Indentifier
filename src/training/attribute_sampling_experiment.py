"""Final B with training-only attribute-rarity sampling."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from src.annotation.review import write_csv
from .attribute_sampling import FEATURES, plan
from .experiment_data import CATEGORIES, MULTILABEL, digest
from .improvement_experiments import inputs, materialize, guard_run, read, configuration as base_configuration, HELDOUT_SHA
from .pipeline import atomic_json, file_sha


def configuration(args, baseline, protocol):
    config = base_configuration(args, baseline)
    folder = Path(__file__).parent
    names = ('attribute_sampling.py', 'attribute_sampling_training.py', 'attribute_sampling_experiment.py',
             'improvement_experiments.py', 'training_v3.py', 'experiment.py', 'experiment_models.py',
             'experiment_data.py', 'experiment_metrics.py', 'pipeline.py', 'pipeline_resume.py', 'error_report.py')
    config.update(architecture_variant='resnet50_global', sampling=protocol,
                  code_sha256=digest({n: (folder / n).read_text(encoding='utf-8') for n in names}))
    config.pop('gradnorm_lr')
    config.pop('gradnorm_alpha')
    return config


def export_plan(args, records, weights, protocol):
    atomic_json(args.output / 'sampling_protocol.json', protocol)
    rows = [dict(photo_id=r['photo_id'], weight=w) for r, w in zip(records['train'], weights)]
    write_csv(args.output / 'sampling_weights.csv', ['photo_id', 'weight'], rows)
    print(json.dumps(dict(train_count=len(weights), min_weight=min(weights), max_weight=max(weights),
                          policy_sha256=protocol['sha256'], training_class_counts=protocol['counts']), indent=2), flush=True)


def target_classes(args, baseline, metrics):
    rows = []
    for feature in FEATURES:
        for name, current in metrics[feature]['per_class'].items():
            if name in ('accuracy', 'macro avg', 'weighted avg', 'micro avg', 'samples avg') or not isinstance(current, dict):
                continue
            before = baseline[feature]['per_class'][name]
            rows.append(dict(feature=feature, label=name, support=current['support'],
                             final_B_f1=before['f1-score'], sampled_f1=current['f1-score'],
                             delta=current['f1-score'] - before['f1-score'],
                             precision=current['precision'], recall=current['recall']))
    write_csv(args.output / 'target_class_comparison.csv', list(rows[0]), rows)


def validate(args, records, proofs, boxes, config):
    import torch
    from .experiment_models import predict_neural, gpu_profile
    from .experiment_models import AttributeModel
    from .experiment_metrics import score
    from .error_report import generate_report
    run = args.output
    if not (run/'training_summary.json').is_file():
        raise ValueError('Finish this task run before validation.')
    cropped = materialize(args, records, proofs, boxes, ['validation'])
    device = torch.device(gpu_profile()['device'])
    state = torch.load(run/'best.pt', map_location='cpu', weights_only=True)
    model = AttributeModel(encoder=True, pretrained=False).to(device).eval()
    model.load_state_dict(state['model'], strict=True)
    predictions = predict_neural(model, cropped['validation'], args.root, device, args.micro_batch)
    metrics = score(records['validation'], predictions)
    rows = [dict(photo_id=r['photo_id'],prediction=p) for r,p in zip(records['validation'],predictions)]
    previous_rows = read(args.baseline_run/'validation_predictions.json')
    previous = {r['photo_id']:r['prediction'] for r in previous_rows}
    ids = [r['photo_id'] for r in records['validation']]
    if len(previous_rows)!=len(previous) or set(previous)!=set(ids):
        raise ValueError('Baseline predictions cover a different/duplicate validation set.')
    previous_metrics = score(records['validation'], [previous[p] for p in ids])
    saved_metric = read(args.baseline_run/'validation_metrics.json')['selection_macro_f1']
    if abs(previous_metrics['selection_macro_f1']-saved_metric)>1e-6:
        raise ValueError('Baseline predictions no longer reproduce its own validation score.')
    atomic_json(run/'validation_metrics.json', metrics)
    atomic_json(run/'validation_predictions.json', rows)
    atomic_json(run/'validation_protocol.json', dict(heldout_sha256=HELDOUT_SHA,
        threshold=.5, best_epoch=state['epoch']+1, checkpoint_sha256=file_sha(run/'best.pt'),
        baseline_checkpoint_sha256=config['baseline_checkpoint_sha256'],
        input_manifest_sha256=config['input_manifest_sha256'], image_only=True,
        test_evaluated=False, paid_api_calls=0))
    comparison=[]
    for name,value in [('final_B',previous_metrics),(args.variant,metrics)]:
        comparison.append(dict(model=name,photos=value['photos'],macro_f1=value['selection_macro_f1'],
            type_accuracy=value['garment_type']['accuracy'],rgb_mae=value['color']['mae_rgb_0_255'],
            exact=value['all_known_discrete_exact']))
    write_csv(run/'comparison.csv',list(comparison[0]),comparison)
    features=[]
    for feature in list(CATEGORIES)+list(MULTILABEL):
        before=previous_metrics[feature].get('macro_f1_supported')
        after=metrics[feature].get('macro_f1_supported')
        features.append(dict(feature=feature,reference_count=metrics[feature]['count'],
                             final_B_f1=before,variant_f1=after,
                             delta=None if before is None or after is None else after-before))
    write_csv(run/'feature_comparison.csv',list(features[0]),features)
    generate_report(records['validation'], {'final_B':previous,args.variant:{r['photo_id']:r['prediction'] for r in rows}},
                    run/'validation_analysis',root=args.root,boxes=boxes,
                    histories={args.variant:read(run/'history.json')},max_gallery=24)
    target_classes(args,previous_metrics,metrics)
    print(json.dumps(comparison,indent=2),flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['plan', 'train', 'validate'])
    for name in ('baseline-run', 'manifest', 'root', 'boxes', 'output', 'crop-cache'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--micro-batch', type=int, choices=[1, 2, 4], default=4)
    args = parser.parse_args(argv)
    args.variant = 'attribute_sampling'
    if args.output.resolve().is_relative_to(args.baseline_run.resolve().parent):
        raise ValueError('Use a separate experiment directory outside the baseline root.')
    records, baseline, proofs, boxes = inputs(args)
    weights, protocol = plan(records['train'], CATEGORIES, MULTILABEL)
    config = configuration(args, baseline, protocol)
    guard_run(args, config)
    differences = {n: dict(baseline=config['baseline_packages'][n], current=value)
                   for n, value in config['packages'].items()
                   if n in config['baseline_packages'] and value != config['baseline_packages'][n]}
    if differences:
        print('Environment differences: ' + json.dumps(differences), flush=True)
    export_plan(args, records, weights, protocol)
    if args.command == 'plan':
        return
    if args.command == 'train':
        import torch
        from .attribute_sampling_training import train_neural
        from .experiment_models import prepare_hardware, gpu_profile
        if not torch.cuda.is_available():
            raise RuntimeError('Select a Colab GPU; local CPU training is disabled.')
        if (args.output / 'training_summary.json').exists():
            print('Completed sampling experiment exists; no training repeated.', flush=True)
            return
        if (args.output / 'last.pt').exists():
            prepare_hardware(args.output, gpu_profile(args.micro_batch))
        cropped = materialize(args, records, proofs, boxes, ['train', 'validation'])
        atomic_json(args.output / 'input_manifest.json', proofs)
        atomic_json(args.output / 'photo_ids.json', {s: [r['photo_id'] for r in members] for s, members in records.items()})
        train_neural(cropped, args.root, args.output, args.output, config)
    else:
        validate(args, records, proofs, boxes, config)


if __name__ == '__main__':
    main()
