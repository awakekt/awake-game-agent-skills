# Reference: Cooking Hand-Painted Black-Background VFX Textures

Cook raw RGB paintings (painted on pure `#000000` black) into clean RGBA PNG textures so additive
and alpha-blended `SceneMeshRenderer` / `SceneParticleEmitter` layers never exhibit box edges, gray
JPEG floors, dome seams, flipbook frame bleed, or opaque whiteout.

## Archetype Recipes

| Archetype | Dimensions | Blend Mode | Floor Crush | Edge / Mask Rule | Alpha / Color Curve |
|---|---|---|---|---|---|
| **Circular magic seal** | `512×512` | `additive = true` | `12.0` | Radial smoothstep `r = 0.82..0.97 -> 0` | `lum^0.78` |
| **Monochrome shockwave** | `512×512` | `additive = true` | `12.0` | Radial smoothstep `r = 0.82..0.97 -> 0` | `lum^0.78` (grayscale RGB) |
| **Billboard star / cast flare** | `256×256` | `additive = true` | `12.0` | Radial smoothstep `r = 0.80..0.97 -> 0` | `lum^0.82` (grayscale RGB, tinted via `emissiveFactor`) |
| **Black-hole singularity** | `512×512` | `additive = false` | `10.0` | Opaque dark core `r < 0.21` (`a = 0.94`), outer fade `0.78..0.96` | `max(coreAlpha, lum^0.72 * outer)` |
| **Curved slash ribbon** | `512×256` | `additive = true` | `12.0` | Crop active swipe, align bright outer edge to mesh rim `v`, feather X `6%` & Y `12%/8%` | `lum^0.72` |
| **360° filigree shield dome** | `512×256` | `additive = true` | `14.0` | Crossfade `24 px` left/right `U` seam; fade top `22%` (`v < 0.22`) to `0` (`meanA <= 20`) | `lum^0.78` |
| **360° energy / aurora pillar** | `512×256` | `additive = true` | `14.0` | Periodic `48 px` `U` crossfade; smooth fade top `22%` & bottom `16%` to `0` | Premul-safe luminous ramp (`vis = lum^0.78`), `a = lum^0.88` |
| **8-frame flame flipbook (`1×8`)** | `1024×128` | `additive = true` | `14.0` | Slice two `2×2` grids, fit content to `86%` (bottom-anchored), `7%` smooth border mask per cell | Vivid dual-tone hue ramp (hot white core -> saturated wisps), `a = lum^0.88` |
| **4-frame billowing smoke (`1×4`)** | `512×128` | `additive = false` or `true` | `14.0` | Slice one `2×2` grid, fit content to `84%` (centered), radial `0.70..0.95` + `7%` cell border | Bright neutral shaded RGB (`0.72 + 0.28 * lum`), `a = lum^0.90` |
| **Star-glint ember / spark** | `128×128` | `additive = true` | `16.0` | Tight content crop to `88%` fill (centered), radial smoothstep `0.72..0.96 -> 0` | Luminous white RGB (`vis` zeroed at black), `a = lum^0.84` |

## Reference Python Cooker (NumPy + Pillow)

