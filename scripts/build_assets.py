#!/usr/bin/env python3
"""Build every hand-made SVG of the profile into assets/. Only the ticker and the lab panel move.

Requires: pip install numpy scipy pillow fonttools brotli. Usage: python scripts/build_assets.py [name ...]
"""
import base64
import io
import re
import sys
from pathlib import Path

import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image

import chrome as c
from theme import COBALT, CYAN, ELECTRIC, FONTS, INK, LIME, MAGENTA, SILVER, STAR, STEEL, svg

OUT = Path(__file__).resolve().parent.parent / "assets"
ALL_FONTS = ("michroma", "mono", "mono-bold", "dot")
CURVE = "M0-100C4-22 22-4 100 0C22 4 4 22 0 100C-4 22-22 4-100 0C-22-4-4-22 0-100Z"
FACE = TTFont(FONTS / "michroma.woff2")


# ---------------------------------------------------------------- pixels

def rgb(hex_):
    return np.array([int(hex_[i:i + 2], 16) for i in (1, 3, 5)], float)


def uri(array, quality):
    buf = io.BytesIO()
    Image.fromarray(np.clip(array, 0, 255).astype("uint8")).save(buf, "WEBP", quality=quality, method=6)
    return f"data:image/webp;base64,{base64.b64encode(buf.getvalue()).decode()}"


def sprite(name, frames, x, y, w, h, dur, quality=84):
    """Frame-by-frame animation: one tall strip stepped inside a clipped window. Returns (css, markup)."""
    n, strip = len(frames), np.concatenate(frames)
    css = (f"@keyframes {name}{{from{{transform:none}}to{{transform:translateY(-{h * n}px)}}}}"
           f".{name}{{animation:{name} {dur}s steps({n}) infinite}}")
    return css, (f'<svg x="{x + 1}" y="{y + 1}" width="{w - 2}" height="{h - 2}" viewBox="1 1 {w - 2} {h - 2}">'
                 f'<image class="{name}" width="{w}" height="{h * n}" preserveAspectRatio="none" href="{uri(strip, quality)}"/></svg>')


def dither_ground(w, h, low, high, power=1.5):
    yy = np.mgrid[0:h, 0:w][0]
    return np.where(c.dither((yy / h) ** power * .8, 4)[..., None], rgb(high), rgb(low))


def metal(dist, radius, t, ground, **kw):
    """Chrome over `ground`, with an ink outline."""
    body, edge = c.coverage(dist)[..., None], c.coverage(dist, 5)[..., None]
    out = ground * (1 - edge) + rgb(INK) * edge
    return out * (1 - body) + c.shade(c.bevel(dist, radius), t, **kw) * body


