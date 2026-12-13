"""Guided garment selection and attribute analysis."""
from __future__ import annotations

import argparse
import html
import logging
import os
import uuid
from pathlib import Path
from importlib.metadata import PackageNotFoundError, requires, version

from packaging.requirements import Requirement


def check_web_dependencies():
    coupled = {'fastapi', 'starlette', 'pydantic', 'gradio-client', 'python-multipart'}
    problems = []
    for package in ('gradio', 'fastapi'):
        for declaration in requires(package) or []:
            requirement = Requirement(declaration)
            if requirement.name not in coupled or (requirement.marker and not requirement.marker.evaluate()):
                continue
            try:
                installed = version(requirement.name)
            except PackageNotFoundError:
                installed = None
            if installed is None or installed not in requirement.specifier:
                problems.append(f'{package}: {requirement}, installed={installed or "missing"}')
    if problems:
        raise RuntimeError('Incompatible demo dependencies. Run python -m pip install -r requirements-app.txt\n'
                           + '\n'.join(problems))


check_web_dependencies()

os.environ.setdefault('GRADIO_ANALYTICS_ENABLED', 'False')
import gradio as gr
from PIL import ImageDraw

from app.inference import ModelManager, load_rgb_image
from app.presentation import loader_html, render_attributes_html, render_colors_html, render_error_html
from app.targeting import add_corner, manual_box

APP_CSS = Path(__file__).with_name('ui.css').read_text(encoding='utf-8')
APP_JS = Path(__file__).with_name('ui.js').read_text(encoding='utf-8')


