"""Single-screen Turkish Gradio demo for Clothes-Identifier."""
from __future__ import annotations

import argparse
import html
import os
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

from app.inference import ModelManager, load_rgb_image
from app.targeting import add_corner, manual_box
from src.annotation.schema import VALUES_TR
from src.training.experiment_data import CATEGORIES

MODE_FULL = 'Tam görüntü (8K model)'
MODE_V2 = 'Kırpma Pipeline (V2 yönlendirme)'
TARGET_AUTO = 'Otomatik'
TARGET_KIND = 'Türü ben seçeceğim'
TARGET_BOX = 'Kutuyu ben seçeceğim'

EMPTY_COLORS_HTML = (
    '<div style="border:1px solid var(--border-color-primary,#ddd);border-radius:8px;padding:12px;">'
    '<div style="font-weight:600;margin-bottom:4px;">Tahmini ana renkler</div>'
    '<div style="font-size:13px;color:#666;">Analiz sonrası en fazla 3 ana renk ve 0–255 RGB değeri burada gösterilir.</div>'
    '</div>'
)

APP_CSS = """
html, body { overflow-x: hidden; }
.gradio-container { max-width: 1180px !important; margin: 0 auto !important; }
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
        return (
            '<div style="border:1px solid var(--border-color-primary,#ddd);border-radius:8px;padding:12px;">'
            '<div style="font-weight:600;margin-bottom:4px;">Tahmini ana renkler</div>'
            '<p style="color:#666;margin:0;">Model bu fotoğraf için baskın renk tahmini üretmedi.</p></div>'
        )
    blocks = []
    for item in colors:
        rgb = item['rgb']
        hex_code = item['hex']
        blocks.append(
            f'<div style="display:flex;align-items:center;gap:10px;margin:6px 0;">'
            f'<span style="display:inline-block;width:28px;height:28px;border-radius:6px;flex-shrink:0;'
            f'border:1px solid #888;background:{html.escape(hex_code)};"></span>'
            f'<span style="min-width:0;line-height:1.35;"><b>{item["rank"]}. Ana renk</b> — RGB({rgb[0]}, {rgb[1]}, {rgb[2]}) · <code>{html.escape(hex_code)}</code></span>'
            f'</div>'
        )
    prefix = 'Örnek önizleme (gerçek model tahmini değildir). ' if preview else ''
    note = f'<p style="font-size:12px;color:#555;margin:8px 0 0 0;">Not: {prefix}Renkler kesin ölçüm değil, model tahminidir (0–255 RGB).</p>'
    return (
        '<div style="border:1px solid var(--border-color-primary,#ddd);border-radius:8px;padding:12px;">'
        '<div style="font-weight:600;margin-bottom:6px;">Tahmini ana renkler</div>'
        + ''.join(blocks) + note + '</div>'
    )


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
    summary = (
        f"### Tahmin edilen kıyafet türü: **{result['garment_type_tr']}** (`{result['garment_type_code']}`)\n"
        f"- **Ham tür skoru:** `{result['garment_raw_score']:.3f}` *(kalibre edilmiş doğruluk yüzdesi değildir)*\n"
        f"- **Tahmin süresi:** `{result['elapsed_seconds']:.3f} sn` · **Cihaz:** `{result['device']}`\n"
        f"- **Modele verilen girdi:** {result['input_used']}\n"
        f"- **Model:** `{info['method']}`{policy_txt} · {epoch_txt} · eşik `0.5` · sha256 `{info['checkpoint_sha256']}`"
    )
    if result.get('routing'):
        r = result['routing']
        summary += f"\n- **Kırpma yönlendirmesi:** `{r['status']}` — {r['reason_tr']}"
        if r.get('target_origin') == 'user_box':
            summary += '\n- **Hedef:** Elle seçilen kırmızı kutu (ek pay yok).'
        else:
            summary += f"\n- **Kaba tür:** {r['coarse_garment_type']} · Mavi: ham kutu, kırmızı: %15 paylı kutu."
        if r.get('target_origin', 'automatic') != 'automatic':
            summary += '\n- **Kullanıcı destekli sonuç:** Seçilen hedef son tür tahminini zorlamaz.'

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

    with gr.Blocks(title='CS423 — Kıyafet Özellik Tanıma Demosu') as demo:
        gr.Markdown(
            '# Kıyafet Özellik Tanıma Demosu (CS423 / CS466)\n'
            'Fotoğraftaki tek ana kıyafetin türünü (`tişört`, `gömlek`, `pantolon`, `eşofman altı`, `kazak`, `sweatshirt`), '
            'uygulanabilir görsel özelliklerini ve en fazla üç tahmini ana rengini çıkarır.\n\n'
            '> **Kapsam notu:** Kalıp (fit), lif yüzdesi ve fotoğraf sunumu bu model tarafından tahmin edilmez. '
            'Kumaş görünümü yalnızca görsel yüzey dokusu tahminidir; lif içeriği değildir.'
        )
        if ui_preview:
            gr.HTML(
                '<div class="ci-alert"><b>Yerel arayüz önizleme modu aktif:</b> Gerçek model yüklü değildir. '
                '<b>Analiz et</b> düğmesi yalnızca düzen kontrolü için örnek çıktı gösterir.</div>'
            )
        else:
            gr.Markdown(manager.status_summary())

        with gr.Row():
            with gr.Column(scale=5, min_width=240):
                image_input = gr.Image(type='filepath', label='Kıyafet fotoğrafı yükle', height=320)
                mode_select = gr.Radio(
                    choices=mode_choices,
                    value=default_mode,
                    label='Çalışma modu',
                    interactive=len(mode_choices) > 1,
                )
                corners = gr.State([])
                target_select = gr.Radio([TARGET_AUTO, TARGET_KIND, TARGET_BOX], value=TARGET_AUTO,
                                         label='Fotoğrafta hangi kıyafet?', visible=has_v2)
                kind_select = gr.Dropdown(
                    choices=[(VALUES_TR.get(k, k), k) for k in CATEGORIES['garment_type']],
                    label='Hedef kıyafet türü', visible=has_v2, interactive=False)
                selection_note = gr.Markdown('Elle seçim için “Kutuyu ben seçeceğim” modunu seçin.', visible=has_v2)
                selection_preview = gr.Image(label='İki karşı köşeyi seçin', height=320,
                                             interactive=False, visible=has_v2)
                analyze_btn = gr.Button('Analiz et', variant='primary')
                error_box = gr.HTML('')
                if examples:
                    example_select = gr.Dropdown(choices=[(Path(path).stem, path) for path in examples],
                                                 label='Örnek fotoğraf seç', value=None)
                    example_select.change(fn=lambda path: path, inputs=example_select, outputs=image_input)

            with gr.Column(scale=7, min_width=240):
                summary_md = gr.Markdown('')
                with gr.Row():
                    overlay_img = gr.Image(label='Orijinal / seçilen kutu', height=220, interactive=False, min_width=140)
                    model_input_img = gr.Image(label='Modele verilen görüntü', height=220, interactive=False, min_width=140)
                attr_table = gr.Dataframe(
                    headers=['Özellik', 'Durum', 'Tahmin', 'Ham skor'],
                    datatype=['str', 'str', 'str', 'str'],
                    column_widths=['29%', '25%', '26%', '20%'],
                    wrap=True,
                    elem_classes=['ci-table'],
                    label='Görsel özellikler (ham skorlar kalibre doğruluk yüzdesi değildir)',
                    interactive=False,
                )
                colors_out = gr.HTML(value=EMPTY_COLORS_HTML)

        outputs = [summary_md, overlay_img, model_input_img, attr_table, colors_out, error_box]

        def reset_selection(path, selection, mode):
            manual = mode == MODE_V2 and selection == TARGET_BOX
            note = ('Kıyafetin tamamını kapsayacak iki karşı köşeye tıklayın.' if manual
                    else 'Elle seçim için “Kutuyu ben seçeceğim” modunu seçin.')
            return ([], gr.update(value=path), gr.update(value=note),
                    gr.update(interactive=mode == MODE_V2 and selection == TARGET_KIND), *clear_outputs())

        reset_outputs = [corners, selection_preview, selection_note, kind_select, *outputs]
        for control in (image_input, mode_select, target_select):
            control.change(fn=reset_selection, inputs=[image_input, target_select, mode_select],
                           outputs=reset_outputs)
        kind_select.change(fn=clear_outputs, inputs=[], outputs=outputs)

        def select_corner(path, points, target, mode, evt):
            if not path:
                return [], None, 'Önce fotoğraf yükleyin.', *clear_outputs()
            if target != TARGET_BOX or mode != MODE_V2:
                return [], path, 'Önce “Kutuyu ben seçeceğim” modunu seçin.', *clear_outputs()
            points = add_corner(points, evt.index)
            image = load_rgb_image(path)
            draw = ImageDraw.Draw(image)
            if len(points) == 2:
                try:
                    box = manual_box(points, image.size)
                    draw.rectangle(box, outline='red', width=3)
                    note = 'Kutu hazır. Analiz et’e basın. Yeniden seçmek için tekrar tıklayın.'
                except ValueError as exc:
                    points, note = [], str(exc)
            else:
                x, y = points[0]
                draw.ellipse((x-5, y-5, x+5, y+5), fill='red')
                note = 'Şimdi karşı köşeye tıklayın.'
            return points, image, note, *clear_outputs()

        select_corner.__annotations__['evt'] = gr.SelectData
        selection_preview.select(fn=select_corner, inputs=[image_input, corners, target_select, mode_select],
                                 outputs=[corners, selection_preview, selection_note, *outputs])

        def _run(path, mode_label, target, kind, points, progress=gr.Progress()):
            return analyze_photo(manager, path, mode_label, progress=progress, ui_preview=ui_preview,
                                 target_mode=target, target_kind=kind, points=points)

        analyze_btn.click(fn=_run, inputs=[image_input, mode_select, target_select, kind_select, corners], outputs=outputs)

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
    demo.launch(server_name=args.host, server_port=args.port, share=False, css=APP_CSS)


if __name__ == '__main__':
    main()
