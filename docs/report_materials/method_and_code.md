# Method, architecture and implementation evidence

## Four original approaches

| Approach | Input/features | What is learned | Role |
|---|---|---|---|
| Classical | Handcrafted HSV, HOG and LBP features | SGD hinge-loss classification heads; regression for color | Non-deep baseline |
| Frozen ResNet-50 | ImageNet-pretrained image encoder, cached features | Attribute/output heads; encoder remains fixed | Transfer-learning baseline |
| Fine-tuned ResNet-50 | Same pretrained backbone and matched output heads | Progressive encoder unfreezing plus heads | Main learned model |
| GPT API | Image and structured attribute prompt | No project training; cached API inference | External multimodal reference |

The later localization pipeline is a refinement of the learned approach, not a fifth replacement for the original four-way comparison. Classical heads are not miniature neural networks. HOG represents edge/shape information, HSV represents color, and LBP represents local texture. See [model implementation](../../src/training/experiment_models.py) and the [historical common-subset figure](../figures/historical_8k/cell_28_01.png).

## Final B automatic pipeline

```mermaid
flowchart LR
    I[Input photograph] --> R[Frozen source 8K ResNet-50 router]
    R --> F[Predicted upper/lower family and candidate types]
    I --> D[Grounding DINO: separate type queries]
    F --> D
    D --> G[Confidence, geometry and family checks]
    G --> C[Accepted crop with 15% padding]
    G --> X[Full-image fallback if no reliable crop]
    C --> P[384 x 384 RGB padding and normalization]
    X --> P
    P --> B[Fine-tuned ResNet-50]
    B --> H[Shared 2048-dimensional representation]
    H --> A[10 categorical and 2 multilabel heads]
    H --> K[12 applicability outputs]
    H --> RGB[3 ranked RGB colors + 3 presence outputs]
```

This diagram describes the automatic evaluation input policy. User-confirmed or manually selected demo crops use a different assisted workflow and must not be described as the automatic benchmark. Ground-truth type, annotations and product text are not router inputs. The source model is frozen; the Final B attribute model starts from ImageNet rather than the earlier B checkpoint. Sources: [V2 policy](../pipeline_v2.md), [V3 protocol](../training_v3.md), [final wrapper](../../src/training/final_b.py).

## Progressive unfreezing

| Human-readable epoch | Trainable encoder parameters | Other behavior |
|---|---|---|
| 1–2 | None | Heads train; backbone BatchNorm statistics stay fixed |
| 3–5 | `layer4` | Heads continue training |
| 6 onward | All encoder parameters | BatchNorm running statistics still stay fixed |

The stages follow the zero-based `ep` variable in [training_v3.py](../../src/training/training_v3.py). Keeping BatchNorm layers in evaluation mode does not freeze every encoder parameter; affine parameters can still receive gradients when enabled. Learning rates follow a cosine schedule with a nonzero floor. See [optimizer and scheduler](../../src/training/experiment_models.py).

## Why effective-batch masking matters

Some photographs have a leg label while others do not. Averaging each micro-batch independently would give unequal weight to micro-batches containing different numbers of valid labels. V3 computes denominators across the full effective batch of 32, then accumulates micro-batch loss contributions using those same denominators. Weighted categorical loss uses the sum of target class weights; other terms use valid-element counts. This fixes the loss-normalization issue, not every source of cross-hardware numerical variation.

The objective combines weighted categorical cross-entropy, multilabel BCE, applicability BCE (coefficient 0.2), color-presence BCE (0.25) and Smooth L1 RGB regression (0.25). RGB regression applies only to known present colors. The aggregate is divided by the number of categorical plus multilabel tasks. See [exact loss implementation](../../src/training/training_v3.py).

## Short code excerpts

These are copied excerpts, not an alternative training script. Their surrounding source functions remain authoritative.

**Shared representation and output heads** — `AttributeModel.__init__`, [experiment_models.py](../../src/training/experiment_models.py):

```python
self.dropout = nn.Dropout(0.2)
self.heads = nn.ModuleDict({f: nn.Linear(2048, len(v)) for f, v in {**CATEGORIES, **MULTILABEL}.items()})
self.heads['applicability'] = nn.Linear(2048, len(FEATURES))
self.heads['rgb'] = nn.Linear(2048, 9)
self.heads['present'] = nn.Linear(2048, 3)
```

**Separate learning rates** — `neural_optimizer`, [experiment_models.py](../../src/training/experiment_models.py):

```python
return torch.optim.AdamW([
    {'params': model.heads.parameters(), 'lr': config['head_lr']},
    {'params': model.encoder.parameters(), 'lr': config['encoder_lr']},
], weight_decay=config['weight_decay'])
```

**Ignore unknown categorical targets and use the shared denominator** — `loss_for`, [training_v3.py](../../src/training/training_v3.py):

```python
indices=[i for i,r in enumerate(records) if r['targets']['categorical'][f] is not None]
if indices and normalizers[f]:
    y=torch.tensor([records[i]['targets']['categorical'][f] for i in indices],device=device)
    parts.append(F.cross_entropy(output[f][indices].float(),y,weight=weights[f],reduction='sum')/normalizers[f])
```

**Do not let cache construction change head initialization RNG** — `preserve_rng`, [training_v3.py](../../src/training/training_v3.py):

```python
python,numpy=random.getstate(),np.random.get_state()
try:
    with torch.random.fork_rng(devices=list(range(torch.cuda.device_count()))):yield
finally:random.setstate(python);np.random.set_state(numpy)
```

Use at most one of these excerpts in the main talk. The architecture diagram and masked-batch explanation usually communicate more than several code slides.
