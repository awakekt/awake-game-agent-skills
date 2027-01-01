---
name: awake-compose-authoring
description: >
  Author Compose-shaped UI on Awake's retained :awake:compose runtime. Use before adding or changing
  Compose UI in an editor, tool, sample, app, or in-game screen UI, before nesting Compose UI in a canvas
  element with compose { }, and before choosing CompositionLocal, slots, remembered state, or a state
  boundary. It prevents upstream Compose APIs from being assumed here.
license: Apache-2.0
metadata:
  author: awake
  last-updated: '2027-01-01'
  keywords: Awake Compose, Composer, CompositionLocal, CompositionLocalProvider, DisposableEffect, SideEffect, derivedStateOf, DrainEffects, ProvideChildContainer, rememberScoped, OverlayWindowStack, OverlayWindowHost, SceneViewport, rememberEmbeddedScene, EmbeddedScene, EmbeddedSceneHost, PolledIntState, DrawModifierNode, buildSemantics, Modifier.offset, CanvasOverlay, slot API, state hoisting, remember, editor UI, SubcomposeLayout, zIndex, drawWithCache, nestedScroll, nested compose, canvas element, SceneCanvas, canvasContent
---

# Awake Compose Authoring

Awake Compose is a retained, frame-driven UI engine with a Compose-shaped API. It is not AndroidX
Compose: it has no compiler plugin, snapshot isolation, `@Composable`, `rememberSaveable`,
`ViewModel`, or coroutine `LaunchedEffect`. Synchronous `DisposableEffect` and `SideEffect` are built
in for deterministic cleanup and post-pass work. Do not copy upstream coroutine effects verbatim.

