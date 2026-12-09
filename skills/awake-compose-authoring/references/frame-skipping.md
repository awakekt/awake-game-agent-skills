# Frame skipping, steady-state allocations, and measuring UI cost

## Frame skipping

A host may skip a frame whose inputs did not change (`ComposeHost.skipUnchangedComposition`, and
`skipUnchangedMeasure` on top of it). Both are off by default and whole-frame: one changed read
recomposes or re-measures the whole tree. Write UI that stays correct with them on:

- **Hold what the UI shows in snapshot state** (`mutableStateOf`, a remembered state object, or a
  `PolledState` over a value a store or system owns). A plain field or a getter polled each frame
  changes without the runtime knowing, so a skipped frame keeps showing the old value. Run the
  host's `verifySkippedCompositions` on a screen before turning skipping on for it.
- **Do not use `BoxWithConstraints` in steady-state HUDs or overlays.** `BoxWithConstraints` runs
  subcomposition during measure on every frame, so any clock read invalidates measure and even an
  idle HUD panel pays subcomposition cost. Use `LocalViewportSize.current` with `Box` when you only
  need viewport bounds, rely on parent constraints (`fillMaxWidth()`, `weight()`), or write a custom
  `Layout` / placement modifier instead. When cleaning up a legacy codebase, add a CI ratchet test
  that locks the remaining `BoxWithConstraints` count in HUD packages so new sites cannot slip in.
- **Keep moving HUD indicators and continuous animations out of composition and measure.**
  - Use placement-only `Modifier.offset { IntOffset(x, y) }` (`Density.() -> IntOffset`) for moving
    HUD indicators, dragged windows, pointer badges, and screen followers rather than `Dp` offsets
    or recomposed padding. Moving coordinates are read strictly during placement, giving **0
    recompositions and 0 remeasures** when `skipUnchangedComposition` and `skipUnchangedMeasure`
    are on.
  - Drive continuous visual animations (cooldown sweeps, cast bars, pulsing rings, minimap trails)
    from a draw-phase `DrawModifierNode` (or `Modifier.drawWithCache`) that caches `DrawPath`
    geometry across frames and rebuilds paths only when bounds or shape inputs change, reading
    `LocalFrameClock` strictly in draw while motion is active.
  - For world-anchored HUD followers, rely on `CanvasOverlay` (`:awake:ui:canvas`, Awake `0.96.0+`),
    which keeps moving and hidden followers on placement-only / draw-only modifier nodes instead of
    recomposing or remeasuring the overlay subtree every frame.
- **Pace continuous HUD feeds and quantize floats before writing snapshot state.** Because skipping
  is root-wide, a single HUD piece mutating raw unquantized floats at 60–120 Hz (minimap bounds,
  camera heading, roaming entity markers, skill/buff cooldown progress, pulse curves, fade alphas,
  visual touch-stick offsets) defeats skipping for every window and HUD piece on screen:
  - Pace continuous HUD updates (such as minimaps or roaming markers) to ~10 Hz while flushing
    **discrete changes** (open/close, zoom, title, selection, intents, teleports, layout changes)
    on the very next frame with zero lag.
  - Quantize continuous floats to visible visual steps before publishing snapshot state (`coords`,
    `heading`, cooldown/cast/speed fractions, chip trails, fade alpha, visual thumbstick position),
    keeping raw unquantized values only in simulation/input controls.
  - Hoist callback lambdas out of per-frame state objects (fresh `{ ... }` closures inside a `data
    class` fail structural equality every frame), cache derived lists by revision, skip inactive or
    off-theme animations, and guard writes with identity + structural checks before assigning
    `state.value`.
  - Lock active-gameplay skip rate with a deterministic `ComposeHost` test
    (`skipUnchangedComposition = true`, `skipUnchangedMeasure = true`) covering walking, camera
    panning, nearby moving entities, and active cooldowns — asserting most frames skip while
    discrete interactions apply on the very next frame.
