---
name: awake-vfx-authoring
description: Author hand-painted 3D skill, fire, aura, and spell VFX for Awake games using black-background RGBA textures, 1xN particle flipbook strips, full SceneParticleEmitter controls (endColor, spin, burstCount, alphaCurve), calibrated additive scene prefabs, anti-artifact rules, and headless Vulkan parity grids. Use before painting VFX textures, building fire or aura particle emitters, assembling spell prefabs, or fixing amateurish, stretched, polka-dot, or washed-out game effects.
license: Apache-2.0
metadata:
  author: awake
  last-updated: '2026-12-07'
---

# Awake: Hand-Painted 3D VFX & Particle Authoring

Good real-time game VFX reads immediately in motion without erasing the character silhouette or
looking like geometric programmer art or pasted stickers. On Awake (`:awake:scene:scene3d` and
`:awake:scene:particles`), combine hand-painted black-background RGBA textures and horizontal
flipbook strips with calibrated `SceneMeshRenderer`, `ScenePbrMaterial`, `SceneKeyframeAnimation`,
`SceneSpinControl`, and full `SceneParticleEmitter` controls, then verify every effect side by side
against reference benchmarks in a headless render before shipping.

## 1. Hand-Painted Black-Background Textures First

Never synthesize magic circles, shockwaves, shield veils, slash trails, energy pillars, or flame
sprites with programmatic polygon primitives, sine-wave stripes, radial Gaussian dots, or math
teardrops.

- **Paint on pure `#000000` black:** Create source art at `1024×1024` (circular seals, shockwaves,
  vortexes, star flares, and `2×2` particle flipbook grids) or `1024×512` (seamless shield domes,
  vertical aurora pillars, curved slash ribbons) with soft luminous brushwork and natural
  color-temperature shifts.
- **Crush compression noise to exact zero:** JPEG/compressed sources carry faint `(5..14)` dark
  background floors that become glowing gray squares under additive blending. Remap values below a
  floor (`10..16`) to `0` and apply smoothstep radial or 4-edge feathering before saving RGBA PNGs.
- **Derive alpha from peak luminance (`max(R, G, B)^gamma`)** and zero RGB cleanly where luminance
  reaches `0`, except for dark-core occlusion effects (such as black holes) that intentionally retain
  an opaque dark center under non-additive alpha blending.
- **Keep shield domes and pillars seam-free and clear:** For cylindrical/hemispherical meshes,
  crossfade the horizontal `U` wrap seam (`24–48 px`) with smoothstep blending and fade top/bottom
  edges to exact `alpha = 0` (`meanA <= 20` on domes so characters stay legible).

See [references/texture-cooking.md](references/texture-cooking.md) for the full archetype table and
reference NumPy + Pillow cooking formulas.

## 2. Proper Animated Particle Flipbooks & Volumetric Fire / Auras

Static `frameCount = 1` radial dots or opaque teardrop sprites make fire and magic look like
stiff clipart. Use Awake's full `SceneParticleEmitter` pipeline:

- **Paint and pack `1×N` horizontal flipbook strips:** Paint sequential animation stages in clean
  `2×2` monochrome white-on-black grids (e.g., two `2×2` grids for an 8-frame `1024×128` licking
  flame strip; one `2×2` grid for a 4-frame `512×128` billowing smoke strip). Tightly crop each
  cell's artwork to `84–86%` fill (bottom-anchored for rising flames, centered for smoke/sparks)
  with a `7%` smooth border mask on every cell so adjacent flipbook frames never bleed under
  bilinear/mip filtering.
- **Drive every particle's lifetime with `frameCount`, `frameRate`, `endColor`, `spin`, and
  `burstCount`:**
  - Set `frameRate = frameCount / lifetime` so each particle plays its full ignition → lick →
    dissolve sequence once over its life.
  - Always wire hot-to-cool `color` → `endColor` gradients (e.g., pale hot core → saturated
    mid/tail hue) instead of flat single-color tinting.
  - Wire `SceneParticleSpin` with `randomStartAngle = true` and swirl on smoke, mist, and sparks
    so sprites never read as identical stamped copies; use gentle upright wobble
    (`minDegreesPerSecond = -18f`, `maxDegreesPerSecond = 18f`, `randomStartAngle = false`) on
    rising flames so tips always lick upward.
  - Use `burstCount` on impacts, spawns, and awakenings for instant ignition punch instead of slow
    steady trickle.
