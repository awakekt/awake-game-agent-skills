# Offline GLB Optimization, Atlas Merging, Foliage Overdraw & `MSFT_lod` Cooking

Reference for [awake-fbx-asset-cooking](../SKILL.md). Apply these deterministic offline passes after
converting source art to GLB/glTF and before publishing assets to runtime packs.

## 1. Lossless Static GLB/glTF Optimization

Apply these strictly lossless passes to static world props, architecture, and unskinned meshes:

1. **Exact bit-identical multi-attribute vertex deduplication:**
   - Deduplicate vertices only when **every** vertex attribute (`POSITION`, `NORMAL`, `TEXCOORD_0`,
     `COLOR_0`, `TANGENT`, etc.) matches bit-for-bit (normalize `-0.0f` to `+0.0f` so IEEE sign bits
     do not split identical vertices).
   - **Never use position-only welding for lossless GLB optimization.** Core's
     `MeshGeometry.weld` (`MeshRepair.kt`, backed by `MeshHealer.weld`) merges vertices by spatial
     position and averages attributes across collapsed vertices, which smears hard normal creases
     and tears UV seams on textured meshes.
2. **Post-transform cache & sequential vertex-fetch reordering:**
   - Reorder index buffers with Tom Forsyth LRU-32 triangle ordering to maximize post-transform
     vertex-cache reuse, then remap the vertex buffer in sequential first-use order so vertex fetches
     stay cache-friendly on mobile and desktop GPUs.
3. **`U16` (`UNSIGNED_SHORT`) index compaction:**
   - Compact 32-bit indices to 16-bit `U16` whenever `vertexCount <= 65,535` (indices `0..65534`).
   - **Strictly avoid index `0xFFFF` (`65535`):** Vulkan and WebGPU reserve `0xFFFF` as the 16-bit
     primitive-restart sentinel. Keep `U32` whenever a primitive needs `65,536` or more unique
     vertices.

## 2. Foliage Alpha-Cutout Overdraw Pruning

Alpha-tested (`MASK`) foliage is fill-rate-bound on mobile GPUs because transparent fringes invoke
fragment `discard` and break Early-Z depth rejection across stacked cards:

1. **Zero-visual-loss tight-crop on flat `[0, 1]` alpha quads:**
   - For flat two-triangle alpha-cutout quads whose UVs lie inside `[0, 1]`, scan the alpha channel
     at the material's `alphaCutoff` (typically `alpha >= 128` for 8-bit masks), compute the tight
     opaque bounding box plus a small safety margin (e.g., `2px` clamped to texture dimensions), and
     linearly interpolate each quad corner's 3D position and UV onto that tight box.
   - This eliminates dead transparent border overdraw with zero visual silhouette change.
2. **Hull-seeded spatial interior thinning:**
   - On dense stacked grass mats, shrub clumps, and flower clusters, keep outer hull/perimeter tufts
     pinned so the silhouette stays full, then thin tightly overlapping interior elements via
     furthest-point or spatial-cell selection.
   - Always prune **whole tufts, curved strips, stalks, or connected flower components**—never cut
     partial fragments out of a strip, and never merge opaque stems/petals with alpha-masked leaf
     primitives.

## 3. Safe Policy-A Multi-Primitive & Multi-Node Merging

Merging primitives cuts draw calls, pipeline switches, and bind-group/descriptor traffic, but unsafe
merging breaks Early-Z, shading, or scripted visual toggles. Enforce Policy A strictly:

| Check | Hard rule | Why |
|---|---|---|
| Alpha mode (`OPAQUE` vs `MASK`/`BLEND`) | **Never merge `OPAQUE` with `MASK` or `BLEND`** | Keeping opaque draws discard-free preserves mobile tile-based GPU Early-Z and depth pre-pass efficiency |
| Material & vertex signature | Group strictly by `(alphaMode, alphaCutoff, doubleSided, baseColorFactor, metallicFactor, roughnessFactor, extraTextures, vertexAttributes)` | Merging mismatched material factors or `doubleSided` flags alters shading and backface culling |
| Independently toggled nodes | **Never merge primitives pinned to toggled child nodes** (night lights, additive glows, scripted swaps) | Collapsing a toggled child into the static shell breaks runtime enable/disable or additive blending |
| Identical texture fast path | **SHA-256 byte match merges with zero atlas and zero UV remap** | Works even when UVs are tiled (`REPEAT`), eliminating duplicate primitives at zero quality cost |
| Tiled UVs on atlas path | Skip primitives whose UV span exceeds `1.02` in U or V | Repeating textures cannot sample from an atlas sub-rectangle without custom wrap shaders |
| Shifted single-tile UVs | Allow lossless integer UV shift `(-floor(uMin), -floor(vMin))` when `span <= 1.02` | Brings single-tile UVs authored outside `[0, 1]` cleanly into `[0, 1]` before atlas packing |

