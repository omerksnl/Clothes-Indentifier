"""Image-space target selection for the demo."""
import math


def manual_box(points, size):
    if len(points or []) != 2 or any(len(p) != 2 for p in points):
        raise ValueError('Kıyafetin iki karşı köşesine tıklayın.')
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for p in points for v in p):
        raise ValueError('Kutu koordinatları geçersiz.')
    width, height = size
    xs, ys = zip(*points)
    box = [math.floor(min(xs)), math.floor(min(ys)), math.ceil(max(xs)), math.ceil(max(ys))]
    if box[0] < 0 or box[1] < 0 or box[2] > width or box[3] > height:
        raise ValueError('Kutu görüntünün içinde olmalı.')
    if box[2] - box[0] < 8 or box[3] - box[1] < 8:
        raise ValueError('Kutu çok küçük; kıyafetin tamamını seçin.')
    return box


def add_corner(points, point):
    return ([list(point)] if len(points or []) >= 2 else list(points or []) + [list(point)])
