#!/usr/bin/env python3
"""Build every hand-made SVG of the profile into assets/.

Requires: pip install numpy scipy pillow. Run from anywhere: python scripts/build_assets.py [name ...]
"""
import base64
import io
import sys
from pathlib import Path
from xml.sax.saxutils import escape

import numpy as np
from PIL import Image

import chrome as c
from theme import COBALT, CYAN, ELECTRIC, INK, LIME, MAGENTA, SILVER, STAR, STEEL, star, svg

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets"
AVATAR = np.asarray(Image.open(ROOT / "src" / "avatar.jpg").convert("RGB"))
ALL_FONTS = ("michroma", "mono", "mono-bold", "dot")


def rgb(hex_):
    return np.array([int(hex_[i:i + 2], 16) for i in (1, 3, 5)], float)


def uri(array, quality=80, fmt="WEBP"):
    buf = io.BytesIO()
    image = Image.fromarray(np.clip(array, 0, 255).astype("uint8"))
    if fmt == "PNG":
        image.quantize(8).save(buf, "PNG", optimize=True)
    else:
        image.save(buf, "WEBP", quality=quality, alpha_quality=85, method=6)
    return f"data:image/{fmt.lower()};base64,{base64.b64encode(buf.getvalue()).decode()}"


def sprite(name, frames, x, y, w, h, dur, quality=70, inset=0):
    """Frame-by-frame animation: one tall strip stepped inside a clipped window. Returns (css, markup)."""
    n, strip = len(frames), np.concatenate(frames)
    css = (f"@keyframes {name}{{from{{transform:none}}to{{transform:translateY(-{h * n}px)}}}}"
           f".{name}{{animation:{name} {dur}s steps({n}) infinite}}")
    return css, (f'<svg x="{x + inset}" y="{y + inset}" width="{w - 2 * inset}" height="{h - 2 * inset}" '
                 f'viewBox="{inset} {inset} {w - 2 * inset} {h - 2 * inset}"><image class="{name}" width="{w}" height="{h * n}" '
                 f'preserveAspectRatio="none" href="{uri(strip, quality)}"/></svg>')


def dither_sky(w, h, low, high, cell=4, power=1.6):
    """Flat colour that breaks into 1-bit pixels towards the bottom."""
    gw, gh = w // cell, h // cell
    ramp = np.repeat((np.linspace(0, 1, gh) ** power * .8)[:, None], gw, 1)
    mask = c.dither(ramp)[..., None]
    return (f'<image width="{w}" height="{h}" preserveAspectRatio="none" style="image-rendering:pixelated" '
            f'href="{uri(np.where(mask, rgb(high), rgb(low)), fmt="PNG")}"/>')


def metal(field, radius, t, outline=7, drop=0, **kw):
    """Chrome fill + ink outline as RGBA."""
    body, edge = c.coverage(field)[..., None], c.coverage(field, outline)
    if drop:
        edge = np.maximum.reduce([np.roll(edge, i, 0) for i in range(0, drop + 1, 2)])
    colour = rgb(INK) * (1 - body) + c.shade(c.bevel(field, radius), t, **kw) * body
    return np.dstack([colour, edge * 255])


def eye(x, y, r, delay):
    rays = "".join(f'<path d="M0 {-r * .30:.1f}L0 {-r * .60:.1f}" transform="rotate({a})"/>' for a in range(0, 360, 12))
    return (f'<g transform="translate({x:.1f} {y:.1f})"><circle r="{r + 3}" fill="{INK}"/><g class="lid" style="animation-delay:{delay}s">'
            f'<circle r="{r}" fill="url(#sclera)"/><g class="look"><circle r="{r * .66:.1f}" fill="url(#iris)"/>'
            f'<g stroke="#dff6ff" stroke-width="1" opacity=".55">{rays}</g><circle r="{r * .25:.1f}" fill="#26060f"/></g>'
            f'<circle cx="{-r * .34:.1f}" cy="{-r * .38:.1f}" r="{r * .13:.1f}" fill="#fff"/></g></g>')


