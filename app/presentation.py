"""Structured result helpers and perceptual Turkish color naming."""
from __future__ import annotations

import colorsys
import html
import math

# Perceptual sRGB anchors for Turkish garment color names (matched in CIELAB).
_COLOR_ANCHORS: tuple[tuple[str, tuple[int, int, int]], ...] = (
    ('Siyah', (18, 18, 20)),
    ('Koyu gri', (62, 64, 68)),
    ('Koyu gri', (84, 86, 90)),
    ('Gri', (128, 130, 134)),
    ('Açık gri', (186, 188, 192)),
    ('Açık gri', (214, 216, 220)),
    ('Beyaz', (246, 246, 245)),
    ('Krem', (242, 235, 218)),
    ('Krem', (234, 225, 204)),
    ('Bej', (212, 195, 168)),
    ('Bej', (186, 168, 144)),
    ('Bej', (168, 152, 134)),
    ('Haki', (108, 110, 74)),
    ('Haki', (88, 94, 62)),
    ('Kahverengi', (126, 84, 54)),
    ('Kahverengi', (154, 108, 72)),
    ('Koyu kahverengi', (74, 48, 34)),
    ('Bordo', (118, 26, 42)),
    ('Bordo', (92, 24, 38)),
    ('Kırmızı', (204, 38, 42)),
    ('Kırmızı', (178, 32, 36)),
    ('Turuncu', (224, 114, 44)),
    ('Turuncu', (206, 94, 46)),
    ('Hardal', (196, 152, 46)),
    ('Sarı', (236, 208, 66)),
    ('Sarı', (242, 224, 118)),
    ('Koyu yeşil', (30, 74, 48)),
    ('Yeşil', (56, 138, 78)),
    ('Yeşil', (92, 164, 104)),
    ('Yeşil', (86, 116, 92)),
    ('Turkuaz', (54, 174, 178)),
    ('Turkuaz', (108, 198, 194)),
    ('Açık mavi', (134, 182, 222)),
    ('Açık mavi', (168, 204, 232)),
    ('Açık mavi', (142, 164, 188)),
    ('Mavi', (52, 108, 184)),
    ('Mavi', (74, 126, 176)),
    ('Mavi', (86, 108, 136)),
    ('Mavi', (108, 128, 154)),
    ('Mavi', (72, 92, 120)),
    ('Lacivert', (28, 44, 84)),
    ('Lacivert', (38, 56, 102)),
    ('Lacivert', (50, 66, 96)),
    ('Mor', (112, 62, 146)),
    ('Mor', (78, 42, 104)),
    ('Lila', (186, 154, 208)),
    ('Pembe', (226, 136, 168)),
    ('Pembe', (236, 176, 194)),
    ('Pembe', (196, 78, 128)),
)


def _srgb_to_lab(rgb: tuple[int, int, int] | list[int]) -> tuple[float, float, float]:
    def _lin(c: float) -> float:
        c = max(0.0, min(1.0, c / 255.0))
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = _lin(rgb[0]), _lin(rgb[1]), _lin(rgb[2])
    x = (r * 0.4124564 + g * 0.3575761 + b * 0.1804375) / 0.95047
    y = (r * 0.2126729 + g * 0.7151522 + b * 0.0721750) / 1.00000
    z = (r * 0.0193339 + g * 0.1191920 + b * 0.9503041) / 1.08883

    def _f(t: float) -> float:
        return t ** (1.0 / 3.0) if t > 0.008856 else (7.787 * t) + (16.0 / 116.0)

    fx, fy, fz = _f(x), _f(y), _f(z)
    return (116.0 * fy - 16.0, 500.0 * (fx - fy), 200.0 * (fy - fz))


_ANCHOR_LABS = tuple((name, _srgb_to_lab(rgb)) for name, rgb in _COLOR_ANCHORS)


def color_name(rgb) -> str:
    """Return an approximate Turkish garment color name using CIELAB distance."""
    clamped = [max(0, min(255, int(v))) for v in rgb]
    l1, a1, b1 = _srgb_to_lab(clamped)
    best_name = 'Gri'
    best_dist = float('inf')
    for name, (l2, a2, b2) in _ANCHOR_LABS:
        # Slightly down-weight lightness vs chroma to keep hue identity crisp.
        dl = (l1 - l2) * 0.85
        da = a1 - a2
        db = b1 - b2
        dist = dl * dl + da * da + db * db
        if dist < best_dist:
            best_dist = dist
            best_name = name
    return best_name


