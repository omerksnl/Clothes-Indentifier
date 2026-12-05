import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p/'src/annotation/schema.py').is_file())
sys.path.insert(0,str(ROOT))
from src.annotation.schema import VOCAB,REGIONS,MULTI_FEATURES,LABEL_FIELDS,read_csv
from src.annotation.review import export_bundle,write_csv,write_json,validate_coords,sample_rgb
from src.annotation.openai_batch import validate_prediction,to_task

HERE=Path(__file__).parent
BASE=ROOT/'data/annotations/submissions/openai/balanced600_v1'
OUT=ROOT/'data/annotations/current/balanced600_v2'
tasks=json.loads((BASE/'task_snapshot.json').read_text(encoding='utf-8'))
model='codex-direct-visual';reviewer='codex_visual_20261205'
nk={'r':'round_crew','v':'v','h':'high_neck','b':'boat','o':'other','n':'not_visible','u':'unknown','U':'scoop_u'}
cl={'0':'collarless','p':'polo_collar','s':'shirt_collar','t':'turtleneck','m':'mock_neck','d':'stand_collar','b':'button_down','w':'shawl_collar','o':'other','n':'not_visible','u':'unknown'}
sl={'0':'sleeveless','s':'short','e':'elbow','q':'three_quarter','l':'long','n':'not_visible','u':'unknown'}
pt={'s':'solid','t':'striped','c':'checked','p':'polka_dot','h':'heathered','o':'patterned_other','n':'not_visible','u':'unknown'}
fa={'s':'smooth','k':'knitted','r':'ribbed','u':'unknown','n':'not_visible','o':'other','d':'denim','f':'fleece_fuzzy','a':'shiny_satin_like','v':'velvet_like','c':'corduroy','l':'leather_like','y':'terry'}
dc={'t':'text','l':'logo','f':'floral','g':'geometric','x':'graphic_other','-':'none','n':'not_visible','u':'unknown'}
lg={'s':'straight','t':'tapered','w':'wide','f':'flared','b':'barrel','c':'cuffed','n':'not_visible','u':'unknown'}
le={'f':'full_length','c':'cropped','n':'not_visible','u':'unknown'}
wc={'b':'button_zip','d':'drawstring','p':'pull_on','o':'other','n':'not_visible','u':'unknown'}
pl={'y':'present','a':'absent','n':'not_visible','u':'unknown'}
missing={'unknown','not_visible','not_applicable','none','absent','collarless','sleeveless'}
decisions={};predictions=[];converted=[];imports=[];queue=[];index=[];proposals=[]

def nums(text):return [float(x) for x in text.split(',')]
def rects(text):return [nums(x) for x in text.replace(';','/').split('/')]
def flag(photo,feature,issue):queue.append({'photo_id':photo,'feature':feature,'issue':issue})
def box_region(p,feature,box):
    labels=p[feature] if isinstance(p[feature],list) else [p[feature]]
    if set(labels)&missing:return
    validate_coords({'type':'rectangle','bbox':box})
    p['regions'].append({'feature':feature,'labels':labels,'bbox':dict(zip(['x','y','width','height'],box))})
def patch(cx,cy,w,h,bounds=None):
    x=max(0,cx-w/2);y=max(0,cy-h/2)
    if bounds:
        bx,by,bw,bh=bounds;x=max(bx,x);y=max(by,y)
        return [x,y,min(w,bx+bw-x,100-x),min(h,by+bh-y,100-y)]
    return [x,y,min(w,100-x),min(h,100-y)]

