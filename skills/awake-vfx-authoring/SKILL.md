---
name: awake-vfx-authoring
description: Author hand-painted 3D skill and spell VFX for Awake games using black-background RGBA textures, calibrated additive scene prefabs, particle and ribbon anti-artifact rules, multi-stage cast/impact anchoring, and side-by-side headless Vulkan visual parity grids. Use before painting VFX textures, building spell prefabs, tuning SceneParticleEmitter or ScenePbrMaterial additive layers, or fixing washed-out, stretched, or misaligned game effects.
license: Apache-2.0
metadata:
  author: awake
  last-updated: '2026-12-06'
---

# Awake: Hand-Painted 3D VFX Authoring

Good real-time game VFX reads immediately in motion without erasing the character silhouette or
looking like geometric programmer art. On Awake (`:awake:scene:scene3d` and
`:awake:scene:particles`), combine hand-painted black-background RGBA textures with calibrated
`SceneMeshRenderer`, `ScenePbrMaterial`, `SceneKeyframeAnimation`, `SceneSpinControl`, and
`SceneParticleEmitter` nodes, then verify every effect side by side against reference benchmarks in
a headless render before shipping.

## 1. Hand-Painted Black-Background Textures First

Never synthesize magic circles, shockwaves, shield veils, or slash trails with programmatic polygon
primitives, 1 px vector lines, or flat opaque gradients.

- **Paint on pure `#000000` black:** Create source art at `1024×1024` (circular seals, shockwaves,
  vortexes, star flares) or `1024×512` (seamless shield domes, curved slash ribbons) with soft
  luminous brushwork and natural color-temperature shifts.
- **Crush compression noise to exact zero:** JPEG/compressed sources carry faint `(5..14)` dark
  background floors that become glowing gray squares under additive blending. Remap values below a
  floor (`10..14`) to `0` and apply smoothstep radial or 4-edge feathering before saving RGBA PNGs.
- **Derive alpha from peak luminance (`max(R, G, B)^gamma`),** except for dark-core occlusion
  effects (such as black holes) that intentionally retain an opaque dark center under non-additive
  alpha blending.
- **Keep shield domes crystal clear over the character's head:** For cylindrical/hemispherical dome
  meshes (`v = 1.0` base rim, `v = 0.0` apex), crossfade a `24 px` horizontal `U` wrap seam and
  fade the top `22%` of the texture to exact `alpha = 0` (`meanA <= 20`).

See [references/texture-cooking.md](references/texture-cooking.md) for the full archetype table and
reference NumPy + Pillow cooking formulas.

## 2. Additive Alpha Calibration & Prefab Composition

Additive layers (`SceneMeshRenderer` with `transparent = true, additive = true`) accumulate rapidly
when stacked. Over-driving alpha clips straight to flat white (`#FFFFFF`) and turns layered spells
into neon blobs.

| Layer Type | Blend Mode | Material / Emitter Alpha | Notes |
|---|---|---|---|
| Ground magic seals & runes | `additive = true` | `0.46–0.56` | Spin calmly with `SceneSpinControl`; keep `y ≈ 0.06–0.10 m` to prevent z-fighting |
| Expanding shockwave rings | `additive = true` | `0.50–0.60` | Drive rapid expand + smooth fade via `SceneKeyframeAnimation` |
| Translucent shield domes | `additive = true` | `0.50–0.60` | Pair with low-mean-alpha filigree texture so silhouette stays crisp |
| Curved slash ribbons | `additive = true` | `0.54–0.66` | High-speed spin + fast `< 0.9 s` fade |
| Billboard core & hand flares | `additive = true` | `0.46–0.62` | `billboard = true` on a monochrome flare quad tinted via `emissiveFactor` |
| Additive sparks & rising motes | `additive = true` | `0.42–0.56` | Avoid bright `> 0.70` particle stacks over the character face |
| Dark-core vortex / smoke | `additive = false` | `0.84–0.92` (core) / `0.44–0.46` (smoke) | Occludes bright additive rings cleanly for depth contrast |

- **Zero clipart 3D props:** Do not bolt novelty 3D props (rigid crossbars, floating flat crowns,
  thin edge-on halo rings, wireframe tether tangles) over characters or targets. Convey identity
  through painted ground seals, socket-attached hand flares, translucent domes, and slash ribbons.
- **Double-check glTF emissive bindings:** Every VFX `.gltf` mesh must bind `emissiveTexture` to the
  same texture index as `baseColorTexture` (with `alphaMode = "BLEND"` and `doubleSided = true`). A
  non-zero `emissiveFactor` without an `emissiveTexture` makes transparent pixels glow uniformly.

## 3. Particle & Ribbon Anti-Artifact Guards

Four visual defects recur in 3D game VFX; prevent all four up front:

1. **Never default `stretchWithVelocity = true` globally:** Velocity stretching turns dark smoke
   billboards into tall distorted almond ovals and turns radial burst sparks into harsh horizontal
   needle spikes. Default `stretchWithVelocity = false` on all dark smoke, radial burst, and
   converging emitters; enable gentle `stretchFactor <= 0.14` only on slow vertical rising motes.
2. **Never pair `convergeToOrigin = true` with `orientSpawnRing = true` at eye height:** Spawning
   converging particles on a flat 2D ring around `y ≈ 0.9–1.2 m` projects into an artificial
   horizontal row of floating dots across the frame. Keep `orientSpawnRing = false` with vertical
   lift (`pos.y ≈ 0.45–0.56`, `vel.y ≈ 0.65–1.05`, generous `velocityJitter`) so motes swirl in 3D.
3. **Avoid edge-on angles on curved slash ribbons:** Tilting a 3D curved ribbon near `ry ≈ ±1.57 rad`
   (`±90°`) aligns its plane with a follow camera and collapses the ribbon into a razor-thin diagonal
   wire. Keep opposing dual-ribbon tilts gentle (`rx ∈ [-0.10, +0.12]`, `ry ∈ [0.0, 1.15]`,
   `rz ∈ [-0.12, +0.16]`) and cap peak scale so arcs stay framed inside 16:9.
4. **Use soft cloud sprites for dark smoke — never sharp teardrops:** Unstretched sharp flame or
   teardrop icons read as stamped repeating droplets. Drive dark aura smoke with a soft cloud sprite,
   `additive = false`, deep dark RGB tints, and `startAlpha ≈ 0.44–0.46`.

## 4. Multi-Stage Staging, Motion & Anchor Hygiene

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

## 5. Mandatory Headless Visual Parity Verification

Never approve VFX from prefab JSON alone. Verify rendered pixels on `HeadlessSurface`:

1. **Render a side-by-side parity contact sheet** in a gated test (env-var controlled so regular CI
   incurs zero GPU cost) with **Row 1 = approved benchmark/reference effects** and **Rows 2..N =
   new or revised effects** under the exact same camera, lighting, and character rig.
2. **Drive real skill animations during capture** (pre-warming streamed clips and effect templates so
   peak frames are deterministic) and save both the contact sheet and full-resolution PNG tiles using
   `TextureAsset.writePng` or `VulkanEngine.snapshotPng`.
3. **Inspect every tile visually** before signing off: check for whiteout over the character, needle
   spikes, horizontal dot lines, edge-on ribbon wires, stamped smoke droplets, and socket alignment.
   Iterate and re-capture until every tile matches or exceeds Row 1's polish.
