#!/usr/bin/env python3
"""Build every hand-made SVG of the profile into assets/.

Requires: pip install numpy scipy pillow fonttools brotli. Usage: python scripts/build_assets.py [name ...]
"""
import base64
import io
import sys
from pathlib import Path

import numpy as np
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from PIL import Image

import chrome as c
from theme import COBALT, CYAN, ELECTRIC, FONTS, INK, LIME, MAGENTA, SILVER, STAR, STEEL, star, svg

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


def wire(d, colour, dur=2.4, delay=0.0):
    """A dim path with a bright pulse running along it."""
    return (f'<path d="{d}" stroke="{STEEL}" stroke-opacity=".6" stroke-width="2" fill="none"/>'
            f'<path class="pulse" style="animation-duration:{dur}s;animation-delay:-{delay:.1f}s" pathLength="100" d="{d}" stroke="{colour}" stroke-width="4" fill="none"/>')


CURSOR = f'<path d="M0 0L0 26L7 20L12 31L17 29L12 18L21 18Z" fill="#fff" stroke="{INK}" stroke-width="2"/>'
PULSE = ".pulse{stroke-dasharray:9 91;animation:pulse 2.4s linear infinite}@keyframes pulse{from{stroke-dashoffset:9}to{stroke-dashoffset:-91}}"
BLINK = ".blink{animation:blink 1.6s steps(1) infinite}@keyframes blink{0%,60%{opacity:1}61%,100%{opacity:.15}}"


# ---------------------------------------------------------------- hero

def outline(text, size, x, y):
    """Glyph outlines plus their real on-curve anchors and control handles."""
    glyphs, cmap, k = FACE.getGlyphSet(), FACE.getBestCmap(), size / FACE["head"].unitsPerEm
    d, anchors, handles = "", set(), ""
    for ch in text:
        name = cmap[ord(ch)]
        pen = DecomposingRecordingPen(glyphs)
        glyphs[name].draw(pen)
        for op, raw in pen.value:
            pts = [(round(x + px * k, 1), round(y - py * k, 1)) for px, py in raw]
            if op == "closePath":
                d += "Z"
                continue
            if op == "qCurveTo":  # TrueType leaves the on-curve points between control points implied
                for i, q in enumerate(pts[:-1]):
                    end = pts[-1] if i == len(pts) - 2 else ((q[0] + pts[i + 1][0]) / 2, (q[1] + pts[i + 1][1]) / 2)
                    d += f"Q{q[0]} {q[1]} {end[0]:.1f} {end[1]:.1f}"
                handles += f"M{prev[0]} {prev[1]}L{pts[0][0]} {pts[0][1]}M{pts[-1][0]} {pts[-1][1]}L{pts[-2][0]} {pts[-2][1]}"
            else:
                d += f"{'M' if op == 'moveTo' else 'L'}{pts[0][0]} {pts[0][1]}"
            prev = pts[-1]
            anchors.add(prev)
        x += FACE["hmtx"][name][0] * k
    return d, sorted(anchors), handles


