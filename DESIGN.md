# ✦ VINSTROOM design system

Y2K acid graphics seen from inside the tool: ink canvas, neon frames, vector handles, dither and liquid chrome.
The DESIGN / IMAGE / VIDEO panel (`assets/lab.svg`) is the reference: when in doubt, match it.

## Colour

| Token | Hex | Use |
|---|---|---|
| Ink | `#09090B` | Main ground, outlines, text on neon |
| Cobalt | `#1B56B8` | Ground behind chrome |
| Electric | `#3F86F5` | Dither pixels over cobalt, wireframe lines |
| Silver | `#E2E8F0` | Text on ink, badges |
| Cyan | `#00F0FF` | Accent: image |
| Magenta | `#FF00AA` | Accent: video |
| Lime | `#CCFF00` | Accent: design, highest value in charts |

Neon carries text only on ink, or as a ground under ink text.
The full spectrum belongs to chrome, never to type.

## Type

- **Michroma**: the wordmark, headlines and names. Always flat, never chrome. The wordmark may show its real anchors and handles.
- **Space Mono**: everything you read. 20px minimum in a 1280px canvas.
- **DotGothic16**: short Japanese labels.

## Material

- **Panels**: a 32px grid inside a 3px neon frame, with a drawing that shows the thing working. No decoration without a subject.
- **Chrome**: only as liquid drops or objects. Bright sky, white, then a hard black horizon. An oil-slick film shifts phase per colour channel, stronger in some patches than others.
- **Dither**: gradients and crops break into an 8×8 Bayer pattern. No soft fades, blurs or glows.
- **Frames**: 3px hard outlines, square corners, no shadows.
- **Sparkles (✦)**: four thin points, placed where light would really hit. They swell and vanish.

## Motion

- Chrome flows on 12 to 24 stepped frames, like animation shot on twos.
- Drawings loop through one real action: a deal moves, a build passes, a cursor clicks.
- Glitch is rare: two brief colour offsets every 9 seconds.
- Every loop is seamless, and everything stops under `prefers-reduced-motion`.

## Prompt vocabulary

> Y2K acid graphics, neo-Y2K, cybercore, liquid chrome, iridescent oil-slick chrome, holographic prismatic gradients,
> dithered texture, glitch artifacts, 90s retro-futurist anime linework, hard light, sharp starburst sparkles,
> brutalist wireframe UI, high-contrast cobalt blue and silver

## Build

```bash
pip install numpy scipy pillow fonttools brotli
python scripts/build_assets.py          # everything
python scripts/build_assets.py hero     # one asset
```

`scripts/chrome.py` renders the metal, `scripts/theme.py` holds the tokens, and `scripts/build_assets.py` composes each SVG.
The contribution panels refresh every six hours through GitHub Actions.
