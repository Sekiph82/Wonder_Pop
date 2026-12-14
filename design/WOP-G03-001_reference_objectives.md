# WOP-G03-001 | First three reference objectives (Daltonbr Level01-03)

Status: `IMPLEMENTED_PARTIAL / NOT_VERIFIED` (documentation deliverable only).
Task row: root `TASKS.md` -> `WOP-G03-001 Document first 3 reference objectives`.
Prepared 2026-12-14 by the Claude Wonder Pop specialist under the Match3 Master Orchestrator.

This document is design input for `WOP-G03-002..006`. It is **not** a level pack, contains no
level JSON, no game code and no imported scene, and does not satisfy the row's Unity 6.6
smoke/regression or independent-audit acceptance. Those remain gated by Engine `ENG-M24`,
Level Factory `LFX-M14` and Visual-UI-Factory `VUF-M11` independent PASS.

## 1. Reference source and rights

| Field | Value |
|---|---|
| Repository | `https://github.com/daltonbr/Match3` |
| Reviewed commit | `026af1f6663e8656e8d12616d4d5873c8a308aa0` (default branch `main`, read 2026-12-14) |
| Files reviewed (read-only, via GitHub API) | `Assets/Scenes/Level01.unity`, `Level02.unity`, `Level03.unity`; `Assets/Scripts/Level.cs`, `LevelMoves.cs`, `LevelObstacles.cs`, `LevelTimer.cs`, `LevelType.cs`, `PieceType.cs`, `ColorType.cs`; special-piece rules in `GameGrid.cs`; colour sprite count in `Assets/Prefabs/NormalPiecePrefab.prefab` |
| Licence at reviewed commit | Root `LICENSE` is MIT ("Copyright (c) 2018-2026 Dalton Lima"), added in upstream commit `6cd00f6` on 2026-11-22 with the message "Add MIT license and document third-party licensing". |

**Rights note for the lead/owner.** Wonder Pop `TASKS.md` (written 2026-10-12) says the Daltonbr
repo "does not currently establish permission for code/asset reuse". That statement predates the
upstream MIT licence. This document does **not** rely on the new licence: per the existing
`TASKS.md` rule, the reference is used for mechanics inspiration only. No Daltonbr C#, scene,
prefab, sprite, audio or numeric balance is copied into Wonder Pop. Any future reuse of upstream
code or assets would need a separate per-file rights check (the upstream commit message mentions
third-party licensing) and an owner/lead decision; nothing here requests that.

## 2. What the three reference levels teach (abstracted)

The reference has three level kinds (`Moves`, `Obstacle`, `Timer`) and six colours of normal
pieces (six colour sprites on the shared normal-piece prefab, used unchanged by all three levels;
the scenes do not override the colour count). Specials: a 4-match creates a row or column clearer; a 5+-match creates a colour clearer
("rainbow"); swapping a colour clearer with a coloured piece clears that colour. The single
blocker kind ("bubble") is cleared by a match in an orthogonally adjacent cell.

Machine-checkable reference values (verified against the reviewed commit, see section 6):

<!-- REFERENCE-TABLE:BEGIN -->
| Level | Kind | Board (w x h) | Colours | Limit | Win condition | 1/2/3-star score | Pre-placed blockers |
|---|---|---|---|---|---|---|---|
| Level01 | Moves | 6x7 | 6 | 14 moves | score >= 15000 when moves run out | 15000/18000/21000 | 0 |
| Level02 | Obstacle | 9x9 | 6 | 15 moves | clear every bubble before moves run out | 10000/20000/30000 | 9 |
| Level03 | Timer | 8x8 | 6 | 90 seconds | score >= 50000 when time runs out | 50000/60000/75000 | 0 |
<!-- REFERENCE-TABLE:END -->

Level02 blocker layout (reference only, coordinates as stored in the scene):
`(1,4) (3,4) (5,4) (7,4) (2,6) (4,6) (6,6) (8,6) (8,5)` - two staggered mid-board rows plus one
cell at the right edge, so most blockers sit beside open cells and can be reached by ordinary
matches.

Design observations (our own analysis, not upstream text):

1. **Level01 - pure swap/match, single number goal.** Small board, no blockers, a score target
   equal to the 1-star threshold. It teaches "swap two neighbours to make a line of three" and
   "watch a counter go down". Weakness for a broad audience: a score target is abstract and
   gives no visible progress object.
