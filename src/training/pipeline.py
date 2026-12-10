"""Image-only garment routing and a separate cropped-image experiment."""
from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import re
import sys
import time
from pathlib import Path

from PIL import Image, ImageOps

from src.annotation.schema import ROOT
from src.annotation.review import write_csv
from .experiment import code_signature, dataset_signature, prepare_run_config
from .experiment_data import CATEGORIES, MULTILABEL, digest, subsets

DETECTOR = 'IDEA-Research/grounding-dino-tiny'
DETECTOR_REVISION = 'a2bb814dd30d776dcf7e30523b00659f4f141c71'
QUERIES = dict(tshirt='t-shirt', shirt='shirt', trousers='trousers', sweatpants='sweatpants',
               sweater='sweater', sweatshirt='sweatshirt')


def file_sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def atomic_json(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    temporary.replace(path)


def open_cache(path, protocol):
    if Path(path).exists():
        cache = json.loads(Path(path).read_text(encoding='utf-8'))
        if cache['protocol'] != protocol:
            raise ValueError('Pipeline cache protocol changed. Preserve this output and select a new --output.')
        return cache
    return {'protocol': protocol, 'coarse': {}, 'entries': {}, 'sessions': []}


def phrase_classes(label):
    text = re.sub(r'[^a-z0-9]+', ' ', label.lower()).strip()
    found = set()
    for phrase, kind in [('t shirt', 'tshirt'), ('tshirt', 'tshirt'), ('sweat shirt', 'sweatshirt'),
                         ('sweatshirt', 'sweatshirt'), ('sweat pants', 'sweatpants'), ('sweatpants', 'sweatpants')]:
        if re.search(r'\b' + phrase + r'\b', text):
            found.add(kind); text = re.sub(r'\b' + phrase + r'\b', ' ', text)
    for phrase, kind in [('shirt', 'shirt'), ('trousers', 'trousers'), ('pants', 'trousers'),
                         ('sweater', 'sweater'), ('cardigan', 'sweater')]:
        if re.search(r'\b' + phrase + r'\b', text):found.add(kind)
    return found


def overlap(a, b):
    intersection = max(0, min(a[2], b[2])-max(a[0], b[0])) * max(0, min(a[3], b[3])-max(a[1], b[1]))
    area = lambda x: max(0, x[2]-x[0]) * max(0, x[3]-x[1])
    return intersection / max(1e-9, area(a)+area(b)-intersection)


def select_box(detections, probabilities, size, padding=.08, margin=.15, min_area=.03):
    width, height = size
    fallback = lambda reason: dict(status='fallback', reason=reason, box=[0, 0, width, height], raw_box=None)
    if not probabilities or max(probabilities.values()) < .35:return fallback('low_type_confidence')
    ranked = []
    for candidate in detections:
        raw = candidate['box']
        if len(raw) != 4 or not all(math.isfinite(v) for v in raw):continue
        x0, y0, x1, y1 = raw
        box = [max(0., x0), max(0., y0), min(float(width), x1), min(float(height), y1)]
        if box[2] <= box[0] or box[3] <= box[1]:continue
        area = (box[2]-box[0])*(box[3]-box[1])/(width*height)
        if area < min_area:continue
        classes = phrase_classes(candidate['label'])
        if not classes:continue
        prior = max(probabilities.get(k, 0.) for k in classes)
        value = float(candidate['score']) * (.1 + .9*prior)
        if not math.isfinite(value) or value <= 0:continue
        ranked.append(dict(candidate, box=box, rank_score=value, classes=sorted(classes)))
    ranked.sort(key=lambda r: (-r['rank_score'], r['box']))
    if not ranked:return fallback('no_valid_detection')
    best = ranked[0]
    different = next((r for r in ranked[1:] if overlap(best['box'], r['box']) < .5), None)
    if different and best['rank_score'] < different['rank_score']*(1+margin):return fallback('ambiguous_target')
    x0, y0, x1, y1 = best['box']; dx, dy = (x1-x0)*padding, (y1-y0)*padding
    padded = [max(0, math.floor(x0-dx)), max(0, math.floor(y0-dy)),
              min(width, math.ceil(x1+dx)), min(height, math.ceil(y1+dy))]
    if (padded[2]-padded[0])*(padded[3]-padded[1])/(width*height) > .95:return fallback('box_covers_full_image')
    return dict(status='cropped', reason='predicted_type_and_detection', box=padded,
                raw_box=best['box'], detection_score=best['score'], classes=best['classes'])


def materialize_crop(record, entry, cache_dir):
    if entry['image_sha256'] != record['sha256']:
        raise ValueError('Crop cache refers to a changed source image: ' + record['photo_id'])
    if entry['status'] == 'fallback':return dict(record)
    key = digest({'sha256': record['sha256'], 'box': entry['box']})
    path = Path(cache_dir) / (key+'.png'); path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with Image.open(record['image_path']) as source:
            image = ImageOps.exif_transpose(source).convert('RGB')
            x0, y0, x1, y1 = entry['box']
            if not (0 <= x0 < x1 <= image.width and 0 <= y0 < y1 <= image.height):
                raise ValueError('Invalid cached crop bounds: ' + record['photo_id'])
            temporary = path.with_suffix('.tmp')
            image.crop(entry['box']).save(temporary, format='PNG'); temporary.replace(path)
    return dict(record, image_path=str(path.resolve()), sha256=file_sha(path))


def load_source(args):
    source_run = args.source_output / f'finetune_trainall_seed{args.seed}_{args.source_tag}'
    config = json.loads((source_run/'run.json').read_text())
    if not (source_run/'training_summary.json').exists():
        raise ValueError('Complete the source 8K fine-tune run before using it as a fixed router.')
    records = subsets(args.source_output, 'all', args.root, False, 0)
    ids = json.loads((source_run/'photo_ids.json').read_text())
    if any(ids[s] != [r['photo_id'] for r in records[s]] for s in records):
        raise ValueError('Source 8K split membership changed.')
    if config['dataset_sha256'] != dataset_signature(records) or config['code_sha256'] != code_signature():
        raise ValueError('Source 8K data/code changed. Preserve its snapshot; do not bypass checkpoint checks.')
    if config['classes'] != CATEGORIES or config['multilabel'] != MULTILABEL:
        raise ValueError('Source model vocabulary changed.')
    old_test = source_run/'test_metrics.json'
    if old_test.exists() and json.loads(old_test.read_text())['test_target_sha256'] != digest([r['targets'] for r in records['test']]):
        raise ValueError('Source 8K final test reference changed; preserve the original labels.')
    if any(not (r['verified'] or r['team_reviewed']) for members in records.values() for r in members):
        raise ValueError('Pipeline requires matching team review for every photo.')
    for members in records.values():
        for record in members:record['image_path'] = str((args.root/record['image_path']).resolve())
    return records, source_run, config


def protocol(args, records, source_run, source_config):
    packages = {name: importlib.metadata.version(name) for name in ('torch','torchvision','Pillow','transformers')}
    return dict(version=1, code_sha256=digest({'base': code_signature(), 'pipeline': Path(__file__).read_text(encoding='utf-8')}),
                dataset_sha256=dataset_signature(records), split_sha256=file_sha(args.source_output/'splits.json'),
                heldout_sha256=digest({s:[{'photo_id':r['photo_id'],'sha256':r['sha256'],'targets':r['targets']} for r in records[s]]
                                      for s in ('validation','test')}),
                source_config_sha256=digest(source_config), checkpoint_sha256=file_sha(source_run/'best.pt'),
                detector=DETECTOR, detector_revision=DETECTOR_REVISION, packages=packages,
                parameters=dict(padding=args.padding, margin=args.margin, min_area=.03, coarse_threshold=.35,
                                box_threshold=.25, text_threshold=.2, shortest_edge=480, longest_edge=800),
                routing_inputs='image_and_predicted_type_probabilities_only')


def checkpoint_preparation(path, cache, started):
    cache['sessions'][-1]['seconds'] = time.perf_counter()-started
    atomic_json(path,cache)


def source_probabilities(records, checkpoint, cache, path, batch_size, started):
    import torch
    from torch.utils.data import DataLoader
    from .experiment_models import AttributeModel, ImageDataset
    missing = [r for r in records if r['photo_id'] not in cache['coarse']]
    if not missing:return
    model = AttributeModel(encoder=True, pretrained=False).cuda().eval()
    state = torch.load(checkpoint, map_location='cpu', weights_only=False)
    model.load_state_dict(state['model']); del state
    loader = DataLoader(ImageDataset(missing, ROOT), batch_size=batch_size, num_workers=0)
    try:
        with torch.inference_mode():
            for x, indices in loader:
                torch.cuda.synchronize(); tick = time.perf_counter()
                probabilities = model(x.cuda())['garment_type'].softmax(-1).cpu().tolist()
                torch.cuda.synchronize(); seconds = (time.perf_counter()-tick)/len(indices)
                for i, values in zip(indices.tolist(), probabilities):
                    r = missing[i]
                    cache['coarse'][r['photo_id']] = dict(image_sha256=r['sha256'], probabilities=dict(zip(CATEGORIES['garment_type'], values)),
                                                        batch_average_compute_seconds=seconds)
                if len(cache['coarse']) % 256 < batch_size:
                    checkpoint_preparation(path,cache,started); print(f"Type router cached {len(cache['coarse'])} photos", flush=True)
    finally:
        checkpoint_preparation(path,cache,started); del model; torch.cuda.empty_cache()


class GarmentDetector:
    def __init__(self):
        os.environ.setdefault('USE_TF','0')
        os.environ.setdefault('USE_FLAX','0')
        from transformers import AutoProcessor, AutoModelForZeroShotObjectDetection
        self.processor = AutoProcessor.from_pretrained(DETECTOR, revision=DETECTOR_REVISION,
                                                       size={'shortest_edge':480, 'longest_edge':800})
        self.model = AutoModelForZeroShotObjectDetection.from_pretrained(
            DETECTOR, revision=DETECTOR_REVISION, use_safetensors=True, disable_custom_kernels=True).cuda().eval()

    def __call__(self, image, probabilities):
        import torch
        kinds = sorted(probabilities, key=lambda k: (-probabilities[k], k))[:2]
        text = ' . '.join(QUERIES[k] for k in kinds) + ' .'
        inputs = self.processor(images=image, text=text, return_tensors='pt').to('cuda')
        with torch.inference_mode():outputs = self.model(**inputs)
        result = self.processor.post_process_grounded_object_detection(
            outputs, inputs.input_ids, threshold=.25, text_threshold=.2,
            target_sizes=[(image.height,image.width)])[0]
        labels = result.get('text_labels', result.get('labels', []))
        return [dict(box=box, score=score, label=label) for box,score,label in
                zip(result['boxes'].cpu().tolist(),result['scores'].cpu().tolist(),labels)]


def prepare_boxes(args, records, source_run, cache):
    import torch
    from .experiment_data import balanced_order
    from .experiment_models import gpu_profile
    selected = [r for split in args.splits for r in records[split]]
    if args.limit:
        by = {r['photo_id']:r for r in selected}
        selected = [by[p] for p in balanced_order(selected,args.seed)[:args.limit]]
    path = args.output/'boxes.json'
    started = time.perf_counter()
    for session in cache['sessions']:
        if session.get('status') == 'running':session['status'] = 'interrupted_time_is_lower_bound'
    session = dict(splits=args.splits,selected=len(selected),new_boxes=0,seconds=0.,status='running',
                   python=sys.version,hardware=gpu_profile(args.micro_batch))
    cache['sessions'].append(session); atomic_json(path,cache)
    detector = None
    complete = False
    try:
        source_probabilities(selected,source_run/'best.pt',cache,path,gpu_profile(args.micro_batch)['micro_batch'],started)
        missing = [r for r in selected if r['photo_id'] not in cache['entries']]
        print(f'Routing needs {len(missing)} new detections; {len(selected)-len(missing)} cached.',flush=True)
        detector = GarmentDetector() if missing else None
        for i,r in enumerate(missing,1):
            coarse = cache['coarse'][r['photo_id']]
            if coarse['image_sha256'] != r['sha256']:raise ValueError('Stale coarse prediction.')
            probabilities = coarse['probabilities']
            tick = time.perf_counter()
            with Image.open(r['image_path']) as source:
                image = ImageOps.exif_transpose(source).convert('RGB')
                detections = detector(image,probabilities) if max(probabilities.values()) >= .35 else []
                entry = select_box(detections,probabilities,image.size,args.padding,args.margin)
            entry.update(image_sha256=r['sha256'], detections=detections,
                         seconds=time.perf_counter()-tick)
            cache['entries'][r['photo_id']] = entry
            session['new_boxes'] += 1
            if i % 50 == 0:
                checkpoint_preparation(path,cache,started)
                print(f'Garment routing {i}/{len(missing)}; elapsed={time.perf_counter()-started:.1f}s',flush=True)
        complete = True
    finally:
        session['status'] = 'complete' if complete else 'interrupted'
        checkpoint_preparation(path,cache,started); del detector; torch.cuda.empty_cache()
    summary_rows = []
    for r in selected:
        entry = cache['entries'][r['photo_id']]
        summary_rows.append(dict(photo_id=r['photo_id'],status=entry['status'],reason=entry['reason'],
                                 presentation=r['presentation'],source=r['source'],box=json.dumps(entry['box'])))
    write_csv(args.output/('routing_'+'_'.join(args.splits)+'.csv'),list(summary_rows[0]),summary_rows)
    print(f"Prepared {len(selected)} photos; cropped={sum(r['status']=='cropped' for r in summary_rows)}; none discarded.",flush=True)


def cropped_records(args, records, cache, splits, timings=None):
    result = {}
    for split in splits:
        started = time.perf_counter()
        result[split] = []
        for i,r in enumerate(records[split],1):
            if r['photo_id'] not in cache['entries']:
                raise ValueError(f'{split}: missing crop for {r["photo_id"]}; run prepare for this split.')
            result[split].append(materialize_crop(r,cache['entries'][r['photo_id']],args.crop_cache))
            if i % 1000 == 0:print(f'{split}: prepared local crops {i}/{len(records[split])}',flush=True)
        if timings is not None:timings[split] = time.perf_counter()-started
    return result


def log_materialization(run,phase,timings):
    path = run/'materialization_sessions.json'
    sessions = json.loads(path.read_text()) if path.exists() else []
    sessions.append(dict(phase=phase,seconds_by_split=timings))
    atomic_json(path,sessions)


def train(args, records, source_config, cache):
    from .experiment_models import train_neural
    timings = {}
    cropped = cropped_records(args,records,cache,['train','validation'],timings)
    cropped['test'] = []
    run = args.output/f'finetune_seed{args.seed}_{args.tag}'
    run.mkdir(parents=True,exist_ok=True)
    config = dict(source_config, epochs=args.epochs, patience=args.patience, micro_batch=args.micro_batch,
                  head_lr=args.head_lr, encoder_lr=args.encoder_lr, weight_decay=args.weight_decay,
                  dataset_sha256=dataset_signature(cropped), pipeline=cache['protocol'], method='finetune')
    import sys
    config['python'] = sys.version
    config['packages'] = {name: importlib.metadata.version(name) for name in source_config['packages']}
    prepare_run_config(run,config)
    log_materialization(run,'train',timings)
    atomic_json(run/'photo_ids.json',{s:[r['photo_id'] for r in records[s]] for s in records})
    print(f"Pipeline train={len(cropped['train'])}, validation={len(cropped['validation'])}; ImageNet initialization.",flush=True)
    train_neural(cropped,args.root,args.output,run,config)


def evaluate(args, records, source_run, cache):
    import torch
    from .experiment_models import AttributeModel, gpu_profile, predict_neural
    from .experiment_metrics import score
    from .experiment_analysis import analyze
    run = args.output/f'finetune_seed{args.seed}_{args.tag}'
    require_completed(run)
    config = json.loads((run/'run.json').read_text())
    split = args.eval_split
    needed = ['train','validation'] + (['test'] if split == 'test' else [])
    timings = {}
    cropped = cropped_records(args,records,cache,needed,timings)
    if config['pipeline'] != cache['protocol'] or config['dataset_sha256'] != dataset_signature(cropped):
        raise ValueError('Pipeline data/code/settings changed since training.')
    log_materialization(run,'evaluate_'+split,timings)
    original_ids = json.loads((run/'photo_ids.json').read_text())
    if original_ids[split] != [r['photo_id'] for r in records[split]]:raise ValueError('Evaluation membership changed.')
    profile = gpu_profile(args.micro_batch)
    model = AttributeModel(encoder=True,pretrained=False).cuda()
    model.load_state_dict(torch.load(run/'best.pt',map_location='cpu',weights_only=False)['model'])
    started = time.perf_counter()
    torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize()
    predictions = predict_neural(model,cropped[split],args.root,torch.device('cuda'),profile['micro_batch'])
    torch.cuda.synchronize(); seconds = time.perf_counter()-started
    rows = [dict(photo_id=r['photo_id'],prediction=p) for r,p in zip(records[split],predictions)]
    atomic_json(run/f'{split}_predictions.json',rows)
    metrics = score(records[split],predictions)
    metrics.update(attribute_inference_seconds=seconds,peak_vram_gib=torch.cuda.max_memory_allocated()/2**30,
                   crop_materialization_seconds=timings[split],
                   detector_seconds=sum(cache['entries'][r['photo_id']]['seconds'] for r in records[split]),
                   coarse_batch_average_compute_seconds=sum(cache['coarse'][r['photo_id']]['batch_average_compute_seconds'] for r in records[split]),
                   timing_note='Routing timings exclude model loading; coarse timings exclude image decoding. Preparation sessions contain wall time.',
                   target_sha256=digest([r['targets'] for r in records[split]]))
    atomic_json(run/f'{split}_metrics.json',metrics)
    del model; torch.cuda.empty_cache()
    model = AttributeModel(encoder=True,pretrained=False).cuda()
    model.load_state_dict(torch.load(source_run/'best.pt',map_location='cpu',weights_only=False)['model'])
    torch.cuda.synchronize(); tick = time.perf_counter()
    values = predict_neural(model,records[split],args.root,torch.device('cuda'),profile['micro_batch'])
    torch.cuda.synchronize(); metrics['baseline_inference_seconds'] = time.perf_counter()-tick
    atomic_json(run/f'{split}_metrics.json',metrics)
    baseline = [dict(photo_id=r['photo_id'],prediction=p) for r,p in zip(records[split],values)]
    atomic_json(run/f'baseline_{split}_predictions.json',baseline)
    del model; torch.cuda.empty_cache()
    compared = {'full_image_8k':{r['photo_id']:r['prediction'] for r in baseline},
                'pipeline_crop_8k':{r['photo_id']:r['prediction'] for r in rows}}
    analysis = run/('analysis_'+split)
    analyze(records[split],compared,analysis)
    for status in ('cropped','fallback'):
        subset = [r for r in records[split] if cache['entries'][r['photo_id']]['status']==status]
        if subset:
            ids = {r['photo_id'] for r in subset}
            analyze(subset,{m:{p:v for p,v in preds.items() if p in ids} for m,preds in compared.items()},
                    analysis/status)
    print(json.dumps({'photos':len(rows),'macro_f1':metrics['selection_macro_f1'],
                      'split':split,'attribute_inference_seconds':seconds,'output':str(analysis)},indent=2),flush=True)


def require_completed(run):
    if not (Path(run)/'training_summary.json').exists() or not (Path(run)/'best.pt').exists():
        raise ValueError('Complete pipeline training before evaluation or final test preparation.')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['prepare','train','evaluate'])
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--source-output',type=Path,required=True)
    parser.add_argument('--source-tag',default='8k_reviewed_v1')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--crop-cache',type=Path,default=ROOT/'.cache/pipeline_crops')
    parser.add_argument('--tag',default='crop_v1')
    parser.add_argument('--seed',type=int,default=423)
    parser.add_argument('--micro-batch',type=int)
    parser.add_argument('--epochs',type=int,default=25)
    parser.add_argument('--patience',type=int,default=5)
    parser.add_argument('--head-lr',type=float,default=1e-3)
    parser.add_argument('--encoder-lr',type=float,default=1e-5)
    parser.add_argument('--weight-decay',type=float,default=1e-4)
    parser.add_argument('--padding',type=float,default=.08)
    parser.add_argument('--margin',type=float,default=.15)
    parser.add_argument('--splits',nargs='+',choices=['train','validation','test'],default=['train','validation'])
    parser.add_argument('--limit',type=int)
    parser.add_argument('--eval-split',choices=['validation','test'],default='validation')
    args = parser.parse_args(argv)
    for name in ('root','source_output','output','crop_cache'):setattr(args,name,getattr(args,name).resolve())
    if not re.fullmatch(r'[A-Za-z0-9_-]+',args.tag) or not re.fullmatch(r'[A-Za-z0-9_-]+',args.source_tag):parser.error('Invalid tag.')
    if args.output == args.source_output or args.source_output in args.output.parents or args.output in args.source_output.parents:
        parser.error('Pipeline output must be separate from the original 8K output.')
    if not 1 <= args.epochs <= 100 or args.patience < 1:parser.error('Invalid epoch/patience.')
    if args.micro_batch is not None and args.micro_batch not in (1,2,4,8,16,32):parser.error('Invalid micro-batch.')
    if args.limit is not None and (args.limit < 1 or args.command != 'prepare'):parser.error('--limit is only for prepare previews.')
    if not (0 <= args.padding <= .3 and 0 <= args.margin <= 1):parser.error('Invalid crop parameters.')
    for name in ('head_lr','encoder_lr','weight_decay'):
        v = getattr(args,name)
        if not math.isfinite(v) or v < 0 or (name != 'weight_decay' and v == 0):parser.error('Invalid optimizer settings.')
    import torch
    if not torch.cuda.is_available():raise RuntimeError('Select a Colab GPU runtime (T4/L4/A100).')
    if args.command == 'evaluate' or (args.command == 'prepare' and 'test' in args.splits):
        require_completed(args.output/f'finetune_seed{args.seed}_{args.tag}')
    records,source_run,source_config = load_source(args)
    args.output.mkdir(parents=True,exist_ok=True)
    cache = open_cache(args.output/'boxes.json',protocol(args,records,source_run,source_config))
    if args.command == 'prepare':prepare_boxes(args,records,source_run,cache)
    elif args.command == 'train':train(args,records,source_config,cache)
    else:evaluate(args,records,source_run,cache)


if __name__ == '__main__':main()
