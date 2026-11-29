---
name: awake-motion-net-verification
description: >
  Verify multiplayer movement, client-side prediction, server reconciliation
  (Correction.Blend, Correction.Shift, Correction.Snap), and high-refresh-rate (>60 Hz: 90/120/240 Hz)
  sub-step interpolation smoothness without relying on 60 Hz-only tests. Read before claiming a
  movement, controller teleport, speed-scaling, or mobile running stutter/lag fix works.
license: Apache-2.0
metadata:
  author: awake
  last-updated: '2026-11-29'
  keywords: Awake motion, high refresh rate, 90 Hz, 120 Hz, 240 Hz, Correction.Blend, Correction.Shift, Correction.Snap, CharacterController.teleport, SteppedPose, MovementControl, client prediction, reconciliation, stutter, sub-step interpolation, speed parity
---

# Awake: Motion & Net Prediction Verification

A multiplayer movement or reconciliation change is not verified because it passes at 60 Hz.
Standard 60 Hz tests (`1f / 60f` per frame) run one fixed physics step on every rendered frame, so
they **never execute a 0-fixed-step frame** and are blind to bugs that affect 90, 120, and 240 Hz
displays (especially modern mobile phones requesting their fastest refresh rate).

Verify networked movement across three layers:

1. **Deterministic High-Refresh (`>60 Hz`) Sub-Step & Reconciliation Tests** — prove that 0-fixed-step
   frames advance smoothly under live `Correction.Blend`, `Correction.Shift`, and hitch catch-up.
2. **Client–Server Movement-Speed Parity & Stamp Tests** — prove that client prediction and server
   simulation agree on speed across every modifier so reconciliation does not fire continuously.
3. **Headless Before/After Motion Proof GIF** — prove the stutter reproduces before the fix and
   vanishes after it on the real renderer (see [awake-gif-evidence](../awake-gif-evidence/SKILL.md)).

Pairs with [awake-net-authoring](../awake-net-authoring/SKILL.md),
[awake-ecs-authoring](../awake-ecs-authoring/SKILL.md), and
[awake-core-math](../awake-core-math/SKILL.md).

---

## Why 60 Hz Tests Miss Mobile Running Stutter

When client prediction blends a small drift (`Correction.Blend`), shifts the controller
(`Correction.Shift`), or catches up dropped steps, it calls `CharacterController.teleport` to move
the kinematic body to the reconciled fixed-step pose. Inside `:awake:scene:character`,
`CharacterController.teleport` calls `SteppedPose.jumpTo`, collapsing `previous == current == target`.

- **At 60 Hz (1 frame per fixed step):** the next frame runs a new physics step before rendering,
  re-populating `SteppedPose` so the collapse is invisible.
- **At 90 / 120 / 240 Hz (1.5–4 frames per fixed step):** 33%–75% of rendered frames run **0 fixed
  steps**. If the client restores a *static* pre-teleport sub-step offset on those 0-step frames
  instead of advancing it proportionally by `delta / stepSeconds`, both character and follow camera
  freeze dead still (`0.00 m`) on every 0-step frame and lurch `2x` on the next fixed step.
- **Why flying or non-controller modes often feel smooth:** free-motion modes that write `Transform`
  directly bypass `CharacterController.teleport` and never collapse `SteppedPose`.

---

## Layer 1: Deterministic High-Refresh (`>60 Hz`) Verification

Whenever you touch client movement, `CharacterController.teleport`, `CharacterControllerSystem`,
`InputCadence`, `PredictionHistory`, or reconciliation (`:awake:net:prediction`), add or run tests
at both **120 Hz** (2 frames per 60 Hz step) and **240 Hz** (4 frames per 60 Hz step).

### 1. Unit-test sub-step advancement across all edge cases

Hold post-teleport sub-step state in primitive floats / preallocated `Vec3f` fields (zero per-frame
allocations, per [awake-core-math](../awake-core-math/SKILL.md)) and verify:

| Case | Required Assertion |
|---|---|
| **120 Hz single 0-step frame** | Advancing by `delta = 1f / 120f` moves rendered position halfway toward the fixed step (`0.05 m` out of `0.10 m`), never `0.00 m`. |
| **240 Hz consecutive 0-step frames** | Three consecutive 0-step frames advance monotonically (`0.25 -> 0.50 -> 0.75` of the step) with identical increments. |
| **Repeated blends across 0-step frames** | Recording a fresh offset after a mid-step `Correction.Blend` shift preserves remaining progress instead of resetting backward. |
| **Slopes and vertical motion** | Vertical (`y`) interpolation advances proportionally with planar (`x`/`z`) progress on ramps and stairs. |
| **Overshoot clamp** | When `delta / stepSeconds` exceeds the remaining fraction, rendered position clamps cleanly to the fixed step and clears active state. |
| **Stationary step (`step == 0`)** | Zero step length never divides by zero or produces non-finite coordinates. |

