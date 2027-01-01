---
name: awake-camera-director
description: >
  Direct cinematic cameras, lighting, atmosphere, beat-synced audio/music, slow-motion speed ramps,
  scripted staging, and deterministic gameplay replay to generate storyboards and gameplay trailers
  with Awake's Director system (:awake:director, :awake:scene:director, and awake CLI/MCP tools).
  Use before writing a .director.json script, .reel.json trailer reel, in-game cutscene, storyboard
  preview, or headless trailer capture.
license: Apache-2.0
metadata:
  author: awake
  last-updated: '2027-01-01'
---

# Awake: Camera Director & Trailer Capture

Never direct a trailer by guessing raw world coordinates or exporting blind. Use Awake's closed
vibe-directing loop — stage inspection, schema validation, annotated storyboard contact sheets with
quantitative framing telemetry, deterministic fixed-step video + WAV capture, and declarative
overlay mastering.

Full JSON/DSL blueprints and framing-warning fixes live in
[script-and-lighting-recipes.md](references/script-and-lighting-recipes.md); headless multi-act
Gradle capture, declarative title/callout overlays, and loudness mastering live in
[trailer-overlay-and-mastering.md](references/trailer-overlay-and-mastering.md).

## 1. Follow the Closed Directing Loop

1. **Inspect the stage on CPU first.** Run `awake stage <scene> --json` (or MCP `inspect_stage`) to
   discover composed world positions, forward vectors, lights, cameras, rails, stage markers, audio
   files, scripts, and recorded input takes. Never invent entity names or coordinates.
2. **Author intent, not brittle coordinates.** Write a `DirectorScript` (`*.director.json` or
   `directorScript { ... }`) or multi-scene `TrailerReel` (`*.reel.json`) using `FramingSpec`
   subjects, shot sizes, and angle presets.
3. **Validate on CPU before touching a GPU.** Run `awake director validate <file> --scene <scene>`
   (or MCP `validate_director`) to catch missing rails, cameras, subjects, audio clips, takes, or
   invalid lens ranges. When the standalone `awake` CLI is not on `PATH`, run a unit test that
   builds every `DirectorScript` and passes `DirectorRuntimeOverride` into `VulkanEngine` headless
   capture (see [trailer-overlay-and-mastering.md](references/trailer-overlay-and-mastering.md)).
4. **Preview and fix warnings on a storyboard contact sheet.** Run
   `awake storyboard <scene> --director <file> --guides --json` (or MCP `preview_storyboard` /
   `preview_shot`), or emit annotated midpoint tiles with `FramingAnalyzer` in a headless capture
   harness. Inspect both the rendered PNG (Rule-of-Thirds grid, action-safe box, projected subject
   bounds, header badges) and `ShotFramingMetrics`. Eliminate occlusion, clipping, ground clearance,
   and exposure warnings before final capture.
5. **Capture deterministically and master overlays.** Run `awake capture` (or MCP `capture_trailer`
   / headless `VulkanEngine` multi-act harness) at fixed step (`1f / fps`) with `OfflineAudioMixer`
   producing frame-locked video and 48 kHz stereo audio. Composite title cards, class/ability
   callouts, and progression-tree end cards via [compose_trailer.py](scripts/compose_trailer.py).

## 2. Frame by Intent and Optics

Describe *what* the viewer should feel using `FramingSpec` (`FramingSolver`) and `LensSpec`
(`CameraOptics`), instead of hardcoding eye/center vectors:

| Intent | `ShotSize` | `LensSpec` focal length | `AnglePreset` / Rig |
|---|---|---|---|
| Grand location reveal | `Establishing` / `Wide` | `24mm–35mm` | `High` / `Crane` / `SplineRail` |
| Hero introduction | `Full` / `Cowboy` | `35mm–50mm` | `LowHero` or `EyeLevel` + `Orbit` |
| Dialogue / emotion | `Medium` / `CloseUp` | `50mm–85mm` | `OverShoulderLeft` / `RuleOfThirdsLeft` |
| Climax tension / boss drop | `Medium` | `28mm → 85mm` | `DollyZoom` (`CameraOptics.dollyZoomDistance`) |
| High-speed chase | `Full` / `Wide` | `28mm–35mm` | `ChaseFollow` + `lookAheadSeconds` |

Rules:
- **Check low angles over wide ground.** `LowHero` and `WormsEye` use negative elevation angles; over
  large floors or docks the camera can dip below the surface. Verify `groundClearance` on the
  storyboard, enable `ShotCollisionSpec`, or supply a positive `elevationDeg`.