def hero():
    W, H = 1280, 784
    size = 1130 / width("VINSTROOM", 1)
    d, anchors, handles = outline("VINSTROOM", size, 75, 240)
    top, base = min(y for _, y in anchors), max(y for _, y in anchors)
    shift = 182 - (top + base) / 2  # centre the word in its frame
    guides = "".join(f"M32 {y:.0f}H1248" for y in (base + shift, top + shift, 182))
    word = (grid(32, 72, 1216, 220) + f'<path d="{guides}" stroke="{STEEL}" stroke-dasharray="4 6"/><g transform="translate(0 {shift:.1f})">'
            f'<path class="glitch" transform="translate(8 0)" fill="{MAGENTA}" d="{d}"/><path class="glitch" transform="translate(-8 0)" fill="{CYAN}" d="{d}"/>'
            f'<path class="fill" d="{d}" fill="#fff" stroke="#fff" stroke-width="5"/>'
            f'<path class="draw" pathLength="100" d="{d}" fill="none" stroke="{LIME}" stroke-width="2.5"/>'
            f'<g class="pts"><path d="{handles}" stroke="{CYAN}" stroke-width="1.6"/>'
            + "".join(f'<rect x="{x - 4:.1f}" y="{y - 4:.1f}" width="8" height="8" fill="{INK}" stroke="{LIME}" stroke-width="1.8"/>' for x, y in anchors) + "</g></g>")

    bx, by, bw, bh = 448, 316, 800, 260

    def balls(t):
        for k in range(9):
            a = c.TAU * (t * (1 if k % 2 else -1) + k / 9)
            yield bw / 2 + np.cos(a) * (90 + 30 * k), bh / 2 + np.sin(a + k) * (34 + 5 * k), 40 - 2.4 * k + 12 * (k == 0)

    css, blob = sprite("lq", liquid(bw, bh, balls, 20, dither_ground(bw, bh, COBALT, ELECTRIC), 33), bx, by, bw, bh, 2.6)

    # Timeline: one track per discipline.
    tracks, ty = "", 604
    clips = {"CODE": (SILVER, [(0, 250), (262, 300), (590, 210)]), "DESIGN": (LIME, [(40, 330), (400, 180), (640, 120)]),
             "IMAGE": (CYAN, [(120, 160), (292, 260), (568, 200)]), "VIDEO": (MAGENTA, [(210, 280), (502, 298)])}
    for i, (name, (colour, spans)) in enumerate(clips.items()):
        y = ty + i * 38
        tracks += (f'<text class="d" x="32" y="{y + 23}" font-size="22" fill="{colour}">{name}</text><path d="M200 {y + 15}H432" stroke="{colour}" stroke-width="2" stroke-dasharray="2 8"/>'
                   f'<rect x="{bx}" y="{y}" width="{bw}" height="30" fill="#15151b"/>')
        for s, (at, w) in enumerate(spans):
            x = bx + at
            tracks += f'<rect x="{x}" y="{y}" width="{w}" height="30" fill="{colour}"/>'
            if name == "CODE":
                bits = "".join(f"M{x + 12 + k} {y + 10 + (k * 7 + s) % 3 * 5}h{8 + k % 5 * 3}" for k in range(0, w - 40, 27))
            elif name == "DESIGN":
                bits = f"M{x + 12} {y + 22}C{x + w * .4:.0f} {y + 22} {x + w * .4:.0f} {y + 8} {x + w - 12} {y + 8}"
            elif name == "IMAGE":
                bits = "".join(f"M{x + 12 + k} {y + 6}v18" for k in range(0, w - 16, 9 + s * 3))
            else:
                bits = "".join(f"M{x + 14 + k} {y + 9}l6 6l-6 6l-6-6z" for k in range(0, w - 16, 44))
            tracks += f'<path d="{bits}" stroke="{INK}" stroke-width="2.5" fill="none"/>'
    tracks += f'<g class="play"><path d="M{bx} {ty - 12}V{ty + 152}" stroke="#fff" stroke-width="3"/><path d="M{bx - 9} {ty - 18}h18v9l-9 9l-9-9z" fill="#fff"/></g>'

    body = (f'<rect width="{W}" height="{H}" fill="{INK}"/>'
            f'<text class="m" font-weight="700" x="32" y="48" font-size="22" fill="{SILVER}">COMPASS SOLUTIONS</text>'
            f'<text class="j" x="1248" y="50" font-size="26" fill="{STEEL}" text-anchor="end">液体金属</text>'
            f"{word}{frame(32, 72, 1216, 220, LIME)}{grid(32, by, 384, bh)}{frame(32, by, 384, bh, CYAN)}"
            f'<g class="d" font-size="29" fill="#fff"><text x="56" y="{by + 62}">FULL-STACK</text><text x="56" y="{by + 108}">CODE, DESIGN,</text><text x="56" y="{by + 154}">IMAGE + VIDEO</text>'
            f'<text x="56" y="{by + 200}">GENERATION<tspan class="blink" fill="{LIME}">_</tspan></text></g>'
            f"{blob}{frame(bx, by, bw, bh, MAGENTA)}{star(bx + 742, by + 52, 34, .3)}{star(bx + 60, by + 206, 26, 1.8, LIME, 2.7)}{tracks}")
    css += BLINK + (
        ".draw{stroke-dasharray:100;animation:draw 9s ease-in-out infinite}@keyframes draw{0%{stroke-dashoffset:100}26%,100%{stroke-dashoffset:0}}"
        ".fill{animation:fill 9s infinite}@keyframes fill{0%,20%{opacity:.1}30%,100%{opacity:1}}"
        ".pts{animation:pts 9s infinite;opacity:0}@keyframes pts{0%,30%{opacity:1}40%,94%{opacity:0}100%{opacity:1}}"
        ".glitch{opacity:0;animation:gl 9s steps(1) infinite}@keyframes gl{0%,52%{opacity:0}53%{opacity:1}54%{opacity:0}55%{opacity:1}57%,81%{opacity:0}82%{opacity:1}83.5%{opacity:0}}"
        f".play{{animation:play 7.8s linear infinite}}@keyframes play{{to{{transform:translateX({bw}px)}}}}")
    return svg(W, H, "VINSTROOM. Full-stack code, design, image and video generation.", body, css, ALL_FONTS)