- **Layer volumetric fire & body auras (3 coordinated layers, never opaque dark teardrops):**
  1. **Expanding miasma/smoke under-layer (`additive = false`):** 4-frame smoke strip, low
     `startAlpha ≈ 0.28–0.36`, **`endScale > scale`** so clouds expand and dissipate softly, with
     `randomStartAngle = true` spin. Never put `additive = false` teardrops at `startAlpha > 0.70`
     over a character (produces scattered dark polka-dots).
  2. **Overlapping licking flame tongues (`additive = true`):** 8-frame painted flame strip with
     sufficient scale and density so adjacent flames overlap into a cohesive flame curtain (pair
     large casts/awakenings with a soft `additive = true` 4-frame heat-glow bed at
     `startAlpha ≈ 0.22–0.28` to fuse flames seamlessly).
  3. **Crisp star-glint embers (`additive = true`):** Tight-cropped 4-point star-glint sprite (not
     a blurry dot), smaller scale (`0.22–0.32 -> 0.02`), high spin, and bright hot-to-cool tint.
- **Choose particle space intentionally:** Use `ParticleSpace.World` for moving bone-tracked body
  auras, weapon trails, and projectile wakes so particles trail organically in world space; use
  `ParticleSpace.Local` for stationary ground casts and target impacts.

See [references/particle-emitters.md](references/particle-emitters.md) for copy-ready Kotlin and
JSON emitter presets plus a symptom-to-fix diagnostic table.

## 3. Additive Alpha Calibration & Prefab Composition

Additive layers (`SceneMeshRenderer` with `transparent = true, additive = true`) accumulate rapidly
when stacked. Over-driving alpha clips straight to flat white (`#FFFFFF`) and turns layered spells
into neon blobs.

| Layer Type | Blend Mode | Material / Emitter Alpha | Notes |
|---|---|---|---|
| Ground magic seals & runes | `additive = true` | `0.46–0.56` | Spin calmly with `SceneSpinControl`; keep `y ≈ 0.06–0.10 m` to prevent z-fighting |
| Expanding shockwave rings | `additive = true` | `0.50–0.60` | Drive rapid expand + smooth fade via `SceneKeyframeAnimation` |
| Translucent shield domes / pillars | `additive = true` | `0.46–0.60` | Seamless `U` wrap + top/bottom fade so character silhouette stays crisp |
| Curved slash ribbons | `additive = true` | `0.54–0.66` | High-speed spin + fast `< 0.9 s` fade |
| Billboard core & hand flares | `additive = true` | `0.46–0.62` | `billboard = true` on a monochrome flare quad tinted via `emissiveFactor` |
| Soft volumetric fire glow bed | `additive = true` | `0.22–0.28` | 4-frame smoke strip, expanding scale, fuses flame tongues into volume |
| Animated flame flipbook tongues | `additive = true` | `0.54–0.64` | 8-frame strip, `color -> endColor`, `stretchWithVelocity = false` |
| Star-glint sparks & rising embers | `additive = true` | `0.64–0.74` | Tight-cropped 4-point spark sprite, small scale, random spin |
| Dark-core vortex / billowing smoke | `additive = false` | `0.84–0.92` (core) / `0.28–0.36` (smoke) | Occludes bright additive layers for contrast without dark polka-dots |

- **Zero clipart 3D props:** Do not bolt novelty 3D props (rigid crossbars, floating flat crowns,
  thin edge-on halo rings, wireframe tether tangles) over characters or targets. Convey identity
  through painted ground seals, socket-attached hand flares, translucent domes, slash ribbons, and
  layered flipbook particles.
- **Double-check glTF emissive bindings:** Every VFX `.gltf` mesh must bind `emissiveTexture` to the
  same texture index as `baseColorTexture` (with `alphaMode = "BLEND"` and `doubleSided = true`). A
  non-zero `emissiveFactor` without an `emissiveTexture` makes transparent pixels glow uniformly.

## 4. Particle & Ribbon Anti-Artifact Guards