for filename,lower in [('top_labels.txt',False),('bottom_labels.txt',True)]:
    for line in (HERE/filename).read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.startswith('#'):continue
        cells=[x.strip() for x in line.split('|')];tokens=cells[0].split();i=int(tokens[0])
        assert i not in decisions,i
        opts={}
        if len(cells)>4:
            for item in cells[4].split(';'):
                key,value=item.split('=',1);opts[key]=value
        decisions[i]={'photo_index':i,'photo_id':tasks[i]['data']['photo_id'],'record':line,
                      'first_pass_budget_seconds':30,'additional_review_cap_seconds':20,
                      'elapsed_seconds':None,'method':'direct_visual_first_pass'}
        photo=tasks[i]['data']['photo_id'];data=tasks[i]['data'];source=data['source_snapshot']
        index.append({'photo_id':photo,'product_id':data['product_id'],'source':data['source'],
                      'selection_type':source['scraped_type'],'status':'excluded' if 'EXCLUDE' in opts else 'needs_review',
                      'reason':opts.get('EXCLUDE','')})
        if 'EXCLUDE' in opts:
            imports.append({'data':{**data,'direct_status':'excluded','direct_reason':opts['EXCLUDE']},'predictions':[]})
            flag(photo,'photo',opts['EXCLUDE']);continue
        mode=tokens[-1];view=opts.get('VIEW',{'b':'back','s':'side','u':'unknown'}.get(mode[1:],'front'))
        p={k:(['not_applicable'] if k in MULTI_FEATURES else 'not_applicable') for k in VOCAB}
        p.update({'garment_type':opts.get('GT',source['scraped_type']),
                  'fit':source.get('scraped_fit','unknown'),'image_view':view,
                  'presentation':{'m':'model','p':'product_only','u':'unknown'}[mode[0]],
                  'regions':[],'color_points':[],
                  'notes':'Direct visual first pass by Codex. AI needs_review. Uncertain fields retained; unverified derived geometry is kept in proposals only, not applied to annotations.'})
        if p['fit'] not in VOCAB['fit']:p['fit']='unknown'
        if lower:
            _,l,length,waist,pleat,pattern,texture,decor,_=tokens
            p.update({'leg_shape':lg[l],'trouser_length':le[length],
                      'waist_closure':[wc[x] for x in waist],'pleats':pl[pleat],
                      'pattern':pt[pattern],'fabric_appearance':fa[texture],'decoration':[dc[x] for x in decor]})
            for box in rects(cells[1]):
                if box[2]>0 and box[3]>0:box_region(p,'leg_shape',box)
            waistband=nums(cells[2])
            if waistband[2]>0 and waistband[3]>0:
                box_region(p,'waist_closure',waistband)
                if p['pleats']=='present':
                    x,y,w,h=waistband
                    proposals.append({'photo_id':photo,'feature':'pleats','bbox':[x+w*.15,y+h*.8,w*.65,min(12,100-y-h*.8)]})
                    flag(photo,'pleats','approximate_fold_region_needs_review')
            bounds=None
        else:
            _,neck,collar,sleeve,pattern,texture,decor,_=tokens
            p.update({'neckline_shape':nk[neck],'collar_shape':cl[collar],'sleeve_length':sl[sleeve],
                      'pattern':pt[pattern],'fabric_appearance':fa[texture],'decoration':[dc[x] for x in decor],
                      'hood':'absent' if view=='back' else 'not_visible'})
            nbox=nums(cells[1]);bounds=nums(cells[2]);x,y,w,h=nbox
            if w>0 and h>0:
                box_region(p,'collar_shape',nbox)
                opening=nbox if collar in {'0','n','u'} else [x+w*.2,y,w*.6,max(2,h*.55)]
                if 'NK' in opts:opening=nums(opts['NK'])
                if collar not in {'0','n','u'} and 'NK' not in opts:
                    proposals.append({'photo_id':photo,'feature':'neckline_shape','bbox':opening})
                    flag(photo,'neckline_shape','approximate_opening_box_needs_review')
                else:box_region(p,'neckline_shape',opening)
            if p['sleeve_length'] not in missing:
                if 'SL' in opts:
                    for box in rects(opts['SL']):box_region(p,'sleeve_length',box)
                else:
                    bx,by,bw,bh=bounds;sy=max(by,y+h*.5);height=by+bh-sy
                    arm_w=max(3,min(bw*.22,(bw-w)*.45))
                    if height>0:
                        proposals.extend([{'photo_id':photo,'feature':'sleeve_length','bbox':box} for box in
                                          [[bx,sy,arm_w,height],[bx+bw-arm_w,sy,arm_w,height]]])
                        flag(photo,'sleeve_length','approximate_vertical_reference_boxes_needs_review')
            if 'HD' in opts:
                p['hood']='present'
                for box in rects(opts['HD']):box_region(p,'hood',box)
        for text in cells[3].split(';'):
            if text!='none':
                x,y=nums(text);validate_coords({'type':'point','point':[x,y]})
                p['color_points'].append({'x':x,'y':y})
        if p['color_points']:
            point=p['color_points'][0];cx,cy=point['x'],point['y']
            box_region(p,'fabric_appearance',patch(cx,cy,5,6,bounds))
            if 'PT' in opts:
                for box in rects(opts['PT']):box_region(p,'pattern',box)
            else:
                if p['pattern'] in {'striped','checked','polka_dot','patterned_other'}:
                    proposals.append({'photo_id':photo,'feature':'pattern','bbox':patch(cx,cy,12,14,bounds)})
                    flag(photo,'pattern','representative_patch_geometry_needs_review')
                else:box_region(p,'pattern',patch(cx,cy,6,8,bounds))
        if 'DC' in opts:
            for box in rects(opts['DC']):box_region(p,'decoration',box)
        for feature in VOCAB:
            value=p[feature]
            if value=='unknown' or value==['unknown']:flag(photo,feature,'uncertain_in_time_bounded_visual_pass')
        known={r['feature'] for r in p['regions']}
        for feature in REGIONS:
            values=p[feature] if isinstance(p[feature],list) else [p[feature]]
            if not set(values)&missing and feature not in known:flag(photo,feature,'known_feature_without_region')
        validate_prediction(p)
        prediction={'photo_id':photo,'model':model,'annotation_method':'direct_visual','reviewer':reviewer,'prediction':p}
        predictions.append(prediction)
        task=to_task(tasks[i],p,model=model);converted.append(task)
        imports.append({'data':{**data,'direct_status':'needs_review'},'predictions':[{'model_version':model,'result':task['annotations'][0]['result']}]})

