"""Single-screen Turkish Gradio demo for Clothes-Identifier."""
from __future__ import annotations

import argparse
import html
import os
from typing import Any

from PIL import Image, ImageDraw

from app.inference import ModelManager, load_rgb_image
from app.targeting import add_corner, manual_box
from src.annotation.schema import VALUES_TR
from src.training.experiment_data import CATEGORIES

MODE_FULL = 'Tam görüntü (8K model)'
MODE_V2 = 'Kırpma Pipeline (V2 yönlendirme)'
TARGET_AUTO = 'Otomatik'
TARGET_KIND = 'Tür seç'
TARGET_BOX = 'Elle seç'

EMPTY_COLORS_HTML = ''

APP_CSS = """
html, body { overflow-x: hidden; }
.gradio-container { max-width: 1080px !important; margin: 0 auto !important; font-family: 'Segoe UI', Arial, sans-serif !important; }
.ci-header { padding: 18px 0 22px; border-bottom: 1px solid var(--border-color-primary); margin-bottom: 20px; }
.ci-header h1 { font-size: 29px; font-weight: 650; letter-spacing: -.8px; margin: 0 0 6px; }
.ci-header p { margin: 0; color: var(--body-text-color-subdued); }
.ci-result { padding: 8px 0 14px; }
.ci-result h2 { font-size: 30px; letter-spacing: -.6px; margin: 0 0 4px; }
.ci-result p { color: var(--body-text-color-subdued); margin: 0; }
.ci-empty { padding: 30px 0; color: var(--body-text-color-subdued); }
.ci-properties { margin: 12px 0; }
.ci-properties dl { margin: 0; }
.ci-property { display: flex; justify-content: space-between; gap: 20px; padding: 11px 0; border-bottom: 1px solid var(--border-color-primary); }
.ci-property dt { color: var(--body-text-color-subdued); }
.ci-property dd { margin: 0; text-align: right; font-weight: 550; }
.ci-palette { display: flex; flex-wrap: wrap; gap: 12px; margin: 12px 0 18px; }
.ci-color { display: flex; align-items: center; gap: 8px; font-size: 13px; }
.ci-swatch { width: 32px; height: 32px; border-radius: 50%; border: 1px solid #8888; }
.ci-technical { margin-top: 18px; font-size: 12px; color: var(--body-text-color-subdued); }
.ci-technical summary { cursor: pointer; padding: 10px 0; }
.ci-technical table { width: 100%; border-collapse: collapse; }
.ci-technical td { padding: 6px 0; overflow-wrap: anywhere; }
.ci-alert {
  border: 1px solid #d97706; background: #fffbeb; color: #92400e;
  border-radius: 8px; padding: 10px 12px; font-size: 14px; line-height: 1.4;
}
.ci-error {
  border: 1px solid #dc2626; background: #fef2f2; color: #991b1b;
  border-radius: 8px; padding: 10px 12px; font-size: 14px; line-height: 1.4;
}
.ci-table { max-width: 100%; overflow-x: auto; }
.ci-table td, .ci-table th { word-break: normal !important; overflow-wrap: break-word !important; }
.ci-table td:last-child { white-space: nowrap !important; }
@media (max-width: 640px) {
  .ci-table td, .ci-table th { font-size: 12.5px !important; padding: 6px 5px !important; }
}
"""


def render_error_html(message: str) -> str:
    if not message:
        return ''
    return f'<div class="ci-error"><b>Hata:</b> {html.escape(message)}</div>'


def render_colors_html(colors: list[dict[str, Any]], preview: bool = False) -> str:
    if not colors:
        return ''
    blocks = []
    for item in colors:
        rgb = item['rgb']
        hex_code = item['hex']
        blocks.append(
            f'<div class="ci-color" title="Model tahmini · RGB({rgb[0]}, {rgb[1]}, {rgb[2]})">'
            f'<span class="ci-swatch" style="background:{html.escape(hex_code)}" aria-hidden="true"></span>'
            f'<span>{html.escape(hex_code)}</span></div>'
        )
    label = 'Örnek renkler' if preview else 'Renkler'
    return f'<h3>{label}</h3><div class="ci-palette">{"".join(blocks)}</div>'


def render_attributes_html(rows):
    fields = []
    for title, status, value, _ in rows:
        if status == 'Bu kıyafete uygulanmaz':
            continue
        value = 'Belirlenemedi' if value == '—' else value
        fields.append(f'<div class="ci-property"><dt>{html.escape(str(title))}</dt>'
                      f'<dd>{html.escape(str(value))}</dd></div>')
    return '<div class="ci-properties"><dl>' + ''.join(fields) + '</dl></div>' if fields else ''


