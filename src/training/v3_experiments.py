"""Run the local V3 hypothesis series and publish small validation reports."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime,timezone
from pathlib import Path
from types import SimpleNamespace

RUNS=[('A_crop_lr1e5','v2',1e-5),('B_crop_lr3e5','v2',3e-5),
      ('C_upper_only_lr3e5','upper_only',3e-5),('D_full_image_lr3e5','full_image',3e-5)]


def load(path):return json.loads(Path(path).read_text(encoding='utf-8'))


def save(path,value):
    from .pipeline import atomic_json
    atomic_json(path,value)


def stream_child(command,cwd,env,stream,on_start):
    process=subprocess.Popen(command,cwd=cwd,env=env,stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,text=True,encoding='utf-8',bufsize=1)
    try:
        on_start(process.pid)
        for line in process.stdout:stream.write(line);stream.flush();print(line,end='',flush=True)
        return process.wait()
    except BaseException:
        if process.poll() is None:
            process.terminate()
            try:process.wait(timeout=10)
            except subprocess.TimeoutExpired:process.kill();process.wait()
        raise


def raw_probabilities(args,run,records):
    import torch
    from torch.utils.data import DataLoader
    from .experiment_models import AttributeModel,ImageDataset,decode
    from .pipeline_resume import stable_input
    from .experiment_data import MULTILABEL
    cache=load(run.parent/'boxes.json');config=load(run/'run.json')
    if config['pipeline']!=cache['protocol']:raise ValueError('Calibration crop protocol changed.')
    inputs=[];evidence=[]
    for r in records:
        image,proof=stable_input(r,cache['entries'][r['photo_id']],args.output/'local_crops')
        inputs.append(image);evidence.append(proof)
    if evidence!=load(run/'input_manifest.json')['validation']:raise ValueError('Calibration RGB inputs changed.')
    saved={r['photo_id']:r['prediction'] for r in load(run/'validation_predictions.json')}
    model=AttributeModel(encoder=True,pretrained=False).cuda().eval()
    model.load_state_dict(torch.load(run/'best.pt',map_location='cpu',weights_only=False)['model'])
    result={}
    with torch.inference_mode():
        for x,indices in DataLoader(ImageDataset(inputs,args.workspace/'data_snapshot'),
                                    batch_size=args.micro_batch,num_workers=0):
            output=model(x.cuda());decoded=decode(output)
            for index,pred in zip(indices.tolist(),decoded):
                photo=records[index]['photo_id']
                if any(pred[f]!=saved[photo][f] for f in ('categorical','multilabel','applicability','present')):
                    raise ValueError('Raw probability pass differs from saved discrete predictions.')
            for i,index in enumerate(indices.tolist()):
                result[records[index]['photo_id']]={f:output[f][i].sigmoid().cpu().tolist() for f in MULTILABEL}
    del model;torch.cuda.empty_cache()
    save(run/'validation_multilabel_probabilities.json',result)
    return saved,result


def summarize(args,completed):
    import pandas as pd
    from .experiment_analysis import analyze
    from .experiment_data import digest
    from .experiment_metrics import score
    from .pipeline import load_source
    from .pipeline_resume import verified_checkpoints
    from .thresholds_v3 import crossfit
    records,_,_=load_source(SimpleNamespace(root=args.workspace/'data_snapshot',
        source_output=args.workspace/'source',source_tag='8k_reviewed_v1',seed=423))
    refs=records['validation'];target=digest([r['targets'] for r in refs]);predictions={};metadata={}
    for name,run in completed.items():
        state=verified_checkpoints(run)
        metrics=load(run/'validation_metrics.json')
        if metrics['target_sha256']!=target:raise ValueError('Validation reference changed.')
        rows=load(run/'validation_predictions.json')
        if len(rows)!=len({r['photo_id'] for r in rows}):raise ValueError('Duplicate prediction IDs.')
        predictions[name]={r['photo_id']:r['prediction'] for r in rows}
        metadata[name]=dict(config=load(run/'run.json'),summary=load(run/'training_summary.json'),
            best_epoch=next(h['epoch'] for h in state['history'] if abs(h['validation_macro_f1']-state['best'])<1e-12))
    legacy=args.workspace/'experiment_rtx4050_mb4/finetune_seed423_verified_crop_v2_local'
    if (legacy/'validation_predictions.json').exists():
        if load(legacy/'validation_metrics.json')['target_sha256']!=target:raise ValueError('Legacy reference changed.')
        predictions['legacy_v2']={r['photo_id']:r['prediction'] for r in load(legacy/'validation_predictions.json')}
    analysis=args.output/'analysis_validation';analyze(refs,predictions,analysis)
    args.report_dir.mkdir(parents=True,exist_ok=True)
    for filename in ('summary.csv','features.csv'):shutil.copyfile(analysis/filename,args.report_dir/filename)
    summary=pd.read_csv(analysis/'summary.csv').set_index('method')
    best=max(completed,key=lambda name:float(summary.loc[name,'macro_f1']))
    original,probabilities=raw_probabilities(args,completed[best],refs)
    calibrated,audit=crossfit(refs,original,probabilities)
    calibration=args.output/'calibration';calibration.mkdir(exist_ok=True)
    save(calibration/'threshold_audit.json',audit)
    save(calibration/'validation_crossfit_predictions.json',[dict(photo_id=r['photo_id'],prediction=calibrated[r['photo_id']]) for r in refs])
    analyze(refs,{'default_0_5':original,'crossfit_thresholds':calibrated},calibration/'analysis')
    for filename in ('summary.csv','features.csv'):
        shutil.copyfile(calibration/'analysis'/filename,args.report_dir/('calibration_'+filename))
    default=score(refs,[original[r['photo_id']] for r in refs],False)
    adjusted=score(refs,[calibrated[r['photo_id']] for r in refs],False)
    findings=dict(selected_run=best,runs=metadata,calibration=dict(
        default_macro_f1=default['selection_macro_f1'],crossfit_macro_f1=adjusted['selection_macro_f1'],
        limitation=audit['limitation']))
    save(args.output/'results.json',findings)
    lines=['# V3 results and response to the earlier analysis','',
        'These are single-seed development results on the same 300 validation photos. No test evaluation or paid API request was made.','',
        '## Response to the analysis','',
        '- The masked micro-batch normalization and cold/warm frozen-cache RNG findings were reproduced. V3 fixes shared effective-batch denominators and isolates cache RNG use without changing the protected legacy modules.',
        '- A higher encoder learning rate and missing lower-body context were treated as plausible hypotheses and tested separately. Neither was assumed to be the established dominant cause.',
        '- Multilabel threshold calibration was tested with saved sigmoid probabilities and five cross-fitted validation folds. Categorical fabric appearance is not governed by the 0.5 multilabel threshold.',
        '- The earlier dataset-wide majority rates are not directly comparable with validation accuracy. A predictive constant baseline must be fitted on training records, with applicability handled explicitly.',
        '- High micro-F1 does not prove the model predicts only the majority: the earlier v2 fabric recalls included knitted 0.652 (46 examples) and denim 0.875 (8 examples). Sparse classes still need separate attention.',
        '- Visual error mechanisms, such as losing ankle context or including background colors, remain hypotheses unless confirmed by paired images. Comparing separately trained models is not a crop-only causal test.',
        '- Threshold calibration requires probabilities, not saved binary labels. Shared-window loss checks isolate normalization; dropout and finite precision can still produce different training trajectories across micro-batch sizes.','',
        '## Experiment design','',
        'Same source data d700aea20, seed 423, ImageNet initialization, RTX 4050, BF16, micro-batch '+str(args.micro_batch)+', effective batch 32, head LR 1e-3, decay 1e-4, epochs '+str(args.epochs)+', patience '+str(args.patience)+'. Frozen v2 boxes were reused with parent digest/protocol checks. A/B share identical crops; C changes only the predicted-lower-family input policy relative to B; D is the full-image control.','',
        '| Run | Policy | Encoder LR | Macro-F1 | Type accuracy | RGB MAE ↓ | Epochs | Best epoch | Training min |',
        '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for name,policy,lr in RUNS:
        row=summary.loc[name];item=metadata[name];s=item['summary']
        lines.append(f'| {name} | {policy} | {lr:g} | {row.macro_f1:.6f} | {row.garment_accuracy:.4f} | {row.color_mae_rgb:.3f} | {s["epochs_completed"]} | {item["best_epoch"]} | {s["total_seconds_including_feature_extraction"]/60:.1f} |')
    delta=lambda x,y:float(summary.loc[x,'macro_f1']-summary.loc[y,'macro_f1'])
    lines+=['','## Measured hypothesis outcomes','',
        f'- Higher LR, B minus A: {delta(RUNS[1][0],RUNS[0][0]):+.6f} macro-F1.',
        f'- Lower-body full context, C minus B: {delta(RUNS[2][0],RUNS[1][0]):+.6f} macro-F1.',
        f'- Full image versus v2 crops, D minus B: {delta(RUNS[3][0],RUNS[1][0]):+.6f} macro-F1.']
    if 'legacy_v2' in summary.index:lines.append(f'- Corrected loss, A minus completed legacy v2: {delta(RUNS[0][0],"legacy_v2"):+.6f} macro-F1; see the changed objective and prior runtime evidence.')
    lines+=['',f'Selected uncalibrated run: **{best}**. Default threshold macro-F1: {default["selection_macro_f1"]:.6f}; cross-fitted thresholds: {adjusted["selection_macro_f1"]:.6f}.',
        '',audit['limitation'],'',
        'Feature-level changes and RGB/exact-match trade-offs are retained in features.csv. A higher aggregate score does not imply all attributes improved. No arbitrary target such as F1 ≥0.685 was treated as a guaranteed result.',
        '', 'The new frozen HP reruns and a second training seed were not part of this four-run series. Existing checkpoints, labels, test identities and demo files were preserved. Full logs, checkpoints, input manifests and raw calibration probabilities remain in the local output directory.']
    (args.report_dir/'review_and_results.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(summary[['macro_f1','garment_accuracy','color_mae_rgb']].to_string(),flush=True)
    print('Selected run:',best,'crossfit F1:',adjusted['selection_macro_f1'],flush=True)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--report-dir',type=Path,required=True)
    parser.add_argument('--micro-batch',type=int,default=4)
    parser.add_argument('--epochs',type=int,default=25)
    parser.add_argument('--patience',type=int,default=5)
    args=parser.parse_args(argv)
    for name in ('workspace','output','report_dir'):setattr(args,name,getattr(args,name).resolve())
    if args.micro_batch not in (1,2,4,8,16,32) or not 1<=args.epochs<=100 or args.patience<1:parser.error('Invalid training settings.')
    if args.workspace==args.output or args.workspace in args.output.parents or args.output in args.workspace.parents:
        parser.error('The V3 output must be separate from the preserved V2 workspace.')
    repo=Path(__file__).resolve().parents[2];args.output.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,HF_HOME=str(repo/'.cache/hf_pipeline'),HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',
        TOKENIZERS_PARALLELISM='false',TORCH_HOME=str(repo/'.cache/torch'),CUBLAS_WORKSPACE_CONFIG=':4096:8',
        OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',PYTHONUTF8='1',PYTHONIOENCODING='utf-8')
    os.environ.update({k:v for k,v in env.items() if k in ('CUBLAS_WORKSPACE_CONFIG','OMP_NUM_THREADS','MKL_NUM_THREADS','TORCH_HOME')})
    status=dict(pid=os.getpid(),status='running',started_utc=datetime.now(timezone.utc).isoformat(),stages=[])
    completed={}
    lock=args.output/'.queue.lock'
    descriptor=os.open(lock,os.O_WRONLY|os.O_CREAT|os.O_EXCL)
    with os.fdopen(descriptor,'w') as stream:stream.write(str(os.getpid()))
    try:
        for name,policy,lr in RUNS:
            output=args.output/('crops' if policy=='v2' else policy)
            common=['--root',str(args.workspace/'data_snapshot'),'--source-output',str(args.workspace/'source'),
                '--boxes-from',str(args.workspace/'experiment_rtx4050_mb4/boxes.json'),
                '--output',str(output),'--crop-cache',str(args.output/'local_crops'),'--crop-policy',policy,
                '--tag','v3_'+name,'--micro-batch',str(args.micro_batch),'--epochs',str(args.epochs),
                '--patience',str(args.patience),'--encoder-lr',str(lr)]
            for command,extra in [('train',[]),('evaluate',['--eval-split','validation'])]:
                status.update(current_run=name,current_stage=command);save(args.output/'status.json',status)
                started=time.perf_counter();print('STAGE',name,command,flush=True)
                log=args.output/'logs'/(name+'_'+command+'.log');log.parent.mkdir(exist_ok=True)
                with log.open('a',encoding='utf-8') as stream:
                    def record_child(pid):
                        status['child_pid']=pid;save(args.output/'status.json',status)
                    command_args=[sys.executable,'-u','-m','src.training.pipeline_v3',command]+common+extra
                    code=stream_child(command_args,repo,env,stream,record_child)
                status['stages'].append(dict(run=name,command=command,seconds=time.perf_counter()-started,exit_code=code))
                save(args.output/'status.json',status)
                if code:raise subprocess.CalledProcessError(code,command_args)
            completed[name]=output/f'finetune_seed423_v3_{name}'
        status.update(current_stage='comparison_and_calibration');save(args.output/'status.json',status)
        summarize(args,completed)
        status.update(status='complete',finished_utc=datetime.now(timezone.utc).isoformat());save(args.output/'status.json',status)
        print('V3 series, calibration and report complete.',flush=True)
    except BaseException:
        status.update(status='failed');save(args.output/'status.json',status);raise
    finally:lock.unlink()


if __name__=='__main__':main()