def liquid(w, h, balls, n, ground, seed):
    """Metaballs. `balls(t)` yields (x, y, r) and must be periodic in t."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    frames = []
    for i in range(n):
        field = sum(r * r / ((xx - x) ** 2 + (yy - y) ** 2 + 60) for x, y, r in balls(i / n))
        frames.append(metal((1 - np.sqrt(field)) * 62, 40, i / n, ground, seed=seed, warp=.13))
    return frames


# ---------------------------------------------------------------- shared drawing

def width(text, size):
    """Advance width of Michroma text, so nothing is placed by guesswork."""
    cmap, hmtx = FACE.getBestCmap(), FACE["hmtx"]
    return sum(hmtx[cmap[ord(ch)]][0] for ch in text) * size / FACE["head"].unitsPerEm


def grid(x, y, w, h, step=32):
    d = "".join(f"M{x + g} {y}v{h}" for g in range(step, w, step)) + "".join(f"M{x} {y + g}h{w}" for g in range(step, h, step))
    return f'<path d="{d}" stroke="{ELECTRIC}" stroke-opacity=".28" fill="none"/>'


def frame(x, y, w, h, colour):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="none" stroke="{colour}" stroke-width="3"/>'


def head(x, y, w, title, jp, colour, size=34):
    return (f'<text class="d" x="{x}" y="{y}" font-size="{size}" fill="{colour}">{title}</text>'
            f'<text class="j" x="{x + w}" y="{y}" font-size="26" fill="{STEEL}" text-anchor="end">{jp}</text>')


def copy(x, y, *lines):
    return f'<g class="m" font-size="20.5" fill="{SILVER}">' + "".join(
        f'<text x="{x}" y="{y + i * 28}">{line}</text>' for i, line in enumerate(lines)) + "</g>"


def node(x, y, colour="#fff", r=6):
    return f'<rect x="{x - r}" y="{y - r}" width="{2 * r}" height="{2 * r}" fill="{INK}" stroke="{colour}" stroke-width="2"/>'


def horizon(w, y, h):
    """Cobalt rising out of ink in 1-bit pixels."""
    cell = 4
    ramp = np.repeat((np.linspace(0, 1, h // cell) ** 1.3)[:, None], w // cell, 1)
    pixels = np.where(c.dither(ramp)[..., None], rgb(COBALT), rgb(INK)).astype("uint8")
    buf = io.BytesIO()
    Image.fromarray(pixels).save(buf, "WEBP", lossless=True)
    return (f'<image y="{y}" width="{w}" height="{h}" preserveAspectRatio="none" style="image-rendering:pixelated" '
            f'href="data:image/webp;base64,{base64.b64encode(buf.getvalue()).decode()}"/>')


# 16x16 one-bit icons.
ICONS = {
    "business": """
................
.############...
.#..........#...
.#.######...#...
.#..........#...
.#.####.....#...
.#..........#...
.#.......##.#...
.#.......##.#...
.#....##.##.#...
.#.##.##.##.#...
.#.##.##.##.#...
.#.##.##.##.#...
.#..........#...
.############...
................""",
    "mobile": """
....########....
...#........#...
...#..####..#...
...#........#...
...##########...
...#........#...
...#.##.##..#...
...#.##.##..#...
...#........#...
...#.##.##..#...
...#.##.##..#...
...#........#...
...##########...
...#...##...#...
...#........#...
....########....""",
    "automation": """
.......##.......
.......##.......
........#.......
..############..
..#..........#..
..#.##....##.#..
###.##....##.###
#.#..........#.#
#.#..........#.#
###.########.###
..#..........#..
..############..
.....#....#.....
...##########...
...#........#...
...#........#...""",
    "web": """
.....######.....
...##..##..##...
..#...#..#...#..
.#....#..#....#.
.##############.
#....#....#....#
#....#....#....#
#....#....#....#
################
#....#....#....#
#....#....#....#
.##############.
.#....#..#....#.
..#...#..#...#..
...##..##..##...
.....######.....""",
    "infra": """
................
.##############.
.#............#.
.#.##.##....#.#.
.#............#.
.##############.
.##############.
.#............#.
.#.##.##....#.#.
.#............#.
.##############.
.......##.......
.......##.......
.##############.
.......##.......
................""",
}


def icon(name, x, y, px, colour):
    rows = ICONS[name].split()
    d = "".join(f"M{x + m.start() * px} {y + r * px}h{len(m[0]) * px}v{px}h-{len(m[0]) * px}z" for r, row in enumerate(rows) for m in re.finditer("#+", row))
    return f'<path d="{d}" fill="{colour}" shape-rendering="crispEdges"/>'


def hero():
    W, H = 1280, 500
    size = 1216 / width("VINSTROOM", 1)
    body = (f'<rect width="{W}" height="{H}" fill="{INK}"/>{horizon(W, 330, 170)}'
            f'<text class="d" x="32" y="66" font-size="24" fill="{SILVER}">COMPASS SOLUTIONS</text>'
            f'<text class="d" x="28" y="236" font-size="{size:.1f}" fill="#fff" stroke="#fff" stroke-width="3">VINSTROOM</text>'
            f'<text class="d" x="32" y="312" font-size="31" fill="{LIME}">Code, design, image and video.</text>'
            f'<path d="{STAR}" transform="translate(1204 58) scale(.36)" fill="#fff"/>')
    return svg(W, H, "VINSTROOM. Code, design, image and video.", body, fonts=("michroma",))