EYE_DEFS = (f'<radialGradient id="iris"><stop offset=".34" stop-color="#e0245a"/><stop offset=".50" stop-color="#4aa3ff"/>'
            f'<stop offset=".82" stop-color="#2f7bff"/><stop offset="1" stop-color="{MAGENTA}"/></radialGradient>'
            f'<linearGradient id="sclera" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{CYAN}"/><stop offset=".35" stop-color="#fff"/>'
            f'<stop offset=".62" stop-color="{LIME}"/><stop offset=".8" stop-color="#ff9a3d"/><stop offset="1" stop-color="{MAGENTA}"/></linearGradient>')
EYE_CSS = ("@keyframes look{0%,18%,100%{transform:none}22%,40%{transform:translate(-5px,2px)}45%,62%{transform:translate(5px,-2px)}68%,84%{transform:translate(0,4px)}}"
           ".look{animation:look 7s infinite}@keyframes lid{0%,93%,100%{transform:scaleY(1)}96.5%{transform:scaleY(.04)}}.lid{animation:lid 5s infinite}")


def hero():
    W, H, S = 1280, 760, .74
    size = round(1024 * S)
    ox = W - size
    alpha = c.cutout(AVATAR)
    yy, xx = np.mgrid[0:1024, 0:1024]
    # The arm is cropped by the photo's left edge: let it break into 4px dither instead of a hard cut.
    alpha = alpha * np.where(xx < 135, c.dither(np.clip((xx - 4) / 130, 0, 1), 5), 1)
    figure = np.dstack([AVATAR, alpha * 255])
    P = lambda x, y: (round(ox + x * S, 1), round(y * S, 1))

    cap, ww, wh, frames = 133, W, 268, 16
    field, eyes, _ = c.word_field("VINSTROOM", ww, wh, cap, 42, 54)
    strip = [metal(field, cap * .11, i / frames, outline=8, drop=8, seed=4, slick=.95) for i in range(frames)]
    wy = H - wh - 4
    css, word = sprite("word", strip, 0, wy, ww, wh, 1.9, 66)

    # Eye crops keep cycling through the spectrum on their own.
    irises = ""
    for i, (cx, cy, rx, ry, rot) in enumerate([(479, 301, 104, 66, -36), (251, 471, 37, 41, 0)]):
        pad = 112 if i == 0 else 46
        crop = AVATAR[cy - pad:cy + pad, cx - pad:cx + pad]
        x, y = P(cx, cy)
        irises += (f'<clipPath id="e{i}"><ellipse cx="{x}" cy="{y}" rx="{rx * S * .92:.1f}" ry="{ry * S * .86:.1f}" transform="rotate({rot} {x} {y})"/></clipPath>'
                   f'<g clip-path="url(#e{i})"><image class="hue" x="{x - pad * S:.1f}" y="{y - pad * S:.1f}" width="{2 * pad * S:.1f}" height="{2 * pad * S:.1f}" href="{uri(crop, 86)}"/></g>')

    tears = "".join(
        f'<path class="tear" style="animation-delay:-{d}s" d="M{P(*a)[0]} {P(*a)[1]}L{P(*b)[0]} {P(*b)[1]}"/>'
        for a, b, d in [((465, 420), (524, 582), 0), ((500, 398), (577, 612), 1.1), ((562, 366), (641, 580), 2.3), ((300, 540), (392, 706), 1.7)])
    glints = "".join(star(*P(x, y), s, d, dur=u) for x, y, s, d, u in [
        (150, 315, 58, 0, 3.4), (503, 180, 46, 1.2, 2.8), (675, 472, 62, 2.0, 4.2), (235, 257, 26, .6, 2.4), (625, 66, 30, 1.7, 3.1), (740, 605, 34, 2.6, 3.7)])
    slices = "".join(
        f'<clipPath id="s{i}"><rect x="{ox - 60}" y="{y}" width="{size + 60}" height="{h}"/></clipPath>'
        f'<g clip-path="url(#s{i})" class="gl" style="animation-delay:{d}s"><use href="#fig" x="{dx}"/></g>'
        for i, (y, h, dx, d) in enumerate([(92, 16, -34, 0), (214, 34, 26, .06), (330, 10, -52, .1), (392, 22, 38, .03)]))

    gx, gy = P(560, 330)
    globe = "".join(f'<ellipse rx="{r}" ry="330"/>' for r in (60, 165, 250, 305, 330)) + "".join(
        f'<path d="M{-(330 ** 2 - k * k) ** .5:.0f} {k}H{(330 ** 2 - k * k) ** .5:.0f}"/>' for k in (-260, -170, -80, 0, 80, 170, 260))
    chips = ""
    x = 48
    for label, colour in (("CODE", SILVER), ("DESIGN", LIME), ("IMAGE", CYAN), ("VIDEO", MAGENTA)):
        w = 26 + len(label) * 13
        chips += (f'<rect x="{x}" y="372" width="{w}" height="36" fill="{INK}" stroke="{colour}" stroke-width="2"/>'
                  f'<text class="m" font-weight="700" font-size="20" x="{x + w / 2}" y="397" text-anchor="middle" fill="{colour}">{label}</text>')
        x += w + 10

    body = f"""<defs>{EYE_DEFS}<image id="fig" x="{ox}" y="0" width="{size}" height="{size}" href="{uri(figure, 78)}"/></defs>
{dither_sky(W, H, COBALT, ELECTRIC, power=2.8)}
<g transform="translate({gx} {gy}) rotate(-28)"><g fill="none" stroke="#fff" stroke-opacity=".38" stroke-width="1.2">{globe}</g></g>
<circle class="orb" cx="{gx}" cy="{gy}" r="352" fill="none" stroke="{LIME}" stroke-width="2.5" stroke-dasharray="3 15"/>
<use href="#fig"/>{irises}<g fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round">{tears}</g>{slices}{glints}
<g fill="#fff"><path d="M48 58h118v3H48z"/><text class="m" font-size="20" x="48" y="48" font-weight="700">COMPASS SOLUTIONS</text>
<text class="m" font-size="20" x="48" y="92">compasssolutions.io</text></g>
<g class="d" fill="#fff" font-size="43"><text x="46" y="180">FULL-STACK</text><text x="46" y="234">CODE. DESIGN.</text>
<text x="46" y="288">IMAGE + VIDEO</text><text x="46" y="342">GENERATION.</text></g>{chips}
<g class="j" font-size="30" fill="{LIME}">{"".join(f'<text x="1236" y="{52 + i * 36}" text-anchor="middle">{k}</text>' for i, k in enumerate("液体金属"))}</g>
{word}{"".join(eye(x, y + wy, 34, i * .12) for i, (x, y) in enumerate(eyes))}
{star(60, wy + 48, 40, .4)}{star(1218, wy + 96, 46, 1.6, dur=3.6)}{star(640, wy + 40, 26, 2.2, LIME, 2.6)}
<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 3}" fill="none" stroke="{INK}" stroke-width="3"/>"""
    css += EYE_CSS + ("@keyframes hue{to{filter:hue-rotate(360deg)}}.hue{animation:hue 6s linear infinite}"
                      ".tear{stroke-dasharray:22 400;animation:tear 3.4s ease-in infinite}@keyframes tear{from{stroke-dashoffset:22}to{stroke-dashoffset:-240}}"
                      ".gl{opacity:0;animation:gl 5.5s steps(1) infinite}@keyframes gl{0%,90%{opacity:0}91%{opacity:1}92.5%{opacity:0}94%{opacity:1}96%{opacity:0}}"
                      f".orb{{transform-origin:{gx}px {gy}px;animation:orb 60s linear infinite}}@keyframes orb{{to{{transform:rotate(360deg)}}}}")
    return svg(W, H, "VINSTROOM. Full-stack code, design, image and video generation.", body, css, ALL_FONTS)


