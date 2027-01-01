---
name: awake-ui-layout-guidance
description: >
  Design and review retained Compose layouts in Awake when deciding between fixed and adaptive
  sizing, parent spacing, Spacer, arrangement, and alignment. Use for showcase pages, catalog
  shells, and component composition. It does not override `ui-designsystem` recipe internals or
  their pinned shadcn source metrics.
license: Apache-2.0
metadata:
  author: awake
  last-updated: '2027-01-01'
  keywords: Awake Compose, layout, Row, Column, FlowRow, FlowColumn, FlexBox, BoxWithConstraints, Layout, Modifier.offset, DrawModifierNode, fixed size, adaptive size, Spacer, alignment, showcase
---

# Awake UI Layout Guidance

Use this skill before changing a catalog page, preview shell, or composed component layout. The
goal is predictable bounds under both the headless preview viewport and the live application host.

## Gameplay command groups

Use [awake-game-hud-design](../awake-game-hud-design/SKILL.md) before choosing a layout for an
in-play toolbar. Remove duplicated actions and switch choices with the selection first. A short
command strip usually fits a single row. Wrap only when the player needs the visible commands
together and the extra line preserves the play area and usable targets.

## Size ownership

- Use fixed size only for a real design constraint: a control's standard height, a sidebar width,
  an icon/tap target, or a deliberately fixed preview viewport.
- Use adaptive sizing for page content and reusable fields: `fillMaxWidth()`, `fillMaxHeight()`,
  `weight()`, and the parent's constraints. A recipe should not guess its caller's width.
- `heightIn(min = ...)` is a minimum content contract; `height(...)` is a hard control or viewport
  contract. Do not use a hard height to hide overflow.
- In a `Row`, use `weight()` for a pane that consumes remaining width. `fillMaxWidth()` is not a
  substitute for a weighted sibling and can leave retained descendants intrinsically narrow.

## Spacing and alignment

- Use `Arrangement.spacedBy(...)` for equal gaps between all adjacent siblings.
- Use `Spacer(...)` only for an exceptional, conditional, or weighted relationship.
- Keep component padding inside the component when it defines the visual or tap boundary; keep
  section/page gaps in the parent.
- In showcase input and textarea specimens, authored **page-level** card-content padding is capped
  at `8.dp` unless the pinned reference explicitly requires a larger inset. This does not change
  `ui-designsystem` recipe padding; recipes keep their own source-derived metrics. Do not use a
  large page inset to compensate for a missing parent width or spacing contract.
- Alignment positions a child in space already allocated; it does not make a narrow child fill.
  Fix the parent width contract before changing alignment or typography.

## Choosing the layout primitive

Choose the least powerful primitive that expresses the layout. Extra flexibility is not free: it
increases the number of sizing, wrapping, and alignment states that must be reasoned about and
verified.

| Need | Use | Do not use |
|---|---|---|
| One non-wrapping horizontal sequence | `Row` | `FlexBox` configured as a row, unless flex growth/shrink/order is required |
| One non-wrapping vertical sequence | `Column` | `FlexBox` configured as a column |
| Horizontal children that wrap into additional rows | `FlowRow` | A `Row` with manual line breaks, or a `FlexBox` used only for ordinary wrapping |
| Vertical children that wrap into additional columns | `FlowColumn` | A `Column` with manual column bookkeeping |
| CSS-like flex behavior: grow/shrink, reverse direction, per-item order, line distribution, or cross-line alignment | `FlexBox` | Nested `Row`/`Column` trees that simulate flex behavior with magic widths or spacers |
| Viewport-responsive or steady-state HUD overlay sizing | `Box` + `LocalViewportSize.current`, parent constraints, or custom `Layout` | `BoxWithConstraints` (triggers subcomposition during measure every frame) |
| Moving HUD indicators, dragged panels, or continuous visual animations | Placement-only `Modifier.offset { ... }` / draw-phase `DrawModifierNode` with cached `DrawPath` | Per-frame `Dp` offsets, recomposed padding, or layout-state animation loops |

### Row and Column

- Use `Row` and `Column` for the normal one-dimensional case when all children belong on one line
  or one column.
- Put equal sibling gaps on `horizontalArrangement` or `verticalArrangement` with
  `Arrangement.spacedBy(...)`.
- Use scoped `weight()` only when a child consumes the remaining main-axis space. A weighted child
  is not a substitute for a fixed gap, and `fillMaxWidth()`/`fillMaxHeight()` does not distribute
  remaining space among siblings.
