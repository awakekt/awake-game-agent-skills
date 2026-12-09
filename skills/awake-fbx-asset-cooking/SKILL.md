---
name: awake-fbx-asset-cooking
description: >
  Convert FBX source assets (including Mixamo characters and clips) into Awake-compatible GLB
  assets, and run offline GLB/glTF optimization passes: lossless multi-attribute dedup and vertex-cache
  reordering, alpha-cutout foliage overdraw pruning, Policy-A atlas and skinned-node merging, flat
  grid and compound-prop decimation, and GltfLodCooker MSFT_lod proofing. Use when importing,
  optimizing, validating, or troubleshooting FBX-to-glTF or offline GLB cooking; do not use for
  runtime animation-player work.
license: Apache-2.0
metadata:
  author: awake
  last-updated: '2026-12-09'
  keywords: FBX, FBX2glTF, GLB, glTF, Mixamo, asset cooking, MeshGeometry.weld, Forsyth, U16, foliage overdraw, atlas merge, Early-Z, skinned character, GltfLodCooker, MSFT_lod, LodQuality
---

# Awake FBX & GLB Asset Cooking

FBX is an authoring interchange format, not an Awake runtime asset format. Cook source art offline
to GLB, optimize geometry/atlases/LODs offline, then load through `:awake:asset:gltf`. Do not add an
FBX parser, an FBX runtime dependency, or FBX-specific types to `:awake:core:animation` or the scene
runtime.

Read [references/glb-optimization-and-lod-cooking.md](references/glb-optimization-and-lod-cooking.md)
for the complete barrier tables, atlas-padding formulas, and cooking checklists.

## Default converter