def ticker():
    W, H, x, row = 1280, 58, 0, ""
    for item in ("DESIGN SYSTEMS", "IMAGE GENERATION", "VIDEO GENERATION", "MOTION", "WEB", "MOBILE", "AUTOMATION", "CRM"):
        row += f'<path d="{STAR}" transform="translate({x + 26} 29) scale(.15)"/><text x="{x + 56}" y="38">{item}</text>'
        x += round(width(item, 24)) + 86
    css = f"@keyframes run{{to{{transform:translateX(-{x}px)}}}}.run{{animation:run 32s linear infinite}}"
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


# ---------------------------------------------------------------- systems

def art_crm(w, h):
    """A pipeline board; one deal keeps moving to the last column."""
    out, cw = "", (w - 80) / 3
    for i, colour in enumerate((STEEL, CYAN, LIME)):
        x = 20 + i * (cw + 20)
        out += f'<path d="M{x:.0f} 26h{cw:.0f}" stroke="{colour}" stroke-width="6"/><rect x="{x:.0f}" y="40" width="{cw:.0f}" height="{h - 60}" fill="{INK}" stroke="{STEEL}" stroke-dasharray="4 6"/>'
        for k in range((2, 1, 2)[i]):
            y = 106 + k * 52
            out += (f'<rect x="{x + 9:.0f}" y="{y}" width="{cw - 18:.0f}" height="42" fill="#1b1d27" stroke="{STEEL}"/><path d="M{x + 18:.0f} {y + 15}h{cw * .5:.0f}M{x + 18:.0f} {y + 28}h{cw * .3:.0f}" stroke="{SILVER}" stroke-width="4"/>'
                    f'<rect x="{x + cw - 31:.0f}" y="{y + 9}" width="12" height="12" fill="{colour}"/>')
    out += (f'<g class="deal"><rect x="29" y="54" width="{cw - 18:.0f}" height="42" fill="{LIME}"/><path d="M38 69h{cw * .5:.0f}M38 82h{cw * .3:.0f}" stroke="{INK}" stroke-width="4"/>'
            f'<g transform="translate({cw - 24:.0f} 80)">{CURSOR}</g></g>')
    css = (f"@keyframes deal{{0%,14%{{transform:none}}30%,48%{{transform:translateX({cw + 20:.0f}px)}}64%,92%{{transform:translateX({2 * (cw + 20):.0f}px)}}100%{{transform:none}}}}"
           ".deal{animation:deal 6s cubic-bezier(.7,0,.2,1) infinite}")
    return css, out


