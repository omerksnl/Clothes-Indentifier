"""Conservative garment routing with separate prompts and crop verification."""
from __future__ import annotations

import contextlib
import math
import sys
from pathlib import Path

from PIL import Image, ImageOps

from . import pipeline as legacy
from . import pipeline_resume as resume
from .experiment_data import digest

FAMILIES = {k: 'lower' if k in ('trousers', 'sweatpants') else 'upper' for k in legacy.QUERIES}
FAMILY_THRESHOLD = .70
PADDING = .15


def type_evidence(probabilities):
    if set(probabilities) != set(FAMILIES):return None
    if any(not math.isfinite(p) or not 0 <= p <= 1 for p in probabilities.values()):return None
    if abs(sum(probabilities.values())-1) > .001:return None
    kind = max(probabilities, key=lambda k: (probabilities[k], k))
    family = FAMILIES[kind]
    mass = sum(p for k,p in probabilities.items() if FAMILIES[k] == family)
    return dict(kind=kind, family=family, mass=mass, confidence=probabilities[kind])


def query_kinds(probabilities):
    target = type_evidence(probabilities)
    if not target or target['confidence'] < .35 or target['mass'] < FAMILY_THRESHOLD:return []
    return sorted((k for k in probabilities if FAMILIES[k] == target['family']
                   and probabilities[k] >= .2*target['confidence']),
                  key=lambda k: (-probabilities[k], k))[:2]


def expanded_box(box, size, padding):
    width,height = size
    x0,y0,x1,y1 = box
    dx,dy = (x1-x0)*padding,(y1-y0)*padding
    return [max(0, math.floor(x0-dx)), max(0, math.floor(y0-dy)),
            min(width, math.ceil(x1+dx)), min(height, math.ceil(y1+dy))]


def candidate_box(candidate, size, family):
    raw = candidate.get('box', [])
    if len(raw) != 4 or not all(math.isfinite(v) for v in raw):return None
    width,height = size
    box = [max(0.,raw[0]),max(0.,raw[1]),min(float(width),raw[2]),min(float(height),raw[3])]
    w,h = box[2]-box[0],box[3]-box[1]
    if w/width < .15 or h/height < .15 or w*h/(width*height) < .05:return None
    kind = candidate.get('query_kind')
    if FAMILIES.get(kind) != family:return None
    classes = legacy.phrase_classes(candidate.get('label',''))
    if not classes or any(FAMILIES[k] != family for k in classes):return None
    confidence = candidate.get('score',0.)
    if not math.isfinite(confidence) or not .30 <= confidence <= 1:return None
    return box


def select_box(detections, probabilities, size, padding=PADDING, margin=.15):
    width,height = size
    target = type_evidence(probabilities)
    def fallback(reason):
        return dict(status='fallback',reason=reason,box=[0,0,width,height],raw_box=None,
                    target_evidence=target)
    if not target or target['confidence'] < .35:return fallback('low_type_confidence')
    if target['mass'] < FAMILY_THRESHOLD:return fallback('uncertain_upper_lower')
    ranked=[]
    for candidate in detections:
        if candidate.get('query_kind') not in query_kinds(probabilities):continue
        box=candidate_box(candidate,size,target['family'])
        if box is None:continue
        crop=type_evidence(candidate.get('crop_probabilities',{}))
        if not crop or crop['family'] != target['family'] or crop['mass'] < FAMILY_THRESHOLD:continue
        rank=candidate['score']*(.1+.9*probabilities[candidate['query_kind']])*crop['mass']
        ranked.append(dict(candidate,box=box,rank_score=rank,crop_evidence=crop))
    ranked.sort(key=lambda c: (-c['rank_score'],c['box']))
    if not ranked:return fallback('no_verified_target')
    best=ranked[0]
    other=next((c for c in ranked[1:] if legacy.overlap(best['box'],c['box']) < .5),None)
    if other and best['rank_score'] < other['rank_score']*(1+margin):return fallback('ambiguous_target')
    box=expanded_box(best['box'],size,padding)
    if (box[2]-box[0])*(box[3]-box[1])/(width*height) > .95:return fallback('box_covers_full_image')
    return dict(status='cropped',reason='separate_query_and_crop_agreement',box=box,raw_box=best['box'],
                detection_score=best['score'],classes=[best['query_kind']],
                target_evidence=target,crop_evidence=best['crop_evidence'])


