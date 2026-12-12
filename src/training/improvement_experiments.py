"""Three independent, frozen-input ablations against the completed final B."""
from __future__ import annotations

import argparse
import copy
import importlib.metadata
import json
import sys
from pathlib import Path

from .experiment import dataset_signature
from .experiment_data import CATEGORIES, MULTILABEL, digest
from .pipeline import atomic_json, file_sha
from .pipeline_resume import stable_input
from src.annotation.review import write_csv

DATA_COMMIT = '85317e74487cf5c55961223a07f2b39b1c80110d'
HELDOUT_SHA = '6a140e2f4fbcb98718d437b96082e6867c7868976fcced89da617da034080ec6'


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def inputs(args):
    run = args.baseline_run.resolve()
    if args.output.resolve() == run or args.output.resolve().is_relative_to(run):
        raise ValueError('Baseline must remain read-only; choose a separate task output.')
    manifest = read(args.manifest)
    baseline = read(run/'run.json')
    proofs = read(run/'input_manifest.json')
    boxes = read(args.boxes)
    if (manifest.get('dataset_commit') != DATA_COMMIT or manifest.get('review_complete') is not True
            or manifest.get('grouping_complete') is not True):
        raise ValueError('Use the reviewed final B manifest and fixed data commit.')
    if (baseline.get('train_count') != 10169 or baseline.get('seed') != 423
            or baseline.get('source_seed') != 423 or baseline.get('effective_batch') != 32
            or baseline.get('training_objective') != 'effective-batch-masked-means-v1'):
        raise ValueError('Baseline must be completed final B, not the earlier 8K B.')
    if not (run/'training_summary.json').is_file():
        raise ValueError('Final B training summary is missing.')
    if baseline['classes'] != CATEGORIES or baseline['multilabel'] != MULTILABEL:
        raise ValueError('Baseline vocabulary differs.')
    if boxes['protocol'] != baseline['pipeline'] or boxes['protocol'].get('v3_policy') != 'v2':
        raise ValueError('Use final B expanded boxes, not the original 8K or manual/demo boxes.')
    if file_sha(args.manifest) != baseline['pipeline']['final_manifest_sha256']:
        raise ValueError('Final manifest bytes differ from baseline. Do not rebuild/reformat it.')
    if digest(proofs) != baseline['input_manifest_sha256']:
        raise ValueError('Baseline input proof changed.')
    records = copy.deepcopy(manifest['records'])
    if {s: len(v) for s,v in records.items()} != {'train': 10169, 'validation': 300, 'test': 300}:
        raise ValueError('Expected exact final B membership: 10169/300/300.')
    heldout = {s: [{k:r[k] for k in ('photo_id','sha256','targets')} for r in records[s]]
               for s in ('validation','test')}
    if digest(heldout) != HELDOUT_SHA or baseline['pipeline']['heldout_sha256'] != HELDOUT_SHA:
        raise ValueError('Original held-out references changed.')
    ids = {s: [r['photo_id'] for r in members] for s,members in records.items()}
    if read(run/'photo_ids.json') != ids:
        raise ValueError('Baseline and current photo membership/order differ.')
    required = set(ids['train']+ids['validation'])
    if not required.issubset(boxes['entries']):
        raise ValueError('Final boxes are incomplete. Experiments cannot regenerate them.')
    virtual = {}
    root = args.root.resolve()
    for split in ('train','validation'):
        if [r['photo_id'] for r in proofs[split]] != ids[split]:
            raise ValueError('Input proof order differs from baseline.')
        virtual[split] = []
        for record, proof in zip(records[split], proofs[split]):
            path = (root/record['image_path']).resolve()
            if not path.is_relative_to(root) or not path.is_file():
                raise ValueError('Image is outside/missing from the pinned data checkout: '+record['photo_id'])
            if proof['source_sha256'] != record['sha256'] or digest(record['targets']) != proof['targets_sha256']:
                raise ValueError('Image/target metadata differs from baseline: '+record['photo_id'])
            if not (record.get('verified') is True or record.get('team_reviewed') is True):
                raise ValueError('Missing matching review: '+record['photo_id'])
            record['image_path'] = str(path)
            virtual[split].append(dict(record, sha256=proof['rgb_sha256']))
    if dataset_signature(virtual) != baseline['dataset_sha256']:
        raise ValueError('Baseline effective training targets/pixels/review flags differ.')
    return records, baseline, proofs, boxes