def ticker():
    W, H = 1280, 58
    items = ["DESIGN SYSTEMS", "IMAGE GENERATION", "VIDEO GENERATION", "MOTION", "WEB", "MOBILE", "AUTOMATION", "CRM"]
    x, row = 0, ""
    for item in items:
        row += f'<path d="{STAR}" transform="translate({x + 24} 29) scale(.15)"/><text x="{x + 52}" y="38">{item}</text>'
        x += 52 + len(item) * 22 + 24
    css = f"@keyframes run{{to{{transform:translateX(-{x}px)}}}}.run{{animation:run 32s linear infinite}}"
    # textLength pins each label so the loop length is exact whatever the glyph widths are.
    for item in items:
        row = row.replace(f'">{item}<', f'" textLength="{len(item) * 22}">{item}<')
    body = (f'<rect width="{W}" height="{H}" fill="{LIME}"/><g class="d run" font-size="24" fill="{INK}">{row}<g transform="translate({x})">{row}</g></g>'
            f'<path d="M0 2H{W}M0 {H - 2}H{W}" stroke="{INK}" stroke-width="4"/>')
    return svg(W, H, ", ".join(items).lower(), body, css, ("michroma",))


def lab():
    W, H, B = 1280, 640, 384
    cols = [32, 448, 864]
    top = 100
    # Image: noise resolving into the avatar's eye, coarse blocks first.
    src = np.asarray(Image.fromarray(AVATAR[150:570, 190:610]).resize((B, B), Image.LANCZOS)).astype(float)
    rng = np.random.default_rng(7)
    denoise = []
    for i, block in enumerate([48, 48, 32, 24, 16, 12, 8, 4, 2, 1, 1, 1, 1, 1]):
        n = B // block
        small = np.asarray(Image.fromarray(src.astype("uint8")).resize((n, n), Image.BOX)).astype(float)
        static = rng.integers(0, 2, (n, n, 3)) * 255.0
        keep = min(1, (i / 9) ** .8)
        mixed = np.where(rng.random((n, n, 1)) < keep, small, static)
        denoise.append(np.asarray(Image.fromarray(mixed.astype("uint8")).resize((B, B), Image.NEAREST)))
    css1, image = sprite("dn", denoise, cols[1], top, B, B, 4.2, 62, 1)
    # Video: chrome metaballs on a closed orbit.
    frames, n = [], 24
    yy, xx = np.mgrid[0:B, 0:B].astype(np.float32)
    for i in range(n):
        t, field = i / n, np.zeros((B, B), np.float32)
        for k in range(6):
            a = c.TAU * (t * (1 if k % 2 else -1) + k / 6)
            px, py = B / 2 + np.cos(a) * (72 + 13 * k), B / 2 + np.sin(a * (2 if k == 4 else 1) + k) * (62 + 13 * k)
            field += (33 - 2.6 * k + 14 * (k == 0)) ** 2 / ((xx - px) ** 2 + (yy - py) ** 2 + 60)
        dist = (1 - np.sqrt(np.clip(field, 0, None))) * 62
        grid = np.where(c.dither(np.clip((yy / B) ** 1.5 * .8, 0, 1), 4)[..., None], rgb("#5a0a48"), rgb("#170414"))
        rgba = metal(dist, 40, t, outline=5, seed=21, warp=.13)
        a = rgba[..., 3:] / 255
        frames.append(rgba[..., :3] * a + grid * (1 - a))
    css2, video = sprite("vd", frames, cols[2], top, B, B, 2.4, 66, 1)

    # Design: a star under construction, handles and all.
    cx, cy = cols[0] + B / 2, top + B / 2 - 24
    grid = "".join(f"M{cols[0] + g} {top}v{B}M{cols[0]} {top + g}h{B}" for g in range(32, B, 32))
    curve = "M0-100C4-22 22-4 100 0C22 4 4 22 0 100C-4 22-22 4-100 0C-22-4-4-22 0-100Z"
    handles = ""
    for a in range(0, 360, 90):
        handles += (f'<g transform="rotate({a})"><path d="M0-138L5-30M0-138L-5-30" stroke="{CYAN}" stroke-width="1.6"/>'
                    f'<circle cx="5" cy="-30" r="4" fill="{CYAN}"/><circle cx="-5" cy="-30" r="4" fill="{CYAN}"/>'
                    f'<rect x="-6" y="-144" width="12" height="12" fill="{INK}" stroke="#fff" stroke-width="2"/></g>')
    swatches = "".join(f'<rect x="{cols[0] + i * 64}" y="{top + B - 52}" width="64" height="52" fill="{k}"/>'
                       for i, k in enumerate((COBALT, SILVER, CYAN, MAGENTA, LIME, INK)))
    design = (f'<path d="{grid}" stroke="{ELECTRIC}" stroke-opacity=".28" fill="none"/>'
              f'<g transform="translate({cx} {cy})" fill="none"><circle r="138" stroke="{STEEL}" stroke-dasharray="4 6"/><circle r="50" stroke="{STEEL}" stroke-dasharray="4 6"/>'
              f'<path d="M-166 0H166M0-166V166" stroke="{STEEL}" stroke-dasharray="2 6"/>'
              f'<g transform="scale(1.38)"><path class="fill" d="{curve}" fill="url(#holo)"/><path class="draw" pathLength="100" d="{curve}" stroke="{LIME}" stroke-width="2"/></g>{handles}</g>{swatches}')

    def head(i, title, jp, colour, line1, line2):
        x = cols[i]
        return (f'<text class="d" x="{x}" y="70" font-size="34" fill="{colour}">{title}</text>'
                f'<text class="j" x="{x + B}" y="70" font-size="26" fill="{STEEL}" text-anchor="end">{jp}</text>'
                f'<g class="m" font-size="20.5" fill="{SILVER}"><text x="{x}" y="{top + B + 74}">{line1}</text><text x="{x}" y="{top + B + 102}">{line2}</text></g>'
                f'<rect x="{x}" y="{top}" width="{B}" height="{B}" fill="none" stroke="{colour}" stroke-width="3"/>')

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
            f'<stop offset=".72" stop-color="{LIME}"/><stop offset="1" stop-color="{ELECTRIC}"/></linearGradient></defs><rect width="{W}" height="{H}" fill="{INK}"/>{design}{image}{video}{bars}'
            + head(0, "DESIGN", "設計", LIME, "Identity, interfaces and", "design systems, in vector.")
            + head(1, "IMAGE", "画像", CYAN, "AI image generation, taken", "from noise to final asset.")
            + head(2, "VIDEO", "映像", MAGENTA, "AI clips, loops and motion,", "directed frame by frame."))
    return svg(W, H, "Design: identity, interfaces and design systems. Image: AI image generation. Video: AI clips, loops and motion.", body, css, ALL_FONTS)


