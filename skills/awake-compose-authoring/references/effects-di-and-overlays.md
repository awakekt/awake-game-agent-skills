# Synchronous Effects, Scoped Compose DI, and Layered Overlay Windows

Reference for `awake-compose-authoring`. Use these Awake Core `0.89+` primitives instead of
hand-rolled lifecycle observers, manual prop drilling for scene services, or `World`-hosted window
registries.

## 1. Synchronous effects (`:awake:compose:runtime`)

Awake Compose runs synchronously on the frame thread with no coroutine runtime inside composition.
Use `DisposableEffect` and `SideEffect` for deterministic, frame-ordered work:

- **`DisposableEffect(key1) { onDispose { ... } }`** (1, 2, or 3 keys): runs its setup block on
  first composition and whenever any key changes, and strictly executes the previous `onDispose`
  callback **before** entering the next key's effect block (and when the node leaves the tree).
- **`SideEffect { ... }`**: runs synchronously after composition succeeds. Use it to mirror
  committed UI state to an external non-Compose host object, never to launch background work.
- **`derivedStateOf { ... }`** (`:awake:compose:runtime`): lazily computes and caches derived UI
  values from read-tracked `State` (including `mutableStateOf` and `collectAsState`), recomputing
  only when an upstream read changes and skipping outer recomposition when the derived result is
  unchanged. Pair with `remember { derivedStateOf { ... } }`.
- **`DrainEffects(source) { ... }`** (`:awake:compose:state`): synchronously drains one-shot
  effects on pure-UI screens (login, menus, modals without an ECS `SceneBridge`) while watching
  `EffectSource.hasPendingEffects` so effect-only dispatches still wake `skipUnchangedComposition`.
- **`LaunchedEffect` remains intentionally unsupported**: start asynchronous work outside
  composition on `SceneSession.coroutineScope` or `ioDispatcher` and feed results back through a
  store or state holder.

```kotlin
context(_: Composer)
fun CameraPreviewHost(previewId: String, registry: PreviewRegistry) {
    DisposableEffect(previewId) {
        val handle = registry.acquire(previewId)
        onDispose { handle.close() }
    }
}
```

## 2. Scoped DI in Compose (`:awake:compose:di` and `SceneSession.container`)

When a scene registers bindings through `di(module)` or `di { session -> ... }` on `SceneAppDsl`,
`SceneAppSpec` and `SceneComposeAppModule` automatically wrap scene UI in
`ProvideContainer(session.container)`. Descendants read `currentContainer` or create subtree scopes
without global service locators:

- **`ProvideChildContainer(module) { ... }`** / **`ProvideChildContainer(key) { ... }`**: creates a
  child `Container` inheriting `LocalContainer`, provides it to the subtree, and closes it
  automatically when `key` changes or the subtree leaves composition.
- **`rememberScoped { ... }`** (and keyed `rememberScoped(key) { ... }`): resolves or builds a
  scoped controller against `currentContainer` and automatically closes any `AutoCloseable` result
  when forgotten.
- **`rememberContainer(key) { ... }`**: creates a remembered child `Container` tied to the node's
  lifecycle when you need the container handle directly.

```kotlin
context(_: Composer)
fun CraftingScreen(stationId: String) {
    ProvideChildContainer(key = stationId, configure = {
        singleton { CraftingController(stationId, get()) }
    }) {
        val controller = rememberScoped(stationId) { get<CraftingController>() }
        CraftingPanel(controller)
    }
}
```

Use Compose DI at screen, dialog, and overlay boundaries. Keep reusable leaf controls and
design-system recipes free of container lookups—pass explicit state and callbacks to them.

## 3. Layered overlay windows (`:awake:compose:game`)

Use `OverlayWindowStack` and `OverlayWindowHost` for overlapping HUD windows (inventory, bank,
vendor, character sheet, settings, crafting) strictly in Compose UI—never inside an ECS `System`,
and never by storing window lambdas or visibility flags in ECS components:

