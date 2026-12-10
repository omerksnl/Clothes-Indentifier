"""Pixel-stable pipeline inputs and explicitly audited checkpoint continuation."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageOps

from . import pipeline as legacy
from .experiment import config_differences, dataset_signature, prepare_run_config
from .experiment_data import digest

LEGACY_IMPLEMENTATION = 'b2a4d459b1ae3a12518530ee5dcf39088a9a6646760c6687335df39c0967edf9'


def pixel_sha(image):
    return hashlib.sha256(f'RGB:{image.width}:{image.height}:'.encode()+image.tobytes()).hexdigest()


def stable_input(record, entry, cache_dir, materialize=legacy.materialize_crop):
    with Image.open(record['image_path']) as source:
        expected = ImageOps.exif_transpose(source).convert('RGB')
        box=entry.get('box',[])
        if (entry.get('status') not in ('cropped','fallback') or len(box)!=4 or any(type(x) is not int for x in box)
                or not (0<=box[0]<box[2]<=expected.width and 0<=box[1]<box[3]<=expected.height)):
            raise ValueError('Invalid frozen crop bounds/status: '+record['photo_id'])
        if entry['status']=='fallback' and box!=[0,0,expected.width,expected.height]:
            raise ValueError('Fallback must preserve the entire original image.')
        if entry['status']=='cropped':expected=expected.crop(box)
        expected_sha=pixel_sha(expected)
    result = materialize(record,entry,cache_dir)
    with Image.open(result['image_path']) as source:
        actual = ImageOps.exif_transpose(source).convert('RGB')
        pixels = pixel_sha(actual); size = list(actual.size)
    if pixels != expected_sha:
        raise ValueError('Local crop pixels do not match the original image and frozen box: '+record['photo_id'])
    evidence = dict(photo_id=record['photo_id'],source_sha256=record['sha256'],
                    box=entry['box'],status=entry['status'],size=size,rgb_sha256=pixels,
                    targets_sha256=digest(record['targets']),verified=record['verified'],
                    team_reviewed=record['team_reviewed'])
    return dict(result,sha256=pixels),evidence


def reused_boxes(cache, count):
    sessions = cache.get('sessions',[])
    first = next((i for i,s in enumerate(sessions) if s.get('status') == 'complete'
                  and set(s.get('splits',[])) == {'train','validation'} and s.get('selected') == count),None)
    return first is not None and all(not s.get('new_boxes',0) for s in sessions[first+1:]
                                    if set(s.get('splits',[])) & {'train','validation'})


def load(path):return json.loads(Path(path).read_text())


def verified_checkpoints(run):
    import torch
    state=torch.load(run/'last.pt',map_location='cpu',weights_only=False)
    best=torch.load(run/'best.pt',map_location='cpu',weights_only=False)
    history=load(run/'history.json')
    if state['history']!=history or [r['epoch'] for r in history]!=list(range(1,state['epoch']+2)):
        raise ValueError('Checkpoint/history transaction is incomplete; existing files are preserved.')
    if (not 0<=best['epoch']<=state['epoch'] or abs(best['validation']['selection_macro_f1']-state['best'])>1e-6
            or abs(history[best['epoch']]['validation_macro_f1']-state['best'])>1e-6):
        raise ValueError('Best and last checkpoints disagree; existing files are preserved.')
    return state


def seed_continuation(parent, staging, config, manifest, cache):
    previous = load(parent/'run.json')
    if set(config_differences(previous,config))-{'dataset_sha256'}:
        raise ValueError('Parent data/code/settings differ beyond the legacy encoded-image signature.')
    if previous['pipeline'] != cache['protocol'] or cache['protocol']['code_sha256'] != LEGACY_IMPLEMENTATION:
        raise ValueError('Parent does not match the verified legacy routing protocol.')
    if not reused_boxes(cache,sum(len(v) for v in manifest.values())):
        raise ValueError('Frozen train/validation boxes were regenerated or their history is incomplete.')
    ids = load(parent/'photo_ids.json')
    if any(ids[s] != [r['photo_id'] for r in manifest[s]] for s in manifest):
        raise ValueError('Parent input membership/order changed.')
    state = verified_checkpoints(parent)
    evidence = dict(parent=str(parent),parent_config_sha256=legacy.file_sha(parent/'run.json'),
                    parent_last_sha256=legacy.file_sha(parent/'last.pt'),parent_best_sha256=legacy.file_sha(parent/'best.pt'),
                    parent_dataset_sha256=previous['dataset_sha256'],current_dataset_sha256=config['dataset_sha256'],
                    next_epoch=state['epoch']+2,created_utc=datetime.now(timezone.utc).isoformat(),
                    verification='Current RGB pixels match original images and reused boxes. Legacy per-image pixels were not saved; exact historical pixel equality is unverified.',
                    wrapper_sha256=legacy.file_sha(__file__))
    staging.mkdir(parents=True,exist_ok=True)
    marker=staging/'staging_owner.json'
    owner={k:evidence[k] for k in ('parent','parent_config_sha256','parent_last_sha256','parent_best_sha256')}
    if marker.exists() and load(marker)!=owner:raise ValueError('Continuation staging belongs to different parent state.')
    if not marker.exists() and any(staging.iterdir()):raise ValueError('Unknown staging files are preserved.')
    legacy.atomic_json(marker,owner)
    for name in ('last.pt','best.pt','history.json','hardware.json','photo_ids.json'):
        shutil.copy2(parent/name,staging/name)
    if legacy.file_sha(staging/'last.pt') != evidence['parent_last_sha256'] or legacy.file_sha(staging/'best.pt') != evidence['parent_best_sha256']:
        raise ValueError('Checkpoint copy verification failed.')
    legacy.atomic_json(staging/'input_manifest.json',manifest)
    legacy.atomic_json(staging/'continuation.json',evidence)
    legacy.atomic_json(staging/'run.json',dict(config,input_manifest_sha256=digest(manifest),
                                             input_schema='rgb-pixels-v1',resume_wrapper_sha256=evidence['wrapper_sha256']))
    print(f"Copied parent checkpoint; next epoch {evidence['next_epoch']}. Parent is preserved.",flush=True)


@contextlib.contextmanager
def hardware_policy(enabled):
    from . import experiment_models as models
    original = models.prepare_hardware
    def prepare(run, profile):
        if not enabled or not (run/'last.pt').exists():return original(run,profile)
        if not (run/'continuation.json').exists() and not (run/'input_manifest.json').exists():return original(run,profile)
        def admitted(p):
            gpu=p.get('gpu','').upper()
            return (('L4' in gpu and p.get('precision')=='bfloat16' and p.get('micro_batch')==16)
                    or ('T4' in gpu and p.get('precision')=='float16' and p.get('micro_batch')==8))
        saved=load(run/'hardware.json')
        history=load(run/'history.json') if (run/'history.json').exists() else []
        if not all(admitted(p) for p in [saved,profile]+history):
            raise ValueError('This continuation permits only audited L4/BF16/16 and T4/FP16/8 profiles.')
        if any(saved.get(k)!=profile.get(k) for k in ('gpu','precision','micro_batch')):
            path=run/'hardware_transitions.json'; events=load(path) if path.exists() else []
            events.append(dict(previous=saved,current=profile,after_epoch=history[-1]['epoch'] if history else 0,
                               effective_batch=32,note='Mixed-profile continuation; micro-batch loss normalization and precision can affect gradients.'))
            legacy.atomic_json(path,events)
            legacy.atomic_json(run/'hardware.json',profile)
            print('Audited hardware transition:',saved.get('gpu'),'->',profile.get('gpu'),flush=True)
    models.prepare_hardware=prepare
    try:yield
    finally:models.prepare_hardware=original


def main(argv=None):
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('--resume-from-tag')
    parser.add_argument('--allow-hardware-transition',action='store_true')
    parser.add_argument('--recover-legacy-inputs',action='store_true')
    controls,rest=parser.parse_known_args(sys.argv[1:] if argv is None else argv)
    if controls.resume_from_tag and not re.fullmatch(r'[A-Za-z0-9_-]+',controls.resume_from_tag):
        raise ValueError('Invalid parent tag.')
    if digest({'base':legacy.code_signature(),'pipeline':Path(legacy.__file__).read_text(encoding='utf-8')}) != LEGACY_IMPLEMENTATION:
        raise ValueError('Recovery requires the pinned, verified legacy routing implementation.')
    state={}; captured={}
    original_materialize=legacy.materialize_crop
    original_load=legacy.load_source
    original_prepare=legacy.prepare_run_config
    original_completed=legacy.require_completed
    def source(args):
        result=original_load(args);state.update(args=args,records=result[0]);return result
    def materialize(record,entry,cache_dir):
        result,evidence=stable_input(record,entry,cache_dir,original_materialize)
        captured[record['photo_id']]=evidence
        return result
    def manifest():
        return {s:[captured[r['photo_id']] for r in state['records'][s]] for s in ('train','validation')}
    def prepared(run,config):
        args=state['args'];current=manifest()
        if (run/'run.json').exists():
            saved=load(run/'run.json')
            if saved.get('input_schema')!='rgb-pixels-v1':
                raise ValueError('Legacy run is preserved. Use a distinct --tag with --resume-from-tag and --recover-legacy-inputs.')
            if controls.resume_from_tag:
                link=load(run/'continuation.json')
                expected=args.output/f'finetune_seed{args.seed}_{controls.resume_from_tag}'
                if Path(link['parent']).resolve()!=expected.resolve():raise ValueError('Continuation parent tag changed.')
            if load(run/'input_manifest.json') != current:raise ValueError('Frozen RGB input manifest changed.')
            if (run/'last.pt').exists():verified_checkpoints(run)
            config=dict(config,input_manifest_sha256=digest(current),input_schema='rgb-pixels-v1',
                        resume_wrapper_sha256=legacy.file_sha(__file__))
            prepare_run_config(run,config)
        elif controls.resume_from_tag:
            if not controls.recover_legacy_inputs:raise ValueError('Legacy recovery requires explicit --recover-legacy-inputs.')
            if controls.resume_from_tag==args.tag:raise ValueError('Continuation tag must differ from parent.')
            parent=args.output/f'finetune_seed{args.seed}_{controls.resume_from_tag}'
            if parent==run:raise ValueError('Parent must remain unchanged.')
            staging=run.with_name(run.name+'_initializing')
            seed_continuation(parent,staging,config,current,load(args.output/'boxes.json'))
            # legacy.train creates an empty run directory before this callback.
            if any(run.iterdir()):raise ValueError('Continuation destination is not empty.')
            run.rmdir();staging.replace(run)
        else:
            config=dict(config,input_manifest_sha256=digest(current),input_schema='rgb-pixels-v1',
                        resume_wrapper_sha256=legacy.file_sha(__file__))
            staging=run.with_name(run.name+'_initializing');staging.mkdir(exist_ok=True)
            marker=staging/'staging_owner.json';owner=dict(kind='fresh',config_sha256=digest(config))
            if marker.exists() and load(marker)!=owner:raise ValueError('Different initialization state is preserved.')
            if not marker.exists() and any(staging.iterdir()):raise ValueError('Unknown initialization files are preserved.')
            legacy.atomic_json(marker,owner)
            legacy.atomic_json(staging/'input_manifest.json',current);legacy.atomic_json(staging/'run.json',config)
            if any(run.iterdir()):raise ValueError('New run destination is not empty.')
            run.rmdir();staging.replace(run)
    def completed(run):
        original_completed(run)
        if load(run/'run.json').get('input_schema')!='rgb-pixels-v1':
            raise ValueError('Use the continuation run for pixel-stable evaluation.')
    legacy.load_source=source;legacy.materialize_crop=materialize
    legacy.prepare_run_config=prepared;legacy.require_completed=completed
    # Evaluation compares the dataset signature; additionally pin the rendered input manifest.
    original_signature=legacy.dataset_signature
    def signature(records):
        if state.get('args') and state['args'].command=='evaluate' and all(captured.get(r['photo_id']) for s in ('train','validation') for r in records[s]):
            run=state['args'].output/f"finetune_seed{state['args'].seed}_{state['args'].tag}"
            current=manifest();config=load(run/'run.json')
            if (load(run/'input_manifest.json') != current or config.get('input_manifest_sha256')!=digest(current)
                    or config.get('resume_wrapper_sha256')!=legacy.file_sha(__file__)):
                raise ValueError('Frozen RGB manifest or continuation implementation changed.')
        return original_signature(records)
    legacy.dataset_signature=signature
    try:
        with hardware_policy(controls.allow_hardware_transition):legacy.main(rest)
    finally:
        legacy.load_source=original_load;legacy.materialize_crop=original_materialize
        legacy.prepare_run_config=original_prepare;legacy.require_completed=original_completed
        legacy.dataset_signature=original_signature


if __name__=='__main__':main()
