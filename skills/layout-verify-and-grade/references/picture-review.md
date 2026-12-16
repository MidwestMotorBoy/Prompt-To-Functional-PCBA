# Picture review: the rubric

The scores do not see everything. The owner has rejected boards on sight that every number passed: power parts
scattered (a PD chip 69 mm from its USB-C connector), pours with fingers and arms, stair-step tracks. The picture
review is the step that looks. Tool: `tools/layout/grade/look.py` (`layout.sh look`).

## How it runs

1. `L look <run> --place` after `L moves` (placement only, seconds), and `L look <run>` on the routed or cleaned
   board. It writes pictures and `packet.md` into `<run>/look_place/` or `<run>/look_<board>/`.
2. **A reviewer that did not lay the board out** reads `packet.md`, opens every picture and writes
   `findings.json` in the same folder. The reviewer gets the folder and nothing else: not the scores, not your
   notes, not the board file. If you can start a fresh agent, do that (prompt below). If you cannot, do it
   yourself in one sitting, pictures first, before you read any score of this board version.
3. `L look <run> [--place] --check` tests the findings against the board and writes `look.json` (verdict) and
   `todo.md` (each finding with a marked crop `f_<id>.png` and the kit action for its kind).
4. Work through `todo.md` (below), then draw the pictures again and review again with
   `--prev=<old look.json>`: the earlier reject and fix findings go into the new packet to be checked off.
5. `L grade` reads `look_<board>/look.json` by itself: the gate line `picture_review` fails while a reject is
   open, and is "not run" when the review is of another version of the board. Final grade: `--need-look`.

Reviewer prompt (one fresh agent per review; any model that reads pictures):

```
You are reviewing a printed circuit board layout by eye. Work only in the folder <DIR>.
1. Read <DIR>/packet.md. 2. Open every PNG picture it lists and study each one.
3. Write <DIR>/findings.json exactly in the packet's format; set "reviewer" to your model name.
Do not open any other file or folder and do not run analysis code: judge only what you see. Follow the
packet's severity rules closely. Report what is really visible; do not invent findings and do not hold one back.
```

## The pictures

All carry the board's mm grid (the same numbers as `L view`, `L pads` and the text files).

| Picture | Shows | Look for |
|---|---|---|
| `parts.png` | parts coloured by schematic block; a black line for every power-path link, part to part, with net and mm; grey dashed lines for a supply bus many parts share | a long line, a line through another block, a block in two patches, two ports that differ |
| `copper_<layer>.png` | every pour filled per net with its outline, tracks, pads, vias | pour shapes nobody would draw, necks, power copper going the long way, sheets cut by tracks |
| `tracks.png`, `tracks_a.png`, `tracks_b.png` | signal tracks only, by layer, at true width; the halves zoomed | odd angles, stair steps, loops and detours, width changes |

## Questions

P1 power paths, P2 blocks and copies, P3 switching stages, C1 pour shapes, C2 power copper, C3 sheets, T1 angles,
T2 stairs and wandering, T3 widths, vias and bundles, O1 overall. The exact wording is in every `packet.md`.

## Severity (the owner's order: it must work first; after that he is much less picky)

- `reject`: the placement makes a power path sprawl, so no routing can save the board. A power part whose line
  is longer than about 20 mm or more than three times its twin's; a connector's switch chip not at its connector;
  a power line through another block; a switching stage pulled apart. Copper and tracks are `reject` only when
  the board is plainly unfinished.
- `fix`: worth one more pass, the board works: a pour with fingers or arms, a sheet cut by tracks, a power pour
  taking the long way, a link 10 to 20 mm that its twin does in half, stairs, a wandering track, a width change.
- `note`: seen, nothing to do.

At most 8 findings per review, most important first. A dense board is not a finding.

## What to do with each finding (the same table `look.py kinds` prints and todo.md quotes)

| Kind | Do |
|---|---|
| STRANDED | move the part against its partner in `moves.txt` (`beside` / `row`); the whole stage moves together |
| CHAIN_ORDER | re-order the block so the current runs one way through it |
| BLOCK_MIXED | pull the block's passives back round their chip (`L parts <section>`) |
| ASYMMETRIC | place the second copy with `twin` from the first, or mirror it |
| LOOSE_STAGE | capacitor or inductor against the switch pin (`L pads REF`), then `L hot` on the planned copper |
| POUR_BLOB | check the outline step ran (`ORTHO` not 0; `ortho.py --why`); replace a pour that stays odd by a hand rectangle or polygon in `copper.txt` |
| POUR_NECK | move what pinches it, or carry the current on a hand track |
| POUR_DETOUR | usually placement: bring the two parts together; if they are close, a direct hand pour |
| PLANE_CUT | tracks to another layer or bundled (`routes.txt`), then `L route --keep` |
| SWITCH_BIG | shrink the switch pour to its pads and the inductor pad, on the parts' side |
| ISLAND | remove it or give it a via (`L pieces <run> NET`) |
| ODD_ANGLE, STAIRS, SQUIGGLE | `L clean`; what stays is a squeezed track: free the lane, re-lay the net (`route --keep`) |
| WIDTH_STEP | one signal width (`--w=0.15 --neck=0.15`); `route --keep` narrows older tracks |
| VIA_CLUTTER, BUS_MESSY | re-lay on one layer; route the bundle together in `routes.txt` |

Rules for the layout agent:

- A `reject` is fixed, never argued with: go back to the stage its kind names. Placement rejects are found at
  `look --place` for the price of seconds; found after routing they cost the whole route.
- A `fix` gets one honest try. If the try makes loss, loops or the gate worse, undo it and say so.
- Each open finding ends as: gone at the next review; or `status: "wrong"` with what you measured (the check
  marks findings it cannot find at their place); or `status: "waived"` when a person said so. Write the
  `status_note`. You do not waive your own board's findings.
- A finding a measurement could have caught belongs in the placement check or the grade as a rule, so the same
  miss cannot pass twice. Say so in your report.

## What the check tests

Every question answered; kind, severity, picture and place valid; the place on the board; named parts and nets
exist. Where a machine can measure the thing it does, and prints it in todo.md: pad-to-pad distance for STRANDED,
off-45 pieces for ODD_ANGLE, widths for WIDTH_STEP, short pieces for STAIRS, a pour at the place for pour kinds.
`NOT FOUND BY MEASUREMENT` means look at the crop before acting.

## Evidence (2026-12-09; the full record, `docs/layout-bench/PICTURE-REVIEW.md`, is in the full repository only)

Eight past boards, reviewed blind (coded names, no scores) by fresh agents. With the severity rules above, 14
reviews: the three boards with scattered power parts were rejected in all 5 reviews (an early-placer board with
a 36 mm VBUS link, team E with its 5 V inductors 43 and 28 mm out, team D with one 23 mm out); the five boards
with sound placement (team B, the two fifth-run boards, the two hand-made-look boards) got `rework`, never
`reject`, in all 9 (Opus 5.5 and Sonnet 5.5). Before the severity rules and the bus drawing, the same reviewers
rejected 13 of 14, good boards included: the rules matter more than the model.

Limits: reviewers fill the 8 slots on every board, so "8 findings" says nothing by itself; read the kinds. They
misread small labels now and then (PP5V as PPSV; the check prints "no such net"). They judge pictures: they do
not know a net's current beyond line thickness. No board has yet been reviewed, fixed and reviewed again by a
layout agent inside a bench run.