def art_phone(w, h):
    """Two handsets sharing one backend."""
    def phone(x, tint, cls):
        rows = "".join(f'<rect x="12" y="{40 + k * 46}" width="24" height="24" fill="{tint if k % 3 == 0 else "#2b2f3e"}"/><path d="M46 {47 + k * 46}h48M46 {59 + k * 46}h30" stroke="{SILVER}" stroke-width="4"/>' for k in range(8))
        return (f'<g transform="translate({x} 18)"><rect width="112" height="{h - 36}" fill="{INK}" stroke="#fff" stroke-width="3"/><svg x="2" y="26" width="108" height="{h - 90}" viewBox="0 26 108 {h - 90}"><g class="{cls}">{rows}</g></svg>'
                f'<path d="M40 12h32" stroke="#fff" stroke-width="4"/><rect x="12" y="{h - 58}" width="88" height="12" fill="{tint}"/></g>')
    mid = h / 2
    out = wire(f"M140 {mid}H{w - 140}", CYAN, 1.8) + phone(28, CYAN, "scr") + phone(w - 140, LIME, "scr s2")
    for k in range(3):
        y = mid - 39 + k * 27
        out += (f'<rect x="{w / 2 - 30}" y="{y}" width="60" height="22" fill="{INK}" stroke="{CYAN}" stroke-width="2"/><path d="M{w / 2 - 20} {y + 11}h22" stroke="{SILVER}" stroke-width="3"/>'
                f'<rect class="blink" style="animation-delay:-{k * .5}s" x="{w / 2 + 12}" y="{y + 7}" width="8" height="8" fill="{LIME}"/>')
    css = "@keyframes scr{0%,20%{transform:none}35%,55%{transform:translateY(-46px)}70%,88%{transform:translateY(-138px)}100%{transform:none}}.scr{animation:scr 6s cubic-bezier(.7,0,.2,1) infinite}.s2{animation-delay:-2.5s}"
    return css, out


def art_nodes(w, h):
    """A schedule triggers a bot, which fans out."""
    m, hub, x = h / 2, w * .47, w - 62
    ys = (44, m, h - 44)
    out = wire(f"M96 {m}H{hub}", MAGENTA, 1.6)
    out += "".join(wire(f"M{hub} {m}C{hub + 70} {m} {x - 90} {y} {x} {y}", MAGENTA, 1.6, .3 * i) for i, y in enumerate(ys))
    ticks = "".join(f'<path d="M0-38V-31" transform="rotate({a})" stroke="{SILVER}" stroke-width="2"/>' for a in range(0, 360, 30))
    out += (f'<g transform="translate(62 {m})"><circle r="44" fill="{INK}" stroke="{MAGENTA}" stroke-width="3"/>{ticks}<path class="hand" d="M0 6V-27" stroke="{LIME}" stroke-width="4"/><path d="M0 0H16" stroke="#fff" stroke-width="4"/></g>'
            f'<g transform="translate({hub} {m})"><rect x="-36" y="-30" width="72" height="60" fill="{INK}" stroke="#fff" stroke-width="3"/><path d="M0-30V-46" stroke="#fff" stroke-width="3"/><rect class="blink" x="-5" y="-54" width="10" height="10" fill="{LIME}"/>'
            f'<path d="M-18-8h10M8-8h10M-16 14h32" stroke="{MAGENTA}" stroke-width="7"/></g>')
    out += "".join(f'<rect x="{x - 34}" y="{y - 24}" width="68" height="48" fill="{INK}" stroke="{colour}" stroke-width="3"/>' for y, colour in zip(ys, (CYAN, LIME, SILVER)))
    out += (f'<path d="M{x - 18} 34h36M{x - 18} 44h24M{x - 18} 54h30" stroke="{CYAN}" stroke-width="4"/><path d="M{x - 14} {m}l10 10l20-20" stroke="{LIME}" stroke-width="5" fill="none"/>'
            f'<path d="M{x - 20} {h - 56}h40v24h-40zl20 14l20-14" stroke="{SILVER}" stroke-width="3" fill="none"/>')
    return ".hand{animation:hand 3.2s steps(12) infinite}@keyframes hand{to{transform:rotate(360deg)}}", out