- **`rememberOverlayWindowStack()`** creates a snapshot-backed `OverlayWindowStack` supporting
  `open`, `close`, `toggle`, `setOpen`, `bringToFront`, `closeFront`, `dock`, `undock`,
  `setCloseHandler`, `visibleOrder`, and `frontWindowId`.
- **`OverlayWindowHost(stack, modifier, closeOnEscape = true, modalScrim = null) { ... }`**
  declares each window with `window(id, visible, modifier, modal, dismissOnOutsideClick,
  dismissOnEscape, onClose) { ... }`, automatically renders floating windows in back-to-front stack
  order, wraps each window in `Modifier.bringToFrontOnPress(stack, id)`, closes the front-most
  closable window on `Escape` when `closeOnEscape = true`, and mounts `modal = true` windows inside
  a `LayerKind.Dialog` modal layer that traps focus, blocks clicks behind it, sets
  `InputOwnership.isModalOpen`, and intercepts `Escape` before floating windows.
- **`stack.dock(childId, hostId)`** keeps a companion window (such as a bag panel beside a vendor
  or storage panel) strictly above its host and skips the docked child during `closeFront()` so
  Escape closes the host cleanly.

```kotlin
context(_: Composer)
fun PlayOverlay(model: PlayOverlayModel) {
    val stack = rememberOverlayWindowStack()
    val bag by model.bag.collectAsState()
    val storage by model.storage.collectAsState()

    DisposableEffect(stack) {
        stack.dock(childId = "bag", hostId = "storage")
        onDispose { stack.undock(childId = "bag", hostId = "storage") }
    }

    OverlayWindowHost(stack = stack, modifier = Modifier.fillMaxSize()) {
        window(
            id = "bag",
            visible = bag.isShown,
            onClose = { model.bag.dispatchAction(BagAction.Close) },
        ) {
            bag.snapshot?.let { BagWindow(it, model.bag::dispatchAction) }
        }
        window(
            id = "storage",
            visible = storage.isShown,
            onClose = { model.storage.dispatchAction(StorageAction.Close) },
        ) {
            storage.snapshot?.let { StorageWindow(it, model.storage::dispatchAction) }
        }
    }
}
```

## 4. Embedded 3D viewports (`SceneViewport` & `rememberEmbeddedScene`, `:awake:scene:runtime`)

Use `SceneViewport` and `rememberEmbeddedScene` (Awake Core `0.90+`) whenever Compose UI needs an
embedded 3D preview, turntable, diorama, portrait, or in-place replay stage without tearing down
the live scene:

- **`SceneViewport(scene, camera = scene.camera, transparent = false, refresh = CanvasViewRefresh.Always, modifier)`**
  (and the `SceneViewport(views, camera, transparent, refresh, modifier)` overload for an existing
  `CanvasViews` handle): draws the offscreen 3D camera texture directly during the **Draw** phase
  at exact measured pixel dimensions. Never wrap `CanvasOverlay` inside `BoxWithConstraints` to
  fake a 3D viewport—composing during measure breaks `skipUnchangedComposition` and
  `skipUnchangedMeasure`.
- **`rememberEmbeddedScene(key, host = null) { ... }`**: resolves `EmbeddedSceneHost` from
  `LocalContainer` (`SceneSession.container` provides it automatically), creates an isolated
  `EmbeddedScene`, and disposes it deterministically via `DisposableEffect` when `key` changes or
  the composable leaves the tree.
- Never smuggle `SceneAppLifecycleRuntime` or a `prewarm` lambda through an ECS component just to
  spawn a preview world; resolve `EmbeddedSceneHost` from `SceneSession.container` / `LocalContainer`.

```kotlin
context(_: Composer)
fun ModelTurntableCard(modelNode: SceneNode) {
    val stage = rememberEmbeddedScene(key = modelNode.name) {
        camera(SceneCamera(eye = SceneVec3(0f, 1.4f, 4.2f), center = SceneVec3(0f, 0.9f, 0f)))
        systems { standard3dPresentation() }
    }
    if (stage != null) {
        SceneViewport(
            scene = stage,
            transparent = true,
            modifier = Modifier.fillMaxSize(),
        )
    }
}
```