- **Keep rail speed constant.** Author reusable multi-point tracks as `SceneCameraRail` nodes
  (`ArcLengthSpline3f`) and reference them by `railName` in `ShotRigSpec.SplineRail`.
- **Add organic life sparingly.** Use `CameraFeelSpec` (`CameraFeelRig`) for subtle `handheldIntensity`
  (`0.08–0.20`), damped follow (`smoothTime`), and beat-triggered `ActionCueSpec.CameraTrauma`
  impulses (`0.25–0.65`) on impacts rather than constant heavy shake.

## 3. Orchestrate Lighting, Atmosphere, and Audio on the Beat

A static flat-lit camera move looks like a debug viewer. Layer `lightingTrack`, `audioTrack`, and
`music` onto a shared `BeatClock`:

- **Lock cuts and accents to music.** Set `BeatClock` (`bpm`, `beatsPerBar`, `offsetSeconds`) and
  express shot durations and cue triggers with `DurationRef` / `TimeRef` in beats so cuts, flashes,
  and speed ramps land directly on downbeats.
- **Shape silhouette and mood dynamically.** Combine:
  - `LightingCueSpec.DayCycleSweep` to move the sun and shadow angles across a shot.
  - `LightingCueSpec.HeroRimLight` to spawn a camera-relative practical rim light separating the
    hero from dark backgrounds.
  - `LightingCueSpec.LightFlash` for exponential-decay lightning or spell impacts (optionally
    boosting sun intensity).
  - `LightingCueSpec.DirectionalLight`, `LightingCueSpec.FogRamp`, and `LightingCueSpec.ColorGrade`
    for contrast, saturation, white balance, and bloom shifts. `DirectorSystem` always applies
    `ToneMappingMode.Passthrough` on `ToneMappingGradeEffect` so lit scene color is never double
    tone-mapped.
- **Mix audio deterministically — never hand-code SFX in FFmpeg.** `OfflineAudioMixer` implements
  `AudioPlayer` and mixes in-game 3D `AudioSystem` sounds, custom game audio systems,
  `AudioCueSpec.PlaySfx` cues, and `MusicTrackSpec` into one sample-locked 48 kHz stereo WAV.
  - **Custom game audio systems must consume `SceneHostServices.audio`.** In any `SceneFeature`
    `plan.frame("audio") { services -> ... }` factory, use `services.audio ?: AudioPlayerFactory.create()`
    and only call `player.dispose()` on `close()` when the system created its own player (`services.audio == null`).
    Calling `AudioPlayerFactory.create()` unconditionally bypasses `DirectorRuntimeOverride.audioPlayer`
    and causes `OfflineAudioMixer` to record silence (`0 dB`), tempting brittle post-process SFX hand-placement.
  - **Separate BGM from SFX cleanly.** Mute or suppress regional/town BGM when scoring a trailer
    with `MusicTrackSpec` / `TrailerReel.music` while keeping gameplay SFX at full level, and use
    `duckMusicGain` (or gentle sidechain ducking) so impacts cut cleanly through the music bed.
  - **Gate warmup audio and isolate music across multi-act captures.** When a capture runs warmup
    ticks before recorded frame `0` or spans multiple scenes, wrap `OfflineAudioMixer` in an
    `AudioPlayer` delegate (`AudioPlayer by backend`) that drops `playSound` / `playSound3D` until
    recording begins, ignores external `musicVolume` overwrites from game settings, suppresses
    regional `playMusicStream` BGM, and keeps `stopMusic()` / `dispose()` as no-ops until final
    `encodeWav()`. Step `OfflineAudioMixer.advance` in exact lockstep with recorded frames (including
    any trailing outro card frames while fading music to `0f`).
- **Verify and master audio loudness.** Pair with
  [awake-audio-verification](../awake-audio-verification/SKILL.md) to validate `.wav`/`.ogg`
  loudness, loop seams, and zero clipping before mixing, and master final `.mp4` audio to
  `-14 LUFS` / `<= -1.0 dBFS` true peak (`loudnorm` + `ebur128` verification).

## 4. Combine Live Gameplay Replay and Scripted Action

Trailers look authentic when real gameplay runs beneath cinematic angles:

- **Drive real gameplay paths, not VFX-only shortcuts.** Trigger authentic gameplay requests
  (skills, combat, locomotion, riding, swimming, flight) or replay an `InputTake` so character body
  animations, timeline sound markers, particle emitters, and baked game SFX stay synchronized.
  Never fake combat shots by spawning isolated particle cues without the real action pipeline.

- **Record once, re-shoot from any angle.** Capture live play with `InputRecordSystem` into an
  `InputTake` (`*.take.json`), then replay it through `InputReplaySystem` (`--take <file>` or
  `DirectorScript.inputTake`).
