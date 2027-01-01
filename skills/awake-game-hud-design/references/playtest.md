# Gameplay HUD playtest

Use the rows that match the game's rules. The example is a defense game with a clickable board.
Translate the decisions to the actual game before implementing the screen.

| Situation | What the player needs | Behavior to check |
| --- | --- | --- |
| Empty site | Site identity, choices, costs, wave readiness | Pick a site, then click a purchase. Exactly one structure appears and the cost is deducted once. |
| Occupied site | Current structure and level, upgrade or sell | The choices change in place. At maximum level no further upgrade can spend money. |
| Insufficient funds | Price and shortfall | Try the same action by key and pointer. Check for feedback and an unchanged balance. |
| Active threat | Route, objective health, current resources | The next-wave action leaves the strip during combat. Both the threat and destination remain visible. |
| Inspect camera | Subject, path back | Return to the overview once. Do not select the object under the return control. |
| Pause | Resume, essential help | Press movement or build keys and click behind the overlay. The clock, selection and world stay put. Resume once. |
| Victory or loss | Result and allowed next action | Confirm the right outcome and that restart resets the level. Check for stale feedback after restart. |
| Read-only replay | Current objective and outcome | No interactive commands appear or react to input. Capture the manual controls separately. |

## Evidence that distinguishes layout from behavior

- Use the same game tick, camera, viewport and data for a visual comparison. Check a busy moment as
  well as the first frame. Include the longest values and an action that becomes unavailable.
- At the smallest supported size, inspect text, touch targets, safe insets and the edges of each
  command group. Exercise the control nearest a corner. Check for hidden overlap with the world.
- When the host exposes bounds, test that required controls fit the viewport and do not intersect
  one another. Check that a modal intercepts input even where a live target sits underneath it.
- For a pointer test, send press and release on separate updates. Verify the target, resulting state
  and absence of a second unintended effect. Calling a command directly only checks game rules.
- A scripted replay can prove progression and camera timing. Compare event logs across output
  frame rates when determinism is a requirement. Label the evidence as replay or interactive.
- A menu or large touch layout may need extra rows. Keep them when the alternatives lose required
  simultaneous actions. Explain the choice with a frame at the limiting width.
