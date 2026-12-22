---
name: layout-placement-team
description: Get a better placement than one agent can make - several independent placers, blind pairwise judging that ranks them and names each one's worst faults, then a lead engineer who merges them into one placement. For the coordinating agent, which starts every other agent. Use for any board worth more than one hour of placement; for a quick board use layout-placement alone.
---

# Placement by a team

You coordinate; you place nothing. Subagents usually cannot start subagents, so **you start every agent**. Each one is
a fresh context that sees its own task file and nothing of the others: do not tell a placer about other placers, a
judge which run is which, or anyone what you expect. Start the agents of one step in parallel, in one message.

Why: on five boards, judged blind in both orders, a merge from ranked placements beat every single placement, and
single placements improved after self-review or outside review. A merge from unranked ones was clearly weaker. The
judges caught 16 of 16 known-worse placements and called 6 of 6 harmless changes ties.

Setup, from the repo root, in each shell (the judge steps need `LAYOUT_BOARD`; keep run names out of the path `W`):

```
export LAYOUT_BOARD=<pack> W=<absolute work folder outside the repo>; export RUNS=$W LAYOUT_RUNS=$W
export NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1; L=tools/layout/layout.sh
```

## 1. Placers (3; about 150-200 k tokens and 12-20 min each)

```
for n in A1 A2 A3; do mkdir -p $W/$n/runs $W/$n/tmp; sed "s#{D}#$W/$n#g; s#{REPO}#$PWD#g; s#{PACK}#$LAYOUT_BOARD#g" \
  skills/layout-placement-team/placer_prompt.md > $W/$n/prompt.txt; done
```

Start one agent per folder: `Read <W>/A1/prompt.txt and follow it exactly.` Each uses the `layout-placement` skill in
its own runs folder and its own tmp, and leaves `final_moves.txt` and `NOTES.md`. The limits that were used are in the
prompt: 4 `place` runs, `block` twice, no routing, no search program, one hour. All get the same prompt. Six placers
also worked.

## 2. Judge

```
$L judge plan A1 A2 A3            # all pairs; prints the judge folder, here $W/judge1
```

It places every run again and refuses one with a FAIL line in `moves`: send that back to its placer. Look at
`judge1/runs/*/place.png` yourself, for a run that is broken in a way no check names, not to rank them.

Start one fresh agent per file in `judge1/batches/`: `Read <batch file> and follow it exactly.` Eight pairs
cost about 160 k tokens and 2 min; three runs make 4 batches of 3, six runs 8 batches of 7 or 8. Both orders of a pair,
and its two judges, are always in different batches: do not join batches. The packets hold pictures and measured facts,
without names. Never give a judge `key.json` or a run's folder.

```
$L judge rank judge1              # ranking, order flips, 90 % interval, named faults per run; rank.json
```

`no usable verdict yet` names the batch to start again (a new agent, only the prompts listed). An order flip counts as
a tie. With three runs the intervals overlap: use the order, do not read much into small gaps.

## 3. Merge by two leads (about 150-180 k tokens and 10-15 min each)

```
$L merge judge1 M1; $L merge judge1 M2
```

Each folder holds the candidates in ranked order with moves, notes, pictures, nets and the faults the judges named,
and `prompt.txt`. Start one fresh agent for each: `Read <W>/M1/prompt.txt and follow it exactly.` The lead compares
all candidates in `compare.md`, takes the best base (not always number 1), and changes only what cures a named fault.
Limits used: 3 `place` runs, `block` twice, 40 min. It leaves `final_moves.txt`.

## 4. Judge the merges against the best single

```
$L judge plan --against=A1 M1 M2  # A1: the top of the ranking; prints $W/judge2
```

Start the batches (4 of 2 pairs), then `$L judge rank judge2`. If neither merge beats the single one, keep the single
one. If the two merges tie, take the one whose named faults are cheaper to cure.

## 5. Route the winner

```
$L init final; $L place final $W/M1/final_moves.txt
```

Then go on with `skills/layout-power-and-routing` and stages 2 to 7 of `skills/layout-flow`. Hand over `compare.md`,
the ranking and the winner's `NOTES.md` with the board.

## Cost

Three placers, 12 judgments, two leads, 8 judgments: roughly 1.2 to 1.4 M tokens and 30 to 45 min.

## What not to do

- **Do not hand out floorplan concepts.** Different concepts written by another agent and forced on the placers did
  not help; independent placers with the same prompt did.
- **Do not polish one placement instead.** Self-review of a single placement gains little.
- **Do not merge unranked placements.** On one board the lead then picked the wrong base.
- **Do not average.** A part halfway between two good spots serves neither. Whole blocks move over, or nothing.
- Do not judge a pair in one order only, or rank from numbers alone, or let a placer, a lead or yourself be the judge.
- Do not resume a finished agent for the next step: it is no longer blind.