def art_web(w, h):
    """A page assembling itself beside a turning globe."""
    bw, r = w - 230, 76
    third = (bw - 56) / 3
    blocks = [(16, 44, bw - 32, 56, ELECTRIC), (16, 112, third, 54, CYAN), (28 + third, 112, third, 54, SILVER), (40 + 2 * third, 112, third, 54, MAGENTA)]
    out = f'<g transform="translate(20 20)"><rect width="{bw}" height="{h - 40}" fill="{INK}" stroke="#fff" stroke-width="3"/><path d="M0 32H{bw}" stroke="#fff" stroke-width="3"/>'
    out += "".join(f'<rect x="{12 + k * 18}" y="11" width="10" height="10" fill="{col}"/>' for k, col in enumerate((MAGENTA, LIME, CYAN))) + f'<path d="M78 16H{bw - 16}" stroke="{STEEL}" stroke-width="8"/>'
    out += "".join(f'<rect class="blk" style="animation-delay:{i * .22}s" x="{x:.0f}" y="{y}" width="{wide:.0f}" height="{tall}" fill="{col}"/>' for i, (x, y, wide, tall, col) in enumerate(blocks))
    out += f'<path d="M32 65H{bw * .5:.0f}M32 81H{bw * .36:.0f}" stroke="#fff" stroke-width="7"/></g>'
    lines = "".join(f'<ellipse class="mer" style="animation-delay:-{k}s" rx="{r}" ry="{r}"/>' for k in range(4))
    out += (f'<g transform="translate({w - 108} {h / 2})" fill="none" stroke="{CYAN}" stroke-width="2"><circle r="{r}" stroke="#fff" stroke-width="3" fill="{INK}"/>{lines}'
            f'<path d="M-{r} 0H{r}M-64-40H64M-64 40H64"/></g>' + star(w - 40, 42, 24, .5, LIME))
    css = (".mer{animation:mer 4s linear infinite}@keyframes mer{from{transform:scaleX(1)}50%{transform:scaleX(0)}to{transform:scaleX(-1)}}"
           ".blk{animation:blk 5s steps(5) infinite backwards;transform-box:fill-box;transform-origin:left}@keyframes blk{0%{transform:scaleX(0)}14%,92%{transform:scaleX(1)}100%{transform:scaleX(0)}}")
    return css, out


def art_infra(w, h):
    """Build, test, deploy, then a monitor trace."""
    xs = [96, w / 2, w - 96]
    out = wire(f"M{xs[0]} 62H{xs[2]}", LIME, 2.4)
    for i, name in enumerate(("BUILD", "TEST", "DEPLOY")):
        bw = width(name, 19) + 36
        box = f'x="{xs[i] - bw / 2:.0f}" y="38" width="{bw:.0f}" height="48"'
        out += (f'<rect {box} fill="{INK}" stroke="{LIME}" stroke-width="3"/><rect class="stage" style="animation-delay:{i * .8}s" {box} fill="{LIME}" fill-opacity=".32"/>'
                f'<text class="d" font-size="19" x="{xs[i]}" y="69" text-anchor="middle" fill="#fff">{name}</text>')
    beat = "M20 158" + "".join(f"H{x + 34}l10-12l10 12h8l9-44l14 74l10-30h12" for x in range(20, w - 120, 138)) + f"H{w - 20}"
    out += (f'<path d="{beat}" fill="none" stroke="{STEEL}" stroke-opacity=".5" stroke-width="2"/>'
            f'<path class="beat" pathLength="100" d="{beat}" fill="none" stroke="{CYAN}" stroke-width="3.5"/>')
    css = (".beat{stroke-dasharray:34 66;animation:beat 3.2s linear infinite}@keyframes beat{from{stroke-dashoffset:34}to{stroke-dashoffset:-66}}"
           ".stage{animation:stage 2.4s steps(1) infinite}@keyframes stage{0%{opacity:1}34%,100%{opacity:0}}")
    return css, out


