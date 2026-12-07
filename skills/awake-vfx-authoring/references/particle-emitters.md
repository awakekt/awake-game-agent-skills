# Reference: Awake `SceneParticleEmitter` Recipes & Volumetric Fire Stacking

Awake's `SceneParticleEmitter` (`:awake:scene:particles`) natively supports horizontal flipbooks
(`frameCount`, `frameRate`), lifetime color transitions (`color` -> `endColor`), per-particle
rotation (`SceneParticleSpin`), instant impact bursts (`burstCount`, `SceneParticleBurstCycle`),
alpha fade curves (`SceneParticleAlphaCurve`), turbulence, cones (`coneHalfAngleDegrees`), and
world vs. local simulation space (`ParticleSpace.World`, `ParticleSpace.Local`).

## 1. Four Core Particle Archetypes

### A. 8-Frame Animated Flame Tongue (`additive = true`)
Use an `8×1` horizontal flame strip (`1024×128`), play all 8 frames once per particle lifetime
(`frameRate = 8f / lifetime`), cool from hot near-white to saturated hue, wobble gently upright
(`randomStartAngle = false`), and keep `stretchWithVelocity = false`.

```kotlin
SceneParticleEmitter(
    texture = "assets/vfx/fire_wisp_strip.png",
    maxParticles = 44,
    spawnRate = 64f,
    lifetime = 0.62f,
    startAlpha = 0.60f,
    scale = 0.58f,
    endScale = 0.22f,
    velocity = SceneVec3(0f, 1.35f, 0f),
    velocityJitter = 0.34f,
    spawnRadius = 0.65f,
    radialSpeed = 0.18f,
    color = SceneColor(1.00f, 0.90f, 1.00f, 1f),
    endColor = SceneColor(0.54f, 0.14f, 0.96f, 1f),
    frameCount = 8,
    frameRate = 8f / 0.62f,
    additive = true,
    facing = ParticleFacing.Camera,
    acceleration = SceneVec3(0f, 0.26f, 0f),
    alphaCurve = SceneParticleAlphaCurve(fadeInEnd = 0.12f, fadeOutStart = 0.58f),
    turbulence = 0.80f,
    turbulenceFrequency = 3.0f,
    stretchWithVelocity = false,
    spin = SceneParticleSpin(minDegreesPerSecond = -18f, maxDegreesPerSecond = 18f, randomStartAngle = false),
    space = ParticleSpace.World,
)
```

### B. Expanding Billowing Miasma / Smoke (`additive = false`)
Use a `4×1` painterly cloud strip (`512×128`), low `startAlpha` (`0.28–0.36`), **`endScale > scale`**
so each puff grows as it thins out, and random start angle + gentle swirl.

```kotlin
SceneParticleEmitter(
    texture = "assets/vfx/smoke_puff_strip.png",
    maxParticles = 24,
    spawnRate = 32f,
    lifetime = 0.76f,
    startAlpha = 0.32f,
    scale = 0.38f,
    endScale = 0.74f,
    velocity = SceneVec3(0f, 0.72f, 0f),
    velocityJitter = 0.32f,
    spawnRadius = 0.42f,
    radialSpeed = 0.12f,
    color = SceneColor(0.10f, 0.03f, 0.22f, 1f),
    endColor = SceneColor(0.22f, 0.06f, 0.38f, 1f),
    frameCount = 4,
    frameRate = 4f / 0.76f,
    additive = false,
    facing = ParticleFacing.Camera,
    acceleration = SceneVec3(0f, 0.14f, 0f),
    alphaCurve = SceneParticleAlphaCurve(fadeInEnd = 0.18f, fadeOutStart = 0.50f),
    turbulence = 0.74f,
    turbulenceFrequency = 2.2f,
    stretchWithVelocity = false,
    spin = SceneParticleSpin(minDegreesPerSecond = -54f, maxDegreesPerSecond = 54f, randomStartAngle = true),
    space = ParticleSpace.World,
)
```

### C. Volumetric Heat-Glow Bed (`additive = true`, Optional Under-Layer for Big Casts)
Reuse the same 4-frame smoke strip with `additive = true`, low `startAlpha = 0.22–0.26`, large
expanding scale (`0.58 -> 0.96`), and vibrant `color -> endColor` to bridge separate flame tongues
into one cohesive glowing blaze.

### D. Crisp Star-Glint Ember / Impact Burst (`additive = true`)
Use a tight-cropped `128×128` 4-point star-glint sprite, `burstCount` for instant impact flashes,
rapid spin with `randomStartAngle = true`, and hot white-tinted `color` cooling into the spell's
accent color.

```json
{
  "component": "particle_emitter",
  "texture": "assets/vfx/spark_ember.png",
  "maxParticles": 32,
  "spawnRate": 48.0,
  "burstCount": 18,
  "lifetime": 0.52,
  "startAlpha": 0.72,
  "scale": 0.28,
  "endScale": 0.03,
  "velocity": { "x": 0.0, "y": 1.35, "z": 0.0 },
  "velocityJitter": 0.56,
  "spawnRadius": 0.62,
  "radialSpeed": 0.85,
  "color": { "r": 1.0, "g": 0.96, "b": 0.82 },
  "endColor": { "r": 1.0, "g": 0.56, "b": 0.12 },
  "frameCount": 1,
  "frameRate": 8.0,
  "additive": true,
  "facing": "Camera",
  "acceleration": { "x": 0.0, "y": 0.18, "z": 0.0 },
  "alphaCurve": { "fadeInEnd": 0.10, "fadeOutStart": 0.62 },
  "turbulence": 0.52,
  "turbulenceFrequency": 2.8,
  "stretchWithVelocity": false,
  "spin": { "minDegreesPerSecond": -120.0, "maxDegreesPerSecond": 120.0, "randomStartAngle": true },
  "space": "Local"
}
```

## 2. Diagnostic Checklist: Fixing "Kid's Drawing" Particle Symptoms

| Visual Defect in Render | Root Cause | Exact Fix |
|---|---|---|
| Dark polka-dots or ink spots stuck on body | High-alpha (`0.75–0.92`) `additive = false` teardrop sprites | Swap to 4-frame smoke strip at `startAlpha = 0.28–0.36`, `endScale > scale`, random spin; draw flames on an `additive = true` layer |
| Vertical crayon needles or spiky streaks | `stretchWithVelocity = true` on a blurry `64×64` dot | Set `stretchWithVelocity = false`; use an 8-frame painted flame strip or tight-cropped star-glint sprite |
| Stiff copy-pasted stickers drifting upward | `frameCount = 1`, `spin = null`, flat single `color` | Use `frameCount = 4..8` (`frameRate = frameCount / lifetime`), `endColor` cooling, and `SceneParticleSpin` |
| Tiny sparse floating flame icons | `50%+` empty black border in sprite cells + small `scale` / low `spawnRate` | Tight-crop artwork to `84–88%` cell fill, bump flame `scale` + `spawnRate` so tongues overlap, and add a `0.24`-alpha additive glow bed |
| Sparks shrink to invisible 2 px specks | Small core inside large black margin at `scale <= 0.18` | Tight-crop star-glint sprite to `88%` fill and use `scale = 0.26–0.32`, `startAlpha = 0.68–0.74` |
| Neighboring flipbook frames flash at quad edges | Hard content touching cell boundaries under bilinear filtering | Apply a `7%` smooth border mask around every cell in the `1×N` strip |