class VerifiedDetector(legacy.GarmentDetector):
    def __init__(self, checkpoint, padding=PADDING):
        super().__init__()
        import torch
        from .experiment_models import AttributeModel
        self.padding=padding
        self.verifier=AttributeModel(encoder=True,pretrained=False).cuda().eval()
        state=torch.load(checkpoint,map_location='cpu',weights_only=False)
        self.verifier.load_state_dict(state['model'])

    def detect_query(self, image, kind):
        import torch
        inputs=self.processor(images=image,text=legacy.QUERIES[kind]+' .',return_tensors='pt').to('cuda')
        with torch.inference_mode():outputs=self.model(**inputs)
        result=self.processor.post_process_grounded_object_detection(
            outputs,inputs.input_ids,threshold=.30,text_threshold=.2,
            target_sizes=[(image.height,image.width)])[0]
        labels=result.get('text_labels',result.get('labels',[]))
        candidates=[dict(box=box,score=score,label=label,query_kind=kind)
                    for box,score,label in zip(result['boxes'].cpu().tolist(),result['scores'].cpu().tolist(),labels)]
        return sorted(candidates,key=lambda c: (-c['score'],c['box']))

    def crop_probabilities(self, image, boxes):
        import torch
        from torchvision.transforms import functional as TF
        from .experiment_models import IMAGE_SIZE
        tensors=[]
        for box in boxes:
            crop=ImageOps.pad(image.crop(box),(IMAGE_SIZE,IMAGE_SIZE),
                              method=Image.Resampling.BILINEAR,color=(245,245,245))
            tensors.append(TF.normalize(TF.to_tensor(crop),[.485,.456,.406],[.229,.224,.225]))
        with torch.inference_mode():
            values=self.verifier(torch.stack(tensors).cuda())['garment_type'].softmax(-1).cpu().tolist()
        return [dict(zip(legacy.CATEGORIES['garment_type'],v)) for v in values]

    def __call__(self, image, probabilities):
        kinds=query_kinds(probabilities)
        if not kinds:return []
        family=FAMILIES[kinds[0]]
        candidates=[]
        for kind in kinds:
            valid=[]
            for c in self.detect_query(image,kind):
                box=candidate_box(c,image.size,family)
                if box is not None:valid.append(dict(c,box=box))
            unique=[]
            for c in valid:
                if all(legacy.overlap(c['box'],r['box']) < .85 for r in unique):unique.append(c)
            candidates.extend(unique[:3])
        for start in range(0,len(candidates),2):
            batch=candidates[start:start+2]
            boxes=[expanded_box(c['box'],image.size,self.padding) for c in batch]
            for candidate,values in zip(batch,self.crop_probabilities(image,boxes)):
                candidate['crop_probabilities']=values
        return candidates


@contextlib.contextmanager
def routing_v2():
    names=('load_source','protocol','GarmentDetector','select_box')
    originals={name:getattr(legacy,name) for name in names}
    state={}
    def source(args):
        records,run,config=originals['load_source'](args)
        state.update(checkpoint=run/'best.pt',padding=args.padding)
        return records,run,config
    def protocol(args,records,run,config):
        value=originals['protocol'](args,records,run,config)
        value.update(version=2,code_sha256=digest(dict(legacy=value['code_sha256'],
            routing=Path(__file__).read_text(encoding='utf-8'),
            resume=Path(resume.__file__).read_text(encoding='utf-8'))))
        value['parameters'].update(family_threshold=FAMILY_THRESHOLD,box_threshold=.30,
            min_area=.05,min_side_fraction=.15,queries='top_two_in_predicted_family_separately',
            max_candidates_per_query=3,min_relative_type_probability=.2,
            crop_verification='source_8k_family_probability')
        return value
    legacy.load_source=source
    legacy.protocol=protocol
    legacy.select_box=select_box
    legacy.GarmentDetector=lambda: VerifiedDetector(state['checkpoint'],state['padding'])
    try:yield
    finally:
        for name,value in originals.items():setattr(legacy,name,value)


def main(argv=None):
    argv=list(sys.argv[1:] if argv is None else argv)
    if any(v.split('=')[0] in ('--resume-from-tag','--recover-legacy-inputs') for v in argv):
        raise ValueError('V2 starts a fresh experiment; legacy checkpoint recovery is not supported.')
    if '--padding' not in argv and not any(v.startswith('--padding=') for v in argv):
        argv += ['--padding',str(PADDING)]
    with routing_v2():resume.main(argv)


if __name__=='__main__':main()