def format_colors(colors) -> list[dict]:
    """Build structured ranked color palette entries with wheel coordinates."""
    if not colors:
        return []
    formatted = []
    placed = []
    for item in colors[:3]:
        rgb = [max(0, min(255, int(v))) for v in item['rgb']]
        hex_code = '#{:02X}{:02X}{:02X}'.format(*rgb)
        rank = len(placed) + 1
        hue, saturation, _ = colorsys.rgb_to_hsv(*(v / 255 for v in rgb))
        angle = hue * math.tau - math.pi / 2
        radius = saturation * 98
        x, y = 128 + math.cos(angle) * radius, 128 + math.sin(angle) * radius
        for _ in range(8):
            if all(math.hypot(x - px, y - py) >= 29 for px, py in placed):
                break
            angle += 0.38
            radius = min(99, max(23, radius + 12))
            x, y = 128 + math.cos(angle) * radius, 128 + math.sin(angle) * radius
        placed.append((x, y))
        formatted.append({
            'rank': rank,
            'rgb': rgb,
            'hex': hex_code,
            'name': color_name(rgb),
            'x_pct': round(x / 2.56, 2),
            'y_pct': round(y / 2.56, 2),
        })
    return formatted


def filter_attributes(attributes) -> list[dict]:
    """Return only known applicable attributes; omit unknown/hidden outputs."""
    visible = []
    for item in attributes or []:
        if not isinstance(item, dict):
            title, status, value, *_ = item
            if status != 'Uygulanır' or value in ('—', 'Belirlenemedi'):
                continue
            feature = str(title)
        else:
            if item.get('status') != 'applicable' or not item.get('value_codes'):
                continue
            if any(code in {'unknown', 'not_visible', 'not_applicable'} for code in item['value_codes']):
                continue
            feature = item.get('feature', '')
            title, value = item['title_tr'], item['value_tr']
        if any(word in str(value).lower() for word in ('belirsiz', 'bilinmiyor', 'belirlenemedi')):
            continue
        visible.append({
            'feature': str(feature),
            'title_tr': str(title),
            'value_tr': str(value),
        })
    return visible


def render_colors_html(colors, preview=False):
    formatted = format_colors(colors)
    if not formatted:
        return ''
    dots, legend = [], []
    for item in formatted:
        rank, label, hex_code = item['rank'], item['name'], item['hex']
        dots.append(
            f'<span class="palette-dot" style="left:{item["x_pct"]:.2f}%;top:{item["y_pct"]:.2f}%;--swatch:{hex_code}" '
            f'title="Renk {rank}: {html.escape(label)} {hex_code}">{rank}</span>'
        )
        legend.append(
            f'<button type="button" class="color-copy" data-copy-color="{hex_code}" '
            f'aria-label="Renk {rank}, {html.escape(label)}, {hex_code}. HEX kodunu kopyala">'
            f'<span class="color-chip" style="background:{hex_code}"></span>'
            f'<span class="color-text"><small>Renk {rank}</small><strong>{html.escape(label)}</strong>'
            f'<span class="hex-code">{hex_code}</span></span><span class="copy-mark" aria-hidden="true">⧉</span></button>'
        )
    return (
        '<section class="palette-section"><h2>Renk paleti</h2><div class="palette-layout">'
        '<div class="palette-wheel" aria-label="Ton ve doygunluk paleti">' + ''.join(dots) +
        '</div><div class="palette-legend">' + ''.join(legend) + '</div></div>'
        '<span class="copy-feedback" role="status" aria-live="polite"></span></section>'
    )


def render_attributes_html(attributes):
    visible = filter_attributes(attributes)
    if not visible:
        return ''
    fields = [
        f'<div class="attribute-row"><dt>{html.escape(item["title_tr"])}</dt>'
        f'<dd>{html.escape(item["value_tr"])}</dd></div>'
        for item in visible
    ]
    return '<section class="attribute-section"><h2>Özellikler</h2><dl>' + ''.join(fields) + '</dl></section>'


def render_error_html(message):
    return f'<div class="flow-error" role="alert">{html.escape(str(message))}</div>' if message else ''


def loader_html(text):
    return (
        '<div class="flow-loader" role="status" aria-live="polite"><div class="scan-icon">'
        '<svg viewBox="0 0 100 100" aria-hidden="true"><path d="M29 21 41 15Q50 25 59 15L71 21 88 39 74 52 67 44V85H33V44L26 52 12 39Z"/>'
        '</svg><span class="scan-line"></span></div><h2>' + html.escape(text) +
        '</h2><span class="loading-dots" aria-hidden="true"><i></i><i></i><i></i></span></div>'
    )
