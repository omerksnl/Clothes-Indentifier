"""FastAPI backend and single-port React SPA server for Clothes-Identifier demo."""
from __future__ import annotations

import argparse
import asyncio
import atexit
import io
import logging
import os
import shutil
import tempfile
import uuid
from collections import OrderedDict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.inference import ALLOWED_EXTENSIONS, MAX_FILE_BYTES, ModelManager, load_rgb_image
from app.presentation import filter_attributes, format_colors
from app.targeting import manual_box

FRONTEND_DIST = Path(__file__).resolve().parent / 'frontend' / 'dist'
MAX_ACTIVE_SESSIONS = 24


class AnalyzeRequest(BaseModel):
    ticket: str
    box: list[float]


class SessionStore:
    """Bounded temporary store for uploaded photos with explicit ticket cancellation."""

    def __init__(self, max_items: int = MAX_ACTIVE_SESSIONS):
        self._dir = Path(tempfile.mkdtemp(prefix='clothes_demo_'))
        self._items: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._max_items = max_items
        atexit.register(self.cleanup)

    def cleanup(self) -> None:
        shutil.rmtree(self._dir, ignore_errors=True)
        self._items.clear()

    def create(self, raw_bytes: bytes, suffix: str) -> tuple[str, dict[str, Any]]:
        ticket = uuid.uuid4().hex
        raw_path = self._dir / f'{ticket}_raw{suffix}'
        raw_path.write_bytes(raw_bytes)
        try:
            image = load_rgb_image(raw_path)
            rgb_path = self._dir / f'{ticket}.png'
            image.save(rgb_path, format='PNG')
        finally:
            raw_path.unlink(missing_ok=True)

        entry = {
            'ticket': ticket,
            'path': rgb_path,
            'width': image.width,
            'height': image.height,
            'active': True,
        }
        self._items[ticket] = entry
        while len(self._items) > self._max_items:
            _, evicted = self._items.popitem(last=False)
            evicted['active'] = False
            evicted['path'].unlink(missing_ok=True)
        return ticket, entry

    def get(self, ticket: str) -> dict[str, Any] | None:
        entry = self._items.get(ticket)
        if not entry or not entry.get('active') or not entry['path'].is_file():
            return None
        return entry

    def is_active(self, ticket: str) -> bool:
        entry = self._items.get(ticket)
        return bool(entry and entry.get('active'))

    def cancel(self, ticket: str) -> None:
        entry = self._items.pop(ticket, None)
        if entry:
            entry['active'] = False
            entry['path'].unlink(missing_ok=True)


def _crop_url(ticket: str, box: list[int]) -> str:
    coords = ','.join(str(int(v)) for v in box)
    return f'/api/session/{ticket}/crop?box={coords}'


def _parse_box_param(box_str: str, size: tuple[int, int]) -> list[int]:
    try:
        parts = [float(p) for p in box_str.split(',')]
    except ValueError as exc:
        raise ValueError('Kutu koordinatları geçersiz.') from exc
    if len(parts) != 4:
        raise ValueError('Kutu koordinatları geçersiz.')
    return manual_box([[parts[0], parts[1]], [parts[2], parts[3]]], size)


