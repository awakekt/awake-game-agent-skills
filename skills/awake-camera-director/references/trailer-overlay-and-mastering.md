# Trailer Overlays, Headless Multi-Act Capture & Audio Mastering

Complete workflow for producing reveal trailers (character classes, ability showcases, boss
updates, and feature launches) with `:awake:director` + `:awake:scene:director`, including when the
standalone `awake` CLI is not installed on `PATH`.

## 1. Headless Gradle Multi-Act Capture (CLI Fallback)

When `awake` CLI / MCP tools are unavailable in a project checkout, drive the exact same
`:awake:director`, `FramingAnalyzer`, and `OfflineAudioMixer` APIs from a gated JUnit test in the
desktop app module (enabled only when an output env var is set so normal CI incurs zero GPU cost):

1. Add `testImplementation(libs.awake.director)` and `testImplementation(libs.awake.scene.director)`.
2. Construct one shared `OfflineAudioMixer` and wrap it in a warmup-gated delegate so:
   - Warmup ticks (`frame < warmUpFrames`) drop all `playSound` / `playSound3D` calls.
   - Regional ambient/town BGM (`playMusicStream` and non-trailer `playMusic` clips) is suppressed
     and game audio settings cannot overwrite `musicVolume`.
   - `stopMusic()` and `dispose()` are no-ops across individual acts so the trailer soundtrack
     flows seamlessly across scene cuts until final `encodeWav()`.
3. For each act, pass `DirectorRuntimeOverride(script, audioPlayer = gate, aspectRatioProvider = ...)`
   to `runProject(...)` and step `VulkanEngine.playHeadless(width, height, frames = warmUp + record, step = 1f / fps)`.
4. On every recorded frame (`frame > warmUp`), advance the shared `OfflineAudioMixer` in lockstep:
   `mixer.advance(step, sfxPitchScale = dirSys?.activePlayer?.currentAudioPitchScale ?: 1f)`.
5. At each shot's midpoint, call `FramingAnalyzer.analyze(...)` and stamp Rule-of-Thirds guides +
   warning badges onto an annotated storyboard contact sheet (`storyboard.png`) plus `metrics.json`.
6. After the final 3D act, advance `mixer.advance(step)` through any trailing title/progression-tree
   outro frames while ramping `mixer.musicVolume` smoothly down to `0f`, then write `mixer.encodeWav()`.

```kotlin
internal class WarmupAudioGate(
    private val backend: OfflineAudioMixer,
    private val allowedMusicId: String? = null,
) : AudioPlayer by backend {
    var recording: Boolean = false

    override var musicVolume: Float
        get() = backend.musicVolume
        set(_) {
            // Keep trailer music fade envelope under director/harness control.
        }

    override fun playSound(clip: AudioClip, volume: Float, pan: Float, loop: Boolean): SoundHandle? =
        if (recording) backend.playSound(clip, volume, pan, loop) else null

    override fun playSound3D(
        clip: AudioClip,
        emitterPos: Vec3f,
        listenerPos: Vec3f,
        listenerRight: Vec3f,
        maxDistance: Float,
        loop: Boolean,
    ): SoundHandle? = if (recording) {
        super<AudioPlayer>.playSound3D(clip, emitterPos, listenerPos, listenerRight, maxDistance, loop)
    } else {
        null
    }

    override fun playMusic(clip: AudioClip, volume: Float, loop: Boolean) {
        if (allowedMusicId == null || clip.id == allowedMusicId) backend.playMusic(clip, volume, loop)
    }

    override fun playMusicStream(source: MusicStreamSource, volume: Float, loop: Boolean): Boolean = false

    override fun stopMusic() = Unit

    override fun dispose() = Unit
}
```

## 2. Five-Act Class & Ability Reveal Pacing Blueprint

| Act | Duration (120 BPM) | Camera & Optics | Lighting, Action & Overlays |
|---|---|---|---|
| **Act 1 — Cold Open** | `8–10` beats (`4–5s`) | `Crane` (`32–35mm`, `Full`/`Wide`) | `DayCycleSweep` twilight shift + `HeroRimLight` + opening title lockup (`titleCards`) |
| **Act 2 — Base Archetype** | `16–20` beats (`8–10s`) | `Orbit` (`38–44mm`, `Full`) + `SmoothBlend` | Real base-tier casts + top-left `subjectBadges` + bottom-left `abilityCallouts` + `TimeScaleRamp` on signature buff/burst |
| **Act 3 — Branch 1 Showcase** | `20–24` beats (`10–12s`) | `Orbit` → wide tactical `Orbit` (`30mm`) → `DollyZoom` (`30→64mm`) | Signature mobility/clone mechanic in `0.35–0.40x` slow-mo + `LightFlash` + `CameraTrauma` on ultimate |
| **Act 4 — Branch 2 Boss Arena** | `20–24` beats (`10–12s`) | Multi-subject `Orbit` (`player` + boss) → `DollyZoom` (`30→68mm`) → rising `Crane` | Real boss encounter casts + `0.30x` slow-mo ultimate + `FadeThroughBlack` out |
| **Act 5 — Progression Tree & Outro** | `12–14` beats (`6–7s`) | 2D motion-graphics outro (`outro`) | Animated branching class/skill tree with real emblems & ability icons → game crest & CTA lockup + music fade-out |

## 3. Declarative Overlay Manifest (`*.overlays.json`)

Raw 3D Vulkan captures look far cleaner when title cards, emblem reveal cards, lower-third skill
icon callouts, and progression-tree end cards are authored declaratively in JSON and composited
over the fixed-step PNG sequence with [compose_trailer.py](../scripts/compose_trailer.py):

