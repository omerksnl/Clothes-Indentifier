"""Reusable inference adapter for Clothes-Identifier full-image and v2 crop models."""
from __future__ import annotations

import hashlib
import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageOps, UnidentifiedImageError

from src.annotation.schema import TITLES_TR, VALUES_TR
from src.training import pipeline as legacy_pipeline
from src.training import pipeline_v2
from src.training.experiment_data import CATEGORIES, FEATURES, MULTILABEL
from src.training.experiment_models import AttributeModel, IMAGE_SIZE, decode
from app.targeting import manual_box

MAX_IMAGE_PIXELS = 40_000_000
MAX_FILE_BYTES = 25 * 1024 * 1024
ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.bmp'}

FALLBACK_REASONS_TR = {
    'user_box': 'Kullanıcının seçtiği kutu, ek pay olmadan kullanıldı',
    'low_type_confidence': 'Tür tahmini güveni düşük (tam görüntü kullanıldı)',
    'uncertain_upper_lower': 'Üst/alt kıyafet ayrımı belirsiz (tam görüntü kullanıldı)',
    'no_verified_target': 'Doğrulanmış hedef kutu bulunamadı (tam görüntü kullanıldı)',
    'ambiguous_target': 'Birden fazla olası hedef var (tam görüntü kullanıldı)',
    'box_covers_full_image': 'Seçilen kutu görüntünün neredeyse tamamını kaplıyor (tam görüntü kullanıldı)',
    'separate_query_and_crop_agreement': 'Ayrı tür sorgusu ve kırpım doğrulaması eşleşti',
}


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def resolve_device(device: str = 'auto'):
    import torch

    requested = (device or 'auto').strip().lower()
    if requested == 'auto':
        return torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    if requested == 'cuda':
        if not torch.cuda.is_available():
            raise RuntimeError('CUDA GPU bulunamadı; CPU modu seçin veya GPU sürücüsünü kontrol edin.')
        return torch.device('cuda')
    if requested == 'cpu':
        return torch.device('cpu')
    raise ValueError(f'Desteklenmeyen cihaz: {device} (auto, cpu veya cuda kullanın).')


def load_rgb_image(image_or_path: str | Path | Image.Image) -> Image.Image:
    """Load an uploaded image safely with EXIF orientation and RGB conversion."""
    if isinstance(image_or_path, Image.Image):
        im = ImageOps.exif_transpose(image_or_path).convert('RGB')
        if im.width * im.height > MAX_IMAGE_PIXELS:
            raise ValueError(f'Görsel çözünürlüğü çok yüksek ({im.width}x{im.height}). Daha küçük bir fotoğraf yükleyin.')
        return im
    path = Path(image_or_path)
    if not path.is_file():
        raise FileNotFoundError(f'Görsel dosyası bulunamadı: {path}')
    if path.suffix.lower() and path.suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ValueError(f'Desteklenmeyen dosya uzantısı ({path.suffix}). JPG, PNG, WEBP veya BMP yükleyin.')
    if path.stat().st_size > MAX_FILE_BYTES:
        raise ValueError('Görsel dosyası 25 MB sınırını aşıyor. Daha küçük bir dosya yükleyin.')
    try:
        with Image.open(path) as source:
            source.load()
            if source.width * source.height > MAX_IMAGE_PIXELS:
                raise ValueError(f'Görsel çözünürlüğü çok yüksek ({source.width}x{source.height}).')
            return ImageOps.exif_transpose(source).convert('RGB')
    except UnidentifiedImageError as exc:
        raise ValueError('Dosya geçerli bir görsel olarak okunamadı (bozuk veya desteklenmeyen biçim).') from exc
    except OSError as exc:
        raise ValueError(f'Görsel okunurken hata oluştu: {exc}') from exc