```python
from pathlib import Path
import numpy as np
from PIL import Image


def radial_mask(h: int, w: int, inner_full: float = 0.82, outer_zero: float = 0.97) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w]
    cy, cx = (h - 1) * 0.5, (w - 1) * 0.5
    r = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2)
    t = np.clip((r - inner_full) / max(1e-5, outer_zero - inner_full), 0.0, 1.0)
    return 1.0 - (t * t * (3.0 - 2.0 * t))


def cell_border_mask(size: int, margin: float = 0.07) -> np.ndarray:
    """Smoothstep fade on all 4 edges of each flipbook cell so adjacent frames never bleed."""
    coords = np.linspace(0.0, 1.0, size, dtype=np.float32)
    edge = np.minimum(np.clip(coords / margin, 0.0, 1.0), np.clip((1.0 - coords) / margin, 0.0, 1.0))
    smooth = edge * edge * (3.0 - 2.0 * edge)
    return smooth[:, None] * smooth[None, :]


def fit_content(img: Image.Image, target_size: int, floor: float,
                fill: float = 0.86, anchor_bottom: bool = False) -> np.ndarray:
    """Tightly crop non-black VFX brushwork into `fill` of a square cell to maximize pixel fill."""
    arr = np.asarray(img.convert("RGB"), dtype=np.float32)
    arr = np.clip((arr - floor) * (255.0 / (255.0 - floor)), 0.0, 255.0)
    ys, xs = np.where(np.max(arr, axis=2) > 6.0)
    if len(xs) == 0:
        return np.zeros((target_size, target_size), dtype=np.float32)
    cropped = Image.fromarray(arr[ys.min():ys.max() + 1, xs.min():xs.max() + 1].astype(np.uint8), "RGB")
    inner = max(8, int(round(target_size * fill)))
    scale = min(inner / max(cropped.width, 1), inner / max(cropped.height, 1))
    nw, nh = max(1, int(round(cropped.width * scale))), max(1, int(round(cropped.height * scale)))
    canvas = Image.new("RGB", (target_size, target_size), (0, 0, 0))
    ox = (target_size - nw) // 2
    oy = int(round(target_size * (0.5 + fill * 0.5))) - nh if anchor_bottom else (target_size - nh) // 2
    canvas.paste(cropped.resize((nw, nh), Image.Resampling.LANCZOS), (ox, max(0, min(target_size - nh, oy))))
    return np.max(np.asarray(canvas, dtype=np.float32), axis=2) / 255.0


def cook_flipbook(sources: list[Path], dst: Path, cell_size: int = 128,
                  smoke: bool = False, floor: float = 14.0) -> None:
    """Pack one or more 2x2 black-background grids into a 1xN horizontal strip for SceneParticleEmitter."""
    cells: list[np.ndarray] = []
    border = cell_border_mask(cell_size, margin=0.07)
    rmask = radial_mask(cell_size, cell_size, inner_full=0.70, outer_zero=0.95)
    for src in sources:
        im = Image.open(src).convert("RGB")
        hw, hh = im.width // 2, im.height // 2
        for box in [(0, 0, hw, hh), (hw, 0, im.width, hh), (0, hh, hw, im.height), (hw, hh, im.width, im.height)]:
            lum = fit_content(im.crop(box), cell_size, floor=floor,
                              fill=0.84 if smoke else 0.86, anchor_bottom=not smoke) * border
            if smoke:
                lm = np.clip(lum * rmask, 0.0, 1.0)
                rgb = np.clip((0.72 + 0.28 * lm) * 255.0, 0.0, 255.0)
                alpha = np.clip((lm ** 0.90) * 255.0, 0.0, 255.0)
            else:
                vis = np.clip(lum / 0.14, 0.0, 1.0) ** 0.45
                rgb = vis * 255.0
                alpha = np.clip((lum ** 0.88) * 255.0, 0.0, 255.0)
            cells.append(np.stack([rgb, rgb, rgb, alpha], axis=2).astype(np.uint8))
    Image.fromarray(np.concatenate(cells, axis=1), "RGBA").save(dst)


def cook_spark(src: Path, dst: Path, size: int = 128, floor: float = 16.0) -> None:
    lum = fit_content(Image.open(src), size, floor=floor, fill=0.88, anchor_bottom=False)
    lum *= radial_mask(size, size, inner_full=0.72, outer_zero=0.96)
    white = (np.clip(lum / 0.14, 0.0, 1.0) ** 0.45) * 255.0
    alpha = np.clip((lum ** 0.84) * 255.0, 0.0, 255.0)
    Image.fromarray(np.stack([white, white, white, alpha], axis=2).astype(np.uint8), "RGBA").save(dst)


def cook_pillar(src: Path, dst: Path, width: int = 512, height: int = 256,
                seam_px: int = 48, floor: float = 14.0) -> None:
    arr = np.asarray(Image.open(src).convert("RGB").resize((width + seam_px, height), Image.Resampling.LANCZOS), dtype=np.float32)
    arr = np.clip((arr - floor) * (255.0 / (255.0 - floor)), 0.0, 255.0)
    t = np.linspace(0.0, 1.0, seam_px, dtype=np.float32)[None, :, None]
    st = t * t * (3.0 - 2.0 * t)
    wrapped = arr[:, :width, :].copy()
    wrapped[:, :seam_px, :] = arr[:, :seam_px, :] * st + arr[:, width:, :] * (1.0 - st)
    ys = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    top, bot = np.clip(ys / 0.22, 0.0, 1.0), np.clip((1.0 - ys) / 0.16, 0.0, 1.0)
    v_mask = (top * top * (3.0 - 2.0 * top)) * (bot * bot * (3.0 - 2.0 * bot))
    lum = (np.max(wrapped, axis=2) / 255.0) * v_mask
    rgb = (lum ** 0.78) * 255.0
    alpha = np.clip((lum ** 0.88) * 255.0, 0.0, 255.0)
    Image.fromarray(np.stack([rgb, rgb, rgb, alpha], axis=2).astype(np.uint8), "RGBA").save(dst)
```

## Quick Sanity Checks After Cooking

- **Zero box borders:** Verify border pixels (`row 0`, `row -1`, `col 0`, `col -1`) have exact
  `alpha == 0` on every circular seal, flare, spark, ribbon, and individual flipbook cell so UV
  clamping and mipmapping never leak a glowing outline or neighboring frame.
- **Tight particle cell fill:** Verify flames and sparks fill `~84–88%` of their cell height/width
  rather than sitting inside `50%` wasted black margins (otherwise emitters look tiny and sparse).
- **Clear dome apex & pillar caps:** Verify translucent dome textures report `meanA <= 20` with
  `row 0..int(height * 0.12)` at `0`, and pillar veils fade to exact `0` across top `22%` and bottom
  `16%` with a periodic `U` wrap seam.
- **Dual-tone flame ramps vs. neutral smoke:** For signature elemental fire strips, baking a subtle
  temperature ramp (hot near-white core -> vivid saturated outer wisps) lets each flame tongue hold
  two tones at once while `SceneParticleEmitter.color` -> `endColor` cools it over lifetime. Keep
  smoke strips bright neutral shaded RGB so dark `color` tints stay clean and controllable.
