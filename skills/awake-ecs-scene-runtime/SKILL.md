---
name: awake-ecs-scene-runtime
description: >
  Consume Awake ECS scenes from a game or sample: scene documents, entity content, scene sessions,
  scheduling, and lifecycle-safe activation. Use before wiring 3D scene content; it prevents
  duplicate scene/UI hosts and keeps scene bindings apart from the capability logic they wrap.
license: Apache-2.0
metadata:
  author: awake
  last-updated: '2026-12-07'
  keywords: Awake, ECS, World, Entity, SceneDocument, SceneSession, SceneSchedule, WorldEventBus, EmbeddedScene, EmbeddedSceneSpec, EmbeddedSceneHost, SceneViewport, TransformSystem, RenderSystem3D, StaticColliderStreamSystem
---

# Awake ECS Scene Runtime

Use this skill for a game or sample with ECS-managed 3D content: a `World`, entities, scene
documents, and scheduled systems. For the surrounding Platform/Bootstrap/Compose composition,
read [awake-app-composition](../awake-app-composition/SKILL.md) first.

Read [the app lifecycle guide](https://github.com/awakekt/awake/blob/main/website/docs/guides/app-lifecycle.md)
and [the scene documents guide](https://github.com/awakekt/awake/blob/main/website/docs/guides/scene-documents.md),
then inspect the actual scene runtime API in `awake/scene/runtime` before writing a DSL call.

## Ownership

- A scene session owns one `World`, scene document load/switch, its `SceneSchedule`, its
  scene-scoped `SceneSession.container` (configured via `di(module)` / `di { session -> ... }` on
  `SceneAppDsl`, automatically binding `EmbeddedSceneHost`, and auto-disposed on teardown), and
  scene asset/extension access.
- For isolated secondary 3D worlds (character previews, item turntables, summon altars, in-place
  replay theaters, inspector stages) while the live scene stays running underneath, use
  `EmbeddedScene` created through `EmbeddedSceneHost` (resolved from `SceneSession.container` or
  `runtime.embeddedScenes`, Awake Core `0.90+`) rather than hand-managing a raw `World()`,
  copy-pasting `LinkedHashMap<SpawnedNode, ScenePrewarm>` settlement loops, manually stepping a
  dozen presentation systems, or smuggling runtime/prewarm references in an ECS component:
  - Configure `componentBindings(...)`, optional `camera(SceneCamera(...))`, and phased `systems {
    standard3dPresentation(); ... }` via `EmbeddedSceneSpec`.
  - Spawn nodes with `stage.spawn(node, onAttached = { spawned, entities -> ... })` so async
    prewarm, deferred renderer attachment, `isLoading` / `pendingCount`, dead-node pruning, view
    invalidation, reverse-order despawn, and `AutoCloseable` system disposal are managed centrally
    by `stage.advance(delta)` and `stage.close()`.
  - Use `EmbeddedScene.headless(...)` in pure JVM unit tests without a GPU renderer.
- Emit pure simulation/domain events (never UI commands, window IDs, toast structs, or Compose
  state) from ECS systems through `WorldEventBus` (`world.emitEvent`) backed by a bounded
  `FrameEventQueue`. Observe them outside ECS at the `SceneBridge` boundary via `drainWorldEvents`
  on `ContextualEffectDrainer` with a `FrameEventRouter`—never import Compose, `OverlayWindowStack`,
  or UI stores into an ECS `System`, and never accumulate unbounded `MutableList` queues on gameplay
  components.
- The application root installs the session. A scene is not an application host and must not
  create a second frame loop or `ComposeHost`.
- Entities remain ECS data. Compose renders application UI around a supplied session or `World`;
  entities are not composables.
- In a scene module, keep a component, its binding and the system that applies it together. The
  capability's own logic (a simulation, an algorithm, a behaviour) belongs in a module outside
  `scene/` that depends on no `scene:*` module; the scene module wraps it, as `awake:scene:audio`
  wraps `awake:core:audio`. The maintainer skill `awake-framework-boundary` has the rules.
  `SceneSchedule` chooses order; it is not a home for rendering, physics, controls, or gameplay
  implementations.

## Scene Content

- Prefer an authored `SceneDocument` for persistent scene data. Use a loader/manager to select and
  instantiate it into a `World`.
- Let each feature own and tear down the entities it creates when that feature or preview ends.
  Do not discover ownership by scanning the whole world.
- Custom audio systems planned through `SceneSystemPlan` must accept `SceneHostServices.audio`
  (`services.audio ?: AudioPlayerFactory.create()`) and must not call `dispose()` on a host-provided
  `AudioPlayer` in `close()`. That preserves shared browser audio across scene switches and routes
  in-game SFX straight into `DirectorRuntimeOverride.audioPlayer` (`OfflineAudioMixer`) during
  directed trailer capture.
- Separate fixed simulation from frame/render work. Register the renderer's normal scene systems
  once; duplicate render registration produces duplicate submissions.
- Treat `Transform` as source data. If its system derives a world matrix from position, rotation,
  scale, and hierarchy, do not rely on a manually assigned derived matrix surviving the next pass.

## Extension Data

Scene documents may reference registered extension providers for assets, environments, animation,
terrain, placement, or generation. Public scene code owns only the generic extension seam.

- Store a provider type/ID, version, and configuration as the authored source of truth.
- Treat generated placement or preview results as disposable until an explicit bake operation.
- Preserve unknown extension payloads verbatim when the provider is absent so another machine or
  private pack can restore them later.
- Do not add genre-specific world rules, water, biomes, vegetation, or procedural algorithms to
  the public scene runtime.

## Physics in a Scene

Use the `scene:physics` components; never touch a Jolt handle or native pointer from game code.

- Physics steps on a fixed timestep, separate from the render frame. Put gameplay that reacts to
  physics in the fixed update, not the frame update.
- Move characters through the character controller binding. A hand-rolled gravity or ground snap
  is game code that fights the simulation.
- Tuning (speeds, gravity, jump height) is a field on a scene component that the game or template
  authors as data, not a constant in a system.
- Destroying an entity removes its body first; do not cache body handles past entity teardown.
- For large open worlds on memory-constrained mobile targets, opt into `StaticColliderStreamSystem`
  (`:awake:project:runtime`) so distant static colliders stream in and out around the active player
  instead of staying resident simultaneously; `SceneDocument` AST data and `SceneTerrain` sample
  arrays are released automatically after instantiation (Awake 0.77+).
- Prefer `:awake:scene:physics` raycast, shape-cast, and overlap queries (low-allocation on Jolt
  from Awake 0.77+, with native multi-body ignore lists and zero per-query JVM cleaner churn) over
  hand-rolled per-frame triangle sweeps.

Changing the physics contract or the Jolt bridge itself: `awake-physics-jolt`.

## Resilience: Missing Content Is Normal

A scene that streams its content always has something not there yet: a mesh still downloading, a
sound the build left out, a feature the game hasn't built. Write systems for that case.

- **Every wait has a deadline.** A system that waits for readiness (every `MeshCollider` to get its
  `PhysicsBody`, a texture, a download) goes on with what it has after a limit, logs what was still
  missing, and takes the rest in as it arrives. An unbounded `?: return` on readiness stalls a
  feature forever when one asset never loads, and only on the slow platform that loses it.
- **Missing art or sound falls back.** Draw a placeholder or cull it, play nothing, log it once per
  id, and list it in the project's import or audit report. Never throw, and never block a frame.
- **Unbuilt means a visible refusal.** A feature the game doesn't have yet answers with a message
  the player sees, decided by the server in a networked game, never a silent no-op. Keep one registry
  of handled and refused entries, and fail CI on an entry that is in neither.
- **Prove it.** Test each feature with one dependency withheld (a mesh that never loads, a missing
  file), and drive the real input path, not a state set by the test.

## Lifecycle and Verification

`SceneAppLifecycleRuntime` is a migration compatibility bridge, not the place for new editor,
Compose, or service-container duties. New composition belongs in the app root and the future
session boundary described by the plan.

For changes, run targeted scene and ECS tests on relevant targets. Cover document load/switch,
system order, and entity teardown. A UI-bearing sample also needs a smoke test showing one app
loop and one Compose host.

## Route Elsewhere

- Component, pool, family-query, and hot-path rules: `awake-ecs-authoring`.
- App root, Platform, Bootstrap, and Compose host ownership: `awake-app-composition`.
- Render pipeline or backend resources: the render-pipeline and backend skills.
- Game/private-pack versus public framework scope: `awake-framework-boundary`.
- Canvas prefabs bound at runtime (HUD widgets, windows): `awake-canvas-binding`.