def systems():
    W, H = 1280, 850
    cells = [(32, 0, 384, 236, "BUSINESS", "業務", LIME, art_crm, ("Custom CRMs, invoicing,", "scheduling and reporting.")),
             (448, 0, 384, 236, "MOBILE", "携帯", CYAN, art_phone, ("Native Android apps that keep", "field teams on one backend.")),
             (864, 0, 384, 236, "AUTOMATION", "自動", MAGENTA, art_nodes, ("Bots, scrapers and cron jobs", "that do the boring work.")),
             (32, 430, 592, 220, "WEB", "ウェブ", CYAN, art_web, ("Fast multilingual sites, built to load", "instantly and convert.")),
             (656, 430, 592, 220, "INFRA", "基盤", LIME, art_infra, ("CI/CD, monitoring and backups.", "We deploy what we build."))]
    css, body = PULSE + BLINK, f'<rect width="{W}" height="{H}" fill="{INK}"/>'
    for x, y, w, h, title, jp, colour, art, lines in cells:
        rules, drawing = art(w, h)
        css += rules
        body += (head(x, y + 70, w, title, jp, colour, 30) + grid(x, y + 100, w, h)
                 + f'<g transform="translate({x} {y + 100})">{drawing}</g>' + frame(x, y + 100, w, h, colour) + copy(x, y + 100 + h + 38, *lines))
    return svg(W, H, "Business: custom CRMs, invoicing, scheduling and reporting. Mobile: native Android apps. Automation: bots, scrapers and cron jobs. "
               "Web: fast multilingual sites. Infra: CI/CD, monitoring and backups.", body, css, ALL_FONTS)


# ---------------------------------------------------------------- project cards

def art_hub(a):
    pts = [(110 + 78 * np.cos(t), 110 + 78 * np.sin(t)) for t in np.radians(range(-90, 270, 60))]
    out = f'<circle cx="110" cy="110" r="78" fill="none" stroke="{STEEL}" stroke-dasharray="4 6"/>'
    out += "".join(wire(f"M110 110L{x:.0f} {y:.0f}", a, 1.8, i * .3) for i, (x, y) in enumerate(pts))
    out += "".join(f'<rect x="{x - 17:.0f}" y="{y - 13:.0f}" width="34" height="26" fill="{INK}" stroke="{a}" stroke-width="2.5"/><path d="M{x - 17:.0f} {y - 5:.0f}h34" stroke="{a}" stroke-width="2.5"/>' for x, y in pts)
    return "", out + f'<rect x="88" y="88" width="44" height="44" fill="{a}"/><path d="M98 110h24M110 98v24" stroke="{INK}" stroke-width="5"/>'


def art_clock(a):
    ticks = "".join(f'<path d="M0-82V-{70 if t % 90 else 62}" transform="rotate({t})" stroke="{SILVER}" stroke-width="{2 if t % 90 else 4}"/>' for t in range(0, 360, 30))
    apps = "".join(f'<rect x="{x}" y="{y}" width="26" height="26" fill="{INK}" stroke="{STEEL}" stroke-width="2"/><path class="blink" style="animation-delay:-{i * .4}s" d="M{x + 6} {y + 6}l14 14m0-14l-14 14" stroke="{a}" stroke-width="4"/>'
                   for i, (x, y) in enumerate(((10, 10), (184, 10), (10, 184), (184, 184))))
    return (".hr{animation:hr 24s linear infinite}.mn{animation:hr 4s linear infinite}@keyframes hr{to{transform:rotate(360deg)}}",
            f'<g transform="translate(110 110)"><circle r="88" fill="{INK}" stroke="{a}" stroke-width="3"/>{ticks}<path class="hr" d="M0 8V-38" stroke="#fff" stroke-width="7"/><path class="mn" d="M0 12V-60" stroke="{a}" stroke-width="4"/>{node(0, 0, a)}</g>{apps}')