2. **Level02 - first blocker, collection-style goal.** The goal counter is the number of blockers
   left, which is concrete and visible. Winning early converts unused moves into score, which
   rewards efficiency without punishing slow players.
3. **Level03 - time pressure.** Same score idea as Level01 but under a 90-second clock on a bigger
   board. It does not introduce a new piece or blocker; specials are present in all three levels
   but are never explicitly taught.

## 3. Mapping to the Wonder Pop G03 rows

The Wonder Pop `TASKS.md` order differs from the reference order. The table states which
reference idea feeds which existing row; it creates no new task IDs.

| Wonder Pop row | Required teaching (from TASKS.md) | Reference idea reused (as inspiration only) | Deliberate difference |
|---|---|---|---|
| `WOP-G03-002` Level 1 tutorial | guided 3-match swap, pointer, valid move list | Level01: small board, no blockers, one goal | Use a visible collect/restore goal instead of an abstract score target; first swap is guided. |
| `WOP-G03-003` Level 2 tutorial | 4-match and line special, controlled layout | Specials exist in all reference levels but are never taught | Controlled starting layout guarantees a 4-match on the first moves; no blockers yet. |
| `WOP-G03-004` Level 3 tutorial | 5-match, colour special or second goal, appropriate pacing | Level03's "same goal, bigger board" step | **No countdown clock.** Moves-limited, because Timed/Endless are optional modes that stay OFF by default (`WOP-G12-011`), and `WOP-G03-009` asks for low-pressure FTUE. |
| `WOP-G03-005` Level 4 | title-specific obstacle or restoration objective | Level02: adjacent-clear blocker with a "blockers left" counter, early-win move bonus | Themed as Wonder Pop "scribbles" covering a faded picture; clearing them restores colour (`ProgressAction` presentation only, no rule fork). |

## 4. Independently authored Wonder Pop level intents (proposals)

These are intents, not balanced levels. Board size, move count, goal amounts, colour count and
star thresholds must be authored in Level Factory under the Wonder Pop namespace (`WOP-G03-006`)
and validated with Engine replays and multi-seed tests (`WOP-G03-007`). No reference numbers are
carried over.

- **L1 "First Splash" (Doodle Village).** Teach: swap and 3-match. Goal: one collect goal of a
  single piece colour, shown as a filling paint pot. No blockers, no specials required. Guided
  first swap with a pointer; idle hint afterwards. Must be winnable by any legal sequence within
  a generous move budget (to be proven by Factory solver, not asserted here).
- **L2 "Brush Stroke".** Teach: 4-match makes a line special; activate it. Controlled opening
  layout with at least one guaranteed 4-match; goal requires clearing pieces in one row/column
  region so the line special is the natural tool. No blockers.
- **L3 "Rainbow Pencil".** Teach: 5-match makes a colour special, or introduce a second goal if
  Factory testing shows the colour special is too hard to set up. Moves-limited, no timer.
- **L4 "Scribble Cleanup".** Teach: first themed blocker (scribbles) cleared by adjacent matches,
  with a visible "scribbles left" counter; clearing all scribbles reveals the restored scene.
  The blocker must map to an existing Engine adjacent-damage obstacle capability (`WOP-G06-001`);
  no custom rule in this repo.

Shared constraints for all four: identical Engine rules for match/gravity/specials/scoring across
the five games; no ads, IAP prompts, tracking or forced monetization in FTUE; reduced-motion and
audio-off must not change outcomes; at most two booster recommendations after repeated losses
(`WOP-G03-009`).

## 5. Open items (not decided here)

- Engine goal-type, blocker and special IDs: take them from the Engine contract pinned in
  `WOP-G00-002` after `ENG-M24` PASS. This document intentionally names none.
- Piece and blocker art (paint drop, scribbles, etc.): `WOP-G01-*`, VUF catalog and owner art approval.
- Tutorial length, readability, move counts and pace: owner acceptance in `WOP-G03-008`.
- Whether the upstream MIT licence changes the Daltonbr reuse rule in `TASKS.md`: owner/lead decision; until then, inspiration only.

## 6. Verification performed

A read-only script fetched the three reviewed scene files at commit `026af1f` through the GitHub
API and compared board size, move/time limit, target score, star thresholds and blocker count with
the table between the `REFERENCE-TABLE` markers above. It also checked that no line of 30+
characters from the reviewed C# files appears in this document. Results are reported to the Master
Orchestrator with the branch SHA; they are builder evidence, not an independent PASS.
