# Awake Game Agent Skills

Agent skills for building games, tools and editor plugins on Awake: ECS and scenes, app
composition, Compose UI, assets, terrain, rendering diagnostics and editor plugins. Changing Awake
Core itself? Use [awake-agent-skills](https://github.com/awakekt/awake-agent-skills).

## Awake repositories

| Repository | Visibility | Holds |
|---|---|---|
| [awakekt/awake](https://github.com/awakekt/awake) | Public, Apache-2.0 | Awake Core: the engine runtime and the editor plugin contract |
| [awakekt/awake-template](https://github.com/awakekt/awake-template) | Public | The starting project for a new game |
| [awakekt/awake-plugin-template](https://github.com/awakekt/awake-plugin-template) | Public | The starting project for an editor plugin, built only on Core's plugin contract |
| [awakekt/awake-project-template](https://github.com/awakekt/awake-project-template) | Public | The app that plays an Awake Studio project; Studio's app export is built on it |
| awakekt/awake-studio | Private, AGPL-3.0 or commercial | Awake Studio: the editor app, its editor library and commercial plugins |
| [awakekt/awake-agent-skills](https://github.com/awakekt/awake-agent-skills) | Public, Apache-2.0 | Skills for maintaining Awake Core, maintainer personas, and the skill installer |
| [awakekt/awake-game-agent-skills](https://github.com/awakekt/awake-game-agent-skills) | Public, Apache-2.0 | Skills for building games, tools and editor plugins on Awake |
| awakekt/awake-studio-agent-skills | Private | Studio tier placement and creative-production personas |

Each project pins the bundles it needs in `.agents/skills.lock.toml`:

| Project | Bundles |
|---|---|
| awake | agent skills, game skills |
| awake-studio | agent skills, game skills, studio skills |

The starter templates (awake-template, awake-project-template and awake-plugin-template) ship no
agent setup: their files land in every project made from them. A game, tool or plugin project
that wants the game skills pins awake-game-agent-skills itself.

## Skills

| Skill | Use it for |
|---|---|
| `awake-app-composition` | Compose an Awake application from engine:platform, engine:bootstrap, an optional Compose UI host, and SceneSession |
| `awake-audio-verification` | Verify game audio assets (`earshot` CLAP/Whisper/LUFS/loop-seam checks) and deterministic ECS audio cue/phase synchronization (`SoundCue`, `OnStart`/`OnHold`/`OnRelease`, timeline markers) |
| `awake-camera-director` | Direct cinematic cameras, lighting, beat-synced audio/music, slow-motion speed ramps, scripted staging, and deterministic `InputTake` replay to preview storyboards and capture headless gameplay trailers |
| `awake-canvas-binding` | Choose canvas or Compose for in-game UI, then build canvas prefabs and bind them at runtime through typed `CanvasParts` handles, without magic string ids |
| `awake-character-animation` | Rig, skin, animate, retarget, and debug 3D characters: choose LBS vs DQS (`SkinnedPose.skinningMode`), diagnose asymmetric weights before remeshing, wire IK solvers and pose-landmark retargeting, and auto-skin equipment |
| `awake-compose-authoring` | Author Compose-shaped UI on Awake's retained :awake:compose runtime |
| `awake-core-math` | Rules for using Awake's `core.math` types (Vec3, Mat4, Camera) and for writing per-frame ECS systems without allocating |
| `awake-ecs-authoring` | Rules for authoring Awake ECS components, systems, `EcsTag` state markers, `AnimationCue`/`SoundCue` pipelines, and scenes |
| `awake-ecs-scene-runtime` | Consume Awake ECS scenes from a game or sample: scene documents, entity content, scene sessions, scheduling, and lifecycle-safe activation |
| `awake-editor-plugin-authoring` | Write an editor plugin for Awake Studio or any other Awake editor host against the public Apache contract com.awakekt.awake.editor:contract |
| `awake-fbx-asset-cooking` | Convert FBX source assets (including Mixamo characters and clips) into GLB and run offline GLB/glTF optimization: multi-attribute dedup, foliage overdraw pruning, Policy-A atlas/skinned merging, and `MSFT_lod` proofing |
| `awake-game-hud-design` | Design and simplify gameplay HUDs, prioritize contextual actions and verify interactive controls across game states and viewport sizes |
| `awake-game-performance` | Performance engineering for Awake games across Desktop, Web (WasmJs), and 4 GB mobile targets: zero-allocation ECS, `StaticTransform`/`FamilySpec` filtering, sparse-set picking, clutter/remote culling, budgeted streaming, deterministic allocation gates, and honest GPU benchmarking |
| `awake-gif-evidence` | Turn a headless test run into an animated GIF that proves a change in motion, with a before clip for a fix, under 1 MB each |
| `awake-motion-net-verification` | Verify multiplayer movement, client prediction, server reconciliation (`Correction.Blend`/`Shift`/`Snap`), `>60 Hz` (`90`/`120`/`240 Hz`) 0-fixed-step interpolation smoothness, and client–server speed parity |
| `awake-net-authoring` | Author multiplayer game protocols, binary packets (`PacketFormat`, `PacketOpcodeRegistry`), Protobuf/JSON channels, and authoritative Ktor game servers (`GameServerHost`, `GameFeature`) |
| `awake-render-debug-views` | Look inside an Awake 3D frame instead of guessing |
| `awake-reusable-systems` | Design reusable, game-agnostic gameplay, world, and multiplayer libraries on Awake with neutral mechanisms, layered DAG boundaries, pairwise glue modules, and UI-free deterministic state |
| `awake-shadcn-recipe-consuming` | Consume Awake's in-repository shadcn design system from a sample, game, or application |
| `awake-state-management` | Manage Awake application, editor, sample, and in-game HUD state with a thin Store/Contract, MVI, or UDF shape |
| `awake-terrain-authoring` | Author Awake heightmaps, dynamic terrain edits, geometry clipmaps, texture splatting, and terrain collision composition |
| `awake-ui-design-audit` | Audit or remediate an Awake Compose screen, screenshot, or web reference for hierarchy, content density, design-system consistency, theme handling, responsive behavior, accessibility, and visual quality |
| `awake-ui-layout-guidance` | Design and review retained Compose layouts in Awake when deciding between fixed and adaptive sizing, parent spacing, Spacer, arrangement, and alignment |
| `awake-vfx-authoring` | Author hand-painted 3D skill, fire, aura, and spell VFX with black-background RGBA textures, 1×N particle flipbook strips, full `SceneParticleEmitter` controls, calibrated additive prefabs, and headless Vulkan parity verification |
| `awake-web-to-compose` | Port a website or raw HTML/CSS into Awake Compose |

## Install in Claude Code

Claude Code does not read `.agents/skills`. This repository is also a Claude Code plugin marketplace,
so Claude Code loads its skills directly:

    claude plugin marketplace add awakekt/awake-game-agent-skills
    claude plugin install awake-game-agent-skills@awake-game-agent-skills

Skills are namespaced by the plugin, for example `awake-game-agent-skills:<skill>`. Update with
`claude plugin update awake-game-agent-skills@awake-game-agent-skills`.

## Install in a game project

Add this bundle to the project's `.agents/skills.lock.toml`, then run the installer from
[awake-agent-skills](https://github.com/awakekt/awake-agent-skills#install-in-a-project). Pin a
release tag; the installer verifies its commit and archive digest.

```toml
version = 1

[[source]]
id = "awake-game"
kind = "maintained-core"
source = "https://github.com/awakekt/awake-game-agent-skills.git"
tag = "v0.1.0"
commit = "<commit the tag points to>"
archive_sha256 = "<sha256 of git archive --format=tar <commit>>"
license = "Apache-2.0"
skill_root = "skills"
skills_target = ".agents/skills"
skills = ["awake-ecs-authoring", "..."]
```

`bump_lock.py` from awake-agent-skills fills in `commit`, `archive_sha256` and the skill list when
it moves the pin to a newer release.

## Write a skill

Follow the [Awake skill standard](https://github.com/awakekt/awake-agent-skills/blob/main/docs/skill-authoring.md).

## Validate

    python3 scripts/verify_bundle.py