def configuration(args, baseline):
    folder = Path(__file__).parent
    names = ('improvement_experiments.py','improvement_training.py','improvement_models.py',
             'training_v3.py','experiment_models.py','experiment_data.py','experiment_metrics.py',
             'pipeline.py','pipeline_resume.py')
    signature = digest({n:(folder/n).read_text(encoding='utf-8') for n in names})
    packages = {n:importlib.metadata.version(n) for n in
                ('torch','torchvision','timm','numpy','Pillow','scikit-learn')}
    return dict(method='finetune', variant=args.variant, architecture_variant=args.variant,
                seed=423, training_seed=423, source_seed=423, train_count=10169,
                image_size=384, effective_batch=32, micro_batch=args.micro_batch,
                head_lr=.001, encoder_lr=.00003, weight_decay=.0001, epochs=25, patience=5,
                gradnorm_lr=.001, gradnorm_alpha=1.5,
                classes=CATEGORIES, multilabel=MULTILABEL, pipeline=baseline['pipeline'],
                dataset_sha256=baseline['dataset_sha256'], input_manifest_sha256=baseline['input_manifest_sha256'],
                baseline_config_sha256=file_sha(args.baseline_run/'run.json'),
                baseline_checkpoint_sha256=file_sha(args.baseline_run/'best.pt'),
                code_sha256=signature, packages=packages, baseline_packages=baseline['packages'], python=sys.version,
                augmentation='horizontal_flip_probability_0.5_only',
                preprocessing='384_ImageOps_pad_bilinear_imagenet_mean_std',
                training_objective='gradnorm_selection_fixed_aux_v1' if args.variant=='gradnorm'
                                   else 'effective-batch-masked-means-v1')


def materialize(args, records, proofs, boxes, splits):
    result = {'test': []}
    for split in splits:
        result[split] = []
        for index,(record,proof) in enumerate(zip(records[split],proofs[split]),1):
            if file_sha(record['image_path']) != record['sha256']:
                raise ValueError('Changed original image: '+record['photo_id'])
            crop,evidence = stable_input(record, boxes['entries'][record['photo_id']], args.crop_cache)
            if evidence != proof:
                raise ValueError('Frozen B crop pixels/targets changed: '+record['photo_id'])
            result[split].append(crop)
            if index % 1000 == 0:
                print(f'{split}: verified frozen inputs {index}/{len(records[split])}', flush=True)
    return result


def guard_run(args, config):
    args.output.mkdir(parents=True, exist_ok=True)
    path = args.output/'run.json'
    if path.exists():
        previous = read(path)
        if previous != config:
            changed = sorted(k for k in set(config)|set(previous) if config.get(k)!=previous.get(k))
            raise ValueError('Existing run differs in '+', '.join(changed)+'. Preserve it and choose a new task output.')
    else:
        foreign = [p.name for p in args.output.iterdir() if p.name!='execution_lock.json']
        if foreign:
            raise ValueError('Unknown existing output files: '+', '.join(foreign))
        atomic_json(path, config)