```json
{
  "fps": 30,
  "letterbox": { "enabled": true, "barHeightPx": 34, "accent": [240, 190, 100] },
  "fonts": {
    "display": "assets/fonts/display.ttf",
    "bold": "assets/fonts/ui-bold.ttf",
    "regular": "assets/fonts/ui-regular.ttf"
  },
  "titleCards": [
    {
      "start": 0.30,
      "end": 2.95,
      "crest": "assets/ui/brand/crest.png",
      "eyebrow": "EXPANSION 2  ·  NEW ARCHETYPE",
      "title": "THE RIFT CONJURER",
      "subtitle": "CONJURER   ·   ILLUSIONIST   ·   WARDEN",
      "accent": [245, 194, 88]
    }
  ],
  "captions": [
    { "start": 3.10, "end": 4.80, "text": "Master shadow duplicates or dimensional bastions" }
  ],
  "subjectBadges": [
    {
      "start": 5.15,
      "end": 14.80,
      "tier": "1ST TIER · LV. 15",
      "title": "CONJURER",
      "subtitle": "Arcane Summoner · Tome & Orb",
      "accent": [186, 128, 255],
      "emblem": "assets/ui/classes/conjurer.png"
    }
  ],
  "abilityCallouts": [
    {
      "start": 5.30,
      "end": 7.55,
      "name": "SUMMON CONSTRUCT",
      "tag": "Autonomous Arcane Ally",
      "accent": [186, 128, 255],
      "icon": "assets/ui/skills/summon_construct.png"
    },
    {
      "start": 12.10,
      "end": 14.65,
      "name": "SOUL OVERDRIVE",
      "tag": "SIGNATURE ULTIMATE · Empowered Aura",
      "accent": [245, 194, 88],
      "icon": "assets/ui/skills/soul_overdrive.png",
      "emphasis": true
    }
  ],
  "outro": {
    "durationSeconds": 7.0,
    "treeDurationSeconds": 4.3,
    "eyebrow": "EXPANSION 2  ·  CLASS LINEAGE",
    "headline": "CHOOSE YOUR PATH",
    "accent": [240, 190, 100],
    "root": {
      "tier": "STARTER  ›  1ST TIER",
      "title": "CONJURER",
      "subtitle": "Arcane Summoner · Tome & Orb",
      "accent": [186, 128, 255],
      "emblem": "assets/ui/classes/conjurer.png"
    },
    "branches": [
      {
        "tier": "2ND TIER  ›  3RD EVOLUTION",
        "title": "ILLUSIONIST",
        "evolution": "›  PHANTOM WEAVER",
        "summary": "Weapon: Floating Tome  ·  Role: Shadow Burst DPS",
        "highlights": "Dual Mirrored Clones · Instant Swap · Eclipse Finisher",
        "accent": [236, 108, 214],
        "emblem": "assets/ui/classes/illusionist.png",
        "abilities": [
          { "icon": "assets/ui/skills/clone.png", "label": "Mirror Clone" },
          { "icon": "assets/ui/skills/swap.png", "label": "Shadow Swap" }
        ]
      },
      {
        "tier": "2ND TIER  ›  3RD EVOLUTION",
        "title": "WARDEN",
        "evolution": "›  ASTRAL SENTINEL",
        "summary": "Weapon: Floating Orb  ·  Role: Dimensional Vanguard",
        "highlights": "Rift Portal · Gravity Pull · Singularity Dome",
        "accent": [245, 194, 88],
        "emblem": "assets/ui/classes/warden.png",
        "abilities": [
          { "icon": "assets/ui/skills/rift.png", "label": "Rift Gate" },
          { "icon": "assets/ui/skills/dome.png", "label": "Astral Dome" }
        ]
      }
    ],
    "endLockup": {
      "crest": "assets/ui/brand/crest.png",
      "title": "MY GAME",
      "eyebrow": "EXPANSION 2  ·  THE RIFT CONJURER",
      "subtitle": "CONJURER   ·   ILLUSIONIST   ·   WARDEN",
      "cta": "COMING SOON   ·   PLAY NOW",
      "accent": [245, 194, 88]
    }
  }
}
```

### Validate First, Then Composite and Master

```bash
# 1. Validate manifest syntax and every emblem/icon/font path on CPU
python3 scripts/compose_trailer.py --manifest trailer.overlays.json --assets-root . --validate-only

# 2. Composite overlays + outro, normalize audio to -14 LUFS / -1.5 dBTP, encode H.264 MP4,
#    and generate both a 12-frame key-frame QA sheet and a compact highlight preview GIF
python3 scripts/compose_trailer.py \
  --manifest trailer.overlays.json \
  --frames out/frames \
  --audio out/trailer.wav \
  --assets-root . \
  --out out/trailer.mp4 \
  --qa-sheet out/trailer-keyframe-qa.png \
  --preview-gif out/trailer-preview.gif
```

## 4. Final Audio & Visual Verification Gate

Before delivering any trailer video:

1. **Inspect the annotated Director storyboard (`storyboard.png`) and `metrics.json`** — resolve
   occlusion, clipping, dark luminance, or ground-clearance warnings before compositing overlays.
2. **Inspect the 12-frame composited QA sheet (`trailer-keyframe-qa.png`)** — confirm emblems,
   skill callout toasts, letterbox bars, and progression-tree text have crisp contrast and zero
   overlap with the hero silhouette or ultimate VFX.
3. **Verify final MP4 loudness & true peak with `ffmpeg` `ebur128`:**

```bash
ffmpeg -i out/trailer.mp4 -af ebur128=peak=true -f null -
```

Target `-14.0 LUFS` (±1.0 LU) integrated loudness and true peak `<= -1.0 dBFS` (zero digital
clipping) with exact video/audio duration parity (`ffprobe`).