def format_attribute_rows(attributes: list[dict[str, Any]]) -> list[list[Any]]:
    return [
        [row['title_tr'], row['status_tr'], row['value_tr'], f"{row['raw_score']:.3f}"]
        for row in attributes
    ]


def clear_outputs():
    return '', None, None, [], EMPTY_COLORS_HTML, ''


def _sample_preview_result(image_path: str | None) -> tuple[str, Any, Any, list[list[Any]], str, str]:
    """Local UI-only layout preview when launched explicitly with --ui-preview (never a real prediction)."""
    if image_path:
        try:
            image = load_rgb_image(image_path)
        except Exception as exc:
            return '', None, None, [], EMPTY_COLORS_HTML, render_error_html(str(exc))
    else:
        image = Image.new('RGB', (360, 480), (235, 238, 242))
        draw = ImageDraw.Draw(image)
        draw.rectangle([70, 50, 290, 420], fill=(42, 68, 98), outline=(25, 40, 60), width=3)
    summary = (
        '<div class="ci-alert"><b>Yerel arayüz önizlemesi:</b> Gerçek model ağırlığı yüklü değildir; '
        'aşağıdaki tablo ve renkler yalnızca düzen kontrolü için örnek veridir.</div>\n\n'
        '### Örnek kıyafet türü: **Gömlek** (`shirt`)\n'
        '- **Ham tür skoru:** `0.812` *(kalibre edilmiş doğruluk yüzdesi değildir)*\n'
        '- **Tahmin süresi:** `0.000 sn` · **Cihaz:** `ui-preview`\n'
        '- **Modele verilen girdi:** Tam görüntü *(önizleme)*'
    )
    rows = [
        ['Yaka açıklığı', 'Uygulanır', 'Diğer', '0.640'],
        ['Yaka tipi', 'Uygulanır', 'Gömlek yakası', '0.880'],
        ['Kol boyu', 'Uygulanır', 'Uzun kol', '0.910'],
        ['Desen', 'Uygulanır', 'Düz', '0.840'],
        ['Baskı ve süsleme', 'Uygulanır', 'Yok', '0.920'],
        ['Kapüşon', 'Uygulanır', 'Yok', '0.960'],
        ['Kumaş görünümü', 'Uygulanır', 'Düz yüzeyli', '0.790'],
        ['Paça tipi', 'Bu kıyafete uygulanmaz', '—', '0.970'],
        ['Pantolon boyu', 'Bu kıyafete uygulanmaz', '—', '0.970'],
        ['Ön pile (bel altındaki kumaş katı)', 'Bu kıyafete uygulanmaz', '—', '0.980'],
        ['Bel tipi', 'Bu kıyafete uygulanmaz', '—', '0.980'],
    ]
    colors = [
        {'rank': 1, 'rgb': [42, 68, 98], 'hex': '#2A4462'},
        {'rank': 2, 'rgb': [232, 234, 238], 'hex': '#E8EAEE'},
    ]
    return summary, image, image, rows, render_colors_html(colors, preview=True), ''