def attention_gallery(model, records, args, device, predictions):
    import html
    import torch
    import numpy as np
    from PIL import Image, ImageDraw
    from .experiment_models import full_image, ImageDataset
    from .error_report import _discrete_eval
    folder = args.output/'attention_gallery'
    folder.mkdir(exist_ok=True)
    ranked = sorted(range(len(records)), key=lambda i:(
        -len(_discrete_eval(records[i]['targets'],predictions[i])[1]),records[i]['photo_id']))[:12]
    keys = list(model.heads)
    model.capture_attention = True
    cards=[]
    try:
        for index in ranked:
            record=records[index]
            image=full_image(record['image_path'])
            tensor,_=ImageDataset([record],args.root)[0]
            with torch.inference_mode():
                model(tensor.unsqueeze(0).to(device))
            maps=model.latest_attention[0].float().cpu().numpy()
            features=['garment_type']+[f for f in ('fabric_appearance','decoration','leg_shape')
                                        if record['targets']['applicability'][f]==1]
            panel=Image.new('RGB',(384*(len(features)+1),410),'white')
            panel.paste(image,(0,26));draw=ImageDraw.Draw(panel);draw.text((8,7),'Model input',fill='black')
            for column,feature in enumerate(features,1):
                heat=maps[keys.index(feature)]
                heat=(heat-heat.min())/max(float(np.ptp(heat)),1e-8)
                mask=Image.fromarray((heat*170).astype('uint8')).resize(image.size,Image.Resampling.BILINEAR)
                overlay=Image.composite(Image.new('RGB',image.size,(220,45,45)),image,mask)
                panel.paste(overlay,(384*column,26));draw.text((384*column+8,7),feature,fill='black')
            name=record['photo_id']+'.jpg';panel.save(folder/name,quality=88)
            cards.append(f'<h2>{html.escape(record["photo_id"])}</h2><img style="max-width:100%" src="{html.escape(name)}">')
    finally:
        model.capture_attention=False
        model.latest_attention=None
    (folder/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>Attention diagnostics</title>'
        '<h1>Illustrative validation error cases</h1><p>Heatmaps are diagnostics, not causal explanations. '
        'Selected after scoring; no metric changes. Uniform attention adds no red overlay.</p>'+''.join(cards),encoding='utf-8')


def validate(args, records, proofs, boxes, config):
    import torch
    from .experiment_models import predict_neural, gpu_profile
    from .improvement_models import build_model
    from .experiment_metrics import score
    from .error_report import generate_report
    run = args.output
    if not (run/'training_summary.json').is_file():
        raise ValueError('Finish this task run before validation.')
    cropped = materialize(args, records, proofs, boxes, ['validation'])
    device = torch.device(gpu_profile()['device'])
    state = torch.load(run/'best.pt', map_location='cpu', weights_only=True)
    model = build_model(config, pretrained=False).to(device).eval()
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
    if args.variant=='attention':
        attention_gallery(model,cropped['validation'],args,device,predictions)
    print(json.dumps(comparison,indent=2),flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['train','validate'])
    parser.add_argument('--variant',choices=['encoder','attention','gradnorm'],required=True)
    for name in ('baseline-run','manifest','root','boxes','output','crop-cache'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--micro-batch',type=int,choices=[1,2,4,8,16,32],default=1)
    args=parser.parse_args(argv)
    records,baseline,proofs,boxes=inputs(args)
    config=configuration(args,baseline)
    guard_run(args,config)
    differences={n:dict(baseline=config['baseline_packages'][n],current=v) for n,v in config['packages'].items()
                 if n in config['baseline_packages'] and config['baseline_packages'][n]!=v}
    if differences:
        print('Record these environment differences when interpreting the comparison: '+json.dumps(differences),flush=True)
    if args.command=='train':
        import torch
        if not torch.cuda.is_available():
            raise ValueError('Select a Colab GPU; CPU training is disabled.')
        from .improvement_training import train_neural
        from .experiment_models import prepare_hardware,gpu_profile
        if (args.output/'training_summary.json').exists():
            print('Completed task exists; no training repeated.',flush=True)
            return
        if (args.output/'last.pt').exists():
            prepare_hardware(args.output,gpu_profile(args.micro_batch))
        cropped=materialize(args,records,proofs,boxes,['train','validation'])
        atomic_json(args.output/'input_manifest.json',proofs)
        atomic_json(args.output/'photo_ids.json',{s:[r['photo_id'] for r in members] for s,members in records.items()})
        train_neural(cropped,args.root,args.output,args.output,config)
    else:
        validate(args,records,proofs,boxes,config)


if __name__=='__main__':
    main()