def systems():
    rows = [("BUSINESS SYSTEMS", "Custom CRMs, invoicing, scheduling and reporting"),
            ("MOBILE", "Native Android apps in Kotlin for field teams"),
            ("AUTOMATION", "Bots, scrapers and cron jobs that do the boring work"),
            ("WEB", "Fast multilingual sites built to load and convert"),
            ("INFRA", "CI/CD, monitoring and backups. We deploy what we build")]
    W, rh = 1280, 84
    H = rh * len(rows) + 6
    body = dither_sky(W, H, COBALT, "#2F6FDB")
    for i, (name, text) in enumerate(rows):
        y = 3 + i * rh
        body += (f'<path d="M0 {y}H{W}" stroke="{INK}" stroke-width="3"/>' + star(44, y + rh / 2, 22, i * .5, LIME)
                 + f'<text class="d" x="84" y="{y + 52}" font-size="27" fill="#fff">{name}</text>'
                   f'<text class="m" x="540" y="{y + 51}" font-size="21.5" fill="#fff">{escape(text)}</text>')
    body += (f'<path class="scan" d="M0 0H{W}V{rh}H0Z" fill="#fff" opacity=".14"/>'
             f'<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 3}" fill="none" stroke="{INK}" stroke-width="3"/><path d="M514 0V{H}" stroke="{INK}" stroke-width="3"/>')
    css = f"@keyframes scan{{to{{transform:translateY({rh * len(rows)}px)}}}}.scan{{animation:scan 7.5s steps({len(rows)}) infinite}}"
    return svg(W, H, ". ".join(f"{a}: {b}" for a, b in rows).replace("&", "&amp;"), body, css)


