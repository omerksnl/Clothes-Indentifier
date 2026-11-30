"""Convert submitted Label Studio tasks into small, auditable review bundles."""
from __future__ import annotations
import csv, json, math
from collections import defaultdict
from pathlib import Path
from PIL import Image, ImageDraw, ImageStat
from .schema import LABEL_FIELDS,OPTIONAL_FEATURES,MULTI_FEATURES,PATCH_FIELDS,REGIONS,ROOT,SOURCE,VOCAB,read_csv


def write_csv(path,fields,rows):
    from tempfile import NamedTemporaryFile
    import os
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(mode='w',encoding='utf-8',newline='',dir=path.parent,delete=False) as f:
        temp=Path(f.name);writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(rows)
    try:os.replace(temp,path)
    finally:temp.unlink(missing_ok=True)


def write_json(path,value):
    from tempfile import NamedTemporaryFile
    import os
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(mode='w',encoding='utf-8',dir=path.parent,delete=False) as f:
        temp=Path(f.name);json.dump(value,f,ensure_ascii=False,indent=2)
    try:os.replace(temp,path)
    finally:temp.unlink(missing_ok=True)


def json_text(value):return json.dumps(value,ensure_ascii=False,separators=(',',':'))


def equivalent(a,b):
    try:return json.loads(a)==json.loads(b)
    except (ValueError,TypeError):return a==b


def source_value(feature,value):
    if value in ('unknown','not_visible','not_applicable'):return 'unknown'
    return value


def validate_value(feature,value):
    if feature in VOCAB:
        values=json.loads(value) if feature in MULTI_FEATURES and value.startswith('[') else [value]
        if not values or any(v not in VOCAB[feature] for v in values):raise ValueError(f'Invalid {feature}: {value}')
        if feature=='decoration' and len(values)>1 and set(values)&{'none','unknown','not_visible','not_applicable'}:
            raise ValueError('Decoration missing/none values cannot be combined with decorations.')
        if feature=='waist_closure' and len(values)>1 and set(values)&{'pull_on','unknown','not_visible','not_applicable','other'}:
            raise ValueError('Only button_zip and drawstring can coexist for waist closure.')
    elif feature=='source_colors':
        if value!='unknown':
            data=json.loads(value)
            if not isinstance(data,list) or not data or any(not isinstance(v,str) or not v.strip() for v in data):raise ValueError('Source colors must be a JSON list of names or unknown.')
    elif feature=='material_composition':
        if value!='unknown':
            data=json.loads(value)
            if not isinstance(data,list) or not data:raise ValueError('Composition must be a non-empty JSON list or unknown.')
            for p in data:
                if set(p)!={'fiber','percent'} or not isinstance(p['fiber'],str) or not p['fiber'].strip() or isinstance(p['percent'],bool) or not isinstance(p['percent'],(int,float)) or not 0<p['percent']<=100:raise ValueError('Invalid fiber/percent entry.')
            if not math.isclose(sum(p['percent'] for p in data),100):raise ValueError('Composition percentages must total 100.')
    else:raise ValueError(f'Unknown feature: {feature}')
    return value


def geometry(result):
    v=result['value'];kind=result['type'].removesuffix('labels')
    if result.get('image_rotation',0)!=0:raise ValueError('Reset image rotation before submitting.')
    if kind=='rectangle':coords={'type':'rectangle','bbox':[v['x'],v['y'],v['width'],v['height']]}
    elif kind=='polygon':coords={'type':'polygon','points':v['points']}
    elif kind=='ellipse':coords={'type':'ellipse','center':[v['x'],v['y']],'radii':[v['radiusX'],v['radiusY']]}
    elif kind=='keypoint':coords={'type':'point','point':[v['x'],v['y']]}
    else:raise ValueError(f'Unsupported region geometry: {kind}')
    if v.get('rotation',0):raise ValueError('Use unrotated boxes/ellipses or a polygon instead.')
    nums=[]
    if kind=='rectangle':
        x,y,w,h=coords['bbox'];nums=[x,y,w,h,x+w,y+h]
        if w<=0 or h<=0:raise ValueError('Empty rectangle.')
    elif kind=='polygon':
        if any(len(p)!=2 for p in coords['points']) or len({tuple(p) for p in coords['points']})<3:raise ValueError('Polygon needs three distinct points.')
        nums=[n for p in coords['points'] for n in p]
    elif kind=='ellipse':
        x,y=coords['center'];rx,ry=coords['radii'];nums=[x-rx,x+rx,y-ry,y+ry]
        if rx<=0 or ry<=0:raise ValueError('Empty ellipse.')
    else:nums=coords['point']
    if any(isinstance(n,bool) or not isinstance(n,(int,float)) or not math.isfinite(n) or n<0 or n>100 for n in nums):raise ValueError('Region coordinates must be finite percentages inside the image.')
    return coords