def art_gallery(a):
    tiles = [f'<path d="M12 14h32M12 26h20" stroke="{SILVER}" stroke-width="5"/><rect x="12" y="38" width="32" height="10" fill="{a}"/>',
             f'<circle cx="28" cy="28" r="17" fill="none" stroke="{CYAN}" stroke-width="4"/>',
             "".join(f'<rect x="{6 + k * 11}" y="6" width="11" height="44" fill="{col}"/>' for k, col in enumerate((COBALT, CYAN, MAGENTA, LIME))),
             f'<path d="M20 14L42 28L20 42Z" fill="{MAGENTA}"/>', f'<path d="{CURVE}" transform="translate(28 28) scale(.22)" fill="#fff"/>',
             "".join(f'<rect x="{10 + k * 10}" y="{40 - v}" width="7" height="{v + 6}" fill="{CYAN}"/>' for k, v in enumerate((10, 24, 16, 30))),
             f'<rect x="8" y="16" width="40" height="22" fill="none" stroke="{SILVER}" stroke-width="3"/><path d="M15 27h16" stroke="{a}" stroke-width="4"/>',
             f'<path d="M8 44C22 44 20 12 48 12" stroke="{MAGENTA}" stroke-width="4" fill="none"/>',
             f'<rect x="9" y="19" width="38" height="18" fill="{SILVER}"/><rect x="29" y="19" width="18" height="18" fill="{INK}" stroke="{SILVER}" stroke-width="3"/>']
    out = "".join(f'<g transform="translate({18 + i % 3 * 64} {18 + i // 3 * 64})"><rect width="56" height="56" fill="{INK}" stroke="{STEEL}" stroke-width="1.5"/>{t}</g>' for i, t in enumerate(tiles))
    out += f'<g class="pick"><rect x="14" y="14" width="64" height="64" fill="none" stroke="{a}" stroke-width="4"/><g transform="translate(58 56)">{CURSOR}</g></g>'
    return ("@keyframes pick{0%,14%{transform:none}20%,34%{transform:translate(128px,0)}40%,54%{transform:translate(64px,64px)}60%,74%{transform:translate(0,128px)}80%,94%{transform:translate(128px,128px)}100%{transform:none}}"
            ".pick{animation:pick 7s cubic-bezier(.7,0,.2,1) infinite}", out)


def art_loom(a):
    ys, order = [34, 72, 110, 148, 186], [2, 4, 0, 3, 1]
    cols = (CYAN, a, MAGENTA, LIME, ELECTRIC)
    out = "".join(wire(f"M26 {y}C92 {y} 128 {ys[order[i]]} 194 {ys[order[i]]}", cols[i], 1.6 + i * .25, i * .4) for i, y in enumerate(ys))
    return "", out + "".join(node(26, y, cols[i], 8) + node(194, ys[order[i]], cols[i], 8) for i, y in enumerate(ys))


def card(art, name, lines, lang, colour):
    W, H = 640, 260
    css, drawing = art(colour)
    body = (f'<rect width="{W}" height="{H}" fill="{INK}"/>{grid(20, 20, 220, 220, 22)}<g transform="translate(20 20)">{drawing}</g>{frame(20, 20, 220, 220, colour)}'
            f'<text class="d" x="268" y="52" font-size="29" fill="{colour}">{name}</text>'
            + "".join(f'<text class="m" x="268" y="{100 + i * 31}" font-size="21.5" fill="{SILVER}">{line}</text>' for i, line in enumerate(lines))
            + f'<rect x="268" y="216" width="16" height="16" fill="{colour}"/><text class="m" font-weight="700" x="296" y="231" font-size="20" fill="#fff">{lang}</text>'
            + star(600, 222, 22, .6, colour))
    return svg(W, H, f"{name}: {' '.join(lines)} {lang}", body, PULSE + BLINK + css)