def ticker():
    W, H, x, row = 1280, 58, 0, ""
    for item in ("DESIGN SYSTEMS", "IMAGE GENERATION", "VIDEO GENERATION", "MOTION", "WEB", "MOBILE", "AUTOMATION", "CRM"):
        row += f'<path d="{STAR}" transform="translate({x + 26} 29) scale(.15)"/><text x="{x + 56}" y="38">{item}</text>'
        x += round(width(item, 24)) + 86
    css = f"@keyframes run{{to{{transform:translateX(-{x}px)}}}}.run{{animation:run 60s linear infinite}}"
    body = (f'<rect width="{W}" height="{H}" fill="{LIME}"/><g class="d run" font-size="24" fill="{INK}">{row}<g transform="translate({x})">{row}</g></g>'
            f'<path d="M0 2H{W}M0 {H - 2}H{W}" stroke="{INK}" stroke-width="4"/>')
    return svg(W, H, "design systems, image generation, video generation, motion, web, mobile, automation, CRM", body, css, ("michroma",))


# ---------------------------------------------------------------- lab

def bloom(B):
    """The picture the IMAGE panel resolves into: a chrome flower against a dithered cobalt sky."""
    S = B * 2
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    clouds = c.noise(S, S, 60, 5) + .5 * c.noise(S, S, 22, 6) + .25 * c.noise(S, S, 9, 7) + (yy / S - .62) * 3.2
    sky = dither_ground(S, S, "#123f8c", ELECTRIC, 1.1)
    sky = np.where(c.dither(np.clip(clouds * .55, 0, 1), 4)[..., None], rgb(SILVER), sky)
    x, y = xx - S * .5, yy - S * .47
    r, a = np.hypot(x, y), np.arctan2(y, x)
    petals = r - S * (.265 + .125 * np.cos(6 * a + .5 + r / S * 2.2))
    out = metal(petals * .75, S * .10, .1, sky, seed=11, warp=.12, ripple=2.8)
    out = metal(r - S * .085, S * .085, .6, out, seed=3, warp=.05, slick=.35)
    return np.asarray(Image.fromarray(out.astype("uint8")).resize((B, B), Image.LANCZOS)).astype(float)