def preprocess_pil(image: Image.Image):
    """Exact match for experiment_models.full_image + ImageDataset.__getitem__."""
    from torchvision.transforms import functional as TF

    padded = ImageOps.pad(image, (IMAGE_SIZE, IMAGE_SIZE), method=Image.Resampling.BILINEAR, color=(245, 245, 245))
    return TF.normalize(TF.to_tensor(padded), [.485, .456, .406], [.229, .224, .225])


def validate_run_dir(run_dir: str | Path, expected_mode: str | None = None) -> tuple[Path, Path, dict[str, Any]]:
    """Validate run.json and best.pt exist and match current AttributeModel contract."""
    run = Path(run_dir).expanduser().resolve()
    missing = [name for name in ('run.json', 'best.pt') if not (run / name).is_file()]
    if missing:
        raise FileNotFoundError(
            f'Model klasöründe gerekli dosyalar eksik ({run}): {", ".join(missing)}. '
            'Çalıştırmak için run.json ve best.pt dosyalarını aynı klasöre yerleştirin.'
        )
    try:
        config = json.loads((run / 'run.json').read_text(encoding='utf-8'))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f'run.json okunamadı ({run / "run.json"}): {exc}') from exc

    method = config.get('method')
    if method not in ('finetune', 'frozen'):
        raise ValueError(f'Desteklenmeyen model yöntemi: {method!r} (yalnız finetune veya frozen desteklenir).')
    if config.get('image_size') != IMAGE_SIZE:
        raise ValueError(f'Girdi boyutu uyuşmuyor: run.json={config.get("image_size")}, beklenen={IMAGE_SIZE}.')
    if config.get('classes') != CATEGORIES or config.get('multilabel') != MULTILABEL:
        raise ValueError('run.json içindeki sınıf listesi veya sırası mevcut model tanımıyla (CATEGORIES/MULTILABEL) uyuşmuyor.')

    pipeline_meta = config.get('pipeline')
    is_crop = isinstance(pipeline_meta, dict)
    if expected_mode == 'full' and is_crop:
        raise ValueError('Tam görüntü yuvasına kırpılmış pipeline modeli verildi. B gibi V2 kırpım modelleri --crop-model-dir ile verilmelidir.')
    if expected_mode == 'crop_v2':
        version = pipeline_meta.get('version') if is_crop else None
        v3_policy = pipeline_meta.get('v3_policy') if is_crop else None
        valid_v2 = version == 2
        valid_v3_b = version == 3 and v3_policy == 'v2'
        if not (valid_v2 or valid_v3_b):
            raise ValueError(
                'Kırpma yuvası yalnız V2 kırpım politikasıyla eğitilmiş modelleri kabul eder '
                f'(pipeline.version=2 veya version=3 + v3_policy=v2; verilen: version={version!r}, v3_policy={v3_policy!r}).'
            )
    return run, run / 'best.pt', config


def _checkpoint_signature(run: Path, checkpoint: Path, device: str) -> tuple[str, int, int, str]:
    st_ckpt = checkpoint.stat()
    st_cfg = (run / 'run.json').stat()
    return (str(run), st_ckpt.st_mtime_ns, st_cfg.st_mtime_ns, device)


