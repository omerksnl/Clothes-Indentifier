import unittest

from PIL import Image

from src.training import pipeline as old


def probabilities(kind):
    return {k: .9 if k == kind else .02 for k in old.QUERIES}


def detection(kind, box=None, label=None, crop_kind=None, score=.8):
    return dict(box=box or [15, 10, 85, 60], score=score,
                label=old.QUERIES[kind] if label is None else label,
                query_kind=kind, crop_probabilities=probabilities(crop_kind or kind))


class RoutingV2Tests(unittest.TestCase):
    def selector(self):
        from src.training.pipeline_v2 import select_box
        return select_box

    def test_other_garment_is_not_a_replacement_for_missing_target(self):
        result=self.selector()([detection('sweatshirt')], probabilities('sweatpants'), (100,100))
        self.assertEqual(result['status'],'fallback')

    def test_combined_upper_lower_phrase_is_rejected(self):
        result=self.selector()([detection('sweatpants',label='sweatpants sweatshirt')],
                               probabilities('sweatpants'),(100,100))
        self.assertEqual(result['status'],'fallback')

    def test_crop_disagreement_is_rejected(self):
        result=self.selector()([detection('sweatpants',crop_kind='sweatshirt')],
                               probabilities('sweatpants'),(100,100))
        self.assertEqual(result['status'],'fallback')

    def test_agreeing_crop_keeps_wider_context(self):
        result=self.selector()([detection('shirt')],probabilities('shirt'),(100,100))
        self.assertEqual(result['status'],'cropped')
        self.assertEqual(result['box'],[4,2,96,68])

    def test_two_different_targets_fall_back(self):
        boxes=[detection('shirt',[0,5,40,90]),detection('shirt',[60,5,100,90],score=.79)]
        self.assertEqual(self.selector()(boxes,probabilities('shirt'),(100,100))['status'],'fallback')

    def test_sliver_is_not_a_whole_garment(self):
        result=self.selector()([detection('trousers',[0,10,100,18])],probabilities('trousers'),(100,100))
        self.assertEqual(result['status'],'fallback')

    def test_inference_needs_no_ground_truth_fields(self):
        result=self.selector()([detection('shirt')],probabilities('shirt'),(100,100))
        self.assertEqual(result['status'],'cropped')

    def test_negligible_alternative_in_same_family_is_not_selected(self):
        result=self.selector()([detection('sweater')],probabilities('shirt'),(100,100))
        self.assertEqual(result['status'],'fallback')

    def test_empty_or_unrecognized_label_is_rejected(self):
        for bad in ('', '.', 'sweat'):
            result=self.selector()([detection('shirt',label=bad)],probabilities('shirt'),(100,100))
            self.assertEqual(result['status'],'fallback')

    def test_out_of_bounds_box_is_clamped_before_verification(self):
        import torch
        from types import SimpleNamespace
        from src.training.pipeline_v2 import VerifiedDetector
        class Inputs(dict):
            input_ids=torch.tensor([[1,2]])
            def to(self,device):return self
        class Processor:
            def __call__(self,**kwargs):return Inputs()
            def post_process_grounded_object_detection(self,*args,**kwargs):
                return [dict(boxes=torch.tensor([[-20,-10,120,80]]),scores=torch.tensor([.8]),text_labels=['shirt'])]
        seen=[]
        detector=VerifiedDetector.__new__(VerifiedDetector)
        detector.processor=Processor();detector.model=lambda **kwargs:SimpleNamespace()
        detector.padding=.15
        detector.crop_probabilities=lambda image,boxes:(seen.extend(boxes) or [probabilities('shirt') for b in boxes])
        result=detector(Image.new('RGB',(100,100)),probabilities('shirt'))
        self.assertEqual(result[0]['box'],[0.,0.,100.,80.])
        self.assertEqual(seen,[[0,0,100,92]])

    def test_separate_prompts_keep_query_provenance(self):
        import torch
        from types import SimpleNamespace
        from src.training.pipeline_v2 import VerifiedDetector
        class Inputs(dict):
            input_ids=torch.tensor([[1,2]])
            def to(self,device):return self
        class Processor:
            def __init__(self):self.prompts=[]
            def __call__(self,**kwargs):
                self.prompts.append(kwargs['text']);return Inputs()
            def post_process_grounded_object_detection(self,*args,**kwargs):
                return [dict(boxes=torch.tensor([[15,10,85,60]]),scores=torch.tensor([.8]),text_labels=['shirt'])]
        detector=VerifiedDetector.__new__(VerifiedDetector)
        detector.processor=Processor();detector.model=lambda **kwargs:SimpleNamespace()
        detector.padding=.15
        detector.crop_probabilities=lambda image,boxes:[probabilities('shirt') for b in boxes]
        p={k:.025 for k in old.QUERIES};p.update(shirt=.6,tshirt=.3)
        result=detector(Image.new('RGB',(100,100)),p)
        self.assertEqual(detector.processor.prompts,['shirt .','t-shirt .'])
        self.assertEqual({c['query_kind'] for c in result},{'shirt','tshirt'})

    def test_v2_hooks_restore_and_old_cache_is_incompatible(self):
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from unittest.mock import patch
        from src.training.pipeline_v2 import routing_v2
        functions={k:getattr(old,k) for k in ('protocol','load_source','select_box','GarmentDetector')}
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)
            (path/'splits.json').write_text('{}');(path/'best.pt').write_bytes(b'checkpoint')
            args=SimpleNamespace(source_output=path,padding=.15,margin=.15)
            records={s:[dict(photo_id=s,sha256=s,targets={},verified=False,team_reviewed=True)]
                     for s in ('train','validation','test')}
            with patch('src.training.pipeline.importlib.metadata.version',return_value='synthetic'):
                original=old.protocol(args,records,path,{})
                with self.assertRaisesRegex(RuntimeError,'stop'):
                    with routing_v2():
                        current=old.protocol(args,records,path,{})
                        self.assertNotEqual(current['code_sha256'],original['code_sha256'])
                        old.atomic_json(path/'boxes.json',old.open_cache(path/'boxes.json',original))
                        with self.assertRaises(ValueError):old.open_cache(path/'boxes.json',current)
                        raise RuntimeError('stop')
        self.assertEqual(functions,{k:getattr(old,k) for k in functions})

    def test_cli_prepare_and_train_freeze_pixel_inputs_in_separate_output(self):
        from src.training import experiment_models
        import tempfile
        import hashlib
        import json
        from contextlib import ExitStack
        from pathlib import Path
        from unittest.mock import patch
        from src.training.pipeline_v2 import main
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'source';source.mkdir();output=root/'v2'
            image=root/'image.png';Image.new('RGB',(100,100),(20,40,60)).save(image)
            (source/'splits.json').write_text('{}');(source/'best.pt').write_bytes(b'source checkpoint')
            records={s:[dict(photo_id=s,image_path=str(image),sha256=hashlib.sha256(image.read_bytes()).hexdigest(),
                targets={},verified=False,team_reviewed=True,presentation='model',source='synthetic')]
                for s in ('train','validation','test')}
            def coarse(members,checkpoint,cache,*args):
                for r in members:cache['coarse'][r['photo_id']]=dict(image_sha256=r['sha256'],
                    probabilities=probabilities('shirt'),batch_average_compute_seconds=0)
            args=['--root',str(root),'--source-output',str(source),'--output',str(output),
                  '--crop-cache',str(root/'crops'),'--tag','v2']
            with ExitStack() as stack:
                stack.enter_context(patch.object(old,'load_source',return_value=(records,source,{'packages':{}})))
                stack.enter_context(patch.object(old,'source_probabilities',side_effect=coarse))
                stack.enter_context(patch('src.training.pipeline.importlib.metadata.version',return_value='synthetic'))
                stack.enter_context(patch('src.training.pipeline_v2.VerifiedDetector',
                    return_value=lambda image,p:[detection('shirt')]))
                stack.enter_context(patch('torch.cuda.is_available',return_value=True))
                stack.enter_context(patch('src.training.experiment_models.gpu_profile',return_value={'micro_batch':2}))
                training=stack.enter_context(patch('src.training.experiment_models.train_neural'))
                main(['prepare']+args)
                main(['train']+args)
                manifest=(output/'finetune_seed423_v2'/'input_manifest.json').read_bytes()
                main(['train']+args)
                self.assertEqual(training.call_count,2)
                self.assertEqual((output/'finetune_seed423_v2'/'input_manifest.json').read_bytes(),manifest)
                config=json.loads((output/'finetune_seed423_v2'/'run.json').read_text())
                self.assertEqual(config['pipeline']['version'],2)
                self.assertEqual(config['input_schema'],'rgb-pixels-v1')
                self.assertFalse((source/'boxes.json').exists())