def validate_coords(coords):
    if coords is None:return
    kind=coords.get('type') if isinstance(coords,dict) else None
    if kind=='rectangle':
        x,y,w,h=coords['bbox'];value={'x':x,'y':y,'width':w,'height':h};typ='rectangle'
    elif kind=='polygon':value={'points':coords['points']};typ='polygon'
    elif kind=='ellipse':
        x,y=coords['center'];rx,ry=coords['radii'];value={'x':x,'y':y,'radiusX':rx,'radiusY':ry};typ='ellipse'
    elif kind=='point':
        x,y=coords['point'];value={'x':x,'y':y};typ='keypoint'
    else:raise ValueError('Invalid coordinate shape.')
    if coords.get('rotation',0):raise ValueError('Rotated geometry is not supported.')
    geometry({'type':typ,'value':value})


def sample_rgb(path,coords):
    with Image.open(path).convert('RGB') as image:
        w,h=image.size
        def p(x,y):return (min(w-1,round(x*w/100)),min(h-1,round(y*h/100)))
        if coords['type']=='point':return list(image.getpixel(p(*coords['point'])))
        mask=Image.new('L',image.size);draw=ImageDraw.Draw(mask)
        if coords['type']=='polygon':draw.polygon([p(*q) for q in coords['points']],fill=255)
        elif coords['type']=='rectangle':
            x,y,a,b=coords['bbox'];draw.rectangle([p(x,y),p(x+a,y+b)],fill=255)
        else:
            x,y=coords['center'];a,b=coords['radii'];draw.ellipse([p(x-a,y-b),p(x+a,y+b)],fill=255)
        return [int(v) for v in ImageStat.Stat(image,mask).median]


def convert_task(task,baseline,root):
    annotations=[a for a in task.get('annotations',[]) if not a.get('was_cancelled') and a.get('result')]
    if not annotations:return None
    annotation=max(annotations,key=lambda a:(a.get('updated_at',a.get('created_at','')),a.get('id',0)))
    results=annotation['result'];controls={}
    regions=defaultdict(list)
    for r in results:
        if r.get('id'):regions[r['id']].append(r)
        if r.get('from_name','').startswith('review_'):
            if r['from_name'] in controls:raise ValueError('Repeated photo-level control.')
            controls[r['from_name']]=r['value']
    def choice(name):
        values=controls.get(name,{}).get('choices',[])
        if not values and name.removeprefix('review_') in VOCAB:
            return ['unknown']
        if not values:raise ValueError(f'{baseline["photo_id"]}: select {name}.')
        return values
    status=choice('review_status')[0]
    if status not in {'verified','needs_review','rejected'}:raise ValueError('Invalid review status.')
    photo=baseline['photo_id'];values={}
    for feature in VOCAB:
        if feature in OPTIONAL_FEATURES and not controls.get('review_'+feature, {}).get('choices'):
            existing=[r['label'] for r in task.get('data',{}).get('label_snapshot',[]) if r['feature']==feature]
            # source_snapshot and annotation snapshot are separate in older tasks;
            # absent optional controls must not invent values or block their export.
            if not existing:continue
            values[feature]=validate_value(feature,existing[0])
            continue
        chosen=choice('review_'+feature)
        values[feature]=validate_value(feature,json_text(chosen) if feature in MULTI_FEATURES and chosen[0] not in {'unknown','not_visible','not_applicable'} else chosen[0])
    for feature in ['source_colors','material_composition']:
        text=controls.get('review_'+feature,{}).get('text',[])
        if len(text)!=1:raise ValueError(f'Enter one value for {feature}.')
        values[feature]=validate_value(feature,text[0].strip())
    garment_type = values['garment_type']
    inapplicable = set()
    if garment_type in {'trousers', 'sweatpants'}:
        inapplicable.update(('neckline_shape', 'collar_shape', 'sleeve_length', 'hood'))
    elif garment_type != 'unknown':
        inapplicable.add('leg_shape')
        inapplicable.update(OPTIONAL_FEATURES.intersection(values))
    for feature in inapplicable:
        values[feature] = 'not_applicable'
    evidence=defaultdict(list);colors=defaultdict(list);uncertain_features=set()
    notes = list(controls.get('review_notes', {}).get('text', []))
    for group in regions.values():
        shapes=[r for r in group if r.get('type') in {'rectangle','polygon','ellipse','keypoint','rectanglelabels','polygonlabels','ellipselabels','keypointlabels'}]
        if not shapes:continue
        if len(shapes)!=1:raise ValueError('A region must have exactly one geometry.')
        labels=[v for r in group for key in ['labels','rectanglelabels','polygonlabels','ellipselabels','keypointlabels'] for v in r.get('value',{}).get(key,[])]
        if garment_type in {'trousers', 'sweatpants'}:
            labels = ['leg_shape' if label == 'sleeve_length' else label for label in labels]
        labels = list(dict.fromkeys(labels))
        if len(labels)!=1:
            notes.append('Unassigned region preserved: ' + json_text({'labels': labels, 'coords': geometry(shapes[0])}))
            continue
        feature = labels[0]
        if feature in inapplicable:
            continue
        coords = geometry(shapes[0])
        if feature.startswith('color_'):
            priority=int(feature[-1])
            if priority not in (1,2,3):raise ValueError('Invalid color priority.')
            if priority in colors:
                uncertain_features.add('color')
            image=(Path(root)/baseline['image_path']).resolve()
            if not image.is_relative_to(Path(root).resolve()):raise ValueError('Image is outside the repository.')
            colors[priority].append((json_text({'priority':priority,'rgb':sample_rgb(image,coords)}),coords))
            continue
        if feature not in REGIONS:raise ValueError(f'Unknown regional feature: {feature}')
        override=[r['value']['choices'] for r in group if r.get('from_name')=='region_'+feature]
        chosen=override[0] if override else None
        value=validate_value(feature,json_text(chosen) if feature in MULTI_FEATURES and chosen else (chosen[0] if chosen else values.get(feature,'unknown')))
        region_values=json.loads(value) if feature in MULTI_FEATURES and value.startswith('[') else [value]
        if set(region_values)&{'not_visible','not_applicable','none','absent','collarless','sleeveless'}:
            notes.append(f'{feature}: selected value {value} conflicts with a drawn region; region preserved with unknown label.')
            uncertain_features.add(feature)
            value = 'unknown'
        if 'unknown' in region_values:
            uncertain_features.add(feature)
            value='unknown'
        evidence[feature].append((value,coords))
    color_state=choice('review_color_state')[0]
    if color_state not in {'annotated','unknown','not_visible'}:raise ValueError('Invalid color state.')
    if (colors and color_state!='annotated') or (color_state=='annotated' and not colors) or (colors and sorted(colors)!=list(range(1,len(colors)+1))):
        uncertain_features.add('color')
    if color_state == 'annotated' and not colors:
        color_state = 'unknown'
    if status=='verified':
        for feature in REGIONS:
            if feature not in values:continue
            value=values[feature]
            if value not in {'unknown','not_visible','not_applicable','none','absent','collarless','sleeveless','["none"]','["unknown"]','["not_visible"]','["not_applicable"]'} and not evidence[feature]:uncertain_features.add(feature)
    feature_status={feature:'needs_review' for feature in uncertain_features} if status=='verified' else {}
    rows=[]
    for feature,value in values.items():
        if feature=='source_colors':continue
        for label,coords in (evidence.get(feature) or [(value,None)]):rows.append(dict(zip(LABEL_FIELDS,[photo,feature,label,json_text(coords),feature_status.get(feature,status)])))
    color_regions = [region for priority in sorted(colors) for region in colors[priority]]
    for label,coords in (color_regions or [(color_state,None)]):rows.append(dict(zip(LABEL_FIELDS,[photo,'color',label,json_text(coords),feature_status.get('color',status)])))
    patches=[]
    for feature,column in SOURCE.items():
        value=source_value(feature,values[feature]);old=baseline[column]
        # Missing visual evidence is not a correction to a known source claim.
        if values[feature] in {'not_visible','not_applicable'} or feature in uncertain_features:continue
        if not equivalent(value,old):patches.append(dict(zip(PATCH_FIELDS,[photo,column,old,value])))
    return rows,patches,status,notes,feature_status


