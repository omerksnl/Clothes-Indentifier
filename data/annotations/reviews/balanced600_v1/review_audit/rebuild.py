import copy
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'src/annotation/schema.py').is_file())
sys.path.insert(0, str(ROOT))
from src.annotation.openai_batch import to_task, validate_prediction
from src.annotation.review import export_bundle, validate_coords, validate_value, write_csv, write_json
from src.annotation.schema import VOCAB, MULTI_FEATURES, REGIONS, LABEL_FIELDS, read_csv

BASE = ROOT / 'data/annotations/submissions/openai/balanced600_v1'
AUDIT = ROOT / 'data/annotations/reviews/balanced600_v1/review_audit'
OUT = ROOT / 'data/annotations/current/balanced600_v1'
NO_REGION = {'unknown','not_visible','not_applicable','none','absent','collarless','sleeveless'}
tasks = json.loads((BASE / 'task_snapshot.json').read_text(encoding='utf-8'))
raw = {x['photo_id']:x for x in json.loads((BASE / 'model_predictions.json').read_text(encoding='utf-8'))}
decisions = {x['photo_id']:x for x in json.loads((AUDIT / 'visual_corrections.json').read_text(encoding='utf-8'))}
excluded = {x['photo_id']:x for x in read_csv(AUDIT / 'excluded_photos.csv')}
hashes = json.loads((BASE / 'files_manifest.json').read_text(encoding='utf-8'))['files']
for name, info in hashes.items():
    assert hashlib.sha256((BASE / name).read_bytes()).hexdigest() == info['sha256'], name
assert len(tasks) == len(raw) == 600
assert set(decisions) | set(excluded) == set(raw)

changes, queue, converted, predictions, imports, index_rows = [], [], [], [], [], []
def flag(photo, feature, issue):
    queue.append({'photo_id':photo,'feature':feature,'issue':issue})

for task in tasks:
    photo = task['data']['photo_id']
    original = raw[photo]['prediction']
    index = {'photo_id':photo,'product_id':task['data']['product_id'],
             'source':task['data']['source'],'selection_type':task['data']['source_snapshot']['scraped_type'],
             'image_path':task['data']['source_snapshot']['image_path']}
    if photo in excluded:
        changes.append({'photo_id':photo,'product_id':index['product_id'],'feature':'photo',
                        'old_value':'included','new_value':'excluded','action':'excluded',
                        'reason':'ambiguous_target','evidence':excluded[photo]['evidence'],'reviewer':'ai_repair_v1'})
        index_rows.append({**index,'garment_type':original['garment_type'],'status':'excluded'})
        imports.append({'data':{**task['data'],'repair_status':'excluded','repair_reason':excluded[photo]['evidence']},'predictions':[]})
        continue
    p = copy.deepcopy(original)
    decision = decisions[photo]
    for feature in VOCAB:
        if feature in decision:
            p[feature] = decision[feature]
    for feature in decision.get('not_visible',[]):
        p[feature] = ['not_visible'] if feature in MULTI_FEATURES else 'not_visible'
    if 'color_points' in decision:
        p['color_points'] = decision['color_points']
    lower = p['garment_type'] in {'trousers','sweatpants'}
    inapplicable = {'neckline_shape','collar_shape','sleeve_length','hood'} if lower else {'leg_shape','trouser_length','waist_closure','pleats'}
    for feature in inapplicable:
        p[feature] = ['not_applicable'] if feature in MULTI_FEATURES else 'not_applicable'
    if not lower and p['hood'] == 'not_applicable':
        p['hood'] = 'not_visible'
    if not lower and p['hood'] == 'absent' and p['image_view'] == 'front':
        p['hood'] = 'not_visible'
    for feature in VOCAB:
        try:
            value = p[feature]
            validate_value(feature,json.dumps(value) if feature in MULTI_FEATURES else value)
        except (ValueError,TypeError):
            p[feature] = ['unknown'] if feature in MULTI_FEATURES else 'unknown'
            flag(photo,feature,'unresolved_invalid_value_masked')
    boxes = decision.get('region_boxes',{})
    kept = []
    for region in p['regions']:
        feature = region['feature']
        if feature in boxes or feature in inapplicable:
            continue
        global_labels = p[feature] if isinstance(p[feature],list) else [p[feature]]
        if set(global_labels) & NO_REGION:
            continue
        if feature == 'pattern':
            region['labels'] = [p['pattern']]
        if not set(region['labels']) <= set(global_labels):
            flag(photo,feature,'conflicting_region_removed')
            continue
        try:
            box = region['bbox']
            bbox = [box[k] for k in ['x','y','width','height']] if isinstance(box,dict) else box
            validate_coords({'type':'rectangle','bbox':bbox})
        except (ValueError,TypeError,KeyError):
            flag(photo,feature,'invalid_region_removed')
            continue
        kept.append(region)
    for feature, rectangles in boxes.items():
        value = p[feature]
        labels = value if isinstance(value,list) else [value]
        for box in rectangles:
            kept.append({'feature':feature,'labels':labels,'bbox':dict(zip(['x','y','width','height'],box))})
    p['regions'] = kept
    p['notes'] = 'AI correction of saved v1 response; visible pattern/color and reported defects checked. Other regions remain unverified.'
    validate_prediction(p)
    for feature in list(VOCAB) + ['color_points'] + REGIONS:
        if feature in REGIONS:
            continue
        if original[feature] != p[feature]:
            changes.append({'photo_id':photo,'product_id':index['product_id'],'feature':feature,
                            'old_value':json.dumps(original[feature],ensure_ascii=False),
                            'new_value':json.dumps(p[feature],ensure_ascii=False),
                            'action':'corrected','reason':'photo_or_scope_correction',
                            'evidence':decision['evidence'],'reviewer':'ai_repair_v1'})
    for feature in REGIONS:
        before = {'label':original[feature],'regions':[r for r in original['regions'] if r['feature']==feature]}
        after = {'label':p[feature],'regions':[r for r in p['regions'] if r['feature']==feature]}
        if before != after:
            changes.append({'photo_id':photo,'product_id':index['product_id'],'feature':feature,
                            'old_value':json.dumps(before,ensure_ascii=False),'new_value':json.dumps(after,ensure_ascii=False),
                            'action':'corrected','reason':'photo_or_scope_correction',
                            'evidence':decision['evidence'],'reviewer':'ai_repair_v1'})
    present = {r['feature'] for r in p['regions']}
    for feature in REGIONS:
        labels = p[feature] if isinstance(p[feature],list) else [p[feature]]
        if not set(labels) & NO_REGION and feature not in present:
            flag(photo,feature,'known_attribute_without_region')
    if p['pattern'] == 'unknown':
        flag(photo,'pattern','photo_too_indistinct_for_pattern')
    if p['garment_type'] != index['selection_type']:
        flag(photo,'garment_type','differs_from_source_selection')
    if decision['sheet_index'] in [102,125,134,175,226,250,501,528]:
        flag(photo,'garment_type','target_or_taxonomy_still_needs_human_decision')
    predictions.append({'photo_id':photo,'model':raw[photo]['model'],'reviewer':'ai_repair_v1','prediction':p})
    corrected = to_task(task,p,model=raw[photo]['model'])
    converted.append(corrected)
    imports.append({'data':{**task['data'],'repair_status':'needs_review'},
                    'predictions':[{'model_version':raw[photo]['model']+'+ai_repair_v1','result':corrected['annotations'][0]['result']}]})
    index_rows.append({**index,'garment_type':p['garment_type'],'status':'needs_review'})

