"""Single-screen Turkish Gradio demo for Clothes-Identifier."""
from __future__ import annotations

import argparse
import html
import os
from typing import Any

from app.inference import ModelManager

MODE_FULL = 'Tam görüntü (8K model)'
MODE_V2 = 'Kırpma Pipeline v2'


def render_colors_html(colors: list[dict[str, Any]]) -> str:
    if not colors:
        return '<p style="color:#666;">Model bu fotoğraf için baskın renk tahmini üretmedi.</p>'
    blocks = []
    for item in colors:
        rgb = item['rgb']
        hex_code = item['hex']
        blocks.append(
            f'<div style="display:flex;align-items:center;gap:10px;margin:6px 0;">'
            f'<span style="display:inline-block;width:30px;height:30px;border-radius:6px;'
            f'border:1px solid #888;background:{html.escape(hex_code)};"></span>'
            f'<span><b>{item["rank"]}. Ana renk</b> — RGB({rgb[0]}, {rgb[1]}, {rgb[2]}) · <code>{html.escape(hex_code)}</code></span>'
            f'</div>'
        )
    note = '<p style="font-size:12px;color:#555;margin-top:8px;">Not: Renkler kesin ölçüm değil, model tahminidir (0–255 RGB).</p>'
    return '<div>' + ''.join(blocks) + note + '</div>'


def format_attribute_rows(attributes: list[dict[str, Any]]) -> list[list[Any]]:
    return [
        [row['title_tr'], row['status_tr'], row['value_tr'], f"{row['raw_score']:.3f}"]
        for row in attributes
    ]


def clear_outputs():
    return '', None, None, [], '', ''


def analyze_photo(manager: ModelManager, image_path: str | None, mode_label: str, progress=None):
    if not image_path:
        return '', None, None, [], '', 'Lütfen önce bir kıyafet fotoğrafı yükleyin.'
    if progress is not None:
        progress(0.2, desc='Görsel hazırlanıyor ve model çalıştırılıyor...')
    mode = 'pipeline_v2' if mode_label == MODE_V2 else 'full'
    try:
        result = manager.predict(image_path, mode=mode)
    except Exception as exc:
        return '', None, None, [], '', f'**Hata:** {exc}'
    if progress is not None:
        progress(1.0, desc='Tamamlandı.')

    info = result['model_info']
    epoch_txt = f"epoch {info['epoch']}" if info['epoch'] is not None else 'epoch bilinmiyor'
    summary = (
        f"### Tahmin edilen kıyafet türü: **{result['garment_type_tr']}** (`{result['garment_type_code']}`)\n"
        f"- **Ham tür skoru:** `{result['garment_raw_score']:.3f}` *(kalibre edilmiş doğruluk yüzdesi değildir)*\n"
        f"- **Tahmin süresi:** `{result['elapsed_seconds']:.3f} sn` · **Cihaz:** `{result['device']}`\n"
        f"- **Modele verilen girdi:** {result['input_used']}\n"
        f"- **Model:** `{info['method']}` · {epoch_txt} · sha256 `{info['checkpoint_sha256']}`"
    )
    if result.get('routing'):
        r = result['routing']
        summary += f"\n- **Kırpma yönlendirmesi:** `{r['status']}` — {r['reason_tr']} *(kaba tür: {r['coarse_garment_type']})*"

    rows = format_attribute_rows(result['attributes'])
    colors_html = render_colors_html(result['colors'])
    return summary, result['overlay_image'], result['input_image'], rows, colors_html, ''


def build_demo(manager: ModelManager):
    import gradio as gr

    has_v2 = bool(manager.crop_run_dir and manager.source_run_dir)
    mode_choices = [MODE_FULL, MODE_V2] if has_v2 else [MODE_FULL]

    with gr.Blocks(title='CS423 — Kıyafet Özellik Tanıma Demosu') as demo:
        gr.Markdown(
            '# Kıyafet Özellik Tanıma Demosu (CS423 / CS466)\n'
            'Fotoğraftaki tek ana kıyafetin türünü (`tişört`, `gömlek`, `pantolon`, `eşofman altı`, `kazak`, `sweatshirt`), '
            'uygulanabilir görsel özelliklerini ve en fazla üç tahmini ana rengini çıkarır.\n\n'
            '> **Kapsam notu:** Kalıp (fit), lif yüzdesi ve fotoğraf sunumu bu model tarafından tahmin edilmez. '
            'Kumaş görünümü yalnızca görsel yüzey dokusu tahminidir; lif içeriği değildir.'
        )
        gr.Markdown(manager.status_summary())

        with gr.Row():
            with gr.Column(scale=1):
                image_input = gr.Image(type='filepath', label='Kıyafet fotoğrafı yükle', height=380)
                mode_select = gr.Radio(
                    choices=mode_choices,
                    value=MODE_FULL,
                    label='Çalışma modu',
                    interactive=len(mode_choices) > 1,
                )
                analyze_btn = gr.Button('Analiz et', variant='primary')
                error_box = gr.Markdown('')

            with gr.Column(scale=2):
                summary_md = gr.Markdown('')
                with gr.Row():
                    overlay_img = gr.Image(label='Orijinal / seçilen kutu (mavi: ham, kırmızı: %15 paylı)', height=240, interactive=False)
                    model_input_img = gr.Image(label='Özellik modeline verilen görüntü', height=240, interactive=False)
                attr_table = gr.Dataframe(
                    headers=['Özellik', 'Durum', 'Tahmin', 'Ham skor (kalibre değil)'],
                    datatype=['str', 'str', 'str', 'str'],
                    label='Görsel özellikler',
                    interactive=False,
                )
                colors_out = gr.HTML(label='Tahmini ana renkler')

        outputs = [summary_md, overlay_img, model_input_img, attr_table, colors_out, error_box]

        image_input.change(fn=clear_outputs, inputs=[], outputs=outputs)
        mode_select.change(fn=clear_outputs, inputs=[], outputs=outputs)

        def _run(path, mode_label, progress=gr.Progress()):
            return analyze_photo(manager, path, mode_label, progress=progress)

        analyze_btn.click(fn=_run, inputs=[image_input, mode_select], outputs=outputs)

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
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    manager = ModelManager(
        full_run_dir=args.model_dir,
        crop_run_dir=args.crop_model_dir,
        source_run_dir=args.source_model_dir,
        device=args.device,
    )
    demo = build_demo(manager)
    demo.launch(server_name=args.host, server_port=args.port, share=False)


if __name__ == '__main__':
    main()
