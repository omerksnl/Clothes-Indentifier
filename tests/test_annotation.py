import copy,json,tempfile,unittest
from pathlib import Path
from PIL import Image
from src.annotation.schema import ROOT,VOCAB,LABEL_FIELDS,prepare_tasks,read_csv
from src.annotation.review import export_bundle,geometry,write_csv
from src.annotation.merge import merge


class AnnotationTests(unittest.TestCase):
    def setUp(self):
        (ROOT/".cache").mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT/".cache");self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.task=copy.deepcopy(prepare_tasks(member='member1')[0]);self.base=self.task['data']['source_snapshot'];self.photo=self.base['photo_id']
        path=self.root/self.base['image_path'];path.parent.mkdir(parents=True);Image.new('RGB',(100,200),(25,50,75)).save(path)
        write_csv(self.root/'data/raw/zara/scraped_products.csv',list(self.base),[self.base])
        write_csv(self.root/'data/annotations/labels.csv',LABEL_FIELDS,self.task['data']['label_snapshot'])
        self.bundle=self.root/'submission'

    def submitted(self,status='verified',fit=None,region=True):
        task=copy.deepcopy(self.task);results=copy.deepcopy(task['predictions'][0]['result'])
        for r in results:
            if r['from_name']=='review_fit' and fit:r['value']['choices']=[fit]
        results += [
            {'from_name':'review_source_colors','type':'textarea','value':{'text':[self.base['scraped_colors']]}},
            {'from_name':'review_material_composition','type':'textarea','value':{'text':[self.base['material_composition']]}},
            {'from_name':'review_status','type':'choices','value':{'choices':[status]}},
            {'from_name':'review_color_state','type':'choices','value':{'choices':['annotated']}},
            {'id':'c1','from_name':'point','type':'keypoint','value':{'x':50,'y':50}},
            {'id':'c1','from_name':'region_feature','type':'labels','value':{'labels':['color_1']}},
        ]
        if region:
            results += [{'id':'leg','from_name':'box','type':'rectangle','value':{'x':10,'y':20,'width':30,'height':60}},
                        {'id':'leg','from_name':'region_feature','type':'labels','value':{'labels':['leg_shape']}}]
        task['annotations']=[{'id':1,'updated_at':'2026-10-27T12:00:00Z','result':results}]
        return task

    def test_assignments_are_disjoint_and_cover_all_products(self):
        groups=[prepare_tasks(member=m) for m in ['member1','member2','member3']]
        ids=[{t['data']['photo_id'] for t in g} for g in groups]
        self.assertTrue(all(ids));self.assertFalse(ids[0]&ids[1] or ids[1]&ids[2] or ids[0]&ids[2])
        self.assertEqual(set.union(*ids),{r['photo_id'] for r in read_csv(ROOT/'data/raw/zara/scraped_products.csv')})

    def test_export_keeps_geometry_and_samples_color(self):
        result=export_bundle([self.submitted()], [self.task], self.bundle,self.root)
        self.assertEqual(result['reviewed_photos'],1)
        labels=read_csv(self.bundle/'labels.csv');leg=next(r for r in labels if r['feature']=='leg_shape')
        self.assertEqual(json.loads(leg['coords'])['bbox'],[10,20,30,60])
        color=json.loads(next(r['label'] for r in labels if r['feature']=='color'))
        self.assertEqual(color['priority'],1);self.assertEqual(len(color['rgb']),3)
        self.assertEqual(len(labels),14)

    def test_missing_required_region_blocks_verified_export(self):
        with self.assertRaisesRegex(ValueError,'leg_shape'):
            export_bundle([self.submitted(region=False)],[self.task],self.bundle,self.root)
        self.assertFalse(self.bundle.exists())

    def test_needs_review_can_have_missing_regions_and_does_not_patch_source(self):
        export_bundle([self.submitted(status='needs_review',fit='regular',region=False)],[self.task],self.bundle,self.root)
        self.assertEqual(merge([self.bundle],self.root,True)['source_cells'],0)
        self.assertEqual(read_csv(self.root/'data/raw/zara/scraped_products.csv')[0],self.base)

    def test_dry_run_then_apply_updates_same_row_and_is_idempotent(self):
        export_bundle([self.submitted(fit='regular')],[self.task],self.bundle,self.root)
        self.assertFalse(merge([self.bundle],self.root)['applied'])
        self.assertEqual(read_csv(self.root/'data/raw/zara/scraped_products.csv')[0],self.base)
        merge([self.bundle],self.root,True)
        merged=read_csv(self.root/'data/raw/zara/scraped_products.csv')
        self.assertEqual(len(merged),1);self.assertEqual(merged[0]['scraped_fit'],'regular')
        first=(self.root/'data/annotations/labels.csv').read_bytes()
        merge([self.bundle],self.root,True)
        self.assertEqual((self.root/'data/annotations/labels.csv').read_bytes(),first)

    def test_concurrent_source_edit_is_not_overwritten(self):
        export_bundle([self.submitted(fit='regular')],[self.task],self.bundle,self.root)
        changed=dict(self.base,scraped_fit='slim');write_csv(self.root/'data/raw/zara/scraped_products.csv',list(changed),[changed])
        with self.assertRaisesRegex(ValueError,'source changed'):merge([self.bundle],self.root,True)
        self.assertEqual(read_csv(self.root/'data/raw/zara/scraped_products.csv')[0]['scraped_fit'],'slim')

    def test_concurrent_label_edit_is_not_overwritten(self):
        export_bundle([self.submitted()],[self.task],self.bundle,self.root)
        path=self.root/'data/annotations/labels.csv';rows=read_csv(path);rows[0]['status']='verified';write_csv(path,LABEL_FIELDS,rows)
        before=path.read_bytes()
        with self.assertRaisesRegex(ValueError,'labels changed'):merge([self.bundle],self.root,True)
        self.assertEqual(path.read_bytes(),before)

    def test_geometry_shapes_and_bounds(self):
        for kind,value,expected in [
            ('polygon',{'points':[[10,10],[20,10],[20,30]]},'polygon'),
            ('ellipse',{'x':50,'y':50,'radiusX':10,'radiusY':20},'ellipse'),
            ('keypoint',{'x':50,'y':20},'point')]:
            self.assertEqual(geometry({'type':kind,'value':value})['type'],expected)
        with self.assertRaises(ValueError):geometry({'type':'rectangle','value':{'x':90,'y':5,'width':20,'height':10}})
        with self.assertRaises(ValueError):geometry({'type':'ellipse','value':{'x':5,'y':5,'radiusX':10,'radiusY':20}})

    def test_skips_drafts_cancelled_and_predictions(self):
        draft=copy.deepcopy(self.task);draft['annotations']=[{'was_cancelled':True,'result':[{}]}]
        with self.assertRaisesRegex(ValueError,'No submitted'):export_bundle([draft],[self.task],self.bundle,self.root)

    def test_two_conflicting_bundles_do_not_partially_apply(self):
        export_bundle([self.submitted(fit='regular')],[self.task],self.bundle,self.root)
        other=self.root/'other'
        export_bundle([self.submitted(fit='slim')],[self.task],other,self.root)
        with self.assertRaisesRegex(ValueError,'disagree|conflicting'):merge([self.bundle,other],self.root,True)
        self.assertEqual(read_csv(self.root/'data/raw/zara/scraped_products.csv')[0],self.base)

    def test_malformed_geometry_in_a_handoff_is_rejected(self):
        export_bundle([self.submitted()],[self.task],self.bundle,self.root)
        rows=read_csv(self.bundle/'labels.csv')
        next(r for r in rows if r['feature']=='leg_shape')['coords']='{"type":"rectangle","bbox":[99,5,30,10]}'
        write_csv(self.bundle/'labels.csv',LABEL_FIELDS,rows)
        with self.assertRaisesRegex(ValueError,'inside the image'):merge([self.bundle],self.root,True)

    def test_second_file_write_failure_restores_both_originals(self):
        from unittest.mock import patch
        export_bundle([self.submitted(fit='regular')],[self.task],self.bundle,self.root)
        a=self.root/'data/raw/zara/scraped_products.csv';b=self.root/'data/annotations/labels.csv'
        before=(a.read_bytes(),b.read_bytes());calls=[]
        def fail_second(*args):
            calls.append(args)
            if len(calls)==2:raise OSError('locked output')
            return write_csv(*args)
        with patch('src.annotation.merge.write_csv',side_effect=fail_second):
            with self.assertRaises(OSError):merge([self.bundle],self.root,True)
        self.assertEqual((a.read_bytes(),b.read_bytes()),before)


if __name__=='__main__':unittest.main()
