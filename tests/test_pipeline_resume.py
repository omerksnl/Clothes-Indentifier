import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image, PngImagePlugin

from src.training.pipeline import atomic_json, file_sha, materialize_crop
from src.training.pipeline_resume import stable_input, seed_continuation, hardware_policy, LEGACY_IMPLEMENTATION


class ResumeTests(unittest.TestCase):
    def test_png_metadata_changes_bytes_but_not_verified_pixel_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'source.png'
            Image.new('RGB',(50,60),(10,20,30)).save(source)
            record=dict(photo_id='a',sha256=file_sha(source),image_path=str(source),targets={},verified=False,team_reviewed=True)
            entry=dict(image_sha256=record['sha256'],box=[0,0,40,40],status='cropped')
            first,proof=stable_input(record,entry,root/'crops')
            before=file_sha(first['image_path'])
            with Image.open(first['image_path']) as image:
                info=PngImagePlugin.PngInfo();info.add_text('metadata','different')
                image.save(first['image_path'],pnginfo=info,compress_level=1)
            self.assertNotEqual(before,file_sha(first['image_path']))
            after,newproof=stable_input(record,entry,root/'crops')
            self.assertEqual(first['sha256'],after['sha256']);self.assertEqual(proof,newproof)
            Image.new('RGB',(40,40),(200,0,0)).save(first['image_path'])
            with self.assertRaises(ValueError):stable_input(record,entry,root/'crops')

    def test_child_keeps_parent_epoch9_and_never_overwrites_parent(self):
        import torch
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);parent=root/'parent';parent.mkdir();stage=root/'child_initializing'
            config=dict(dataset_sha256='legacy',pipeline={'code_sha256':LEGACY_IMPLEMENTATION},epochs=25)
            cache=dict(protocol=config['pipeline'],sessions=[dict(status='complete',splits=['train','validation'],selected=2,new_boxes=2),
                                                          dict(status='complete',splits=['train','validation'],selected=2,new_boxes=0)])
            manifest={'train':[{'photo_id':'a'}],'validation':[{'photo_id':'b'}]}
            history=[dict(epoch=i,validation_macro_f1=.6) for i in range(1,10)]
            for name,value in [('run.json',config),('history.json',history),('hardware.json',{'gpu':'NVIDIA L4'}),
                               ('photo_ids.json',{'train':['a'],'validation':['b'],'test':['c']})]:atomic_json(parent/name,value)
            torch.save(dict(epoch=8,history=history,best=.6,model={'w':torch.tensor([1.])},optimizer={'state':'kept'}),parent/'last.pt')
            torch.save(dict(epoch=4,model={'w':torch.tensor([1.])},validation={'selection_macro_f1':.6}),parent/'best.pt')
            hashes={p.name:file_sha(p) for p in parent.iterdir()}
            seed_continuation(parent,stage,dict(config,dataset_sha256='pixels'),manifest,cache)
            state=torch.load(stage/'last.pt',weights_only=False)
            self.assertEqual(state['epoch'],8);self.assertEqual(state['optimizer'],{'state':'kept'})
            self.assertEqual(json.loads((stage/'continuation.json').read_text())['next_epoch'],10)
            self.assertEqual(hashes,{p.name:file_sha(p) for p in parent.iterdir()})
            with self.assertRaises(ValueError):seed_continuation(parent,root/'bad',dict(config,dataset_sha256='pixels',epochs=20),manifest,cache)

    def test_hardware_transition_is_scoped_and_preserves_history(self):
        from src.training import experiment_models as models
        original=models.prepare_hardware
        l4=dict(gpu='NVIDIA L4',precision='bfloat16',micro_batch=16)
        t4=dict(gpu='TESLA T4',precision='float16',micro_batch=8)
        with tempfile.TemporaryDirectory() as directory:
            run=Path(directory)
            (run/'last.pt').write_bytes(b'checkpoint')
            atomic_json(run/'continuation.json',{'parent':'old'})
            atomic_json(run/'hardware.json',l4);atomic_json(run/'history.json',[dict(l4,epoch=9)])
            with hardware_policy(True):
                models.prepare_hardware(run,t4);models.prepare_hardware(run,t4)
                with self.assertRaises(ValueError):models.prepare_hardware(run,dict(t4,micro_batch=4))
            self.assertIs(models.prepare_hardware,original)
            self.assertEqual(json.loads((run/'history.json').read_text())[0]['gpu'],'NVIDIA L4')
            self.assertEqual(len(json.loads((run/'hardware_transitions.json').read_text())),1)
