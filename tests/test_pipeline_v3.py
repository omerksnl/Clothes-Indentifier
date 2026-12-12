import copy
import tempfile
import unittest
from pathlib import Path

from PIL import Image


class PolicyV3Tests(unittest.TestCase):
    def test_prepare_cannot_generate_unconverted_v2_boxes(self):
        from src.training.pipeline_v3 import main
        with self.assertRaisesRegex(ValueError,'preparation cannot regenerate'):
            main(['prepare','--boxes-from','missing.json'])

    def test_policy_uses_predicted_family_and_preserves_parent(self):
        from src.training.pipeline_v3 import derive_cache
        with tempfile.TemporaryDirectory() as directory:
            image=Path(directory)/'image.png';Image.new('RGB',(100,120)).save(image)
            records={name:dict(image_path=str(image),sha256='same') for name in ('a','b')}
            entries={name:dict(status='cropped',box=[10,10,80,90],raw_box=[15,15,75,85],
                reason='v2',image_sha256='same',target_evidence={'family':family})
                for name,family in [('a','lower'),('b','upper')]}
            parent=dict(entries=entries,protocol={'v':2},coarse={},sessions=[])
            before=copy.deepcopy(parent)
            result=derive_cache(parent,{'v':3},'upper_only',records)
            self.assertEqual(result['entries']['a']['box'],[0,0,100,120])
            self.assertEqual(result['entries']['a']['status'],'fallback')
            self.assertEqual(result['entries']['b'],parent['entries']['b'])
            self.assertEqual(parent,before)
            self.assertEqual(derive_cache(parent,{'v':3},'v2',records)['entries'],parent['entries'])
            full=derive_cache(parent,{'v':3},'full_image',records)
            self.assertTrue(all(e['status']=='fallback' for e in full['entries'].values()))

    def test_changed_source_image_is_rejected(self):
        from src.training.pipeline_v3 import derive_cache
        parent=dict(entries={'a':dict(image_sha256='old')},protocol={},coarse={},sessions=[])
        with self.assertRaises(ValueError):derive_cache(parent,{},'v2',{'a':{'sha256':'new'}})

    def test_cli_reuses_parent_cache_and_records_new_objective(self):
        import hashlib,json
        from contextlib import ExitStack
        from types import SimpleNamespace
        from unittest.mock import patch
        from src.training import pipeline as old,pipeline_v2 as v2,pipeline_v3 as v3
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);source=root/'source';source.mkdir();output=root/'v3'
            image=root/'photo.png';Image.new('RGB',(100,120),(50,60,70)).save(image)
            sha=hashlib.sha256(image.read_bytes()).hexdigest()
            (source/'best.pt').write_bytes(b'weights');(source/'splits.json').write_text('{}')
            records={s:[dict(photo_id=s,image_path=str(image),sha256=sha,targets={},
                verified=False,team_reviewed=True,presentation='model',source='fixture')] for s in ('train','validation','test')}
            config={'packages':{},'seed':423}
            with ExitStack() as stack:
                def fixed_router(args):
                    self.assertEqual(args.seed,423)
                    return records,source,config
                stack.enter_context(patch.object(old,'load_source',side_effect=fixed_router))
                stack.enter_context(patch('src.training.pipeline.importlib.metadata.version',return_value='1.0'))
                stack.enter_context(patch('torch.cuda.is_available',return_value=True))
                training=stack.enter_context(patch('src.training.training_v3.train_neural'))
                with v2.routing_v2():
                    protocol=old.protocol(SimpleNamespace(source_output=source,padding=.15,margin=.15),records,source,config)
                parent=root/'parent.json'
                old.atomic_json(parent,dict(protocol=protocol,coarse={},sessions=[],entries={s:dict(
                    image_sha256=sha,status='cropped',box=[10,10,80,90],raw_box=[15,15,75,85],
                    reason='v2',target_evidence={'family':'lower'}) for s in ('train','validation')}))
                before=parent.read_bytes()
                args=['--root',str(root),'--source-output',str(source),'--output',str(output),
                    '--crop-cache',str(root/'crops'),'--tag','test','--boxes-from',str(parent),'--crop-policy','upper_only']
                v3.main(['train']+args+['--seed','466'])
                run=output/'finetune_seed466_test';saved=json.loads((run/'run.json').read_text())
                self.assertEqual(saved['seed'],466)
                self.assertEqual(saved['training_seed'],466)
                self.assertEqual(saved['source_seed'],423)
                self.assertEqual(training.call_args.args[-1]['seed'],466)
                self.assertEqual(saved['training_objective'],'effective-batch-masked-means-v1')
                self.assertEqual(saved['training_v3_sha256'],v3.training_signature())
                self.assertEqual(saved['pipeline']['v3_policy'],'upper_only')
                self.assertEqual(training.call_count,1)
                self.assertEqual(before,parent.read_bytes())
                (run/'best.pt').write_bytes(b'weights');(run/'training_summary.json').write_text('{}')
                saved['training_v3_sha256']='changed';old.atomic_json(run/'run.json',saved)
                with self.assertRaisesRegex(ValueError,'implementation changed'):v3.main(['evaluate']+args+['--seed','466'])
                second=args.copy();second[second.index('--output')+1]=str(root/'v3_seed2026')
                v3.main(['train']+second+['--training-seed','2026','--source-seed','423'])
                saved_second=json.loads((root/'v3_seed2026/finetune_seed2026_test/run.json').read_text())
                self.assertEqual((saved_second['seed'],saved_second['training_seed'],saved_second['source_seed']),(2026,2026,423))
                self.assertEqual(saved_second['pipeline'],saved['pipeline'])
                self.assertEqual(training.call_args.args[-1]['seed'],2026)
                self.assertEqual(before,parent.read_bytes())