Use upstream [FBX2glTF](https://github.com/facebookincubator/FBX2glTF) unless an asset needs a
manual Blender repair. Its standard command is:

```bash
FBX2glTF --binary --anim-framerate bake30 \
  --input source.fbx \
  --output cooked/character.glb
```

- `--binary` produces one distributable `.glb` file.
- `bake30` is the project default: it makes FBX curves deterministic for the current animation
  player. Use `bake60` only when the source demonstrably needs it and record the file-size cost.
- Do not enable Draco compression until Awake's glTF loader explicitly supports it.
- Do not use `--skinning-weights`; that flag belongs to Godot's unmaintained fork, not upstream
  FBX2glTF.
- Treat the converter binary as a host development tool. Check its source and bundled Autodesk
  FBX SDK licensing before redistributing it.

The Godot FBX2glTF fork is useful only to diagnose a converter discrepancy; it is no longer
actively maintained. `ufbx` is a parser library, not a drop-in GLB converter. Propose a separate
offline cooker only after FBX2glTF and Blender have demonstrated a recurring, reproducible gap.

## Mixamo workflow

1. Download the character and/or animation as FBX from Mixamo.
2. Convert each source FBX into a named `.glb`; use meaningful output names such as
   `adventurer-idle.glb` and `adventurer-run.glb`.
3. Load the GLB through `:awake:asset:gltf`; adapt the loaded scene to `AnimationLibrary`, then
   select clips via `AnimationPlayer`/`Animator`.
4. Keep the mesh-and-skeleton asset and its animation-only assets together in the consumer asset
   pack. For cross-rig retargeting, IK, skinning modes, and weight-transfer workflows after
   loading, follow [character animation](../awake-character-animation/SKILL.md); gameplay state
   selection and asset catalog policy remain consumer concerns.

## Offline GLB optimization & overdraw pruning

- **Lossless static GLB optimization:** Deduplicate vertices only when **all** attributes
  (`POSITION`, `NORMAL`, `TEXCOORD_0`, `COLOR_0`, `TANGENT`) are bit-identical—never run
  position-only welding (`MeshGeometry.weld` in `MeshRepair.kt`, backed by `MeshHealer.weld`) as a
  lossless dedup step because it averages normals and UVs across hard creases and UV seams. Follow
  with Tom Forsyth LRU-32 triangle reordering, sequential vertex-fetch reordering, and `U16` index
  compaction whenever `vertexCount <= 65,535` (indices `0..65534`, strictly avoiding `0xFFFF`
  primitive restart).
- **Foliage alpha-cutout overdraw:** Tight-crop dead transparent texel margins on flat `[0, 1]`
  alpha-cutout quads (zero visual loss), then run hull-seeded spatial interior thinning that keeps
  perimeter coverage and intact whole tufts, curved strips, and stalks.
- **Flat tiled grids & compound props:** Collapse flat tiled cloud/water grids via greedy 2D
  maximal-rectangle merging (and ensure runtime skirt/border generators mark full triangle cell
  AABBs, not single centroids). On compound props (such as a hero drop mesh with satellite sparks),
  keep the hero connected component bit-identical and simplify only tiny over-tessellated satellite
  clutter.

## Safe Policy-A multi-primitive & skinned-node merging

- **Hard merge barriers:** **Never merge `OPAQUE` with `MASK` or `BLEND`** (preserves discard-free
  mobile Early-Z). Never merge across `doubleSided`, PBR factors (`baseColorFactor`,
  `metallicFactor`, `roughnessFactor`, `alphaCutoff`, extra textures, attribute signatures), or
  independently toggled child nodes (night lights, additive glows).
- **Zero-atlas fast path vs tiled UVs:** Primitives sharing identical texture bytes (SHA-256 match)
  merge directly with zero UV remap even when UVs are tiled. On the atlas path, skip tiled UVs
  (`span > 1.02`), allowing lossless integer UV shifts `(-floor(uMin), -floor(vMin))` for
  single-tile UVs outside `[0, 1]`.
- **Mip-safe atlases:** Pack atlas tiles into power-of-two sheets (`<= 2048×2048`) with `8px`
  wrap-extruded gutters and multi-iteration RGBA alpha-bleed on `MASK` atlases to prevent dark mip
  halos and seam bleed.
- **Multi-part skinned characters:** Awake draws 1 primitive per skinned node. Merge compatible
  sibling skinned nodes (same parent, same `skin`, identity transform, no children/morphs/node
  animations, matching barrier signature) into **1 mesh (`1` primitive) + 1 skinned node**, and
  **co-update all referencing prefabs and part tables atomically**.

## `MSFT_lod` cooking & forced `bias = 1` visual gate

- `GltfLodCooker` writes `MSFT_screencoverage = [baseScreenCoverage, ...]` from `MeshLodSettings`
  (for 1 LOD level, LOD0→LOD1 switches at `baseScreenCoverage`), and Low/mobile presets apply
  `LodQuality(bias = 1)`—displaying **LOD1 up close**.
- **Always proof cooked `MSFT_lod` assets in headless Vulkan under forced `LodQuality(bias = 1)`**
  before publishing. Exclude legacy open-boundary textured buildings/meshes whose UV seams tear
  under border-only simplification (`MeshLodSettings(enabled = false)`).

## Acceptance check

Before accepting a cooked asset, verify all of the following in a focused sample or test:

- The mesh is in the expected orientation and scale; no torn UV seams or averaged creases.
- The bind pose is intact; no exploding or offset limbs.
- Every intended clip is present, named predictably, and plays for its full duration.
- Skinning respects Awake's current shader joint limit (`MAX_JOINTS = 64`).
- Skeleton passes `Skeleton.validate` and `validateSkinWeights`, and L/R shoulder/clavicle weights
  are symmetric before blaming skinning math or remeshing.
- Materials/textures render cleanly under Awake's current glTF support, merged prefabs/part tables
  stay in sync, and cooked `MSFT_lod` assets pass headless Vulkan close-up proof at
  `LodQuality(bias = 1)`.

If a check fails, retain the original source and generated GLB, record the converter/cooker version
and full command, and reduce the issue to one asset before changing engine code. Prefer an
asset-side fix or Blender re-export before expanding the runtime format boundary.

## Escalation boundary

Core has no FBX module. Use `awake-framework-boundary` before proposing one, native bindings, or a
shared FBX cooking module. An editor plugin that must import FBX implements the editor contract's
`AssetConverter`, which turns source bytes into GLB. A future cooker must output GLB and preserve
the one-way dependency:

```text
FBX source -> offline cooker -> GLB -> :awake:asset:gltf -> core animation / scene rendering
```
