# Reference: Cooking Hand-Painted Black-Background VFX Textures

Cook raw RGB paintings (painted on pure `#000000` black) into clean RGBA PNG textures so additive
and alpha-blended `SceneMeshRenderer` / `SceneParticleEmitter` layers never exhibit box edges, gray
JPEG floors, dome seams, or opaque whiteout.

## Archetype Recipes

| Archetype | Dimensions | Blend Mode | Floor Crush | Edge / Mask Rule | Alpha Curve |
|---|---|---|---|---|---|
| **Circular magic seal** | `512×512` | `additive = true` | `12.0` | Radial smoothstep `r = 0.82..0.97 -> 0` | `lum^0.78` |
| **Monochrome shockwave** | `512×512` | `additive = true` | `12.0` | Radial smoothstep `r = 0.82..0.97 -> 0` | `lum^0.78` (grayscale RGB) |
| **Billboard star / cast flare** | `256×256` | `additive = true` | `12.0` | Radial smoothstep `r = 0.80..0.97 -> 0` | `lum^0.82` (grayscale RGB, tinted via `emissiveFactor`) |
| **Black-hole singularity** | `512×512` | `additive = false` | `10.0` | Opaque dark core `r < 0.21` (`a = 0.94`), outer fade `0.78..0.96` | `max(coreAlpha, lum^0.72 * outer)` |
| **Curved slash ribbon** | `512×256` | `additive = true` | `12.0` | Crop active swipe, align bright outer edge to mesh rim `v`, feather X `6%` & Y `12%/8%` | `lum^0.72` |
| **360° filigree shield dome** | `512×256` | `additive = true` | `14.0` | Crossfade `24 px` left/right `U` seam; fade top `22%` (`v < 0.22`) to `0` (`meanA <= 20`) | `lum^0.78` |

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


def cook_circular(src: Path, dst: Path, size: int = 512, monochrome: bool = False,
                  floor: float = 12.0, gamma: float = 0.78) -> None:
    arr = np.asarray(Image.open(src).convert("RGB").resize((size, size), Image.Resampling.LANCZOS), dtype=np.float32)
    arr = np.clip((arr - floor) * (255.0 / (255.0 - floor)), 0.0, 255.0)
    arr *= radial_mask(size, size)[..., None]
    lum = np.max(arr, axis=2) / 255.0
    rgb = np.stack([np.clip((lum ** 0.95) * 255.0, 0.0, 255.0)] * 3, axis=2) if monochrome else arr
    alpha = np.clip((lum ** gamma) * 255.0, 0.0, 255.0)
    Image.fromarray(np.concatenate([rgb, alpha[..., None]], axis=2).astype(np.uint8), "RGBA").save(dst)


def cook_vortex(src: Path, dst: Path, size: int = 512, core_radius: float = 0.21, floor: float = 10.0) -> None:
    arr = np.asarray(Image.open(src).convert("RGB").resize((size, size), Image.Resampling.LANCZOS), dtype=np.float32)
    arr = np.clip((arr - floor) * (255.0 / (255.0 - floor)), 0.0, 255.0)
    yy, xx = np.mgrid[0:size, 0:size]
    cy, cx = (size - 1) * 0.5, (size - 1) * 0.5
    r = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2)
    outer = radial_mask(size, size, inner_full=0.78, outer_zero=0.96)
    arr *= outer[..., None]
    lum = np.max(arr, axis=2) / 255.0
    core_t = np.clip((r - core_radius) / 0.08, 0.0, 1.0)
    core_alpha = (1.0 - core_t * core_t * (3.0 - 2.0 * core_t)) * 0.94
    alpha = np.clip(np.maximum(core_alpha, np.clip(lum ** 0.72, 0.0, 1.0) * outer) * 255.0, 0.0, 255.0)
    Image.fromarray(np.concatenate([arr, alpha[..., None]], axis=2).astype(np.uint8), "RGBA").save(dst)


def cook_dome(src: Path, dst: Path, width: int = 512, height: int = 256,
              seam_px: int = 24, floor: float = 14.0) -> None:
    arr = np.asarray(Image.open(src).convert("RGB").resize((width, height), Image.Resampling.LANCZOS), dtype=np.float32)
    arr = np.clip((arr - floor) * (255.0 / (255.0 - floor)), 0.0, 255.0)
    t = np.linspace(0.0, 1.0, seam_px, dtype=np.float32)[None, :, None]
    left, right = arr[:, :seam_px, :].copy(), arr[:, -seam_px:, :].copy()
    blended = left * t + right * (1.0 - t)
    arr[:, :seam_px, :] = blended
    arr[:, -seam_px:, :] = blended[:, ::-1, :] * 0.35 + right * 0.65
    ys = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    arr *= np.clip((ys - 0.12) / 0.18, 0.0, 1.0)
    alpha = np.clip(((np.max(arr, axis=2) / 255.0) ** 0.78) * 255.0, 0.0, 255.0)
    Image.fromarray(np.concatenate([arr, alpha[..., None]], axis=2).astype(np.uint8), "RGBA").save(dst)
```

## Quick Sanity Checks After Cooking

- Verify border pixels (`row 0`, `row -1`, `col 0`, `col -1`) have exact `alpha == 0` on circular
  seals, flares, and ribbons so UV clamping never draws a faint glowing box outline.
- Verify translucent dome textures report `meanA <= 20` and `row 0..int(height * 0.12)` are exact `0`
  so the dome's top apex never obscures the character's head.
- Verify slash ribbon UVs match the target mesh (`v = 1.0` outer arc vs. `v = 0.0` inner arc); flip
  vertically during cooking if the bright blade edge lands on the inner radius.