def analyze_photo(manager: ModelManager, image_path: str | None, mode_label: str,
                  progress=None, ui_preview: bool = False, target_mode=TARGET_AUTO,
                  target_kind=None, points=None):
    if ui_preview:
        return _sample_preview_result(image_path)
    if not image_path:
        return '', None, None, [], EMPTY_COLORS_HTML, render_error_html('Lütfen önce bir kıyafet fotoğrafı yükleyin.')
    if progress is not None:
        progress(0.2, desc='Görsel hazırlanıyor ve model çalıştırılıyor...')
    mode = 'pipeline_v2' if mode_label == MODE_V2 else 'full'
    try:
        options = {}
        if mode == 'pipeline_v2':
            if target_mode == TARGET_KIND:
                if not target_kind:
                    raise ValueError('Lütfen kıyafet türünü seçin.')
                options['target_kind'] = target_kind
            elif target_mode == TARGET_BOX:
                manual_box(points, load_rgb_image(image_path).size)
                options['target_box'] = points
        result = manager.predict(image_path, mode=mode, **options)
    except Exception as exc:
        return '', None, None, [], EMPTY_COLORS_HTML, render_error_html(str(exc))
    if progress is not None:
        progress(1.0, desc='Tamamlandı.')

    info = result['model_info']
    epoch_txt = f"epoch {info['epoch']}" if info['epoch'] is not None else 'epoch bilinmiyor'
    policy_txt = ''
    if info.get('pipeline_version') == 3:
        policy_txt = f" · v3/{info.get('v3_policy')}"
    elif info.get('pipeline_version') == 2:
        policy_txt = ' · v2'
    subtitle = 'Özellikler ve renkler'
    technical = [
        ('Ham tür skoru', f"{result['garment_raw_score']:.3f} (doğruluk yüzdesi değildir)"),
        ('Süre / cihaz', f"{result['elapsed_seconds']:.3f} sn / {result['device']}"),
        ('Girdi', result['input_used']),
        ('Model', f"{info['method']}{policy_txt} / {epoch_txt} / eşik 0.5 / {info['checkpoint_sha256']}"),
    ]
    if result.get('routing'):
        r = result['routing']
        technical.extend([('Hedef seçimi', r.get('target_origin', 'automatic')),
                          ('Kırpma', r['reason_tr']), ('Kaba tür', r['coarse_garment_type'])])
        if r['status'] == 'fallback':
            subtitle = 'Tam fotoğraf kullanıldı. Yanlış kıyafet seçildiyse hedefi değiştirin.'
    summary = (f'<div class="ci-result"><h2 aria-label="Tahmin edilen kıyafet türü">'
               f'{html.escape(result["garment_type_tr"])}</h2><p>{subtitle}</p></div>')
    detail_rows = ''.join(f'<tr><td>{html.escape(key)}</td><td>{html.escape(str(value))}</td></tr>'
                          for key, value in technical)
    summary += ('<details class="ci-technical"><summary>Teknik ayrıntılar</summary>'
                '<table>' + detail_rows + '</table></details>')

    rows = format_attribute_rows(result['attributes'])
    colors_html = render_colors_html(result['colors'])
    return summary, result['overlay_image'], result['input_image'], rows, colors_html, ''