Five visual defects recur in 3D game VFX; prevent all five up front:

1. **Never default `stretchWithVelocity = true` on flames, smoke, sparks, or bursts:** Stretching a
   blurry dot or flame sprite along velocity turns fire into vertical crayon needles and bursts into
   harsh horizontal spikes. Default `stretchWithVelocity = false` everywhere; reserve velocity
   stretch only for dedicated tapered streak sprites (raindrops, speed lines).
2. **Never reuse one single-frame radial dot across every emitter:** Separate painted flame strips,
   billowing smoke strips, and crisp star-glint sparks so each particle role reads distinctly.
3. **Never pair `convergeToOrigin = true` with `orientSpawnRing = true` at eye height:** Spawning
   converging particles on a flat 2D ring around `y ≈ 0.9–1.2 m` projects into an artificial
   horizontal row of floating dots across the frame. Keep `orientSpawnRing = false` with vertical
   lift (`pos.y ≈ 0.45–0.56`, `vel.y ≈ 0.65–1.05`, generous `velocityJitter`) so motes swirl in 3D.
4. **Avoid edge-on angles on curved slash ribbons:** Tilting a 3D curved ribbon near `ry ≈ ±1.57 rad`
   (`±90°`) aligns its plane with a follow camera and collapses the ribbon into a razor-thin diagonal
   wire. Keep opposing dual-ribbon tilts gentle (`rx ∈ [-0.10, +0.12]`, `ry ∈ [0.0, 1.15]`,
   `rz ∈ [-0.12, +0.16]`) and cap peak scale so arcs stay framed inside 16:9.
5. **Never spawn high-alpha `additive = false` sharp teardrops over bodies:** Drive dark aura smoke
   with a soft 4-frame billowing cloud strip (`additive = false`, `startAlpha ≈ 0.28–0.36`,
   `endScale > scale`, random spin) and layer bright `additive = true` 8-frame flames over it.

## 5. Multi-Stage Staging, Motion & Anchor Hygiene

- **Separate cast, hand-link, and impact prefabs:** Never reuse the exact same prefab for both cast
  start and impact release. Attach compact billboard flares to hand/weapon sockets during cast windup,
  pair timed casts with a calm ground seal, and reserve bold shockwaves/ribbons for impact or release.
- **Respect target vs. caster anchors:** Keep coordinate-targeted effects (dash portals, remote area
  bursts, ally wards, companion taunts) anchored on the target/override coordinate rather than a
  caster-pinned slot that silently ignores target coordinates.
- **Match animation phases to skill timing:** Timed casts should play full 3-phase
  start -> hold -> release motions so hand-linked cast flares track raised hands; instant abilities
  should play complete single-clip strike/slam/roar motions rather than frame 0 of a cast windup.
- **Keep persistent companion/aura overlays restrained:** Idle floor rings under summons or pets
  should stay subtle (`alpha <= 0.36`, tight radius) so they never overpower active combat VFX. When
  spawning spectral dash/swap afterimages of rigged characters, pass the character's full body/armor
  part list rather than a truncated rim subset so ghosts never render headless or torsoless.

## 6. Mandatory Headless Visual Parity Verification

Never approve VFX from prefab JSON alone. Verify rendered pixels on `HeadlessSurface`:

1. **Render a side-by-side parity contact sheet** in a gated test (env-var controlled so regular CI
   incurs zero GPU cost) with **Row 1 = approved benchmark/reference effects** and **Rows 2..N =
   new or revised effects** under the exact same camera, lighting, and character rig. Include a
   separate full-body framing pass for persistent bone-tracked character/companion auras.
2. **Drive real skill animations during capture** (pre-warming streamed clips and effect templates so
   peak frames are deterministic) and save both the contact sheet and full-resolution PNG tiles using
   `TextureAsset.writePng` or `VulkanEngine.snapshotPng`.
3. **Inspect every tile visually** before signing off: check for whiteout over the character, crayon
   spikes, sparse isolated candle flames that need larger fill/overlap, dark polka-dots, horizontal
   dot lines, edge-on ribbon wires, flipbook seam bleed, and socket alignment. Iterate and re-capture
   until every tile matches or exceeds Row 1's polish.