# ---------------------------------------------------------------- footer

def footer():
    W, H, B = 1280, 384, 320

    def ring(t):  # nine equal drops, so one ninth of a turn already loops
        for k in range(9):
            a = c.TAU * (k + t) / 9
            yield B / 2 + np.cos(a) * 92, B / 2 + np.sin(a) * 92, 21 + 9 * np.cos(a + 1)

    css, blob = sprite("rg", liquid(B, B, ring, 18, dither_ground(B, B, COBALT, ELECTRIC), 9), 928, 32, B, B, 1.8)
    url, size, wide = "COMPASSSOLUTIONS.IO", 31, round(width("GOT SOMETHING", 50))
    bw = round(width(url, size)) + 130
    body = (f'<rect width="{W}" height="{H}" fill="{INK}"/>{grid(32, 32, 864, B)}{frame(32, 32, 864, B, LIME)}'
            f'<g class="d" font-size="50" fill="#fff"><text x="76" y="124">GOT SOMETHING</text><text x="76" y="190">TO BUILD?</text></g>'
            f'<rect x="60" y="68" width="{wide + 32}" height="140" fill="none" stroke="{CYAN}" stroke-width="2"/>'
            + "".join(node(x, y, CYAN) for x in (60, 92 + wide) for y in (68, 208))
            + f'<g class="btn"><rect x="60" y="244" width="{bw}" height="72" fill="{LIME}"/><text class="d" x="88" y="291" font-size="{size}" fill="{INK}">{url}</text>'
              f'<path d="M{60 + bw - 72} 280h38m-15-15l15 15l-15 15" stroke="{INK}" stroke-width="5" fill="none"/></g>'
              f'<g class="cur"><g transform="translate({bw + 20} 292) scale(1.3)">{CURSOR}</g></g>'
            + star(836, 92, 40, .4, MAGENTA) + star(780, 160, 20, 1.6) + blob + frame(928, 32, B, B, MAGENTA) + star(1204, 78, 30, 1.1))
    css += ("@keyframes cur{0%,12%{transform:translate(60px,-120px)}38%,82%{transform:none}100%{transform:translate(60px,-120px)}}.cur{animation:cur 5s cubic-bezier(.6,0,.2,1) infinite}"
            "@keyframes btn{0%{transform:none}46%{transform:translate(4px,4px)}53%,100%{transform:none}}.btn{animation:btn 5s steps(1) infinite}")
    return svg(W, H, "Got something to build? compasssolutions.io", body, css, ("michroma",))


ASSETS = {
    "hero": hero, "ticker": ticker, "lab": lab, "systems": systems, "footer": footer,
    "card-swarm-hub": lambda: card(art_hub, "SWARM HUB", ["Isolated browser profiles,", "live transcription and", "AI chat personas."], "TypeScript", CYAN),
    "card-livenow": lambda: card(art_clock, "LIVE NOW", ["Android app that blocks", "distractions and runs", "your tasks and alarms."], "Kotlin", MAGENTA),
    "card-devsampler": lambda: card(art_gallery, "DEVSAMPLER", ["Local gallery of UI", "components, templates,", "themes, icons and video."], "TypeScript", LIME),
    "card-signal-loom": lambda: card(art_loom, "SIGNAL LOOM", ["Webhook and event-stream", "router with retries and", "delivery logs."], "TypeScript", SILVER),
}

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for asset in sys.argv[1:] or ASSETS:
        path = OUT / f"{asset}.svg"
        path.write_text(ASSETS[asset](), encoding="utf-8", newline="\n")
        print(f"{path.name}: {path.stat().st_size / 1024:.0f} KB")