- **Never pass a local function reference (`::localFn`) to a non-inlined function in shared/Wasm
  code.** Kotlin/Wasm emits local function-reference reflection metadata embedding the absolute
  source file path into the production `.wasm` binary. Pass a plain lambda `{ ... }` instead.
- **Compare with two runs a side.** Frame cost on one build can settle at two levels between runs.
  A before/after claim needs two agreeing runs of each side on the same commit.

## Production HUD settings & Awake `0.96.0+` unboxed primitives

- **Disable semantics tree construction in production in-game HUD builds (`ComposeHost.buildSemantics = false`).**
  `ComposeHost.buildSemantics` defaults to `true` so editors, UI tests (`onNodeWithTag`), and
  screen readers observe the full semantics tree. For shipping in-game HUDs with no active
  accessibility consumer, wire `ComposeHost.buildSemantics = false` from your app's UI-skip
  settings to eliminate the per-frame semantics walk and release cached semantics nodes while
  keeping it `true` in tests, editors, and accessibility mode.
- **Keep `projectWhenHidden = false` on hidden HUD panels.** On `ContextualEffectDrainer.bindProjected`,
  leave `projectWhenHidden = false` (the default) for closed windows and panels so neither
  `StateFingerprint` nor projection runs while hidden, and reopening immediately projects fresh
  state. Enable `projectWhenHidden = true` only when a hidden panel must still drive an external
  badge or notification counter.
- **Avoid `Int` boxing in state keys and polled counters — use `PolledIntState`.** A generic
  `PolledState<Int>` or boxed `Int` key allocates a boxed value on every read/poll once numbers
  exceed JVM's `-128..127` cache (frame counters, tick revisions, HP/currency counters). On Awake
  `0.96.0+`, subclass `PolledIntState` (`readInt()` / `intValue` / primitive `val v by state`
  delegate) so runtime read tracking stores and compares unboxed `Int` primitives with zero
  allocation.

## Steady-state composition and allocation discipline

Keep screen and HUD code declarative and idiomatic—do not trade readability for hand-rolled caches:

- **Never build manual per-widget `*Cache` classes for layout or modifier chains.** Core's
  `remember` (0, 1, 2, or 3 keys), `key`, `CompositionLocalProvider`, `Box`, `Row`, `Column`,
  `FlowRow`, `FlowColumn`, `FlexBox`, and `Modifier.semantics` are `inline` and reuse policies and
  elements on retained nodes. Leaf widgets (`Text`, `Image`, `BasicTextField`, `ShadcnIcon`) reuse
  their internal policy, semantics, and modifier chains through `rememberGroup`. If a Core
  primitive allocates on unchanged inputs, fix it in Awake Core instead of wrapping call sites in
  manual `if (changed)` cache holders.
- **Use the zero-allocation call shapes.**
  - Memoize derived values (styles, formatted labels, stable callbacks) with `remember(k1)`,
    `remember(k1, k2)`, or `remember(k1, k2, k3)`.
  - Use single-value `CompositionLocalProvider(local provides value) { }` when providing one local
    (avoids vararg array allocation), or reuse a remembered `ProvidedLocals` instance via
    `set(local, value)` for a multi-local boundary.
  - Prefer `Box(modifier)` (no trailing block) for empty painted/sized boxes, and hoist constant
    modifiers to a `val` (or `remember` derived chains) so `LayoutNode`'s same-instance fast path
    skips chain rebuilds.
  - Use `Arrangement.spacedBy(...)` / `Arrangement.spacedByHorizontal(...)` (cached `0..32.dp`)
    rather than building custom spacing wrappers.
- **Fix real consumer waste at the data/system layer.** Guard ECS systems and state projections so
  unchanged frames do not allocate fresh state objects or collections (`if (next == prev) return`),
  and hoist static lookup tables and string formatting caches outside `System.update` and
  composables.