def create_app(
    manager: ModelManager,
    ui_preview: bool = False,
    examples: list[str] | None = None,
    frontend_dist: Path | None = None,
) -> FastAPI:
    app = FastAPI(title='Kıyafet analizi')
    store = SessionStore()
    inference_lock = asyncio.Lock()
    dist_dir = Path(frontend_dist) if frontend_dist else FRONTEND_DIST

    example_paths: list[Path] = []
    for raw in examples or []:
        p = Path(raw).expanduser().resolve()
        if p.is_file() and p.suffix.lower() in ALLOWED_EXTENSIONS:
            example_paths.append(p)

    @app.get('/api/health')
    async def health() -> dict[str, str]:
        return {'status': 'ok'}

    @app.get('/api/config')
    async def config() -> dict[str, Any]:
        return {
            'ui_preview': ui_preview,
            'examples': [{'id': idx, 'name': p.name} for idx, p in enumerate(example_paths)],
        }

    @app.get('/api/examples/{example_id}')
    async def get_example(example_id: int):
        if example_id < 0 or example_id >= len(example_paths):
            raise HTTPException(status_code=404, detail='Örnek görsel bulunamadı.')
        return FileResponse(example_paths[example_id])

    async def _run_detect_for_bytes(raw_bytes: bytes, suffix: str) -> dict[str, Any]:
        if len(raw_bytes) > MAX_FILE_BYTES:
            raise HTTPException(status_code=400, detail='Görsel dosyası 25 MB sınırını aşıyor. Daha küçük bir dosya yükleyin.')
        if suffix and suffix.lower() not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f'Desteklenmeyen dosya uzantısı ({suffix}). JPG, PNG, WEBP veya BMP yükleyin.',
            )
        try:
            ticket, entry = store.create(raw_bytes, suffix.lower() or '.jpg')
        except Exception:
            logging.exception('Photo loading failed')
            raise HTTPException(
                status_code=400,
                detail='Fotoğraf işlenemedi. JPG, PNG veya WEBP biçiminde başka bir fotoğraf deneyin.',
            )

        warning = None
        candidates_out: list[dict[str, Any]] = []
        try:
            if not ui_preview:
                async with inference_lock:
                    if not store.is_active(ticket):
                        return {'ticket': ticket, 'cancelled': True}
                    raw_candidates = await asyncio.to_thread(manager.propose_targets, entry['path'])
                if not store.is_active(ticket):
                    return {'ticket': ticket, 'cancelled': True}
                for idx, item in enumerate(raw_candidates[:2]):
                    box = [int(round(v)) for v in item['box']]
                    candidates_out.append({
                        'index': idx,
                        'box': box,
                        'crop_url': _crop_url(ticket, box),
                    })
        except Exception:
            logging.exception('Garment proposal failed')
            if not store.is_active(ticket):
                return {'ticket': ticket, 'cancelled': True}
            warning = 'Otomatik seçim tamamlanamadı. Kıyafeti elle seçin.'

        return {
            'ticket': ticket,
            'cancelled': False,
            'width': entry['width'],
            'height': entry['height'],
            'source_url': f'/api/session/{ticket}/source',
            'candidates': candidates_out,
            'warning': warning,
        }

    @app.post('/api/detect')
    async def detect(file: UploadFile | None = File(default=None), example_id: int | None = Query(default=None)):
        if file is not None:
            raw_bytes = await file.read()
            suffix = Path(file.filename or 'upload.jpg').suffix
            return await _run_detect_for_bytes(raw_bytes, suffix)
        if example_id is not None:
            if example_id < 0 or example_id >= len(example_paths):
                raise HTTPException(status_code=404, detail='Örnek görsel bulunamadı.')
            path = example_paths[example_id]
            return await _run_detect_for_bytes(path.read_bytes(), path.suffix)
        raise HTTPException(status_code=400, detail='Fotoğraf yüklenmedi.')

    @app.get('/api/session/{ticket}/source')
    async def get_source(ticket: str):
        entry = store.get(ticket)
        if not entry:
            raise HTTPException(status_code=404, detail='Oturum bulunamadı veya kapatıldı.')
        return FileResponse(entry['path'], media_type='image/png', headers={'Cache-Control': 'no-store'})

    @app.get('/api/session/{ticket}/crop')
    async def get_crop(ticket: str, box: str = Query(...)):
        entry = store.get(ticket)
        if not entry:
            raise HTTPException(status_code=404, detail='Oturum bulunamadı veya kapatıldı.')
        try:
            checked = _parse_box_param(box, (entry['width'], entry['height']))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        image = load_rgb_image(entry['path']).crop(checked)
        buf = io.BytesIO()
        image.save(buf, format='PNG')
        return Response(content=buf.getvalue(), media_type='image/png', headers={'Cache-Control': 'no-store'})

    @app.post('/api/analyze')
    async def analyze(payload: AnalyzeRequest):
        if ui_preview:
            raise HTTPException(
                status_code=400,
                detail='Önizleme modunda model çalışmaz. Gerçek analiz için modelle başlatın.',
            )
        entry = store.get(payload.ticket)
        if not entry:
            return JSONResponse({'cancelled': True}, status_code=200)
        if len(payload.box) != 4:
            raise HTTPException(status_code=400, detail='Kutu koordinatları geçersiz.')
        try:
            checked = manual_box(
                [[payload.box[0], payload.box[1]], [payload.box[2], payload.box[3]]],
                (entry['width'], entry['height']),
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        try:
            async with inference_lock:
                if not store.is_active(payload.ticket):
                    return {'ticket': payload.ticket, 'cancelled': True}
                result = await asyncio.to_thread(manager.predict_selection, entry['path'], checked)
        except Exception:
            logging.exception('Attribute analysis failed')
            if not store.is_active(payload.ticket):
                return {'ticket': payload.ticket, 'cancelled': True}
            raise HTTPException(
                status_code=500,
                detail='Analiz tamamlanamadı. Yeniden deneyin veya kıyafeti elle seçin.',
            )

        if not store.is_active(payload.ticket):
            return {'ticket': payload.ticket, 'cancelled': True}

        return {
            'ticket': payload.ticket,
            'cancelled': False,
            'garment_type_code': result['garment_type_code'],
            'garment_type_tr': result['garment_type_tr'],
            'box': checked,
            'crop_url': _crop_url(payload.ticket, checked),
            'colors': format_colors(result['colors']),
            'attributes': filter_attributes(result['attributes']),
        }

    @app.post('/api/session/{ticket}/cancel')
    async def cancel_session(ticket: str) -> dict[str, bool]:
        store.cancel(ticket)
        return {'ok': True}

    # Serve compiled React SPA assets (must be registered AFTER all /api routes)
    assets_dir = dist_dir / 'assets'
    if assets_dir.is_dir():
        app.mount('/assets', StaticFiles(directory=str(assets_dir)), name='assets')

    @app.get('/{full_path:path}')
    async def serve_spa(full_path: str):
        if full_path.startswith('api/'):
            raise HTTPException(status_code=404, detail='Bulunamadı.')
        candidate = (dist_dir / full_path).resolve()
        if full_path and candidate.is_file() and dist_dir.resolve() in candidate.parents:
            return FileResponse(candidate)
        index_file = dist_dir / 'index.html'
        if index_file.is_file():
            return FileResponse(index_file, headers={'Cache-Control': 'no-store'})
        return JSONResponse(
            {'detail': 'React arayüzü henüz derlenmemiş. app/frontend içinde npm run build çalıştırın.'},
            status_code=503,
        )

    return app


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description='Clothes-Identifier demo')
    parser.add_argument('--model-dir', default=os.environ.get('CLOTHES_MODEL_DIR'))
    parser.add_argument('--crop-model-dir', default=os.environ.get('CLOTHES_PIPELINE_V2_DIR'))
    parser.add_argument('--source-model-dir', default=os.environ.get('CLOTHES_SOURCE_MODEL_DIR'))
    parser.add_argument('--device', default=os.environ.get('CLOTHES_DEVICE', 'auto'), choices=['auto', 'cpu', 'cuda'])
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=7860)
    parser.add_argument('--examples', nargs='*', default=[])
    parser.add_argument('--ui-preview', action='store_true')
    return parser.parse_args(argv)


def main(argv=None):
    import uvicorn

    args = parse_args(argv)
    manager = ModelManager(
        full_run_dir=args.model_dir,
        crop_run_dir=args.crop_model_dir,
        source_run_dir=args.source_model_dir,
        device=args.device,
    )
    app = create_app(manager, ui_preview=args.ui_preview, examples=args.examples)
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == '__main__':
    main()
