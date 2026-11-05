"""The shared attribute vocabulary and Label Studio interface."""
from __future__ import annotations
import csv, html, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MISSING = ['unknown', 'not_visible', 'not_applicable']
OPTIONAL_FEATURES = {'trouser_length', 'pleats'}
VOCAB = {
 'garment_type': ['tshirt','shirt','trousers','sweatpants','sweater','sweatshirt','unknown'],
 'neckline_shape': ['round_crew','v','scoop_u','square','boat','high_neck','other'] + MISSING,
 'collar_shape': ['collarless','shirt_collar','polo_collar','stand_collar','turtleneck','mock_neck','shawl_collar','other','button_down'] + MISSING,
 'sleeve_length': ['sleeveless','short','elbow','three_quarter','long'] + MISSING,
 'pattern': ['solid','striped','checked','polka_dot','patterned_other','heathered'] + MISSING,
 'decoration': ['text','floral','geometric','graphic_other','logo','none'] + MISSING,
 'hood': ['present','absent'] + MISSING,
 'fit': ['regular','slim','relaxed','oversized','other','unknown','loose'],
 'fabric_appearance': ['denim','knitted','ribbed','fleece_fuzzy','corduroy','velvet_like','leather_like','shiny_satin_like','smooth','other'] + MISSING,
 'leg_shape': ['straight','tapered','wide','flared','barrel','cuffed','other'] + MISSING,
 'image_view': ['front','back','side','unknown'],
 'presentation': ['flat_lay','hanger','model','unknown'],
 'trouser_length': ['full_length', 'cropped'] + MISSING,
 'pleats': ['present', 'absent'] + MISSING,
}
SOURCE = {'garment_type':'scraped_type','neckline_shape':'scraped_neckline','collar_shape':'scraped_collar',
 'sleeve_length':'scraped_sleeve','pattern':'scraped_pattern','decoration':'scraped_decoration','hood':'scraped_hood',
 'fit':'scraped_fit','fabric_appearance':'scraped_fabric','leg_shape':'scraped_leg_shape',
 'material_composition':'material_composition','source_colors':'scraped_colors'}
REGIONS = ['neckline_shape','collar_shape','sleeve_length','pattern','decoration','hood','fabric_appearance','leg_shape']
LABEL_FIELDS = ['photo_id','feature','label','coords','status']
PATCH_FIELDS = ['photo_id','column','old_value','new_value']


def read_csv(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))


def choices(name, values, region=False):
    extra = ' perRegion="true"' if region else ''
    multi = 'multiple' if name.endswith('decoration') else 'single'
    return f'<Choices name="{name}" toName="image" choice="{multi}" layout="select"{extra}>'+''.join(f'<Choice value="{v}"/>' for v in values)+'</Choices>'


def label_config():
    parts=['<View><Header value="$identity"/><View style="display:flex;gap:20px;align-items:flex-start;flex-wrap:wrap">',
      '<View style="flex:1;min-width:340px;position:sticky;top:0"><Image name="image" value="$image" zoom="true" zoomControl="true"/>',
      '<Header value="Draw a region: choose its feature, then a shape. Color 1 is the largest garment color."/>',
      '<Labels name="region_feature" toName="image">']
    for feature in REGIONS+['color_1','color_2','color_3']:parts.append(f'<Label value="{feature}"/>')
    parts+=['</Labels><Rectangle name="box" toName="image"/><Polygon name="polygon" toName="image"/><Ellipse name="ellipse" toName="image"/><KeyPoint name="point" toName="image"/>']
    for feature in REGIONS:
        parts += [f'<View visibleWhen="region-selected" whenLabelValue="{feature}"><Header value="Region value: {feature} (optional override)"/>',choices('region_'+feature,VOCAB[feature],True),'</View>']
    parts+=['</View><View style="flex:1;min-width:320px;max-width:600px"><Header value="Source information — compare with the photo"/>',
      '<View style="max-height:180px;overflow:auto;font-size:13px"><Text name="source_info" value="$source_info"/></View><Header value="Reviewed attributes — edit the source suggestions below"/>']
    for feature,values in VOCAB.items():parts += [f'<Header size="5" value="{feature}"/>',choices('review_'+feature,values)]
    parts += ['<Header value="Trousers: draw leg_shape for the legs. Use barrel for a rounded balloon cut and tapered for a carrot cut that narrows toward the ankle."/>',
              '<Header value="Trouser length and front pleats are separate attributes. Use not_applicable for tops. For plain smooth trouser fabric use smooth when visible; use unknown if unsure."/>']
    for field in ['source_colors','material_composition']:
        parts += [f'<Header value="{field} (source metadata; JSON or unknown)"/>',f'<TextArea name="review_{field}" toName="image" value="$seed_{field}" editable="true" transcription="true" rows="2" maxSubmissions="1"/>']
    parts += ['<Header value="Color regions: draw color_1, then optionally color_2 and color_3. A point samples its RGB; larger regions use their median RGB. Rank by garment area, excluding background."/>',
      '<Header value="Color state"/><Choices name="review_color_state" toName="image" choice="single-radio" required="true"><Choice value="annotated"/><Choice value="unknown"/><Choice value="not_visible"/></Choices><Header value="Review status"/><Choices name="review_status" toName="image" choice="single-radio" required="true"><Choice value="verified"/><Choice value="needs_review"/><Choice value="rejected"/></Choices>',
      '<TextArea name="review_notes" toName="image" placeholder="Uncertainty or rejection reason" rows="2" editable="true"/>',
      '</View></View></View>']
    return '\n'.join(parts)


def prepare_tasks(root=ROOT):
    source=read_csv(Path(root)/'data/raw/zara/scraped_products.csv')
    labels=read_csv(Path(root)/'data/annotations/labels.csv')
    current={}
    for row in labels:
        if row['coords']=='null':current[(row['photo_id'],row['feature'])]=row['label']
    tasks=[]
    for row in source:
        seed={}
        for feature in VOCAB:
            value=current.get((row['photo_id'],feature),row.get(SOURCE.get(feature,''),'unknown'))
            if feature in OPTIONAL_FEATURES and value == 'unknown':
                continue
            values=json.loads(value) if feature=='decoration' and value.startswith('[') else [value]
            seed[feature]=values if all(v in VOCAB[feature] for v in values) else ['unknown']
        result=[{'from_name':'review_'+f,'to_name':'image','type':'choices','value':{'choices':values}} for f,values in seed.items()]
        data={'image':'/data/local-files/?d='+row['image_path'],'identity':row['photo_id']+' | '+row['product_id'],
          'photo_id':row['photo_id'],'product_id':row['product_id'],'source_info':'\n'.join(f'{k}: {v}' for k,v in row.items() if k.startswith('scraped_') or k in ['material_composition','product_url']),
          'seed_source_colors':row['scraped_colors'],'seed_material_composition':row['material_composition'],
          'source_snapshot':row,'label_snapshot':[r for r in labels if r['photo_id']==row['photo_id']]}
        tasks.append({'data':data,'predictions':[{'model_version':'source-seed-v1','result':result}]})
    return tasks