def build_demo(manager: ModelManager, ui_preview: bool = False, examples: list[str] | None = None):
    import gradio as gr

    has_full = bool(manager.full_run_dir)
    has_v2 = bool(manager.crop_run_dir and manager.source_run_dir)
    if has_v2 and has_full:
        mode_choices, default_mode = [MODE_V2, MODE_FULL], MODE_V2
    elif has_v2:
        mode_choices, default_mode = [MODE_V2], MODE_V2
    else:
        mode_choices, default_mode = [MODE_FULL], MODE_FULL

    empty_result = '<div class="ci-empty">Analiz sonucu burada görünecek.</div>'
    with gr.Blocks(title='Kıyafet analizi') as demo:
        gr.HTML('<header class="ci-header"><h1>Kıyafet analizi</h1>'
                '<p>Bir fotoğraf yükleyin; kıyafetin özelliklerini ve renklerini görün.</p></header>')
        if ui_preview:
            gr.HTML('<div class="ci-alert">Önizleme: sonuçlar örnektir, model çalışmıyor.</div>')

        with gr.Row():
            with gr.Column(scale=5, min_width=260):
                image_input = gr.Image(type='filepath', label='Fotoğraf', height=380,
                                       sources=['upload'], buttons=['fullscreen'],
                                       placeholder='Fotoğrafı sürükleyin veya yükleyin')
                corners = gr.State([])
                with gr.Accordion('Hedefi değiştir', open=False, visible=has_v2):
                    target_select = gr.Radio([TARGET_AUTO, TARGET_KIND, TARGET_BOX], value=TARGET_AUTO,
                                             label='Kıyafet seçimi')
                    kind_select = gr.Dropdown(
                        choices=[(VALUES_TR.get(k, k), k) for k in CATEGORIES['garment_type']],
                        label='Kıyafet türü', interactive=False)
                    selection_note = gr.Markdown('')
                analyze_btn = gr.Button('Analiz et', variant='primary')
                error_box = gr.HTML('')
                if examples:
                    with gr.Accordion('Örnek fotoğraflar', open=False):
                        example_select = gr.Dropdown(
                            choices=[(f'Örnek {i + 1}', path) for i, path in enumerate(examples)],
                            label='Fotoğraf seç', value=None)
                        example_select.change(fn=lambda path: path, inputs=example_select, outputs=image_input)
                with gr.Accordion('Model ayarları', open=False, visible=len(mode_choices) > 1):
                    mode_select = gr.Radio(choices=mode_choices, value=default_mode, label='Model')

            with gr.Column(scale=6, min_width=260):
                summary_md = gr.Markdown(empty_result)
                model_input_img = gr.Image(label='İncelenen alan', height=210, interactive=False,
                                           buttons=['fullscreen'])
                colors_out = gr.HTML('')
                attr_table = gr.HTML('')
                with gr.Accordion('Kırpma ayrıntıları', open=False):
                    overlay_img = gr.Image(label='Seçilen kutu', height=260, interactive=False,
                                           buttons=['fullscreen'])

        outputs = [summary_md, overlay_img, model_input_img, attr_table, colors_out, error_box]

        def ui_result(result):
            summary, overlay, model_input, rows, colors, error = result
            return summary or empty_result, overlay, model_input, render_attributes_html(rows), colors, error

        def reset_selection(path, selection, mode):
            manual = mode == MODE_V2 and selection == TARGET_BOX
            note = 'Fotoğrafta kıyafetin iki karşı köşesine tıklayın.' if manual else ''
            return ([], note, gr.update(interactive=mode == MODE_V2 and selection == TARGET_KIND),
                    *ui_result(clear_outputs()))

        reset_outputs = [corners, selection_note, kind_select, *outputs]
        for control in (image_input, mode_select, target_select):
            control.change(fn=reset_selection, inputs=[image_input, target_select, mode_select],
                           outputs=reset_outputs)
        kind_select.change(fn=lambda: ui_result(clear_outputs()), inputs=[], outputs=outputs)

        def select_corner(path, points, target, mode, evt):
            if not path or target != TARGET_BOX or mode != MODE_V2:
                return (points, gr.skip(), *[gr.skip() for _ in outputs])
            points = add_corner(points, evt.index)
            image = load_rgb_image(path)
            marked = image.copy()
            draw = ImageDraw.Draw(marked)
            if len(points) == 2:
                try:
                    box = manual_box(points, image.size)
                    draw.rectangle(box, outline='#16a6a1', width=3)
                    preview = image.crop(box)
                    note = 'Alan seçildi. Analiz edebilirsiniz.'
                except ValueError as exc:
                    points, preview, note = [], None, str(exc)
            else:
                x, y = points[0]
                draw.ellipse((x-5, y-5, x+5, y+5), fill='#16a6a1')
                preview, note = marked, 'Şimdi karşı köşeye tıklayın.'
            return points, note, empty_result, marked, preview, '', '', ''

        select_corner.__annotations__['evt'] = gr.SelectData
        image_input.select(fn=select_corner, inputs=[image_input, corners, target_select, mode_select],
                           outputs=[corners, selection_note, *outputs])

        def _run(path, mode_label, target, kind, points, progress=gr.Progress()):
            return ui_result(analyze_photo(manager, path, mode_label, progress=progress,
                                          ui_preview=ui_preview, target_mode=target,
                                          target_kind=kind, points=points))

        analyze_btn.click(fn=_run, inputs=[image_input, mode_select, target_select, kind_select, corners],
                          outputs=outputs)

    return demo


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description='CS423/CS466 Clothes-Identifier Gradio Demosu')
    parser.add_argument('--model-dir', default=os.environ.get('CLOTHES_MODEL_DIR'),
                        help='Tam görüntü 8K model klasörü (run.json ve best.pt içermeli)')
    parser.add_argument('--crop-model-dir', default=os.environ.get('CLOTHES_PIPELINE_V2_DIR'),
                        help='İsteğe bağlı pipeline v2 kırpım modeli klasörü (run.json ve best.pt)')
    parser.add_argument('--source-model-dir', default=os.environ.get('CLOTHES_SOURCE_MODEL_DIR'),
                        help='Pipeline v2 için kaynak 8K yönlendirici klasörü (boşsa --model-dir kullanılır)')
    parser.add_argument('--device', default=os.environ.get('CLOTHES_DEVICE', 'auto'),
                        choices=['auto', 'cpu', 'cuda'])
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=7860)
    parser.add_argument('--examples', nargs='*', default=[], help='İsteğe bağlı yerel örnek fotoğraflar')
    parser.add_argument('--ui-preview', action='store_true',
                        help='Yalnız yerel arayüz önizlemesi için örnek çıktı modu (gerçek model tahmini değildir)')
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    manager = ModelManager(
        full_run_dir=args.model_dir,
        crop_run_dir=args.crop_model_dir,
        source_run_dir=args.source_model_dir,
        device=args.device,
    )
    demo = build_demo(manager, ui_preview=args.ui_preview, examples=args.examples)
    import gradio as gr
    demo.launch(server_name=args.host, server_port=args.port, share=False, css=APP_CSS,
                theme=gr.themes.Soft(primary_hue='teal', neutral_hue='slate',
                                     font=['Segoe UI', 'Arial', 'sans-serif']))


if __name__ == '__main__':
    main()