class ExportValidationError(ValueError):
    def __init__(self, issues):
        self.issues = issues
        super().__init__('\n'.join(f'{photo}: {message}' for photo, _, message in issues))


def export_bundle(exported,tasks,output,root=ROOT,workspace='shared'):
    originals={t['data']['photo_id']:t['data'] for t in tasks};seen=set();rows=[];patches=[];reviews=[]
    issues = []
    for task in exported:
        photo=task.get('data',{}).get('photo_id')
        if photo not in originals or photo in seen:raise ValueError('Export has unknown or repeated photo IDs.')
        seen.add(photo);data=originals[photo]
        try:
            converted = convert_task(task, data['source_snapshot'], root)
        except ValueError as error:
            issues.append((photo, task.get('id'), str(error)))
            continue
        if converted is None:continue
        r,p,status,notes,feature_status=converted;rows+=r;patches+=p;reviews.append({'photo_id':photo,'status':status,'baseline_labels':data['label_snapshot'],'notes':notes,'feature_status':feature_status})
    if issues:
        raise ExportValidationError(issues)
    output=Path(output)
    if not reviews:raise ValueError('No submitted annotations. Save with Submit, not only as a draft.')
    write_csv(output/'labels.csv',LABEL_FIELDS,rows);write_csv(output/'scrape_corrections.csv',PATCH_FIELDS,patches)
    write_json(output/'manifest.json',{'schema_version':1,'workspace':workspace,'reviews':reviews,'reviewed_photos':len(reviews)})
    return {'reviewed_photos':len(reviews),'label_rows':len(rows),'source_corrections':len(patches),'needs_review_rows':sum(r['status']=='needs_review' for r in rows),'needs_review_examples':sorted({r['photo_id']+'/'+r['feature'] for r in rows if r['status']=='needs_review'})[:10]}