def lab():
    W, H, B, top = 1280, 640, 384, 100
    cols = [32, 448, 864]
    src, rng = bloom(B), np.random.default_rng(7)
    denoise = []
    for i, block in enumerate([48, 48, 32, 24, 16, 12, 8, 4, 2, 1, 1, 1, 1, 1]):  # coarse blocks first
        n = B // block
        small = np.asarray(Image.fromarray(src.astype("uint8")).resize((n, n), Image.BOX)).astype(float)
        mixed = np.where(rng.random((n, n, 1)) < min(1, (i / 9) ** .8), small, rng.integers(0, 2, (n, n, 3)) * 255.0)
        denoise.append(np.asarray(Image.fromarray(mixed.astype("uint8")).resize((B, B), Image.NEAREST)))
    css1, image = sprite("dn", denoise, cols[1], top, B, B, 4.2)

    def balls(t):
        for k in range(6):
            a = c.TAU * (t * (1 if k % 2 else -1) + k / 6)
            yield (B / 2 + np.cos(a) * (72 + 13 * k), B / 2 + np.sin(a * (2 if k == 4 else 1) + k) * (62 + 13 * k),
                   33 - 2.6 * k + 14 * (k == 0))

    css2, video = sprite("vd", liquid(B, B, balls, 24, dither_ground(B, B, "#170414", "#5a0a48"), 21), cols[2], top, B, B, 2.4)

    cx, cy = cols[0] + B / 2, top + B / 2 - 24
    handles = ""
    for a in range(0, 360, 90):
        handles += (f'<g transform="rotate({a})"><path d="M0-138L5-30M0-138L-5-30" stroke="{CYAN}" stroke-width="1.6"/>'
                    f'<circle cx="5" cy="-30" r="4" fill="{CYAN}"/><circle cx="-5" cy="-30" r="4" fill="{CYAN}"/>{node(0, -138)}</g>')
    swatches = "".join(f'<rect x="{cols[0] + i * 64}" y="{top + B - 52}" width="64" height="52" fill="{k}"/>'
                       for i, k in enumerate((COBALT, SILVER, CYAN, MAGENTA, LIME, INK)))
    design = (grid(cols[0], top, B, B)
              + f'<g transform="translate({cx} {cy})" fill="none"><circle r="138" stroke="{STEEL}" stroke-dasharray="4 6"/><circle r="50" stroke="{STEEL}" stroke-dasharray="4 6"/>'
              f'<path d="M-166 0H166M0-166V166" stroke="{STEEL}" stroke-dasharray="2 6"/>'
              f'<g transform="scale(1.38)"><path class="fill" d="{CURVE}" fill="url(#holo)"/><path class="draw" pathLength="100" d="{CURVE}" stroke="{LIME}" stroke-width="2"/></g>{handles}</g>{swatches}')
    y = top + B + 24
    bars = (f'<g transform="translate({cols[1]} {y})"><rect width="{B}" height="10" fill="#23232b"/><rect class="load" width="{B}" height="10" fill="{CYAN}"/></g>'
            f'<g transform="translate({cols[2]} {y})"><path d="M0 5H{B}" stroke="#4a4a58" stroke-width="2"/>'
            + "".join(f'<path d="M{k} -3l8 8l-8 8l-8-8z" fill="{MAGENTA}"/>' for k in (8, 100, 164, 268, 376))
            + f'<rect class="head" x="-2" y="-8" width="4" height="26" fill="#fff"/></g>'
            f'<path d="M{cols[0]} {y + 5}h{B}M{cols[0]} {y - 2}v14M{cols[0] + B} {y - 2}v14" stroke="{LIME}" stroke-width="2"/>')
    css = css1 + css2 + (
        f".dn{{transform:translateY(-{B * 13}px)}}"  # resting frame when motion is reduced
        "@keyframes load{0%{transform:scaleX(0)}64%,100%{transform:scaleX(1)}}.load{animation:load 4.2s steps(14) infinite}"
        f"@keyframes head{{to{{transform:translateX({B}px)}}}}.head{{animation:head 2.4s linear infinite}}"
        ".draw{stroke-dasharray:100;animation:draw 6s ease-in-out infinite}@keyframes draw{0%{stroke-dashoffset:100}45%,100%{stroke-dashoffset:0}}"
        ".fill{animation:fill 6s infinite}@keyframes fill{0%,42%{opacity:0}56%,94%{opacity:1}100%{opacity:0}}")
    body = (f'<defs><linearGradient id="holo" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{CYAN}"/><stop offset=".3" stop-color="#fff"/><stop offset=".5" stop-color="{MAGENTA}"/>'
            f'<stop offset=".72" stop-color="{LIME}"/><stop offset="1" stop-color="{ELECTRIC}"/></linearGradient></defs><rect width="{W}" height="{H}" fill="{INK}"/>{design}{image}{video}{bars}')
    for x, title, jp, colour, lines in (
            (cols[0], "DESIGN", "設計", LIME, ("Identity, interfaces and", "design systems, in vector.")),
            (cols[1], "IMAGE", "画像", CYAN, ("AI image generation, taken", "from noise to final asset.")),
            (cols[2], "VIDEO", "映像", MAGENTA, ("AI clips, loops and motion,", "directed frame by frame."))):
        body += head(x, 70, B, title, jp, colour) + copy(x, top + B + 74, *lines) + frame(x, top, B, B, colour)
    return svg(W, H, "Design: identity, interfaces and design systems. Image: AI image generation. Video: AI clips, loops and motion.", body, css, ALL_FONTS)


