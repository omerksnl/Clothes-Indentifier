"""Independent encoder, attention and loss-balancing experiments.

All retain ImageDataset's 384px padding and ImageNet normalization. The encoder
variant retains its pretrained pooling/normalization and adds a 768->2048 adapter;
it is therefore a backbone/interface change, not a pure backbone-only ablation.
"""
from __future__ import annotations

import torch
from torch import nn

from .experiment_data import CATEGORIES, MULTILABEL, FEATURES
from .experiment_models import AttributeModel


class _Stages:
    """V3 schedule; BatchNorm statistics stay frozen even after model.train()."""

    def set_stage(self, epoch: int):
        for name, parameter in self.encoder.named_parameters():
            parameter.requires_grad_(epoch >= 5 or (epoch >= 2 and self._last_stage(name)))
        self._freeze_batchnorm()

    def _last_stage(self, name):
        return name.startswith('layer4.')

    def _freeze_batchnorm(self):
        for module in self.encoder.modules():
            if isinstance(module, nn.modules.batchnorm._BatchNorm):
                module.eval()

    def train(self, mode=True):
        super().train(mode)
        self._freeze_batchnorm()
        return self

    def gradnorm_probe(self):
        return None


class GradNormModel(_Stages, AttributeModel):
    """Exactly the baseline architecture; task weights belong to the trainer."""

    def __init__(self, pretrained=True):
        super().__init__(encoder=True, pretrained=pretrained)
        self.model_metadata = {'encoder': 'torchvision.resnet50.IMAGENET1K_V2',
                               'pooling': 'global_mean', 'architecture': 'baseline'}
        self.set_stage(0)

    def gradnorm_probe(self):
        parameter = self.encoder.layer4[-1].conv3.weight
        return parameter if parameter.requires_grad else None


class AttentionModel(_Stages, AttributeModel):
    def __init__(self, pretrained=True):
        # Preserve the baseline encoder and head construction / RNG order.
        super().__init__(encoder=True, pretrained=pretrained)
        self.attention = nn.Conv2d(2048, len(self.heads), kernel_size=1)
        nn.init.zeros_(self.attention.weight)
        nn.init.zeros_(self.attention.bias)
        self.capture_attention = False
        self.latest_attention = None
        self.model_metadata = {'encoder': 'torchvision.resnet50.IMAGENET1K_V2',
                               'pooling': '0.5 * (per_head_spatial_attention + global_mean)',
                               'attention_heads': list(self.heads)}
        self.set_stage(0)

    def forward(self, x):
        encoder = self.encoder
        x = encoder.maxpool(encoder.relu(encoder.bn1(encoder.conv1(x))))
        x = encoder.layer4(encoder.layer3(encoder.layer2(encoder.layer1(x))))
        logits = self.attention(x)
        attention = logits.flatten(2).float().softmax(dim=-1)
        self.latest_attention = (attention.detach().reshape_as(logits)
                                 if self.capture_attention else None)
        # B*heads*HW and B*heads*C only; never B*heads*C*H*W.
        local = torch.einsum('bks,bcs->bkc', attention.to(x.dtype), x.flatten(2))
        global_features = x.mean(dim=(-2, -1))
        fused = .5 * (local + global_features.unsqueeze(1))
        # The baseline shares one dropped feature vector across all heads.
        mask = self.dropout(torch.ones_like(global_features))
        fused = fused * mask.unsqueeze(1)
        return {name: head(fused[:, i]) for i, (name, head) in enumerate(self.heads.items())}


class EncoderModel(_Stages, nn.Module):
    def __init__(self, pretrained=True):
        super().__init__()
        import timm  # Colab dependency: timm==1.0.15; no import-time downloads.

        self.encoder = timm.create_model(
            'convnextv2_tiny.fcmae_ft_in1k', pretrained=pretrained,
            num_classes=0)
        cfg = self.encoder.pretrained_cfg
        expected = {'mean': (.485, .456, .406), 'std': (.229, .224, .225)}
        for key, values in expected.items():
            actual = tuple(cfg.get(key, ()))
            if len(actual) != len(values) or any(abs(a - b) > 1e-6 for a, b in zip(actual, values)):
                raise ValueError(f'ConvNeXt {key}={actual} differs from baseline {values}; '
                                 'baseline preprocessing must not change silently.')
        if self.encoder.num_features != 768:
            raise ValueError('Expected ConvNeXt V2 Tiny embedding with 768 channels.')
        self.dropout = nn.Dropout(.2)
        self.heads = nn.ModuleDict({f: nn.Linear(2048, len(v))
                                    for f, v in {**CATEGORIES, **MULTILABEL}.items()})
        self.heads['applicability'] = nn.Linear(2048, len(FEATURES))
        self.heads['rgb'] = nn.Linear(2048, 9)
        self.heads['present'] = nn.Linear(2048, 3)
        # Outside .encoder: always trainable at the trainer's head learning rate.
        self.adapter = nn.Linear(768, 2048)
        self.model_metadata = {
            'encoder': 'timm/convnextv2_tiny.fcmae_ft_in1k', 'timm_version': timm.__version__,
            'pretrained_cfg': dict(cfg), 'interface': 'pretrained global pooling/head normalization + Linear(768,2048)',
            'preprocessing': {'size': 384, 'resize': 'ImageOps.pad, bilinear', **expected},
            'preprocessing_note': 'Baseline 384px padding retained; checkpoint recommends '
                                  '224px input / 288px test with bicubic crop.',
        }
        if not any(self._last_stage(name) for name, _ in self.encoder.named_parameters()):
            raise ValueError('ConvNeXt feature wrapper lacks the expected last encoder stage.')
        self.set_stage(0)

    def _last_stage(self, name):
        return name.startswith(('stages.3.', 'head.norm.'))

    def forward(self, x):
        x = self.encoder(x)
        if x.ndim != 2 or x.shape[1] != 768:
            raise ValueError('Expected normalized ConvNeXt embeddings with 768 channels.')
        features = self.dropout(self.adapter(x))
        return {name: head(features) for name, head in self.heads.items()}


def build_model(config, pretrained: bool):
    variant = config['variant'] if isinstance(config, dict) else config.variant
    models = {'encoder': EncoderModel, 'attention': AttentionModel, 'gradnorm': GradNormModel}
    if variant not in models:
        raise ValueError(f'Unknown improvement variant: {variant!r}')
    return models[variant](pretrained=pretrained)