OUT.mkdir(parents=True,exist_ok=True)
summary = export_bundle(converted,tasks,OUT,root=ROOT,workspace='openai')
manifest = json.loads((OUT / 'manifest.json').read_text(encoding='utf-8'))
batch_id = json.loads((BASE / 'plan.json').read_text(encoding='utf-8')).get('batch_id') or json.loads((BASE/'cost.json').read_text(encoding='utf-8'))['batch_id']
manifest.update({'round':'balanced600_v1','current':True,'selected_photos':600,
                 'excluded_photos':list(excluded),'reviewer':'ai_repair_v1',
                 'review_scope':'All 600 photos screened for pattern/color; reported defects repaired. Full region correctness NOT verified.',
                 'provenance':{'annotator':'ai','model':next(iter(raw.values()))['model'],'batch_id':batch_id},
                 'raw_handoff':'data/annotations/submissions/openai/balanced600_v1',
                 'changes':dict(Counter(x['feature'] for x in changes))})
write_json(OUT / 'manifest.json',manifest)
rows = read_csv(OUT/'labels.csv')
provenance = {'annotator':'ai','model':next(iter(raw.values()))['model'],'batch_id':batch_id,'reviewer':'ai_repair_v1'}
write_csv(OUT/'ai_labels.csv',LABEL_FIELDS+list(provenance),[{**r,**provenance} for r in rows])
write_csv(OUT/'dataset_index.csv',list(index_rows[0]),index_rows)
write_csv(OUT/'review_changes.csv',list(changes[0]),changes)
write_csv(OUT/'review_queue.csv',['photo_id','feature','issue'],queue)
write_csv(OUT/'excluded_photos.csv',list(next(iter(excluded.values()))),list(excluded.values()))
write_json(OUT/'model_predictions_corrected.json',predictions)
write_json(OUT/'label_studio_predictions.json',imports)
write_json(OUT/'visual_corrections.json',list(decisions.values()))
for name, info in hashes.items():
    assert hashlib.sha256((BASE / name).read_bytes()).hexdigest() == info['sha256'], name
assert len(index_rows) == len(imports) == 600
assert len(converted) == len({r['photo_id'] for r in rows}) == 599
assert not set(excluded) & {r['photo_id'] for r in rows}
failed = {r['photo_id'] for r in read_csv(BASE/'failures.csv')}
assert failed <= {r['photo_id'] for r in rows}
summary.update({'selected':600,'excluded':len(excluded),'recovered_failed_responses':len(failed),
                'changes':len(changes),'change_counts':dict(Counter(x['feature'] for x in changes)),
                'pending_issues':len(queue)})
write_json(OUT/'repair_summary.json',summary)
print(json.dumps(summary,ensure_ascii=False))