Read [the Compose engine README](https://github.com/awakekt/awake/blob/main/awake/compose/README.md) and [the detailed design specs](https://github.com/awakekt/awake/blob/main/docs/reference/compose-engine/README.md) before authoring.
Then read the focused references below when their decision is involved:

| Need | Read |
|---|---|
| Gameplay hierarchy, selection actions, pause and spectator visibility | [awake-game-hud-design](../awake-game-hud-design/SKILL.md) |
| Ambient UI dependency | [`03-composition-locals.md`](https://github.com/awakekt/awake/blob/main/docs/reference/compose-engine/03-composition-locals.md) |
| Modifier state or a new modifier | [`02-modifier.md`](https://github.com/awakekt/awake/blob/main/docs/reference/compose-engine/02-modifier.md) and [`17-modifier-parity.md`](https://github.com/awakekt/awake/blob/main/docs/reference/compose-engine/17-modifier-parity.md) |
| Repeated, subcomposed, or lazy content | [`08-lazy-lists.md`](https://github.com/awakekt/awake/blob/main/docs/reference/compose-engine/08-lazy-lists.md) and `SubcomposeLayout` / `BoxWithConstraints` |
| Gestures, multi-touch, or nested scroll | `Modifier.transformable`, `Modifier.nestedScroll`, [`12-gestures.md`](https://github.com/awakekt/awake/blob/main/docs/reference/compose-engine/12-gestures.md) |
| Custom caching or sibling layer ordering | `Modifier.drawWithCache`, `Modifier.zIndex`, [`10-graphics-layer.md`](https://github.com/awakekt/awake/blob/main/docs/reference/compose-engine/10-graphics-layer.md) |
| Synchronous effects (`DisposableEffect`/`SideEffect`), scoped Compose DI, overlapping overlay windows, or embedded 3D viewports (`SceneViewport`) | [`references/effects-di-and-overlays.md`](references/effects-di-and-overlays.md) |
| Keep steady-state UI zero-allocation and safe when a host skips unchanged frames | [`references/frame-skipping.md`](references/frame-skipping.md) |
| Decide whether a gap belongs to a component, its parent, or a distinct layout relationship | [`references/structural-spacing.md`](references/structural-spacing.md) |
| Choose fixed versus adaptive size, Row/Column vs FlowRow/FlowColumn vs FlexBox, preview frames, Spacer, arrangement, or alignment | [`awake-ui-layout-guidance`](../awake-ui-layout-guidance/SKILL.md) |
| A deliberate API divergence | [`11-refinements.md`](https://github.com/awakekt/awake/blob/main/docs/reference/compose-engine/11-refinements.md) and [`15-compose-parity.md`](https://github.com/awakekt/awake/blob/main/docs/reference/compose-engine/15-compose-parity.md) |
| Before building a new draw primitive, `DrawScope` method, or modifier capability | [`15-compose-parity.md`](https://github.com/awakekt/awake/blob/main/docs/reference/compose-engine/15-compose-parity.md) (what's already **Built** vs a real **Gap**), [`11-refinements.md`](https://github.com/awakekt/awake/blob/main/docs/reference/compose-engine/11-refinements.md) (whether a divergence has the evidence to be legitimate), and [`10-graphics-layer.md`](https://github.com/awakekt/awake/blob/main/docs/reference/compose-engine/10-graphics-layer.md) (what's a known, documented non-fixed limitation rather than an oversight) — check all three before designing something new. |

For in-game UI, decide canvas or Compose first with `awake-canvas-binding`: everything on the
screen (HUD bars, skill bar, party frames, windows, dialogs, chat, menus) is Compose and draws over
`SceneCanvas(world)` in the same host; UI that follows the world (nameplates, bars over entities)
stays on the canvas. Skin pixel-art frames, buttons and gauges with `ImageFill`, `drawImageFill` and
`drawImageFillBar`. Compose UI inside one canvas element is nested `compose { }` (below).

Reach for these in order, and stop at the first that fits:

1. **A Compose component and layout** (row, column, a button, a skinned part). This covers most game
   UI, including pieces that change every frame such as cooldowns and bars.
2. **Compose `Canvas` / `DrawScope`** for custom drawing no component gives: a radial sweep, a
   minimap, a graph. It is the drawing surface inside Compose, not a second UI system: don't
   hand-place a whole HUD on it.
3. **The scene canvas** only for what Compose has no answer for yet: UI that follows the world,
   particles, and prefabs an editor saves as data.

Don't add new canvas widgets, canvas theming, canvas input handling or canvas touch controls: each
duplicates Compose. A replacement deprecates what it replaces in the same change.
For application-root, scene-session, or `ComposeHost` work, also use `awake-app-composition`.
For Store/Contract, intents, effects, or application/editor state, also use
`awake-state-management`.
For visible application/editor/tool controls, also use `awake-shadcn-recipe-consuming`. For a
shared recipe, use `awake-shadcn-recipe-authoring`. This skill governs retained-Compose structure
and state; it does not choose design-system ownership.

## Calling convention and lifetime

Compose functions use a `Composer` context parameter:

```kotlin
context(_: Composer)
fun EditorPanel(/* ... */) { /* ... */ }
```

Every UI tree is reconciled each frame, all of it in a predictable synchronous pass. Local mutable
state is held using `mutableStateOf` (or state holder classes) wrapped in `remember`:

```kotlin
var expanded by remember { mutableStateOf(false) }
var selectedIndex by remember { mutableStateOf(0) }
```

`remember` retains the `MutableState` instance across passes in the matching retained node; it is
not persisted document state or an asynchronous lifecycle. Complex component state (`ScrollState`,
`TextFieldState`, `InteractionSource`) are plain classes also held across passes by `remember`.
Writing `state.value` updates the value immediately for subsequent phases and future passes. App,
session, document, and provider state stay in explicit caller-owned contracts. Async work remains
outside the engine and its result is read on a later frame.

**Read state in the phase that uses it.** Composition captures a value once; layout and paint run
every frame regardless. Anything that changes between frames -- a field's text, a hover flag --
must be read at measure or draw time, not captured into a local at composition. Capturing it there
is what made typing, hover and focus all silently stop repainting; see `TextMeasurePolicy.text`
for the shape that fixes it.

Never put state in a `Modifier` link. Links are rebuilt every pass; a stateful link loses gesture
or interaction state between frames. Keep retained state on the layout node through `remember`, in
an `InteractionSource`, or in a caller-owned object as the relevant API requires.

## Dependency delivery: explicit boundary, scoped UI access

Construct services, sessions, and providers at the app or scene boundary (`SceneSession.container`
is provided automatically to scene UI via `ProvideContainer`). For subtree-scoped bindings or
auto-closed screen controllers, use `ProvideChildContainer` and `rememberScoped` (`:awake:compose:di`);
see [`references/effects-di-and-overlays.md`](references/effects-di-and-overlays.md). For deep
ambient UI values, use `CompositionLocalProvider`:

```kotlin
context(_: Composer)
fun EditorContent(session: EditorSession, providers: EditorProviders) {
    CompositionLocalProvider(
        LocalEditorSession provides session,
        LocalEditorProviders provides providers,
    ) {
        AwakeEditor()
    }
}
```

Pass explicit parameters to reusable leaf controls. A local or container is UI-scoped access, not
implicit global state; never use locals for transient paint state (alpha, transforms).

## State and slots

For a gameplay strip, render only the current selection's actions. Remove inactive hit targets
when switching to pause, result or replay. Check keyboard routing as well as visible controls.

Hoist shared state to the lowest UI ancestor that reads or changes it. Expose new reusable controls
as controlled APIs: value/state in, event callbacks out. Keep only truly private, transient UI
state in `remember` at the node that owns it.

`BasicTextField` is an existing deliberate state-object API: its caller owns a `TextFieldState`,
usually with `rememberTextFieldState`, and commits or synchronises `state.text` through the
surrounding explicit contract. Do not wrap it in a guessed AndroidX-style `value`/
`onValueChange` overload merely for API resemblance.

For fixed-height text controls, preserve Compose's line-limit distinction: single-line fields use
an unwrapped horizontal run, keep the caret in the viewport, center the authored line box within the
control, and use a line-box-sized caret; multiline fields keep their text at the top of the content
box and grow/wrap according to their line limits. Keep this behavior in `BasicTextField`, not in a
shadcn recipe-local y offset. `TextFieldAlignmentTest` is the regression oracle for text placement,
caret height, and single-line overflow.

Use slots when callers own a visible region. A single primary region is the final `content` lambda;
multiple regions use named slots; add a scoped receiver only when callers genuinely need the parent
layout scope. Do not add text/icon/loading/position parameters that duplicate a caller-owned slot.
Use a composition local instead of a slot only for deep, cross-cutting UI context.

### Where a `remember` lives, and what keeps it in line

`remember` stores its slots on the **nearest enclosing node** and indexes them by **call order**
within that node. A call that comes or goes partway through a node shifts the slots of every call
after it. From Core 0.12.0 three things keep that from handing one call another's value:

- **`key(value) { }`** keys the nodes its block declares *and* gives its `remember` calls a slot
  group of their own, found by key. A keyed branch or list item keeps its state as it comes, goes or
  moves, and the calls after it keep theirs. Key every branch that remembers and every item of a
  list.
- **`rememberGroup(key) { }`** does the same for a component's own state without touching node
  identity. A component that remembers wraps its body in one, with a key private to it. It must not
  use `key(...)` for this: that would replace the key its caller gave the node and break the
  caller's keyed list.
- **A value of another type** in a call's slot is recomputed rather than cast, so a shift no longer
  throws a `ClassCastException`. It still loses that state.

What none of them catch: an **unkeyed** call that comes or goes beside another call of the **same
type**. The state then silently belongs to the wrong call. The scene editor shipped this once: adding
a component swapped which inspector section was open. So:

- Wrap a branch that remembers, and each item of a list, in `key(...)`.
- Give a reusable component's state a `rememberGroup` of its own.
- A conditional subtree with no `remember` in it is fine. It is the memo, not the node, that moves.

On Core 0.11.x and earlier, `key(...)` keys nodes only. There, give each repeated or conditional
item its own keyed node (a `Column`/`Box`) so its memos live in that node, and never `remember`
after a variable-length sequence in the same node.

### State, steady-state allocations, and skipped frames

A host may skip unchanged frames: hold displayed values in snapshot state, avoid
`BoxWithConstraints` in steady-state HUDs (use `LocalViewportSize`, `Layout`, or placement
modifiers), move indicators with placement-only `Modifier.offset { ... }`, and run continuous
animations in `DrawModifierNode` with cached `DrawPath`s. In production HUD builds (Awake `0.96.0+`),
set `ComposeHost.buildSemantics = false`, keep `projectWhenHidden = false`, prefer unboxed
`PolledIntState`, and rely on placement-only `CanvasOverlay` followers. Use inline `remember`
(0–3 keys), `rememberGroup`, and `CompositionLocalProvider` directly—never hand-write per-widget
`*Cache` classes. Read [`references/frame-skipping.md`](references/frame-skipping.md).

## Compose inside a canvas element: `compose { }`

`compose { }` (`CanvasContentCompose.kt` in `:awake:scene:canvas`) draws ordinary Compose UI in the
box of a canvas element. Call it in an element's content, inside `canvasContent`:

```kotlin
data class PartyState(val names: List<String>)

context(_: Composer)
fun PartyFrames(party: PartyState) { /* ordinary Compose UI: Column, LazyColumn, Text, ... */ }

canvasContent(world, root = hudRoot, state = partyState) { party ->
    panel(id = "party", settings = { size(240.dp, 120.dp) }) {
        compose { PartyFrames(party) }
    }
}
```

Use it when one part of in-game canvas UI needs Compose behaviour the canvas lacks, such as a
scrolling list or a text field, and must keep the element's place: its canvas order, alpha and
follow position. Use a separate Compose window over `SceneCanvas(world)` for a whole window,
dialog, chat or menu that is laid out on the screen, not on the canvas.

Its limits:
- It is composed within the `SceneCanvas` composition, where the canvas draws the element, keyed to
  that element. It shows only where `SceneCanvas(world)` draws the canvas.
- Compose layout applies inside the element's box only. The canvas places and sizes the element.
- It draws under the element's own children. The pointer reaches it through the canvas's hit
  testing, so an element drawn over it takes a tap first.
- It reads the block's state as a closure, so it sees a new value only after the canvas content
  recomposes: when its `StateFlow` emits, or on `CanvasContent.recompose()`. Its own `remember`
  lives as long as the element, and the locals open around `compose { }` are provided over the
  canvas's.
- Called outside an element's content, it throws.

## State placement guide

| State | Owner |
|---|---|
| Selection, document, Edit/Play mode, provider progress | Explicit editor/session state outside the UI tree; provide it to UI scope when needed |
| A value shared by editor sibling panels | Lowest shared editor shell; pass controlled state/events into children |
| A field's value | Caller-owned model/state and events; `BasicTextField` receives caller-owned `TextFieldState`, never hidden field state |
| Tooltip/open-popover/temporary focus or local animation | The owning node via `remember`, if no sibling or session needs it |
| Renderer resources, preview caches, presentation | Renderer-aware host or provider, never a Compose panel |

## Before finishing

- Calling convention is `context(_: Composer)`, not `@Composable`; modifier links are stateless.
- Construct shared dependencies explicitly; use `CompositionLocalProvider` only for deep UI scope.
- Hoist shared state; reusable controls take values/callbacks; use `remember` only for local transient state.
- Use named slots for caller-owned visible regions (a convenience overload delegates to the same slot path) and stable `key(...)` for repeated/reorderable state.
- Read [`references/structural-spacing.md`](references/structural-spacing.md) for padding vs parent gap vs `Spacer`, `awake-ui-performance` before adding content-lambda work, and `awake-ui-verification` before claiming visual fidelity.
- Visible controls use design-system recipes (`ShadcnButton`, `ShadcnInput` PascalCase nouns; lowercase `shadcn*` shims are deprecated delegates only).
- Verify components with `composeFrame(...) { ... }.captureImage(...)` and semantics assertions (`onNodeWithTag`) in desktop tests.
- Pick the least powerful layout primitive (`Row`/`Column`, `FlowRow`/`FlowColumn`, `FlexBox` only for flex grow/shrink/order/reverse/line-alignment) and avoid `BoxWithConstraints` in steady-state HUDs; follow [`awake-ui-layout-guidance`](../awake-ui-layout-guidance/SKILL.md).
