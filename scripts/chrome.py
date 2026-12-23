"""Liquid-chrome renderer: tapered-stroke lettering and metaballs, shaded with an oil-slick environment.

Everything is numpy. `t` runs 0..1 and every term is periodic in it, so frame sequences loop seamlessly.
"""
import numpy as np
from scipy import ndimage as nd

TAU = 2 * np.pi


def _curve(cx, cy, rx, ry, a0, a1, r, n=14):
    return [(cx + rx * np.cos(a), cy + ry * np.sin(a), r) for a in np.radians(np.linspace(a0, a1, n))]


# Letters are strokes of (x, y, radius) in cap-height units; a radius of 0 is a spike. (advance, strokes)
R = 0.115
GLYPHS = {
    "V": (1.14, [[(-.20, -.16, 0), (.10, .06, R), (.47, .92, .10), (.52, 1.34, 0)],
                 [(1.16, -.22, 0), (.88, .06, R), (.47, .92, .10)]]),
    "I": (.50, [[(.16, -.34, 0), (.16, .12, R), (.16, .88, R), (.16, 1.30, 0)],
                [(-.12, .02, 0), (.16, .07, .07), (.44, .02, 0)], [(-.12, .98, 0), (.16, .93, .07), (.44, .98, 0)]]),
    "N": (1.0, [[(.02, 1.28, 0), (.12, .88, R), (.12, .10, R), (-.18, -.10, 0)], [(.12, .10, R), (.80, .90, R)],
                [(.80, .90, R), (.80, .12, R), (.92, -.32, 0)]]),
    "S": (.92, [[(1.04, -.12, 0), (.72, .10, .10)] + _curve(.43, .28, .31, .22, -45, -270, R)
                + _curve(.43, .72, .33, .22, -90, 135, R) + [(.08, .92, .09), (-.24, 1.12, 0)]]),
    "T": (.96, [[(-.26, .20, 0), (.04, .07, .10), (.76, .07, .10), (1.08, -.10, 0)],
                [(.40, .07, R), (.40, .82, R), (.36, 1.42, 0)]]),
    "R": (.96, [[(-.16, -.06, 0), (.12, .08, R), (.12, .88, R), (.04, 1.30, 0)],
                [(.12, .08, R)] + _curve(.50, .31, .26, .23, -90, 90, R) + [(.12, .55, .09)],
                [(.42, .55, .09), (.74, .92, .10), (1.10, 1.16, 0)]]),
    "O": (1.10, [_curve(.50, .50, .42, .42, 0, 360, .10, 40), [(.50, -.02, .06), (.56, -.30, 0)],
                 [(.50, 1.02, .06), (.44, 1.28, 0)]]),
    "M": (1.24, [[(-.02, 1.26, 0), (.12, .88, R), (.16, .10, R), (-.12, -.16, 0)], [(.16, .10, R), (.58, .74, .10)],
                 [(.58, .74, .10), (1.0, .10, R)], [(1.30, -.24, 0), (1.0, .10, R), (1.04, .88, R), (1.20, 1.36, 0)]]),
    # Project marks, drawn with the same strokes.
    "hub": (1, [[(.5, .5, .20), (.5, .5, .20)]] + [
        [(.5, .5, .05), (.5 + .40 * np.cos(a), .5 + .40 * np.sin(a), .10), (.5 + .66 * np.cos(a), .5 + .66 * np.sin(a), 0)]
        for a in np.radians(range(30, 390, 60))]),
    "clock": (1, [_curve(.5, .5, .42, .42, 0, 360, .085, 40), [(.5, .16, .02), (.5, .5, .075), (.78, .62, .02)],
                  [(.12, .06, .07), (-.10, -.16, 0)], [(.88, .06, .07), (1.10, -.16, 0)],
                  [(.2, .88, .06), (.06, 1.14, 0)], [(.8, .88, .06), (.94, 1.14, 0)]]),
    "rook": (1, [[(.22, .02, .08), (.22, .24, .08), (.78, .24, .08), (.78, .02, .08)], [(.5, .02, .08), (.5, .24, .08)],
                 [(.5, .24, .19), (.5, .72, .20)], [(-.10, .80, 0), (.24, .80, .08), (.76, .80, .08), (1.10, .80, 0)],
                 [(.20, 1.02, .085), (.20, 1.02, .085)], [(.40, 1.02, .085), (.40, 1.02, .085)],
                 [(.60, 1.02, .085), (.60, 1.02, .085)], [(.80, 1.02, .085), (.80, 1.02, .085)]]),
    "loom": (1, [[(x, .5 + s * .30 * np.sin((x + .1) * 7.85), .075 * min(1, 4 * (x + .22), 4 * (1.22 - x)))
                  for x in np.linspace(-.22, 1.22, 26)] for s in (1, -1)] + [[(.5, -.18, 0), (.5, .5, .07), (.5, 1.18, 0)]]),
}


