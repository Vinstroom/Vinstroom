"""Liquid-chrome renderer: height maps shaded with an oil-slick environment.

Everything is numpy. `t` runs 0..1 and every term is periodic in it, so frame sequences loop seamlessly.
"""
import numpy as np
from scipy import ndimage as nd

TAU = 2 * np.pi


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