assert len(decisions)==600 and set(decisions)==set(range(600))
order={t['data']['photo_id']:i for i,t in enumerate(tasks)}
converted.sort(key=lambda t:order[t['data']['photo_id']]);imports.sort(key=lambda t:order[t['data']['photo_id']])
index.sort(key=lambda r:order[r['photo_id']]);predictions.sort(key=lambda r:order[r['photo_id']])
OUT.mkdir(parents=True,exist_ok=True)
summary=export_bundle(converted,tasks,OUT,root=ROOT,workspace='direct_ai')
rows=read_csv(OUT/'labels.csv')
prov={'annotator':'ai','model':model,'reviewer':reviewer,'annotation_method':'direct_visual'}
write_csv(OUT/'ai_labels.csv',LABEL_FIELDS+list(prov),[{**r,**prov} for r in rows])
write_csv(OUT/'dataset_index.csv',list(index[0]),index)
write_csv(OUT/'excluded_photos.csv',list(index[0]),[r for r in index if r['status']=='excluded'])
write_csv(OUT/'review_queue.csv',['photo_id','feature','issue'],queue)
write_json(OUT/'direct_decisions.json',[decisions[i] for i in range(600)])
write_json(OUT/'model_predictions.json',predictions)
write_json(OUT/'label_studio_predictions.json',imports)
write_json(OUT/'proposed_regions_not_applied.json',proposals)
manifest=json.loads((OUT/'manifest.json').read_text(encoding='utf-8'))
manifest.update({'annotation_method':'direct_visual_first_pass','model':model,'reviewer':reviewer,
                 'dataset_version':'balanced600_v2','supersedes_batch_archive':'data/annotations/submissions/openai/balanced600_batch_v2','selected_photos':600,'excluded_photos':[r['photo_id'] for r in index if r['status']=='excluded'],
                 'time_budget_policy':{'first_pass_seconds':30,'additional_review_cap_seconds':20,
                                       'elapsed_per_photo_measured':False},
                 'geometry_note':'Per-photo anchors entered visually. Unverified derived sleeve/opening/pleat/pattern boxes are proposals only and NOT exported as annotations.',
                 'api_requests':0,'not_human_ground_truth':True})
write_json(OUT/'manifest.json',manifest)
write_json(OUT/'summary.json',{**summary,'selected':600,'excluded':600-len(converted),
                              'queue_counts':dict(Counter(r['issue'] for r in queue)),
                              'class_counts':dict(Counter(x['prediction']['garment_type'] for x in predictions)),
                              'pattern_counts':dict(Counter(x['prediction']['pattern'] for x in predictions))})
print(json.dumps({'selected':600,'exported':len(converted),'label_rows':len(rows),'queue':len(queue)},ensure_ascii=False))
