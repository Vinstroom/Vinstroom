# ✦ VINSTROOM design system

Y2K acid graphics with restraint: ink canvas, big flat type, one lime accent, cobalt dither.
Colour and movement are saved for one place, the DESIGN / IMAGE / VIDEO panel (`assets/lab.svg`). Everything around it stays quiet so it can be loud.

## Colour

| Token | Hex | Use |
|---|---|---|
| Ink | `#09090B` | Main ground, outlines, text on neon |
| Cobalt | `#1B56B8` | Dithered horizon in the hero and footer |
| Electric | `#3F86F5` | Dither pixels over cobalt, wireframe lines |
| Silver | `#E2E8F0` | Text on ink, badges |
| Lime | `#CCFF00` | The accent. One use per block |
| Cyan | `#00F0FF` | Lab panel (image) and charts only |
| Magenta | `#FF00AA` | Lab panel (video) only |

Neon carries text only on ink, or as a ground under ink text.
The full spectrum belongs to chrome, never to type.

## Type

- **Michroma**: the wordmark, headlines and names. Always flat, never chrome.
- **Space Mono**: everything you read. 20px minimum in a 1280px canvas.
- **DotGothic16**: short Japanese labels, lab panel only.

## Material

- **Still panels**: ink ground, white type, hairline dividers, no frames. Icons are 16×16 one-bit pixels.
- **Chrome**: lab panel only, as liquid drops or objects. Bright sky, white, then a hard black horizon. An oil-slick film shifts phase per colour channel, stronger in some patches than others.
- **Dither**: gradients and crops break into an 8×8 Bayer pattern. No soft fades, blurs or glows.
- **Frames**: lab panel only. 3px hard outlines, square corners, no shadows.
- **Sparkle (✦)**: one per block at most, still.

## Motion

- Only the lab panel and the ticker above it move. Nothing else does.
- Chrome flows on stepped frames, like animation shot on twos.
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