### Mip-safe atlas packing & alpha-bleed

- Pack non-tiling textures into power-of-two sheets (`<= 2048×2048`) with **`8px` wrap-extruded
  gutters** around every tile so lower mip levels never bleed into neighboring tiles.
- On `MASK` PNG atlases, run **multi-iteration RGBA alpha-bleed** from opaque pixels into adjacent
  transparent pixels so bilinear/trilinear mipmap filtering never introduces dark fringe halos.
- Remap UVs into each tile's padded inner rectangle `(ox + pad + u * tileW) / atlasW`, merge
  geometry, then rerun lossless dedup + Forsyth LRU-32 + `U16` compaction.
- **Co-update referencing prefabs atomically:** collapse merged sibling `SceneMeshRenderer` child
  nodes in every referencing prefab while preserving `castsShadows`, cull mode, and material
  overrides (switching a 1-primitive result back to the bare asset path when appropriate).

### Multi-part skinned characters

Awake draws one primitive per skinned node. When a multi-part skinned character splits one body
across many sibling skinned nodes:

- Merge only sibling skinned mesh nodes that share the **same parent, same `skin`, identity node
  transform, zero children, zero morph targets, zero animations targeting the mesh node**, and the
  same Policy-A material/attribute barrier signature.
- Apply the same SHA-256 zero-atlas fast path (even for tiled UVs) and mip-safe atlas path (`8px`
  gutters + alpha-bleed for `MASK`).
- Merge `POSITION`, `NORMAL`, `TEXCOORD_0`, `JOINTS_0`, `WEIGHTS_0`, and indices into **1 mesh
  (`1` primitive) + 1 skinned node**, leaving all joint nodes, `skins`, and `animations` untouched.
- **Co-update all referencing character prefabs and part-count tables atomically** in the same
  change so runtime part validation never sees stale part indices or counts.

## 4. Flat Grid Merge, Compound Prop Decimation & `MSFT_lod` Visual Gate

### Flat tiled grids (cloud/sky/water layers)

- Merge coplanar equal-cell tiled quads using greedy 2D maximal-rectangle partitioning, preserving
  winding/normals and scaling `REPEAT` UVs proportionally to each merged rectangle's cell width and
  height.
- **Runtime skirt/border pitfall:** any runtime border or skirt generator that samples mesh coverage
  must mark **every grid cell overlapped by each triangle's full cell AABB**, never only a single
  centroid cell per triangle—otherwise a merged multi-cell rectangle leaves interior cells marked
  empty and spawns spurious skirts inside the surface.

### Compound drop & prop meshes

- On compound props made of a recognizable hero mesh surrounded by tiny over-tessellated satellite
  sparks, rings, or decorative clutter, partition by connected components: **keep the hero component
  bit-identical** and simplify only the tiny satellite components.

### `MSFT_lod` cooking and mandatory `LodQuality(bias = 1)` proof

- `GltfLodCooker` (`:awake:asset:mesh-lod`) generates `MSFT_lod` index-only levels sharing the base
  mesh's vertex accessors and writes `MSFT_screencoverage = [baseScreenCoverage, ...]` from
  `MeshLodSettings` (for a single generated LOD level, LOD0 switches to LOD1 at
  `baseScreenCoverage`).
- **Low and mobile graphics presets apply `LodQuality(bias = 1)`, which forces LOD1 to display up
  close** rather than only at far distance.
- **Visual-proof gate (mandatory before publishing):**
  1. Render every cooked `MSFT_lod` asset category in headless Vulkan under **forced
     `LodQuality(bias = 1)`** at close gameplay camera distance and inspect side-by-side against
     LOD0.
  2. **Exclude legacy open-boundary textured buildings and architectural props** whose UV seams or
     multi-panel facades tear, stretch, or crack under border-only geometric simplification
     (`lockBorders = true` preserves geometric open edges, not interior UV seams or thin
     non-manifold trim strips). Opt unstable assets out via `MeshLodSettings(enabled = false)`
     rather than shipping torn Low-tier architecture.