def _format_prediction(output: dict[str, Any], decoded: dict[str, Any]) -> dict[str, Any]:
    """Convert raw model tensors + decode() output into Turkish structured fields."""
    import torch

    garment_probs = output['garment_type'].float().softmax(-1)[0].cpu().tolist()
    garment_idx = decoded['categorical']['garment_type']
    garment_code = CATEGORIES['garment_type'][garment_idx]
    garment_tr = VALUES_TR.get(garment_code, garment_code)
    garment_score = float(garment_probs[garment_idx])

    app_scores = output['applicability'].float().sigmoid()[0].cpu().tolist()
    app_score_by_feat = dict(zip(FEATURES, app_scores))

    attributes = []
    for feature in FEATURES:
        if feature == 'garment_type':
            continue
        title = TITLES_TR.get(feature, feature)
        applicable = decoded['applicability'][feature]
        if applicable == 0:
            attributes.append({
                'feature': feature,
                'title_tr': title,
                'status': 'not_applicable',
                'status_tr': VALUES_TR['not_applicable'],
                'value_codes': [],
                'value_tr': '—',
                'raw_score': round(float(1.0 - app_score_by_feat[feature]), 3),
            })
            continue
        if feature in CATEGORIES:
            probs = output[feature].float().softmax(-1)[0].cpu().tolist()
            idx = decoded['categorical'][feature]
            code = CATEGORIES[feature][idx]
            attributes.append({
                'feature': feature,
                'title_tr': title,
                'status': 'applicable',
                'status_tr': 'Uygulanır',
                'value_codes': [code],
                'value_tr': VALUES_TR.get(code, code),
                'raw_score': round(float(probs[idx]), 3),
            })
        else:
            probs = output[feature].float().sigmoid()[0].cpu().tolist()
            bits = decoded['multilabel'][feature]
            active = [(MULTILABEL[feature][i], float(probs[i])) for i, b in enumerate(bits) if b == 1]
            if active:
                codes = [c for c, _ in active]
                labels = ', '.join(VALUES_TR.get(c, c) for c in codes)
                score_val = max(s for _, s in active)
                status_tr = 'Uygulanır'
            else:
                codes = []
                labels = 'Belirlenemedi (eşik altı)'
                score_val = max(probs) if probs else 0.0
                status_tr = 'Uygulanır (belirsiz)'
            attributes.append({
                'feature': feature,
                'title_tr': title,
                'status': 'applicable',
                'status_tr': status_tr,
                'value_codes': codes,
                'value_tr': labels,
                'raw_score': round(float(score_val), 3),
            })

    colors = []
    for rank in range(3):
        if decoded['present'][rank] == 1:
            rgb_int = [int(round(max(0.0, min(1.0, c)) * 255)) for c in decoded['rgb'][rank]]
            hex_code = '#{:02X}{:02X}{:02X}'.format(*rgb_int)
            colors.append({'rank': rank + 1, 'rgb': rgb_int, 'hex': hex_code})

    return {
        'garment_type_code': garment_code,
        'garment_type_tr': garment_tr,
        'garment_raw_score': round(garment_score, 3),
        'garment_probabilities': dict(zip(CATEGORIES['garment_type'], garment_probs)),
        'attributes': attributes,
        'colors': colors,
    }


@dataclass
class LoadedModel:
    run_dir: Path
    checkpoint_path: Path
    config: dict[str, Any]
    device: Any
    model: Any
    frozen_encoder: Any
    epoch: int | None
    checkpoint_sha256: str