def card(mark, name, lines, lang, colour, seed):
    W, H, B = 640, 250, 220
    field, _, _ = c.word_field([mark], B, B, 132, 44, 44)
    n = 12
    css, art = sprite("mk", [metal(field, 15, i / n, outline=5, seed=seed) for i in range(n)], 12, 15, B, B, 1.8, 66)
    body = (f'<rect width="{W}" height="{H}" fill="{INK}"/><svg width="244" height="{H}">{dither_sky(244, H, COBALT, ELECTRIC)}</svg>{art}'
            f'<text class="d" x="268" y="62" font-size="{25 if len(name) < 14 else 20}" fill="#fff">{name}</text>'
            + "".join(f'<text class="m" x="268" y="{104 + i * 30}" font-size="21" fill="{SILVER}">{escape(l)}</text>' for i, l in enumerate(lines))
            + f'<rect x="268" y="204" width="14" height="14" fill="{colour}"/><text class="m" font-weight="700" x="292" y="218" font-size="20" fill="{colour}">{lang}</text>'
            + star(604, 212, 24, seed * .3, colour) + f'<rect x="1.5" y="1.5" width="{W - 3}" height="{H - 3}" fill="none" stroke="{colour}" stroke-width="3"/>')
    return svg(W, H, f"{name}: {' '.join(lines)} {lang}", body, css)