def word_field(word, w, h, size, x0, y0):
    """Signed distance (px, negative inside) for `word`, plus the centre of every O."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    field, pen, eyes = np.full((h, w), 1e3, np.float32), x0, []
    k = size * .045
    for ch in word:
        adv, strokes = GLYPHS[ch]
        if ch == "O":
            eyes.append((pen + .5 * size, y0 + .5 * size))
        for s in strokes:
            for (ax, ay, ra), (bx, by, rb) in zip(s, s[1:]):
                ax, bx = pen + ax * size, pen + bx * size
                ay, by = y0 + ay * size, y0 + by * size
                dx, dy = bx - ax, by - ay
                u = np.clip(((xx - ax) * dx + (yy - ay) * dy) / (dx * dx + dy * dy + 1e-6), 0, 1)
                d = np.hypot(xx - ax - u * dx, yy - ay - u * dy) - (ra + u * (rb - ra)) * size
                m = np.clip(k - np.abs(field - d), 0, None) / k  # smooth union, so joints pool like liquid
                field = np.minimum(field, d) - m * m * k * .25
        pen += adv * size
    return field, eyes, pen


def noise(h, w, scale, seed):
    n = nd.gaussian_filter(np.random.default_rng(seed).standard_normal((h, w)), scale, mode="wrap")
    return (n / n.std()).astype(np.float32)


CHROME = np.array([  # environment, looking up -> looking down; the white/black cut is the horizon
    (0, 14, 30, 74), (.16, 27, 86, 184), (.30, 120, 176, 255), (.42, 236, 244, 255), (.50, 255, 255, 255),
    (.525, 9, 9, 11), (.62, 40, 42, 56), (.76, 150, 158, 176), (.90, 240, 244, 250), (1, 255, 255, 255)], np.float32)


def shade(height, t, seed=0, warp=.10, slick=1.0, ripple=2.2, light=(-.45, -.70)):
    """Colour a height map (px) as liquid metal. Returns float RGB 0..255."""
    h, w = height.shape
    gy, gx = np.gradient(height)
    nz = 1 / np.sqrt(gx * gx + gy * gy + 1)
    nx, ny = -gx * nz, -gy * nz
    a, b, big = noise(h, w, 9, seed), noise(h, w, 9, seed + 1), noise(h, w, 34, seed + 2)
    flow = a * np.cos(TAU * t) + b * np.sin(TAU * t)
    v = np.clip(.5 + .5 * ny + .12 * nx + warp * flow, 0, 1)
    rgb = np.stack([np.interp(v, CHROME[:, 0], CHROME[:, i]) for i in (1, 2, 3)], -1)
    phase = ripple * (v + .45 * nx) + .55 * big + .35 * flow + t
    film = np.stack([.5 + .5 * np.cos(TAU * (phase + o)) for o in (0, .33, .67)], -1)
    film = np.clip((film - .5) * 1.7 + .5, 0, 1) * 255
    lum = rgb.mean(-1, keepdims=True) / 255
    amount = np.clip(.42 + .42 * big + .25 * np.abs(nx), 0, .92)[..., None] * slick * (1 - .75 * np.abs(lum * 2 - 1) ** 3)
    rgb = rgb * (1 - amount) + film * (.30 + .70 * lum) * amount
    lx, ly = light
    lz = np.sqrt(1 - lx * lx - ly * ly)
    spec = np.clip(nx * lx + ny * ly + nz * lz, 0, 1) ** 38
    return np.clip(rgb + 255 * spec[..., None], 0, 255)


def bevel(field, radius, soft=1.4):
    """Rounded height map from a signed distance field."""
    d = np.clip(-field / radius, 0, 1)
    return nd.gaussian_filter(np.sqrt(1 - (1 - d) ** 2) * radius, soft)


def coverage(field, grow=0.0):
    return np.clip(grow - field + .5, 0, 1)


BAYER = np.array([[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26], [12, 44, 4, 36, 14, 46, 6, 38],
                  [60, 28, 52, 20, 62, 30, 54, 22], [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25],
                  [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]]) / 64 + 1 / 128


def dither(value, cell=1):
    """Ordered 1-bit dither of a 0..1 map."""
    h, w = value.shape
    yy, xx = np.mgrid[0:h, 0:w] // cell
    return value > BAYER[yy % 8, xx % 8]


def cutout(rgb):
    """Alpha for the avatar with its flat sky removed (only large sky regions; blue reflections stay)."""
    r, g, b = (rgb[..., i].astype(float) for i in range(3))
    sky = (b - r > 70) & (b - g > 45) & (b > 150)
    labels, n = nd.label(sky)
    sizes = nd.sum(sky, labels, range(1, n + 1))
    gone = np.isin(labels, 1 + np.flatnonzero(sizes > 6000))
    solid = nd.binary_opening(~gone, iterations=1) | nd.binary_dilation(gone, iterations=1) & ~gone
    return nd.gaussian_filter(solid.astype(float), .6)
