---
name: awake-game-hud-design
description: >
  Design, simplify or review a gameplay HUD in Awake. Use before adding or rearranging in-play
  controls, status bars, contextual actions, targeting feedback, pause and result overlays, or
  spectator UI. Use when commands crowd the world, a HUD spans too many rows or controls compete
  for attention. For a general editor panel or catalog, use awake-ui-layout-guidance instead.
license: Apache-2.0
metadata:
  author: awake
  last-updated: '2027-01-01'
  keywords: gameplay HUD, game UI, action bar, status, selection, progressive disclosure, compact HUD, spectator
---

# Awake Game HUD Design

Start with the player's next decision. Keep the play area visible and the controls predictable as
the selection, game phase and viewport change. Respect the requested visual style and input modes.

## Decide what earns screen space

1. Inspect a playable frame and the commands the game actually accepts. Mark the areas used to aim,
   pick objects, track threats and read objectives. Include camera changes and safe insets.
2. For each reachable state, list the player's goal, essential readouts, available commands,
   feedback and exit. Include the empty selection, blocked actions, interruption and recovery.
   Check replay separately when the game has one.
3. Keep only time-sensitive information persistent. Anchor related readouts together. Put decisions
   about the current selection in one contextual group. Give at most one action in that group
   primary emphasis when a clear next step exists. Equal choices can have equal weight.
4. Prefer selecting a visible object directly when hit testing is reliable. Preserve keyboard,
   controller, touch and accessible alternatives that the game supports. Keep a list when players
   need it to reach off-screen, crowded or otherwise hard-to-select objects.
5. Remove duplicate selectors, repeated titles and permanent instructions before shrinking text or
   wrapping commands. Move infrequent explanations to help or pause. Keep required attribution,
   critical warnings and a discoverable way back.

## Compose the active state

- Start with one action row for a short desktop command set. Keep frequent controls stable as
  values change. Reserve room for the longest real cost, translated label and counter.
- On a narrow screen, shorten labels without losing meaning, defer secondary choices, then reflow
  if simultaneous access matters. A second row may be right for coequal abilities, large touch
  targets or an explicit reference. Never clip a required command to meet a row count.
- Show valid actions for the current selection. If a blocked action teaches the player what is
  missing, keep its cost or prerequisite readable. Explain rejection near the decision. Verify
  that pointer and shortcut attempts cannot bypass the rule or spend twice.
- Keep persistent stats quieter than an urgent warning. Use contrast, grouping and text or shapes
  alongside color. Avoid an opaque full-width bar when a smaller group protects the same content.
- Make an interrupting overlay own input. Suspend underlying picking and gameplay shortcuts while
  paused or on a result. Keep resume or restart reachable. Distinguish spectator controls from
  live commands. Read-only replays should never advertise a build, purchase or restart action.

## Wire it into Awake

- Choose screen-space retained Compose or world-anchored indicators using
  [awake-canvas-binding](../awake-canvas-binding/SKILL.md). Avoid two controls for the same target
  in different coordinate spaces unless the alternative solves a real access problem.
- Derive displayed values and allowed commands from the existing game state or feature projection.
  Dispatch intents through the same command path for every input mode. Recheck permissions in the
  game. Follow [awake-state-management](../awake-state-management/SKILL.md) for ownership.
- Use [awake-compose-authoring](../awake-compose-authoring/SKILL.md) for the retained view and
  [awake-ui-layout-guidance](../awake-ui-layout-guidance/SKILL.md) for constraints and placement.
  A bounded `Row` is useful for a short strip. Choose `FlowRow` after establishing that additional
  lines are usable. Avoid per-frame subcomposition for viewport changes.
- Update visible values when they change. Avoid rebuilding an inventory or formatting every
  hidden label on each tick. Profile moving indicators with
  [awake-game-performance](../awake-game-performance/SKILL.md).

## Prove that it plays well

Use the [state and input checklist](references/playtest.md) for the project's relevant states.
Capture the interactive HUD at the reference viewport and the smallest supported layout. Exercise
a real control through the engine's input path, assert its game effect, and inspect the resulting
pixels. Verify that covered targets receive no input. Recordings made with hidden controls prove
only the states shown. A win alone cannot verify the UI.

For a simplification, compare the same state and camera before and after. Report what moved,
what stayed reachable, the viewports and input modes tested, and any untested platform or device.
Use [awake-ui-design-audit](../awake-ui-design-audit/SKILL.md) for the full visual review and
[Awake UI verification](https://github.com/awakekt/awake-agent-skills/blob/main/skills/awake-ui-verification/SKILL.md)
for test techniques.
