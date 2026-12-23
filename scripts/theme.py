"""Shared tokens for every SVG on the profile. Stdlib only: the scheduled workflow imports it."""
import base64
from pathlib import Path

INK, COBALT, ELECTRIC, SILVER = "#09090B", "#1B56B8", "#3F86F5", "#E2E8F0"
CYAN, MAGENTA, LIME, STEEL = "#00F0FF", "#FF00AA", "#CCFF00", "#8C97AB"
FONTS = Path(__file__).parent / "fonts"

STAR = "M0-100C2-24 5-12 13-13C12-5 24-2 100 0C24 2 12 5 13 13C5 12 2 24 0 100C-2 24-5 12-13 13C-12 5-24 2-100 0C-24-2-12-5-13-13C-5-12-2-24 0-100Z"


def style(css="", fonts=("michroma", "mono", "mono-bold")):
    """SVGs shown through <img> cannot load anything external, so the fonts travel inside."""
    faces = ""
    for name in fonts:
        data = base64.b64encode((FONTS / f"{name}.woff2").read_bytes()).decode()
        family, weight = (name.split("-")[0], 700 if name.endswith("bold") else 400)
        faces += f"@font-face{{font-family:{family};font-weight:{weight};src:url(data:font/woff2;base64,{data})}}"
    return (f"<style>{faces}.d{{font-family:michroma,sans-serif}}.m{{font-family:mono,monospace}}.j{{font-family:dot,sans-serif}}"
            "@keyframes tw{0%,100%{transform:scale(.15) rotate(0)}45%,55%{transform:scale(1) rotate(20deg)}}"
            ".tw{animation:tw 3s ease-in-out infinite}"
            f"{css}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}}}</style>")


def star(x, y, size, delay=0.0, fill="#fff", dur=3.0):
    return (f'<g transform="translate({x} {y}) scale({size / 100:.3f})">'
            f'<path class="tw" style="animation-delay:-{delay}s;animation-duration:{dur}s" d="{STAR}" fill="{fill}"/></g>')


def svg(w, h, label, body, css="", fonts=("michroma", "mono", "mono-bold")):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{label}">{style(css, fonts)}{body}</svg>\n')
