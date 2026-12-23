# ✦ VINSTROOM design system

Y2K acid graphics and chrometype. Liquid metal and saturated spectrum colour against flat, electric cobalt.
The avatar (`src/avatar.jpg`) is the reference: when in doubt, match it.

## Colour

| Token | Hex | Use |
|---|---|---|
| Ink | `#09090B` | Dark ground, outlines, text on neon |
| Cobalt | `#1B56B8` | Main ground |
| Electric | `#3F86F5` | Dither pixels over cobalt, wireframe lines |
| Silver | `#E2E8F0` | Text on ink, badges |
| Cyan | `#00F0FF` | Accent: image |
| Magenta | `#FF00AA` | Accent: video |
| Lime | `#CCFF00` | Accent: design, highest value in charts |

Text on cobalt is always white. Neon carries text only on ink, or as a ground under ink text.
The full spectrum belongs to chrome and eyes, never to flat fills or type.

## Type

- **Chrometype**: the wordmark only. Custom letters built from tapered strokes that end in spikes. The two Os are the avatar's eyes.
- **Michroma**: headlines and names.
- **Space Mono**: everything you read. 20px minimum in a 1280px canvas.
- **DotGothic16**: short Japanese labels.

## Material

- **Chrome**: bright sky, white, then a hard black horizon. An oil-slick film shifts phase per colour channel, stronger in some patches than others.
- **Dither**: gradients and crops break into an 8×8 Bayer pattern. No soft fades, blurs or glows.
- **Frames**: 3px hard outlines, square corners, no shadows.
- **Sparkles (✦)**: four thin points, placed where light would really hit. They swell and vanish.

## Motion

- Chrome flows on 12 to 24 stepped frames, like animation shot on twos.
- Glitch is rare: a few displaced slices for a fraction of a second every 5.5s.
- Every loop is seamless, and everything stops under `prefers-reduced-motion`.

## Prompt vocabulary

> Y2K acid graphics, neo-Y2K, cybercore, liquid chrome, iridescent oil-slick chrome, holographic prismatic gradients,
> dithered texture, glitch artifacts, 90s retro-futurist anime linework, hard light, sharp starburst sparkles,
> brutalist wireframe UI, high-contrast cobalt blue and silver

## Build

```bash
pip install numpy scipy pillow
python scripts/build_assets.py          # everything
python scripts/build_assets.py hero     # one asset
```

`scripts/chrome.py` renders the metal, `scripts/theme.py` holds the tokens, and `scripts/build_assets.py` composes each SVG.
The contribution panels refresh every six hours through GitHub Actions.