### 2. End-to-end 120 Hz client–server test assertions

Drive your real client and authoritative server loop at `2` rendered frames per 60 Hz step (120 Hz)
while moving continuously, and assert **all three** invariants on the rendered local-player samples:

```kotlin
// 1. Prove the test actually exercised reconciliation (never pass vacuously on 1e-7 float noise).
val blends = corrections.filterIsInstance<Correction.Blend>()
assertTrue(
    blends.any { hypot(it.dx, it.dz) > 0.1f },
    "test must trigger non-trivial Correction.Blend (got $corrections)",
)

// 2. Measure per-frame rendered displacement across 120 Hz frames (including 0-fixed-step frames).
val deltas = samples.zipWithNext { a, b -> hypot(b.x - a.x, b.z - a.z) }
val frozenFrames = deltas.count { it < 1e-4f }
val avgDelta = deltas.average().toFloat()
val maxDelta = deltas.max()

assertEquals(0, frozenFrames, "120 Hz blend must not freeze 0-step frames (deltas=$deltas)")
assertTrue(
    maxDelta <= avgDelta * 1.8f,
    "120 Hz blend must not alternate freeze and 2x jump (avg=$avgDelta, max=$maxDelta)",
)
```

> **Avoid vacuous drift triggers:** Do not assume a one-off local `Transform` edit creates real
> reconciliation drift if `PredictionHistory` records post-step poses or snaps immediately. Trigger
> drift organically below `ReconcileConfig.correctMetres` — for example, temporarily differing client
> `MovementControl.moveSpeed` from the server for 10–15 steps (0.3–0.6 m drift) before restoring
> parity, then measuring the next 40+ steps of live `Correction.Blend`.

---

## Layer 2: Client–Server Movement-Speed Parity & Stamp Completeness

Continuous `Correction.Blend` while running on flat ground is frequently caused by client and server
computing different movement speeds (e.g., a buff, pet bonus, or mount applied on one side but missed
on the other). Keep both sides locked together:

1. **One shared speed aggregator:** Compute effective speed percentages in one shared common module
   used by both server movement and client `MovementControl.moveSpeed` scaling (see
   [awake-ecs-authoring](../awake-ecs-authoring/SKILL.md)).
2. **One shared cache-invalidation stamp:** If the client caches derived speed to stay allocation-free,
   include **every** input revision in one stamp value:
   - active buff revisions (consumables, skills, debuffs),
   - equipment / mount version (even for statless mounts that alter turn or base speed),
   - pet or companion bonus revisions,
   - base stats / job / hold / knockback overrides.
3. **No divergent fallback branches:** When an optional lookup table (such as an item table in a
   minimal test or partial-load state) is null, keep tracking all non-item revisions (buffs, pets,
   equipment version) through the same stamp rather than branching into a partial check.
4. **Required parity tests:** Verify add, refresh, expire, hold/stun restore, knockback coexistence,
   statless mount equip/unequip, and null-table pet/buff updates all update `MovementControl.moveSpeed`
   on the same frame without leaking stale overrides.

---

## Layer 3: Headless Vulkan Before/After Motion Proof

Numbers prove the invariant; a slow-motion side-by-side GIF lets a reviewer see the stutter vanish.
For any movement smoothness, camera jitter, or reconciliation bug fix:

1. Add an env-gated headless Vulkan capture test stepped at the affected display rate (`1f / 120f`
   for 120 Hz mobile stutter, never `1f / 60f`).
2. Emit `frames.csv` (`idx,frame,x,y,z,delta_m,frozen`) alongside `frame-000.png`..`frame-NNN.png`.
3. Capture **BEFORE** (with the fix reverted) and **AFTER** (with the fix applied) using the exact
   same scene, seed, input schedule, and step. Confirm BEFORE reproduces real `frozen > 0` frames
   and AFTER reports `frozen == 0`.
4. Follow [awake-gif-evidence](../awake-gif-evidence/SKILL.md) to inspect a rendered frame for
   correct character orientation and camera framing, then encode and attach the comparison.

---

## Verification Checklist Before Claiming Done

- [ ] Sub-step interpolation unit tests cover 120 Hz, 240 Hz, repeated blends, slopes, overshoot clamp, and stationary zero-step.
- [ ] Live 120 Hz client–server test asserts non-trivial `Correction.Blend` (`> 0.1 m`), `frozenFrames == 0`, and `maxDelta <= avgDelta * 1.8f`.
- [ ] Client–server speed parity tests cover buffs, pets, statless mounts, holds/knockback, and null optional tables through one stamp.
- [ ] Zero per-frame allocations added on hot movement/reconciliation paths.
- [ ] Headless Vulkan Before/After GIF proves `frozen > 0` before and `frozen == 0` after on identical inputs.