def build_demo(manager, ui_preview=False, examples=None):
    sessions = {}
    with gr.Blocks(title='Kıyafet analizi') as demo:
        flow = gr.State({})
        with gr.Row(elem_id='ci-header'):
            gr.HTML('<div class="ci-brand"><svg viewBox="0 0 48 48" aria-hidden="true">'
                    '<path d="M14 10 20 7Q24 13 28 7L34 10 42 19 35 25 32 21V41H16V21L13 25 6 19Z"/>'
                    '</svg><div><h1>Kıyafet analizi</h1></div></div>')
            close = gr.Button('Kapat ×', visible=False, elem_id='ci-close', scale=0)
        if ui_preview:
            gr.HTML('<p class="ci-preview-warning">Arayüz önizlemesi. Model tahmini üretilmez.</p>')
        error = gr.HTML('')
        with gr.Group(elem_id='ci-upload-panel') as upload_panel:
            upload = gr.Image(type='filepath', sources=['upload'], show_label=False, height=350,
                              buttons=[], elem_id='ci-upload', placeholder='Fotoğraf ekle',
                              alt_text='Kıyafet fotoğrafı yükleme alanı')
        with gr.Group(visible=False, elem_id='ci-busy') as busy_panel:
            busy = gr.HTML('')
        with gr.Group(visible=False, elem_id='ci-confirm') as confirm_panel:
            confirm_title = gr.HTML('')
            candidate_image = gr.Image(interactive=False, show_label=False, height=430,
                                      buttons=['fullscreen'], elem_id='ci-candidate', format='png')
            with gr.Row(elem_id='ci-answers'):
                reject = gr.Button('Hayır, diğer kıyafet', variant='secondary')
                accept = gr.Button('Evet, analiz et', variant='primary')
        with gr.Group(visible=False, elem_id='ci-manual') as manual_panel:
            gr.HTML('<div class="confirm-heading"><h2>Kıyafeti siz seçin.</h2>'
                    '<p>Kıyafetin iki karşı köşesine tıklayın.</p></div>')
            with gr.Row():
                manual_source = gr.Image(type='pil', interactive=False, show_label=False, height=450,
                                         buttons=[], elem_id='ci-manual-source', format='png')
                manual_preview = gr.Image(interactive=False, label='Seçilen alan', height=450,
                                          buttons=['fullscreen'], elem_id='ci-manual-preview', format='png')
            manual_note = gr.HTML('')
            with gr.Row():
                manual_clear = gr.Button('Seçimi sıfırla', variant='secondary')
                manual_accept = gr.Button('Seçilen kıyafeti analiz et', variant='primary', interactive=False)
        with gr.Row(visible=False, elem_id='ci-result') as result_panel:
            with gr.Column(scale=5, min_width=290, elem_id='ci-result-photo-column'):
                garment_title = gr.HTML('')
                result_photo = gr.Image(interactive=False, show_label=False, height=560,
                                        buttons=['fullscreen','download'], elem_id='ci-result-photo', format='png')
                with gr.Row(elem_id='ci-result-actions'):
                    change_selection = gr.Button('Seçimi değiştir', variant='secondary')
                    new_photo = gr.Button('Yeni fotoğraf', variant='primary')
            with gr.Column(scale=6, min_width=300):
                colors = gr.HTML('')
                attributes = gr.HTML('')

        panels = {'upload':upload_panel, 'busy':busy_panel, 'confirm':confirm_panel,
                  'manual':manual_panel, 'result':result_panel}
        outputs = [flow, close, error, upload, busy, confirm_title, candidate_image,
                   reject, manual_source, manual_preview, manual_note, manual_accept,
                   garment_title, result_photo, colors, attributes, *panels.values()]

        def stage(name):
            return {**{panel:gr.update(visible=key==name) for key,panel in panels.items()},
                    close:gr.update(visible=name!='upload'), error:''}

        def reset(request: gr.Request):
            sessions[request.session_hash] = None
            return {**stage('upload'), flow:{}, upload:None, candidate_image:None,
                    manual_source:None, manual_preview:None, result_photo:None,
                    colors:'', attributes:'', garment_title:'', busy:''}

        def manual_view(state):
            state = dict(state, phase='manual', points=[], box=None)
            return {**stage('manual'), flow:state, manual_source:load_rgb_image(state['path']),
                    manual_preview:None, manual_accept:gr.update(interactive=False),
                    manual_note:'<p class="selection-help">Önce bir köşeye, ardından karşı köşeye tıklayın.</p>'}

        def candidate_view(state):
            proposal = state['candidates'][state['index']]
            state = dict(state, phase='confirm', box=proposal['box'])
            alternate = state['index'] > 0
            subtitle = 'Diğer bulunan kıyafet' if alternate else ''
            title = '<div class="confirm-heading"><h2>Seçtiğiniz kıyafet bu mu?</h2>'
            if subtitle:
                title += '<p>' + subtitle + '</p>'
            title += '</div>'
            last = state['index'] + 1 >= len(state['candidates'])
            return {**stage('confirm'), flow:state, confirm_title:title,
                    candidate_image:load_rgb_image(state['path']).crop(proposal['box']),
                    reject:gr.update(value='Hayır, elle seçeceğim' if last else 'Hayır, diğer kıyafet')}

        def detect(path, request: gr.Request):
            if not path:
                yield reset(request)
                return
            ticket = uuid.uuid4().hex
            sessions[request.session_hash] = ticket
            state = dict(path=path, ticket=ticket, candidates=[], index=0, phase='busy')
            yield {**stage('busy'), flow:state, busy:loader_html('Kıyafet algılanıyor')}
            try:
                load_rgb_image(path)
            except Exception:
                logging.exception('Photo loading failed')
                if sessions.get(request.session_hash) == ticket:
                    yield {**stage('upload'), flow:{}, upload:None,
                           error:render_error_html('Fotoğraf işlenemedi. JPG veya PNG biçiminde başka bir fotoğraf deneyin.')}
                return
            try:
                candidates = [] if ui_preview else manager.propose_targets(path)
                if sessions.get(request.session_hash) != ticket:
                    return
                state['candidates'] = candidates[:2]
                yield candidate_view(state) if candidates else manual_view(state)
            except Exception:
                logging.exception('Garment proposal failed')
                if sessions.get(request.session_hash) == ticket:
                    yield {**manual_view(state),
                           error:render_error_html('Otomatik seçim tamamlanamadı. Kıyafeti elle seçin.')}

        def next_candidate(state):
            if state.get('phase') != 'confirm':
                return {}
            state = dict(state, index=state['index'] + 1)
            return candidate_view(state) if state['index'] < len(state['candidates']) else manual_view(state)

        def select_corner(state, evt: gr.SelectData):
            if state.get('phase') != 'manual':
                return {}
            image = load_rgb_image(state['path'])
            points = add_corner(state.get('points', []), evt.index)
            marked = image.copy()
            draw = ImageDraw.Draw(marked)
            box, preview = None, None
            if len(points) == 2:
                try:
                    box = manual_box(points, image.size)
                    draw.rectangle(box, outline='#2f6551', width=max(3,image.width//200))
                    preview = image.crop(box)
                    note = 'Seçilen alan hazır.'
                except ValueError as exc:
                    points = []
                    note = str(exc)
            else:
                x, y = points[0]
                radius = max(4, image.width//150)
                draw.ellipse((x-radius,y-radius,x+radius,y+radius), fill='#2f6551')
                note = 'Şimdi karşı köşeye tıklayın.'
            state = dict(state, points=points, box=box)
            return {flow:state, manual_source:marked, manual_preview:preview,
                    manual_accept:gr.update(interactive=box is not None),
                    manual_note:'<p class="selection-help">'+html.escape(note)+'</p>',error:''}

        def analyze(state, request: gr.Request):
            if state.get('phase') not in ('confirm','manual') or not state.get('box'):
                return
            if ui_preview:
                yield {error:render_error_html('Önizleme modunda model çalışmaz. Gerçek analiz için modelle başlatın.')}
                return
            ticket = state['ticket']
            if sessions.get(request.session_hash) != ticket:
                return
            previous = state['phase']
            yield {**stage('busy'), flow:dict(state,phase='busy'), busy:loader_html('Kıyafet analiz ediliyor')}
            try:
                result = manager.predict_selection(state['path'],state['box'])
                if sessions.get(request.session_hash) != ticket:
                    return
                title = html.escape(result['garment_type_tr'])
                yield {**stage('result'), flow:dict(state,phase='result'),
                       garment_title:f'<div class="garment-heading"><h2>{title}</h2></div>',
                       result_photo:result['input_image'], colors:render_colors_html(result['colors']),
                       attributes:render_attributes_html(result['attributes']),busy:''}
            except Exception:
                logging.exception('Attribute analysis failed')
                if sessions.get(request.session_hash) == ticket:
                    view = candidate_view(state) if previous == 'confirm' else manual_view(state)
                    yield {**view,error:render_error_html('Analiz tamamlanamadı. Yeniden deneyin veya kıyafeti elle seçin.')}

        upload.upload(detect, inputs=[upload], outputs=outputs, show_progress='hidden',
                      concurrency_id='model', concurrency_limit=1)
        reject.click(next_candidate, inputs=[flow], outputs=outputs, queue=False)
        accept.click(analyze, inputs=[flow], outputs=outputs, show_progress='hidden',
                     concurrency_id='model', concurrency_limit=1)
        manual_accept.click(analyze, inputs=[flow], outputs=outputs, show_progress='hidden',
                            concurrency_id='model', concurrency_limit=1)
        manual_source.select(select_corner, inputs=[flow], outputs=outputs, queue=False)
        manual_clear.click(manual_view, inputs=[flow], outputs=outputs, queue=False)
        change_selection.click(manual_view, inputs=[flow], outputs=outputs, queue=False)
        close.click(reset, inputs=[], outputs=outputs, queue=False)
        new_photo.click(reset, inputs=[], outputs=outputs, queue=False)
    return demo


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description='Clothes-Identifier demo')
    parser.add_argument('--model-dir', default=os.environ.get('CLOTHES_MODEL_DIR'))
    parser.add_argument('--crop-model-dir', default=os.environ.get('CLOTHES_PIPELINE_V2_DIR'))
    parser.add_argument('--source-model-dir', default=os.environ.get('CLOTHES_SOURCE_MODEL_DIR'))
    parser.add_argument('--device', default=os.environ.get('CLOTHES_DEVICE','auto'), choices=['auto','cpu','cuda'])
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=7860)
    parser.add_argument('--examples', nargs='*', default=[])
    parser.add_argument('--ui-preview', action='store_true')
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    manager = ModelManager(full_run_dir=args.model_dir, crop_run_dir=args.crop_model_dir,
                           source_run_dir=args.source_model_dir, device=args.device)
    demo = build_demo(manager, ui_preview=args.ui_preview, examples=args.examples)
    demo.queue(default_concurrency_limit=1).launch(
        server_name=args.host, server_port=args.port, share=False, css=APP_CSS, js=APP_JS,
        theme=gr.themes.Base(primary_hue='green',neutral_hue='gray',font=['Segoe UI','Arial','sans-serif']))


if __name__ == '__main__':
    main()