- Use the cross-axis alignment parameter for the common alignment and the child-scoped
  `align(...)` modifier only for an intentional exception.

### FlowRow and FlowColumn

- Use `FlowRow` for repeated, independently wrappable content whose number or width can exceed the available width:
  chips, tags, compact buttons, filters, and responsive card specimens. Use `FlowColumn` for the
  corresponding height-to-columns case.
- Give the flow container a bounded axis when wrapping is expected. Under an unbounded main axis,
  children stay on one line/column unless `maxItemsInEachRow` or `maxItemsInEachColumn` supplies an
  explicit cap.
- Use `maxItemsInEachRow`/`maxItemsInEachColumn` for a deliberate item-count contract and
  `maxLines` when later lines must be clipped. Do not hide overflow with a hard parent height.
- Use the flow arrangement for equal gaps within each line and between lines. Use child alignment
  only when one item differs from the line’s common cross-axis alignment.

### FlexBox

- Use `FlexBox` only when the layout contract needs flex-specific behavior: `grow`, `shrink`, a
  non-auto `basis`, `order`, reverse direction, `Wrap`/`WrapReverse`, `justifyContent`,
  `alignItems`, or `alignContent`.
- Configure container behavior through `FlexBoxConfig`; configure direct-child behavior through
  `Modifier.flex { ... }`. Do not put `Modifier.flex` on a grandchild and expect the FlexBox to
  consume it. Hoist or `remember` static `FlexBoxConfig` instances so `FlexBox` reuses its retained
  measure policy (`0 B` steady-state composition).
- `FlexBox` uses an intrinsic planning pass during measure to resolve flex basis, grow/shrink, and
  wrapping; keep `Row`, `Column`, and `Box` for non-flex 1D or stacked HUD layouts (all are `inline`
  with single-pass measure and `0 B` steady-state composition). Use `LocalViewportSize.current` with
  `Box` instead of `BoxWithConstraints` when a screen or HUD only needs viewport dimensions.
- `rowGap` is the cross-axis gap and `columnGap` is the main-axis gap for the configured flex
  direction. Prefer `gap(value)` when both should be equal.
- Flex growth and shrink are line-local. If the UI only needs one remaining-width pane, a `Row`
  with `weight()` is clearer and easier to verify.
- Do not use `FlexBox` to paper over an unknown parent width. Fix the parent constraints first,
  then choose the primitive that matches the actual relationship.

### Steady-state HUDs: avoid `BoxWithConstraints` and move in placement or draw

- **Never use `BoxWithConstraints` in steady-state HUDs or overlays.** It triggers subcomposition
  during measure on every frame, defeating `ComposeHost.skipUnchangedMeasure`. Use
  `LocalViewportSize.current` with `Box`, parent constraints (`fillMaxWidth()`, `weight()`), or a
  custom `Layout` / placement modifier instead, and lock any remaining legacy call sites behind a
  downward CI ratchet.
- **Move HUD indicators and followers in placement (`Modifier.offset { ... }`).** Use the
  lambda overload `Modifier.offset { IntOffset(x, y) }` rather than `Dp` offsets or recomposed
  padding for moving markers, dragged windows, and followers so position updates trigger **0
  recompositions and 0 remeasures**.
- **Run continuous visual animations in draw (`DrawModifierNode`).** Keep pulsing borders, radial
  sweeps, and animated trails inside a `DrawModifierNode` (caching `DrawPath` instances across
  frames) instead of mutating layout state on every tick.
- See [`awake-compose-authoring/references/frame-skipping.md`](../awake-compose-authoring/references/frame-skipping.md)
  for `ComposeHost.buildSemantics = false`, `projectWhenHidden = false`, unboxed `PolledIntState`,
  and Awake `0.96.0+` placement-only `CanvasOverlay` followers.

## Catalog contract

- Give preview and code panels an explicit specimen viewport and make their surfaces
  `fillMaxWidth()`.
- Notes, code panels, and preview panels should share the content width unless intentionally
  content-hugging.
- The code sample must declare and render the same states, labels, order, and multiline controls
  as the hero.
- Verify the live catalog route separately from an isolated recipe fixture.

## Verification

Render the actual catalog route at a known viewport and inspect the shell surface, preview frame,
card, input, and textarea bounds in that order. Only after parent bounds match should typography
or recipe tokens be investigated. Read `awake-ui-verification` before treating screenshots as
fidelity evidence.