class AttributePredictor:
    """Loads and caches a validated AttributeModel (finetune or frozen) for CPU/GPU inference."""

    def __init__(self, run_dir: str | Path, device: str = 'auto', expected_mode: str | None = 'full'):
        import torch
        from torchvision.models import ResNet50_Weights, resnet50

        run, ckpt_path, config = validate_run_dir(run_dir, expected_mode=expected_mode)
        dev = resolve_device(device)
        frozen = config['method'] == 'frozen'
        model = AttributeModel(encoder=not frozen, pretrained=False)
        state = torch.load(ckpt_path, map_location='cpu', weights_only=False)
        if not isinstance(state, dict) or 'model' not in state:
            raise ValueError(f'Checkpoint biçimi geçersiz ({ckpt_path}): "model" anahtarı bulunamadı.')
        try:
            model.load_state_dict(state['model'], strict=True)
        except RuntimeError as exc:
            raise ValueError(f'Checkpoint ağırlıkları AttributeModel ({config["method"]}) mimarisiyle uyuşmuyor: {exc}') from exc
        model = model.to(dev).eval()

        frozen_encoder = None
        if frozen:
            enc = resnet50(weights=ResNet50_Weights.IMAGENET1K_V2)
            enc.fc = torch.nn.Identity()
            frozen_encoder = enc.to(dev).eval()

        self.loaded = LoadedModel(
            run_dir=run,
            checkpoint_path=ckpt_path,
            config=config,
            device=dev,
            model=model,
            frozen_encoder=frozen_encoder,
            epoch=state.get('epoch'),
            checkpoint_sha256=file_sha256(ckpt_path),
        )
        self.signature = _checkpoint_signature(run, ckpt_path, str(dev))

    def predict_pil(self, image: Image.Image) -> dict[str, Any]:
        import torch

        started = time.perf_counter()
        tensor = preprocess_pil(image).unsqueeze(0).to(self.loaded.device)
        with torch.inference_mode():
            features = self.loaded.frozen_encoder(tensor) if self.loaded.frozen_encoder is not None else tensor
            output = self.loaded.model(features)
        decoded = decode(output)[0]
        result = _format_prediction(output, decoded)
        if self.loaded.device.type == 'cuda':
            torch.cuda.synchronize()
        pipeline_meta = self.loaded.config.get('pipeline') if isinstance(self.loaded.config.get('pipeline'), dict) else None
        result.update({
            'elapsed_seconds': round(time.perf_counter() - started, 3),
            'device': str(self.loaded.device),
            'mode': 'crop_v2' if pipeline_meta else 'full_image',
            'input_used': 'Tam görüntü',
            'input_image': image,
            'overlay_image': image,
            'routing': None,
            'model_info': {
                'run_dir': str(self.loaded.run_dir),
                'method': self.loaded.config['method'],
                'epoch': (self.loaded.epoch + 1) if isinstance(self.loaded.epoch, int) else None,
                'checkpoint_sha256': self.loaded.checkpoint_sha256[:12],
                'pipeline_version': pipeline_meta.get('version') if pipeline_meta else None,
                'v3_policy': pipeline_meta.get('v3_policy') if pipeline_meta else None,
            },
        })
        return result


