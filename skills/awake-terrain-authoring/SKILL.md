---
name: awake-terrain-authoring
description: Author Awake heightmaps, dynamic terrain edits, geometry clipmaps, texture splatting, and terrain collision composition. Trigger keywords - clipmap, geometry clipmap, concentric rings, terrain driver, worldstream, cell streaming, heightfield tile, splat map, texture array, terrain splatting, tile streaming.
license: Apache-2.0
metadata:
  author: awake
  last-updated: '2026-12-09'
---

# Awake Terrain Authoring

Read [the terrain guide](https://github.com/awakekt/awake/blob/main/website/docs/guides/terrain.md) and
[the framework/game boundary](https://github.com/awakekt/awake/blob/main/docs/reference/framework-game-boundary.md) before adding a
terrain capability.

## Terrain Paradigms: Geometry Clipmaps vs Cell Worldstream

Awake provides two complementary "cousin" paradigms for rendering terrains at scale:

1. **Geometry Clipmaps (`awake:asset:terrain`, `clipmap` package)**:
   - Camera-centric nested concentric rings (`TerrainClipmapGeometry`, `TerrainClipmapTracker`).
   - Rings snap to discrete grid increments as the camera moves; meshes are created once on attach and displaced on the GPU.
   - **$O(1)$ constant VRAM footprint** with zero chunk boundary seams or pop-in. Best for continuous single-zone landscapes, island maps, and heightmap-driven regions.
2. **Cell-Based Worldstream (`awake:scene:world` + `awake:scene:worldstream`)**:
   - `scene:world` streams discrete $(x, z)$ cell coordinates and stays content-agnostic.
   - `scene:worldstream` fills each cell off the frame thread: `MeshCellStreamer`,
     `PhysicsCellStreamer`, `heightFieldCellStreamer` (Jolt heightfield tiles) and
     `VirtualTerrainCellStreamListener`, wired by `WorldstreamTerrainDriver`.
   - Best for large multi-region worlds and background tile streaming.
   - Both modules are Core runtime. Studio's worldstream plugin is only the authoring tool over
     them; a game never needs Studio to stream cells.

## Multi-Texture Splatting

- Multi-layer ground blending uses `TerrainSplatWeightMap` (4-channel RGBA weights) in `awake:asset:terrain` (`splat` package).
- Core's own terrain shader, `PackShaderSets.Terrain` in `awake:asset:shader-pack`, draws a neutral grey surface. Surface
  colour is pack policy.
- Textured layers come from a `TerrainSurfaceProvider` (in `awake:terrain`). `awake:kit:terrain-layers` ships one:
  `TerrainLayersSurfaceProvider` blends layers from a palette and a control map with `TerrainLayersShaders`, which
  sample a 2D texture array. A control texel keeps its four strongest layers, or eight where more meet.
- Check a layered surface with the `DominantLayer`, `LayerWeights` and `Lightmap` [debug views](../awake-render-debug-views/SKILL.md) before blaming import data or the shader.

## Ownership

`awake:asset:terrain` owns backend-neutral terrain source data, clipmap geometry, and splat weights only:

- `Heightmap`: immutable rectangular samples, row-major `z * width + x`, Y-up, corner origin.
- `MutableHeightmap`: explicit runtime edits, revisioned dirty regions, and immutable snapshots.
- `TerrainClipmapGeometry` & `TerrainClipmapTracker`: concentric ring generation and grid snapping.
- `TerrainSplatWeightMap`: 4-channel ground weight data.
- Grid/patch mesh construction and local surface queries.

It must not own GPU handles, ECS entities, materials, Jolt bodies, water, biomes, vegetation, or
placement policy. Those consumers compose the terrain data independently.

## Dynamic edits

Use `MutableHeightmap.apply(...)` for a batch of edits. It validates the entire batch before
committing and returns `HeightmapChange(revision, dirtyRegion)` only when samples changed.

- Pass the change explicitly to the consumers your game owns; do not add a global listener
  registry to the terrain data object.
- A mesh, collision region, water mask, or placement cache decides for itself whether its affected
  region needs rebuilding.
- Use `snapshot()` when a consumer needs stable mesh or collision input. An edit must never mutate
  an already-issued snapshot.

## Geometry and coordinate rules

- Samples use local coordinates: `(x * scale.x, height * scale.y, z * scale.z)`.
- `Vec3f` is mutable: keep scale defensively owned and do not share it as a mutable constant.
- Mesh packing derives from `VertexFormat`; do not introduce hand-written stride, offset, or colour
  arrays.
- Terrain normals are shared CPU geometry logic. Do not duplicate heightmap-normal math in Vulkan
  and WebGPU.
- A future surface query accepts local X/Z only. Scene/game composition transforms the returned
  point; it uses inverse-transpose for a world normal under non-uniform scale.

## Rendering and collision composition

- A `TerrainComponent` (in `awake:scene:scene3d`) is drawn by `TerrainContentSystem`, and
  `TerrainClipmapSystem` keeps its clipmap rings on the camera. Pick a surface with a provider;
  do not add a terrain-specific backend declaration, frame loop, or render feature.
- Render other terrain patches as ordinary `MeshRenderer` entities with `MeshBounds`; reuse
  `RenderSystem3D` culling and `LodGroup` mesh selection.
- `HeightFieldShape` is an explicit game/scene-composition conversion. It is square and static;
  reject incompatible source data rather than crop, centre, or resample it silently.
- `physics:api` never imports `asset:terrain`, and `asset:terrain` never imports physics.

## Streaming budgets and mobile tiers

Multi-area open worlds quickly exhaust mobile GPU memory and Android's 512 MiB ART `largeHeap`
ceiling if streaming radii and quality floors assume desktop hardware:

- **Couple area streaming reach to view distance.** Scale surface load reach and unload hysteresis
  margins with the active view distance (near, mid, or far) so standing at a multi-area
  junction on mid or near does not mount four distant clipmaps and water meshes at once.
- **Scale per-frame prop spawn budgets by graphics tier.** Pass a tier-scaled `nodesPerFrame`
  budget to `BudgetedCellNodeSpawner` rather than spawning desktop-sized bursts on low-spec phones.
- **Keep mobile low/floor tiers closed-loop.** Floor tiers must enable dynamic resolution scaling
  (for example 360 to 480 short edge at 30 fps) rather than pinning a fixed resolution, so unlisted
  weak GPUs self-heal instead of stalling at single-digit FPS. Turn off anisotropic filtering on
  low presets, and avoid pinning uncompressed multi-MB audio/asset buffers on Android's Java heap.

## World props, foliage overdraw, flat tiled grids, and `MSFT_lod`

Environment props, foliage layers, and planar sky/water grids often dominate mobile vertex and
fragment cost alongside terrain surfaces. Cook and wire them with these invariants (see
[awake-fbx-asset-cooking](../awake-fbx-asset-cooking/SKILL.md) and its
[GLB optimization reference](../awake-fbx-asset-cooking/references/glb-optimization-and-lod-cooking.md)
for full algorithms):

- **Flat tiled cloud and water grids:** Merge coplanar equal-cell quads via greedy 2D
  maximal-rectangle partitioning while preserving winding/normals and proportional `REPEAT` UVs.
  Any runtime skirt or border generator reading those meshes must mark **every grid cell covered by
  each triangle's full cell AABB**, never only a single centroid cell per triangle, so merged
  multi-cell rectangles do not produce interior seams or stray skirts.
- **Foliage alpha-cutout overdraw & clutter shadows:** Tight-crop dead transparent margins on flat
  `[0, 1]` alpha-cutout quads (zero visual loss), thin interior overlapping cards via hull-seeded
  spatial thinning that preserves whole tufts, strips, and stalks, and strip `castsShadows`
  declaratively on small ground clutter while keeping architectural landmarks and trees casting
  shadows.
- **Safe Policy-A world prop atlases:** Merge multi-primitive static world props strictly within
  matching material/attribute barriers—never merge `OPAQUE` with `MASK`/`BLEND` (preserves mobile
  Early-Z) or collapse independently toggled child nodes (night lights, additive glows). Use the
  SHA-256 identical-texture fast path for tiled surfaces, `8px` wrap-extruded gutters +
  multi-iteration RGBA alpha-bleed on `<= 2048×2048` `MASK` atlases, and co-update referencing
  cell prop prefabs atomically.
- **`MSFT_lod` world props & `LodQuality(bias = 1)` gate:** `GltfLodCooker` emits
  `MSFT_screencoverage = [baseScreenCoverage, ...]` (for 1 LOD level, LOD0→LOD1 switches at
  `baseScreenCoverage`), and Low/mobile presets apply `LodQuality(bias = 1)`, displaying LOD1 **up
  close**. Proof cooked terrain props in headless Vulkan under forced `LodQuality(bias = 1)` before
  shipping, and exclude legacy open-boundary textured buildings whose UV seams tear under
  border-only simplification.

## Routing

Water, rivers, erosion, biomes, vegetation, prop placement, procedural world generation, and game
assets belong in a consumer/private pack. Promote a reusable pack primitive into Awake only after
two independent consumers use the same public contract unchanged, or a consumer cannot proceed
without a documented minimal Awake API.

## Verification

Run `:awake:asset:terrain:desktopTest` and the relevant KMP target compilation. Add focused tests
for sample ownership, coordinate/indexing rules, dynamic edit atomicity, dirty regions, snapshots,
and patch-border continuity. Rendering or collision changes also require their domain skills.
