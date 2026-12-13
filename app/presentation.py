"""Compact result views and approximate color names."""
import colorsys
import html
import math


def color_name(rgb):
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    if v < .16:
        return 'Siyah'
    if s < .09:
        return 'Beyaz' if v > .86 else ('Açık gri' if v > .60 else 'Gri')
    hue = h * 360
    if 15 <= hue <= 65 and s < .35 and v > .70:
        return 'Krem' if v > .89 else 'Bej'
    if 12 <= hue <= 50 and v < .65:
        return 'Kahverengi'
    if hue < 15 or hue >= 345:
        if v > .72 and s < .52:
            return 'Pembe'
        return 'Bordo' if v < .56 else 'Kırmızı'
    for end, name in [(42, 'Turuncu'), (68, 'Sarı'), (160, 'Yeşil'), (195, 'Turkuaz'),
                      (255, 'Mavi'), (290, 'Mor'), (345, 'Pembe')]:
        if hue < end:
            return 'Lacivert' if name == 'Mavi' and v < .48 else name
    return 'Kırmızı'


def render_colors_html(colors, preview=False):
    if not colors:
        return ''
    dots, legend, placed = [], [], []
    for item in colors[:3]:
        rgb = [max(0, min(255, int(v))) for v in item['rgb']]
        hex_code = '#{:02X}{:02X}{:02X}'.format(*rgb)
        rank = int(item.get('rank', len(placed) + 1))
        hue, saturation, _ = colorsys.rgb_to_hsv(*(v / 255 for v in rgb))
        angle = hue * math.tau - math.pi / 2
        radius = saturation * 98
        x, y = 128 + math.cos(angle) * radius, 128 + math.sin(angle) * radius
        for attempt in range(8):
            if all(math.hypot(x - px, y - py) >= 29 for px, py in placed):
                break
            angle += .38
            radius = min(99, max(23, radius + 12))
            x, y = 128 + math.cos(angle) * radius, 128 + math.sin(angle) * radius
        placed.append((x, y))
        label = color_name(rgb)
        dots.append(f'<span class="palette-dot" style="left:{x/2.56:.2f}%;top:{y/2.56:.2f}%;--swatch:{hex_code}" '
                    f'title="Renk {rank}: {html.escape(label)} {hex_code}">{rank}</span>')
        legend.append(f'<button type="button" class="color-copy" data-copy-color="{hex_code}" '
                      f'aria-label="Renk {rank}, {html.escape(label)}, {hex_code}. HEX kodunu kopyala">'
                      f'<span class="color-chip" style="background:{hex_code}"></span>'
                      f'<span class="color-text"><small>Renk {rank}</small><strong>{html.escape(label)}</strong>'
                      f'<span class="hex-code">{hex_code}</span></span><span class="copy-mark" aria-hidden="true">⧉</span></button>')
    return ('<section class="palette-section"><h2>Renk paleti</h2><div class="palette-layout">'
            '<div class="palette-wheel" aria-label="Ton ve doygunluk paleti">' + ''.join(dots) +
            '</div><div class="palette-legend">' + ''.join(legend) + '</div></div>'
            '<span class="copy-feedback" role="status" aria-live="polite"></span></section>')


def render_attributes_html(attributes):
    fields = []
    for item in attributes:
        if not isinstance(item, dict):
            title, status, value, *_ = item
            if status != 'Uygulanır' or value in ('—', 'Belirlenemedi'):
                continue
        else:
            if item.get('status') != 'applicable' or not item.get('value_codes'):
                continue
            if any(code in {'unknown', 'not_visible', 'not_applicable'} for code in item['value_codes']):
                continue
            title, value = item['title_tr'], item['value_tr']
        if any(word in str(value).lower() for word in ('belirsiz', 'bilinmiyor', 'belirlenemedi')):
            continue
        fields.append(f'<div class="attribute-row"><dt>{html.escape(str(title))}</dt>'
                      f'<dd>{html.escape(str(value))}</dd></div>')
    if not fields:
        return ''
    return '<section class="attribute-section"><h2>Özellikler</h2><dl>' + ''.join(fields) + '</dl></section>'


def render_error_html(message):
    return f'<div class="flow-error" role="alert">{html.escape(str(message))}</div>' if message else ''


def loader_html(text):
    return ('<div class="flow-loader" role="status" aria-live="polite"><div class="scan-icon">'
            '<svg viewBox="0 0 100 100" aria-hidden="true"><path d="M29 21 41 15Q50 25 59 15L71 21 88 39 74 52 67 44V85H33V44L26 52 12 39Z"/>'
            '</svg><span class="scan-line"></span></div><h2>' + html.escape(text) +
            '</h2><span class="loading-dots" aria-hidden="true"><i></i><i></i><i></i></span></div>')