class PipelineV2Predictor:
    """Runs the exact pipeline_v2 routing protocol (separate queries + crop verification + fallback) on GPU or CPU."""

    def __init__(self, source_run_dir: str | Path, crop_run_dir: str | Path, device: str = 'auto'):
        self.router = AttributePredictor(source_run_dir, device=device, expected_mode='full')
        self.attribute_model = AttributePredictor(crop_run_dir, device=device, expected_mode='crop_v2')
        expected_sha = self.attribute_model.loaded.config.get('pipeline', {}).get('checkpoint_sha256')
        if expected_sha and expected_sha != self.router.loaded.checkpoint_sha256:
            raise ValueError(
                'Pipeline v2 kırpım modeli başka bir kaynak 8K yönlendirici checkpoint ile eğitilmiş '
                f'(beklenen={expected_sha[:12]}, verilen={self.router.loaded.checkpoint_sha256[:12]}).'
            )
        self.device = self.router.loaded.device
        params = self.attribute_model.loaded.config.get('pipeline', {}).get('parameters', {})
        self.padding = float(params.get('padding', pipeline_v2.PADDING))
        self.margin = float(params.get('margin', 0.15))
        self._processor = None
        self._detector = None

    def _ensure_detector(self):
        if self._detector is not None:
            return
        os.environ.setdefault('USE_TF', '0')
        os.environ.setdefault('USE_FLAX', '0')
        from transformers import AutoModelForZeroShotObjectDetection, AutoProcessor

        self._processor = AutoProcessor.from_pretrained(
            legacy_pipeline.DETECTOR,
            revision=legacy_pipeline.DETECTOR_REVISION,
            size={'shortest_edge': 480, 'longest_edge': 800},
        )
        self._detector = AutoModelForZeroShotObjectDetection.from_pretrained(
            legacy_pipeline.DETECTOR,
            revision=legacy_pipeline.DETECTOR_REVISION,
            use_safetensors=True,
            disable_custom_kernels=True,
        ).to(self.device).eval()

    def _detect_query(self, image: Image.Image, kind: str) -> list[dict[str, Any]]:
        import torch

        self._ensure_detector()
        inputs = self._processor(images=image, text=legacy_pipeline.QUERIES[kind] + ' .', return_tensors='pt').to(self.device)
        with torch.inference_mode():
            outputs = self._detector(**inputs)
        result = self._processor.post_process_grounded_object_detection(
            outputs, inputs.input_ids, threshold=0.30, text_threshold=0.2,
            target_sizes=[(image.height, image.width)],
        )[0]
        labels = result.get('text_labels', result.get('labels', []))
        candidates = [
            {'box': box, 'score': score, 'label': label, 'query_kind': kind}
            for box, score, label in zip(result['boxes'].cpu().tolist(), result['scores'].cpu().tolist(), labels)
        ]
        return sorted(candidates, key=lambda c: (-c['score'], c['box']))

    def _route(self, image: Image.Image, probabilities: dict[str, float]) -> dict[str, Any]:
        kinds = pipeline_v2.query_kinds(probabilities)
        if not kinds:
            return pipeline_v2.select_box([], probabilities, image.size, self.padding, self.margin)
        family = pipeline_v2.FAMILIES[kinds[0]]
        candidates = []
        for kind in kinds:
            valid = []
            for c in self._detect_query(image, kind):
                box = pipeline_v2.candidate_box(c, image.size, family)
                if box is not None:
                    valid.append(dict(c, box=box))
            unique = []
            for c in valid:
                if all(legacy_pipeline.overlap(c['box'], r['box']) < 0.85 for r in unique):
                    unique.append(c)
            candidates.extend(unique[:3])
        for c in candidates:
            crop_box = pipeline_v2.expanded_box(c['box'], image.size, self.padding)
            crop_pred = self.router.predict_pil(image.crop(crop_box))
            c['crop_probabilities'] = crop_pred['garment_probabilities']
        return pipeline_v2.select_box(candidates, probabilities, image.size, self.padding, self.margin)

    def propose_targets(self, image: Image.Image) -> list[dict[str, Any]]:
        probabilities = self.router.predict_pil(image)['garment_probabilities']
        kinds = [max((k for k, family in pipeline_v2.FAMILIES.items() if family == family_name),
                     key=lambda k: probabilities.get(k, 0.0)) for family_name in ('upper', 'lower')]
        proposals = []
        for kind in kinds:
            for candidate in self._detect_query(image, kind):
                box = pipeline_v2.candidate_box(candidate, image.size, pipeline_v2.FAMILIES[kind])
                if box is None:
                    continue
                box = pipeline_v2.expanded_box(box, image.size, self.padding)
                proposals.append(dict(box=box, kind=kind,
                                      score=candidate['score'] * (0.4 + 0.6 * probabilities.get(kind, 0.0))))
        selected = []
        for candidate in sorted(proposals, key=lambda item: -item['score']):
            if all(legacy_pipeline.overlap(candidate['box'], p['box']) < 0.55 for p in selected):
                selected.append(candidate)
            if len(selected) == 2:
                break
        return selected

    def predict_pil(self, image: Image.Image, target_kind: str | None = None,
                    target_box: list | None = None) -> dict[str, Any]:
        started = time.perf_counter()
        if target_kind is not None and target_kind not in pipeline_v2.FAMILIES:
            raise ValueError('Geçersiz kıyafet türü.')
        if target_box is not None and target_kind is not None:
            raise ValueError('Tür veya kutu seçin; ikisini aynı anda göndermeyin.')
        coarse_type = None
        origin = 'automatic'
        if target_box is not None:
            box = manual_box(target_box, image.size)
            entry = dict(status='cropped', reason='user_box', box=box, raw_box=None)
            origin = 'user_box'
        else:
            coarse = self.router.predict_pil(image)
            coarse_type = coarse['garment_type_tr']
            probabilities = coarse['garment_probabilities']
            if target_kind is not None:
                probabilities = {kind: float(kind == target_kind) for kind in pipeline_v2.FAMILIES}
                origin = 'user_kind'
            entry = self._route(image, probabilities)
        overlay = image.copy()
        draw = ImageDraw.Draw(overlay)
        if entry.get('raw_box'):
            draw.rectangle(entry['raw_box'], outline='blue', width=2)
        if entry['status'] == 'cropped':
            draw.rectangle(entry['box'], outline='red', width=3)
            model_input = image.crop(entry['box'])
            input_desc = 'Kırpılmış görüntü (elle seçilen kutu)' if origin == 'user_box' else 'Kırpılmış görüntü (v2 kutu)'
        else:
            model_input = image
            reason_tr = FALLBACK_REASONS_TR.get(entry['reason'], entry['reason'])
            input_desc = f'Tam görüntü — {reason_tr}'

        result = self.attribute_model.predict_pil(model_input)
        result.update({
            'elapsed_seconds': round(time.perf_counter() - started, 3),
            'mode': 'pipeline_v2',
            'input_used': input_desc,
            'input_image': model_input,
            'overlay_image': overlay,
            'routing': {
                'status': entry['status'],
                'reason': entry['reason'],
                'reason_tr': FALLBACK_REASONS_TR.get(entry['reason'], entry['reason']),
                'box': entry['box'],
                'raw_box': entry.get('raw_box'),
                'coarse_garment_type': coarse_type,
                'target_origin': origin,
                'requested_kind': target_kind,
                'evaluation_protocol': 'image_only' if origin == 'automatic' else 'user_assisted',
            },
        })
        return result