def footer():
    W, H = 1280, 210
    body = (f"<defs>{EYE_DEFS}</defs>" + dither_sky(W, H, INK, COBALT, power=.8)
            + eye(120, 105, 44, 0) + eye(1160, 105, 44, .12)
            + f'<text class="d" x="640" y="104" font-size="38" fill="#fff" text-anchor="middle">COMPASSSOLUTIONS.IO</text>'
              f'<text class="m" x="640" y="148" font-size="23" fill="#fff" text-anchor="middle">Got something to build? Start there.</text>'
            + star(236, 52, 30, .2) + star(1050, 160, 34, 1.4, LIME) + star(300, 168, 18, 2.1, CYAN) + star(988, 44, 20, .9, MAGENTA))
    return svg(W, H, "compasssolutions.io", body, EYE_CSS)


ASSETS = {
    "hero": hero, "ticker": ticker, "lab": lab, "systems": systems, "footer": footer,
    "card-swarm-hub": lambda: card("hub", "SWARM HUB", ["Isolated browser profiles,", "live transcription and", "AI chat personas"], "TypeScript", CYAN, 3),
    "card-livenow": lambda: card("clock", "LIVE NOW", ["Android app that blocks", "distractions and runs", "your tasks and alarms"], "Kotlin", MAGENTA, 5),
    "card-rook": lambda: card("rook", "ROLLERBLADES ROOK", ["Sliding-puzzle engine:", "a rook that glides until", "something stops it"], "Lua", LIME, 8),
    "card-signal-loom": lambda: card("loom", "SIGNAL LOOM", ["Webhook and event-stream", "router with retries and", "delivery logs"], "TypeScript", SILVER, 12),
}

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for asset in sys.argv[1:] or ASSETS:
        path = OUT / f"{asset}.svg"
        path.write_text(ASSETS[asset](), encoding="utf-8", newline="\n")
        print(f"{path.name}: {path.stat().st_size / 1024:.0f} KB")
