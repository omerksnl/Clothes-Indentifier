import unittest
import json
import tempfile
import io
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import torch


class TrainingParameterTests(unittest.TestCase):
    def test_resume_rejects_changed_hardware_before_overwriting_evidence(self):
        from src.training.experiment_models import prepare_hardware
        profile = dict(device='cuda', gpu='TESLA T4', precision='float16', micro_batch=8)
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            prepare_hardware(folder, profile)
            (folder / 'last.pt').write_bytes(b'checkpoint')
            before = (folder / 'hardware.json').read_bytes()
            with self.assertRaisesRegex(ValueError, 'hardware'):
                prepare_hardware(folder, dict(profile, gpu='NVIDIA L4'))
            self.assertEqual((folder / 'hardware.json').read_bytes(), before)
            self.assertEqual((folder / 'last.pt').read_bytes(), b'checkpoint')
            prepare_hardware(folder, profile)
            (folder / 'history.json').write_text(json.dumps([dict(profile, gpu='NVIDIA L4')]))
            with self.assertRaisesRegex(ValueError, 'hardware'):
                prepare_hardware(folder, profile)

    def test_cli_passes_hyperparameters_and_rejects_invalid_values(self):
        from src.training.experiment import main
        with patch('src.training.experiment.train') as train:
            main(['train', '--head-lr', '0.0003', '--encoder-lr', '0.00003', '--weight-decay', '0.001'])
            args = train.call_args.args[0]
            self.assertEqual((args.head_lr, args.encoder_lr, args.weight_decay), (.0003, .00003, .001))
        for flag, value in [('--head-lr', '0'), ('--encoder-lr', 'nan'), ('--weight-decay', '-1')]:
            with self.subTest(flag=flag), patch('src.training.experiment.train') as train:
                with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                    main(['train', flag, value])
                train.assert_not_called()

    def test_optimizer_and_schedule_keep_trial_parameters(self):
        from src.training.experiment_models import neural_optimizer, schedule_learning_rates
        model = SimpleNamespace(heads=torch.nn.Linear(2, 1), encoder=torch.nn.Identity())
        config = dict(head_lr=.0003, encoder_lr=.00003, weight_decay=.001, epochs=25)
        optimizer = neural_optimizer(model, config)
        self.assertEqual([g['lr'] for g in optimizer.param_groups], [.0003, .00003])
        self.assertTrue(all(g['weight_decay'] == .001 for g in optimizer.param_groups))
        schedule_learning_rates(optimizer, config, 10)
        self.assertAlmostEqual(optimizer.param_groups[0]['lr'] / optimizer.param_groups[1]['lr'], 10.)
        self.assertLess(optimizer.param_groups[0]['lr'], .0003)

    def test_t4_uses_fp16_even_when_bf16_emulation_is_supported(self):
        from src.training.experiment_models import gpu_profile
        with patch('torch.cuda.is_available', return_value=True), \
             patch('torch.cuda.get_device_name', return_value='TESLA T4'), \
             patch('torch.cuda.get_device_capability', return_value=(7, 5)), \
             patch('torch.cuda.get_device_properties', return_value=SimpleNamespace(total_memory=16 * 2**30)), \
             patch('torch.cuda.is_bf16_supported', return_value=True):
            self.assertEqual(gpu_profile()['precision'], 'float16')
        with patch('torch.cuda.is_available', return_value=True), \
             patch('torch.cuda.get_device_name', return_value='NVIDIA L4'), \
             patch('torch.cuda.get_device_capability', return_value=(8, 9)), \
             patch('torch.cuda.get_device_properties', return_value=SimpleNamespace(total_memory=24 * 2**30)), \
             patch('torch.cuda.is_bf16_supported', return_value=True):
            self.assertEqual(gpu_profile()['precision'], 'bfloat16')


if __name__ == '__main__':
    unittest.main()