class ModelManager:
    """Caches loaded models in memory and reloads automatically when paths or checkpoint files change."""

    def __init__(self, full_run_dir: str | Path | None = None, crop_run_dir: str | Path | None = None,
                 source_run_dir: str | Path | None = None, device: str = 'auto'):
        self.full_run_dir = Path(full_run_dir) if full_run_dir else None
        self.crop_run_dir = Path(crop_run_dir) if crop_run_dir else None
        self.source_run_dir = Path(source_run_dir) if source_run_dir else self.full_run_dir
        self.device = device
        self._full_cache: tuple[tuple[Any, ...], AttributePredictor] | None = None
        self._v2_cache: tuple[tuple[Any, ...], PipelineV2Predictor] | None = None

    def get_full_predictor(self) -> AttributePredictor:
        if not self.full_run_dir:
            raise FileNotFoundError(
                'Tam görüntü model klasörü ayarlanmamış. CLOTHES_MODEL_DIR ortam değişkeni veya '
                '--model-dir ile run.json + best.pt içeren klasörü verin.'
            )
        run, ckpt, _ = validate_run_dir(self.full_run_dir, expected_mode='full')
        dev = str(resolve_device(self.device))
        sig = _checkpoint_signature(run, ckpt, dev)
        if self._full_cache is not None and self._full_cache[0] == sig:
            return self._full_cache[1]
        self._full_cache = None
        predictor = AttributePredictor(run, device=self.device, expected_mode='full')
        self._full_cache = (sig, predictor)
        return predictor

    def get_v2_predictor(self) -> PipelineV2Predictor:
        if not self.source_run_dir or not self.crop_run_dir:
            raise FileNotFoundError(
                'Kırpma Pipeline v2 için hem kaynak tam görüntü modeli (--source-model-dir) '
                'hem v2 kırpım modeli (--crop-model-dir) gerekir.'
            )
        s_run, s_ckpt, _ = validate_run_dir(self.source_run_dir, expected_mode='full')
        c_run, c_ckpt, _ = validate_run_dir(self.crop_run_dir, expected_mode='crop_v2')
        dev = str(resolve_device(self.device))
        sig = (_checkpoint_signature(s_run, s_ckpt, dev), _checkpoint_signature(c_run, c_ckpt, dev))
        if self._v2_cache is not None and self._v2_cache[0] == sig:
            return self._v2_cache[1]
        self._v2_cache = None
        predictor = PipelineV2Predictor(s_run, c_run, device=self.device)
        self._v2_cache = (sig, predictor)
        return predictor

    def predict(self, image_or_path: str | Path | Image.Image, mode: str = 'full',
                target_kind: str | None = None, target_box: list | None = None) -> dict[str, Any]:
        image = load_rgb_image(image_or_path)
        if mode == 'pipeline_v2':
            return self.get_v2_predictor().predict_pil(image, target_kind=target_kind, target_box=target_box)
        if target_kind is not None or target_box is not None:
            raise ValueError('Hedef seçimi için kırpma modunu kullanın.')
        return self.get_full_predictor().predict_pil(image)

    def propose_targets(self, image_or_path) -> list[dict[str, Any]]:
        image = load_rgb_image(image_or_path)
        if self.crop_run_dir and self.source_run_dir:
            return self.get_v2_predictor().propose_targets(image)
        return []

    def predict_selection(self, image_or_path, box) -> dict[str, Any]:
        image = load_rgb_image(image_or_path)
        checked = manual_box([[box[0], box[1]], [box[2], box[3]]], image.size)
        if self.crop_run_dir and self.source_run_dir:
            return self.get_v2_predictor().predict_pil(
                image, target_box=[[checked[0], checked[1]], [checked[2], checked[3]]])
        result = self.get_full_predictor().predict_pil(image.crop(checked))
        result['routing'] = dict(target_origin='user_box', evaluation_protocol='user_assisted', box=checked)
        return result

    def status_summary(self) -> str:
        lines = []
        if self.full_run_dir:
            try:
                run, _, cfg = validate_run_dir(self.full_run_dir, expected_mode='full')
                lines.append(f'- **Tam görüntü modeli:** Hazır (`{run.name}`, `{cfg["method"]}`)')
            except FileNotFoundError:
                lines.append(f'- **Tam görüntü modeli:** Eksik (`{self.full_run_dir.name}` içinde `run.json` ve `best.pt` gerekli)')
            except Exception as exc:
                lines.append(f'- **Tam görüntü modeli:** Uyumsuz (`{self.full_run_dir.name}`) — {exc}')
        else:
            lines.append('- **Tam görüntü modeli:** Ayarlanmadı (`--model-dir` veya `CLOTHES_MODEL_DIR`)')

        if self.crop_run_dir and self.source_run_dir:
            try:
                run, _, cfg = validate_run_dir(self.crop_run_dir, expected_mode='crop_v2')
                pmeta = cfg.get('pipeline', {})
                ver = f"v{pmeta.get('version')}/{pmeta.get('v3_policy')}" if pmeta.get('version') == 3 else 'v2'
                lines.append(f'- **Kırpma Pipeline (V2 yönlendirme):** Hazır (`{run.name}`, `{cfg["method"]}`, `{ver}`, eşik `0.5`)')
            except FileNotFoundError:
                lines.append(f'- **Kırpma Pipeline (V2 yönlendirme):** Eksik (`{self.crop_run_dir.name}` içinde `run.json` ve `best.pt` gerekli)')
            except Exception as exc:
                lines.append(f'- **Kırpma Pipeline (V2 yönlendirme):** Uyumsuz (`{self.crop_run_dir.name}`) — {exc}')
        else:
            lines.append('- **Kırpma Pipeline (V2 yönlendirme):** Devre dışı (`--source-model-dir` ve `--crop-model-dir` gerekir)')
        return '\n'.join(lines)