- **Camera-basis isolation is automatic.** `DirectorSystem` implements `UnscaledSystem` and owns a
  dedicated primary `Camera` + `AudioListener` while leaving the player's `CameraRig` on
  `ActiveCamera`. Because `CameraRelativeBasis` reads `ActiveCamera`, the player follows the exact
  recorded path no matter where the director flies, while 3D audio spatializes from the directed
  lens.
- **Use speed ramps without stalling the camera.** `ActionCueSpec.TimeScaleRamp` drives
  `SceneSchedule.timeScale` (`0f` hitstop freeze → slow-mo hold → ease back to `1f`) and scales SFX
  pitch via `OfflineAudioMixer` while `DirectorSystem` continues orbiting smoothly at full unscaled
  frame rate.
- **Stage non-player beats with `actionTrack`.** Trigger `ActionCueSpec.InputAction`,
  `ActionCueSpec.ActorMove` (targeting coordinates or `SceneStageMarker` nodes),
  `ActionCueSpec.PlayAnimation`, and `ActionCueSpec.ParticleBurst` on exact timestamps or beats.
- **Embed in-game cutscenes cleanly.** Attach `SceneCameraDirector`, `SceneVirtualCamera`,
  `SceneCameraRail`, and `SceneStageMarker` in `.scene.json`, or pass `DirectorRuntimeOverride` to
  `runProject` for external trailer scripts without editing scene files.

## 5. Export Formats and Delivery Presets

Choose the preset matching the target channel:

| `--preset` | Size | FPS | Use for |
|---|---|---|---|
| `youtube-1080p` | `1920x1080` | `60` | Full gameplay trailer / store page video |
| `youtube-720p` | `1280x720` | `60` | Fast review cut / PR video attachment |
| `shorts-1080p` | `1080x1920` | `60` | Vertical shorts / mobile portrait promos |
| `cinemascope-1080p` | `1920x804` | `24` | Widescreen 2.39:1 teaser / announcement |
| `gif-preview` | `640x360` | `24` | Compact looping preview GIF |

- Pass `--hud hide` (or `hudVisible = false` per shot) for a clean trailer feed, or `hudVisible = true`
  on dedicated gameplay-UI beats.
- Output format is inferred from `--output` (`.mp4`, `.webm`, `.gif`, or a directory for
  `png-sequence` + `audio.wav`). Use `--keep-frames` only when inspecting individual frames.
- **Layer declarative motion-graphics overlays cleanly.** `:awake:director` captures raw 3D Vulkan
  frames and optional in-game HUD (`hudVisible`); keep trailer title cards, class/hero emblem badges,
  synced lower-third ability icon callouts, cinematic letterbox bars, and animated progression-tree
  end cards in a declarative `*.overlays.json` manifest composited with
  [compose_trailer.py](scripts/compose_trailer.py) (validate paths first with `--validate-only`, then
  export MP4 + 12-frame key-frame QA sheet + compact preview GIF). See
  [trailer-overlay-and-mastering.md](references/trailer-overlay-and-mastering.md) for the schema and
  5-act class/ability reveal blueprint.
- For PR motion proof clips under 1 MB, also follow
  [awake-gif-evidence](../awake-gif-evidence/SKILL.md).

## Verification Checklist

When the claim concerns gameplay controls, pair the trailer with a capture of the interactive
HUD in the same situation. Label spectator footage and hidden controls. Follow
[awake-game-hud-design](../awake-game-hud-design/SKILL.md) for the input checks.

- [ ] Inspected the target scene with `awake stage` / `inspect_stage` (or verified scene markers/coords)
      so every referenced subject, rail, camera, marker, take, and audio path exists.
- [ ] Passed `awake director validate` / `validate_director` (or unit-tested `DirectorScript` builders
      and `compose_trailer.py --validate-only`) with 0 errors and reviewed all warnings.
- [ ] Reviewed an annotated `awake storyboard --guides` / `FramingAnalyzer` contact sheet and resolved
      unintended occlusion, clipping, dark/blown-out luminance, or ground-clearance issues (`0` warnings).
- [ ] Confirmed capture produced moving frames and non-silent synced audio (`audioPeakAmplitude > 0`
      when soundtrack/SFX are authored) routed from real in-game audio systems (`SceneHostServices.audio`)
      with warmup gating, mastered cleanly to `-14 LUFS` and true peak `<= -1.0 dBFS` (`ebur128`).
- [ ] Inspected the composited 12-frame key-frame QA sheet (and zoomed key frames on transparent,
      water, particle, HUD, and overlay beats) to confirm zero text overlap, crisp contrast, and clean
      VFX edges before sharing the final render.