# ---------------------------------------------------------------- still panels

def systems():
    rows = [("business", "BUSINESS SYSTEMS", "Custom CRMs, invoicing,", "scheduling and reporting."),
            ("mobile", "MOBILE", "Native Android apps that keep", "field teams on one backend."),
            ("automation", "AUTOMATION", "Bots, scrapers and cron jobs", "that do the boring work."),
            ("web", "WEB", "Fast multilingual sites, built to", "load instantly and convert."),
            ("infra", "INFRA", "CI/CD, monitoring and backups.", "We deploy what we build.")]
    W, rh = 1280, 132
    H = rh * len(rows) + 24
    body = f'<rect width="{W}" height="{H}" fill="{INK}"/>'
    for i, (mark, name, *lines) in enumerate(rows):
        y = 12 + i * rh
        if i:
            body += f'<path d="M32 {y}H1248" stroke="#2A2D38" stroke-width="2"/>'
        body += (icon(mark, 32, y + 34, 4, LIME) + f'<text class="d" x="136" y="{y + 80}" font-size="38" fill="#fff">{name}</text>'
                 + copy(800, y + 60, *lines))
    return svg(W, H, ". ".join(f"{name}: {' '.join(lines)}" for _, name, *lines in rows), body, fonts=("michroma", "mono"))


def card(name, lines, lang):
    W, H = 640, 240
    body = (f'<rect width="{W}" height="{H}" fill="{INK}"/><text class="d" x="32" y="68" font-size="36" fill="#fff">{name}</text>'
            f'{copy(32, 116, *lines)}<text class="m" x="32" y="206" font-size="20.5" fill="{LIME}">{lang}</text>'
            f'<path d="M572 206l28-28m-22 0h22v22" stroke="{LIME}" stroke-width="4" fill="none"/>')
    return svg(W, H, f"{name}: {' '.join(lines)} {lang}", body, fonts=("michroma", "mono"))


def footer():
    W, H = 1280, 330
    url = "COMPASSSOLUTIONS.IO"
    body = (f'<rect width="{W}" height="{H}" fill="{INK}"/>{horizon(W, 190, 140)}'
            f'<text class="d" x="32" y="104" font-size="54" fill="#fff">GOT SOMETHING TO BUILD?</text>'
            f'<rect x="32" y="150" width="{width(url, 30) + 56:.0f}" height="72" fill="{LIME}"/><text class="d" x="60" y="197" font-size="30" fill="{INK}">{url}</text>')
    return svg(W, H, "Got something to build? compasssolutions.io", body, fonts=("michroma",))


ASSETS = {
    "hero": hero, "ticker": ticker, "lab": lab, "systems": systems, "footer": footer,
    "card-swarm-hub": lambda: card("SWARM HUB", ["Isolated browser profiles, live", "transcription and AI chat personas."], "TypeScript"),
    "card-livenow": lambda: card("LIVE NOW", ["Android app that blocks distractions", "and runs your tasks and alarms."], "Kotlin"),
    "card-devsampler": lambda: card("DEVSAMPLER", ["Local gallery of UI components,", "templates, themes, icons and video."], "TypeScript"),
    "card-signal-loom": lambda: card("SIGNAL LOOM", ["Webhook and event-stream router", "with retries and delivery logs."], "TypeScript"),
}

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for asset in sys.argv[1:] or ASSETS:
        path = OUT / f"{asset}.svg"
        path.write_text(ASSETS[asset](), encoding="utf-8", newline="\n")
        print(f"{path.name}: {path.stat().st_size / 1024:.0f} KB")
