#!/usr/bin/env python3
"""Offline demo of the viewer's bicubic upscaling (no sensor or Processing needed).

This is a line-by-line Python port of CCInterpolator.cubicInterpolate() and Pixel.display() from
viewer/sketch_8x8pixels. It renders an 8x8 frame twice, once as raw sensor pixels and once
upscaled 16x, using the sketch's colour map (HSB hue 236 for cold down to 0 for hot, S=86%, B=97%).

    python3 tools/bicubic_demo.py docs/img/bicubic_demo.png

Requires Pillow. The default frame is the `datatest` array from sketch_8x8pixels.pde (synthetic values).
"""
import colorsys
import sys

from PIL import Image, ImageDraw

DATATEST = [
    [1, 2, 3, 4, 1, 2, 3, 4],
    [2, 5, 6, 8, 1, 2, 3, 4],
    [5, 10, 8, 7, 1, 2, 3, 4],
    [7, 6, 4, 8, 1, 2, 3, 4],
    [1, 2, 3, 4, 1, 2, 3, 4],
    [2, 5, 6, 8, 1, 2, 3, 4],
    [5, 10, 8, 7, 1, 2, 3, 4],
    [7, 6, 4, 8, 1, 2, 3, 4],
]


def coefficients(p):
    """Bicubic (Catmull-Rom) coefficients for a 4x4 neighbourhood, as in updateCoefficients()."""
    a = [[0.0] * 4 for _ in range(4)]
    a[0][0] = p[1][1]
    a[0][1] = -.5 * p[1][0] + .5 * p[1][2]
    a[0][2] = p[1][0] - 2.5 * p[1][1] + 2 * p[1][2] - .5 * p[1][3]
    a[0][3] = -.5 * p[1][0] + 1.5 * p[1][1] - 1.5 * p[1][2] + .5 * p[1][3]
    a[1][0] = -.5 * p[0][1] + .5 * p[2][1]
    a[1][1] = .25 * p[0][0] - .25 * p[0][2] - .25 * p[2][0] + .25 * p[2][2]
    a[1][2] = (-.5 * p[0][0] + 1.25 * p[0][1] - p[0][2] + .25 * p[0][3] + .5 * p[2][0] - 1.25 * p[2][1]
               + p[2][2] - .25 * p[2][3])
    a[1][3] = (.25 * p[0][0] - .75 * p[0][1] + .75 * p[0][2] - .25 * p[0][3] - .25 * p[2][0] + .75 * p[2][1]
               - .75 * p[2][2] + .25 * p[2][3])
    a[2][0] = p[0][1] - 2.5 * p[1][1] + 2 * p[2][1] - .5 * p[3][1]
    a[2][1] = (-.5 * p[0][0] + .5 * p[0][2] + 1.25 * p[1][0] - 1.25 * p[1][2] - p[2][0] + p[2][2]
               + .25 * p[3][0] - .25 * p[3][2])
    a[2][2] = (p[0][0] - 2.5 * p[0][1] + 2 * p[0][2] - .5 * p[0][3] - 2.5 * p[1][0] + 6.25 * p[1][1]
               - 5 * p[1][2] + 1.25 * p[1][3] + 2 * p[2][0] - 5 * p[2][1] + 4 * p[2][2] - p[2][3]
               - .5 * p[3][0] + 1.25 * p[3][1] - p[3][2] + .25 * p[3][3])
    a[2][3] = (-.5 * p[0][0] + 1.5 * p[0][1] - 1.5 * p[0][2] + .5 * p[0][3] + 1.25 * p[1][0]
               - 3.75 * p[1][1] + 3.75 * p[1][2] - 1.25 * p[1][3] - p[2][0] + 3 * p[2][1] - 3 * p[2][2]
               + p[2][3] + .25 * p[3][0] - .75 * p[3][1] + .75 * p[3][2] - .25 * p[3][3])
    a[3][0] = -.5 * p[0][1] + 1.5 * p[1][1] - 1.5 * p[2][1] + .5 * p[3][1]
    a[3][1] = (.25 * p[0][0] - .25 * p[0][2] - .75 * p[1][0] + .75 * p[1][2] + .75 * p[2][0]
               - .75 * p[2][2] - .25 * p[3][0] + .25 * p[3][2])
    a[3][2] = (-.5 * p[0][0] + 1.25 * p[0][1] - p[0][2] + .25 * p[0][3] + 1.5 * p[1][0] - 3.75 * p[1][1]
               + 3 * p[1][2] - .75 * p[1][3] - 1.5 * p[2][0] + 3.75 * p[2][1] - 3 * p[2][2]
               + .75 * p[2][3] + .5 * p[3][0] - 1.25 * p[3][1] + p[3][2] - .25 * p[3][3])
    a[3][3] = (.25 * p[0][0] - .75 * p[0][1] + .75 * p[0][2] - .25 * p[0][3] - .75 * p[1][0]
               + 2.25 * p[1][1] - 2.25 * p[1][2] + .75 * p[1][3] + .75 * p[2][0] - 2.25 * p[2][1]
               + 2.25 * p[2][2] - .75 * p[2][3] - .25 * p[3][0] + .75 * p[3][1] - .75 * p[3][2]
               + .25 * p[3][3])
    return a


def value(a, x, y):
    return sum(a[i][j] * x ** i * y ** j for i in range(4) for j in range(4))


def clamp(v):
    return min(max(v, 0), 7)


def upscale(data, scale):
    """Edge pixels are replicated. (The original sketch swaps two corner cases; see docs/code-review.md.)"""
    out = [[0.0] * (8 * scale) for _ in range(8 * scale)]
    for j in range(8):
        for i in range(8):
            sub = [[data[clamp(x + i - 1)][clamp(y + j - 1)] for y in range(4)] for x in range(4)]
            a = coefficients(sub)
            for n in range(scale):
                for m in range(scale):
                    out[i * scale + m][j * scale + n] = value(a, m / scale, n / scale)
    return out


def colour(t, tmin, tmax):
    hue = (t - tmin) / (tmax - tmin) * (0 - 236) + 236
    hue = min(max(hue, 0), 236)
    r, g, b = colorsys.hsv_to_rgb(hue / 360.0, 0.86, 0.97)
    return int(r * 255), int(g * 255), int(b * 255)


def render(matrix, px, tmin, tmax):
    n = len(matrix)
    img = Image.new('RGB', (n * px, n * px))
    d = ImageDraw.Draw(img)
    for x in range(n):
        for y in range(n):
            d.rectangle([x * px, y * px, x * px + px - 1, y * px + px - 1], fill=colour(matrix[x][y], tmin, tmax))
    return img


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else 'bicubic_demo.png'
    scale = 16
    raw = render(DATATEST, 48, 1, 10)
    smooth = render(upscale(DATATEST, scale), 3, 1, 10)
    canvas = Image.new('RGB', (raw.width * 2 + 24, raw.height + 30), 'white')
    canvas.paste(raw, (0, 30))
    canvas.paste(smooth, (raw.width + 24, 30))
    d = ImageDraw.Draw(canvas)
    d.text((4, 8), 'raw 8x8 frame (synthetic test data)', fill='black')
    d.text((raw.width + 28, 8), 'bicubic x%d (viewer algorithm)' % scale, fill='black')
    canvas.save(out)
    print('wrote', out)


if __name__ == '__main__':
    main()
