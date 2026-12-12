"""Controlled V3 training on immutable derivatives of the completed V2 boxes."""
from __future__ import annotations

import argparse
import contextlib
import copy
import importlib.metadata
import json
import sys
from pathlib import Path

from PIL import Image,ImageOps

from . import pipeline as legacy
from . import pipeline_resume as resume
from . import pipeline_v2 as v2
from . import training_v3
from .experiment_data import digest


def training_signature():
    return digest({name:Path(__file__).with_name(name).read_text(encoding='utf-8')
                   for name in ('pipeline_v3.py','training_v3.py')})


def derive_cache(parent,protocol,policy,records):
    if policy not in ('v2','upper_only','full_image'):raise ValueError('Unknown input policy.')
    cache=copy.deepcopy(parent);cache['protocol']=protocol
    for photo,entry in cache['entries'].items():
        if photo not in records or entry['image_sha256']!=records[photo]['sha256']:
            raise ValueError('Source crop image mismatch: '+photo)
        family=(entry.get('target_evidence') or {}).get('family')
        replace=policy=='full_image' or (policy=='upper_only' and family=='lower' and entry['status']=='cropped')
        if replace:
            with Image.open(records[photo]['image_path']) as source:
                image=ImageOps.exif_transpose(source)
                box=[0,0,image.width,image.height]
            entry.update(v2_original_box=entry['box'],v2_original_status=entry['status'],
                v2_original_reason=entry['reason'],box=box,raw_box=None,status='fallback',
                reason='policy_'+policy)
    return cache


@contextlib.contextmanager
def controls(options):
    names=('load_source','protocol','open_cache','train','require_completed')
    original={name:getattr(legacy,name) for name in names};state={}
    def source(args):
        source_args=copy.copy(args);source_args.seed=options.source_seed
        records,run,config=original['load_source'](source_args)
        if config['seed']!=options.source_seed:raise ValueError('Source router seed does not match its configuration.')
        state['records']={r['photo_id']:r for members in records.values() for r in members}
        state['required']={r['photo_id'] for s in ('train','validation') for r in records[s]}
        return records,run,config
    def protocol(args,records,run,config):
        base=original['protocol'](args,records,run,config);state['parent_protocol']=copy.deepcopy(base)
        return dict(base,version=3,v3_policy=options.crop_policy,
            v3_policy_sha256=legacy.file_sha(__file__),parent_boxes_sha256=legacy.file_sha(options.boxes_from))
    def open_cache(path,protocol):
        if Path(path).resolve()==options.boxes_from.resolve():raise ValueError('V2 source cache must remain unchanged.')
        if Path(path).exists():
            existing=original['open_cache'](path,protocol)
            if not state['required'].issubset(existing['entries']):raise ValueError('V3 input cache is incomplete.')
            return existing
        parent=json.loads(options.boxes_from.read_text(encoding='utf-8'))
        if parent['protocol']!=state['parent_protocol']:
            raise ValueError('Parent V2 boxes do not match the current source data/model/routing protocol.')
        if not state['required'].issubset(parent['entries']):raise ValueError('Complete V2 train/validation boxes are required.')
        cache=derive_cache(parent,protocol,options.crop_policy,state['records'])
        legacy.atomic_json(path,cache)
        return cache
    def train(args,records,source_config,cache):
        timings={};cropped=legacy.cropped_records(args,records,cache,['train','validation'],timings)
        cropped['test']=[]
        run=args.output/f'finetune_seed{args.seed}_{args.tag}';run.mkdir(parents=True,exist_ok=True)
        config=dict(source_config,seed=args.seed,training_seed=args.seed,source_seed=options.source_seed,
            epochs=args.epochs,patience=args.patience,micro_batch=args.micro_batch,
            head_lr=args.head_lr,encoder_lr=args.encoder_lr,weight_decay=args.weight_decay,
            dataset_sha256=legacy.dataset_signature(cropped),pipeline=cache['protocol'],method='finetune',
            training_v3_sha256=training_signature(),training_objective='effective-batch-masked-means-v1',
            effective_batch=32,python=sys.version)
        config['packages']={name:importlib.metadata.version(name) for name in source_config['packages']}
        legacy.prepare_run_config(run,config)
        legacy.log_materialization(run,'train',timings)
        legacy.atomic_json(run/'photo_ids.json',{s:[r['photo_id'] for r in records[s]] for s in records})
        print(f'V3: train={len(cropped["train"])}, validation={len(cropped["validation"])}, policy={options.crop_policy}',flush=True)
        training_v3.train_neural(cropped,args.root,args.output,run,config)
    def completed(run):
        original['require_completed'](run)
        config=json.loads((run/'run.json').read_text())
        if config.get('training_v3_sha256')!=training_signature():raise ValueError('V3 training implementation changed.')
    legacy.load_source=source;legacy.protocol=protocol;legacy.open_cache=open_cache;legacy.train=train
    legacy.require_completed=completed
    try:yield
    finally:
        for name,value in original.items():setattr(legacy,name,value)


def main(argv=None):
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('--boxes-from',type=Path,required=True)
    parser.add_argument('--crop-policy',choices=['v2','upper_only','full_image'],default='v2')
    parser.add_argument('--source-seed',type=int,default=423)
    parser.add_argument('--training-seed',type=int)
    options,rest=parser.parse_known_args(sys.argv[1:] if argv is None else argv)
    if options.training_seed is not None:
        if any(v.split('=')[0]=='--seed' for v in rest):raise ValueError('Use either --seed or --training-seed, not both.')
        rest+=['--seed',str(options.training_seed)]
    if not rest or rest[0] not in ('train','evaluate'):
        raise ValueError('V3 only trains/evaluates completed V2 inputs; preparation cannot regenerate boxes.')
    if not options.boxes_from.is_file():raise ValueError('Completed V2 boxes.json is required.')
    if any(v.split('=')[0] in ('--resume-from-tag','--recover-legacy-inputs') for v in rest):
        raise ValueError('V3 uses fresh training runs, not legacy checkpoint continuation.')
    if '--padding' not in rest and not any(v.startswith('--padding=') for v in rest):rest+=['--padding',str(v2.PADDING)]
    with v2.routing_v2(),controls(options):resume.main(rest)


if __name__=='__main__':main()
