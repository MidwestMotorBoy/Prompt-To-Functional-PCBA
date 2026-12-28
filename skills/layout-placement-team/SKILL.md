---
name: layout-placement-team
description: Get a better placement than one agent can make - several independent placers, blind pairwise judging that ranks them and names each one's worst faults, then a lead engineer who merges them into one placement. For the coordinating agent, which starts every other agent. Use for any board worth more than one hour of placement; for a quick board use layout-placement alone.
---

# Placement by a team

**Run it with `layout.sh team`; do not run the steps below by hand.** The script keeps the secrets so you need not:
opaque run names, judges in jail folders outside the team folder (scanned for run names and paths before a task is
handed out), both orders and both judges per pair checked, ranking only when every verdict is in (a short batch goes to
a new agent with only its missing prompts), caps for placers and leads enforced by the kit, two tied merges judged
against each other, the winner picked by code. State is `W/team.json`; you only read it (`team status`).

```
export LAYOUT_BOARD=<pack>; L=tools/layout/layout.sh
$L team init <W> [--placers=3] [--leads=2]        # W: an absolute folder outside the repo
$L team next <W>      # prints TASK <id> <role> NEW AGENT: Read <file> and follow it exactly.
```

Start one **new** agent per TASK line, all lines of one call in one message, with exactly that prompt and nothing else
(no board name, no hint, no other task). When they have all ended, run `team next <W>` again; repeat until
`TEAM done: winner <run> ... moves <W>/winner_moves.txt`. With a signed-in Claude Code or an API key on the machine,
`$L team run <W> --backend=claude` starts the agents itself (judges get Read and Write only, every task a new session,
cost per task in team.json). Then route the winner (step 5). Live check, sensor board 2026-12-26: 3 placers, 12 + 8 + 4
judgments, 2 leads, all by `team next` lines; the merges tied against the best single, judge3 split them 2-0, the
winner placed and routed with 0 open. The sections below explain what the script does and why.

Picture review works the same way: `$L review <run> [board]` prints one reviewer TASK line (a jail with the packet
and pictures only); run it again after the agent ends to collect, stamp and check. look.json then says
`reviewer_fresh: true`; findings written any other way say false.

You coordinate; you place nothing. Subagents usually cannot start subagents, so **you start every agent**. Each one is
a fresh context that sees its own task file and nothing of the others: do not tell a placer about other placers, a
judge which run is which, or anyone what you expect. Start the agents of one step in parallel, in one message.

Why: agents with the same prompt, skill and kit spread widely (a second set of six against the first: 4 pairs won,
3 tied, 11 lost), so pick and combine instead of polishing one. Blind verdicts on five boards (win-tie-loss, pairs judged in both orders):

| | against its best single input | against a merge of three |
|---|---|---|
| merge of 6 to 9 ranked placements | 19-1-0 | 22-14-4 |
| merge of 3 ranked placements | 15-5-0 | |
| merging the merges again | | 10-9-1, and 6-10-4 against the first merge |

Three ranked placements and one lead are the cheap version; six and two leads the good one. Stop after one merge.
A merge cures local faults (a part off its pin, turned wrong) in about 5 of 6 cases and floorplan faults (a rail that
crosses the board, a wide loop) in about 1 of 3: look for a candidate whose floorplan is right. The judges caught 16 of
16 known-worse placements and called 6 of 6 harmless changes ties; they see the placement only, not the routed board.

Setup, from the repo root, in each shell (the judge steps need `LAYOUT_BOARD`; keep run names out of the path `W`):

```
export LAYOUT_BOARD=<pack> W=<absolute work folder outside the repo>; export RUNS=$W LAYOUT_RUNS=$W
export NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1; L=tools/layout/layout.sh
```

## 1. Placers (3, or 6 for a board that matters; about 150-200 k tokens and 12-20 min each)

```
for n in A1 A2 A3; do mkdir -p $W/$n/runs $W/$n/tmp; sed "s#{D}#$W/$n#g; s#{REPO}#$PWD#g; s#{PACK}#$LAYOUT_BOARD#g" \
  skills/layout-placement-team/placer_prompt.md > $W/$n/prompt.txt; done
```

Start one agent per folder: `Read <W>/A1/prompt.txt and follow it exactly.` Each uses the `layout-placement` skill in
its own runs folder and its own tmp, and leaves `final_moves.txt` and `NOTES.md`. The limits that were used are in the
prompt: 4 `place` runs, `block` twice, no routing, no search program, one hour. All get the same prompt.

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
- **Do not polish one placement instead.** A review round cures the faults it names and still ends about level with the
  best of several first tries; a merge beat it 12-0.
- **Do not turn the judges' faults into more rules for the placers.** Nine placements made with 230 words of such
  rules, against nine made without them, won 7 pairs, tied 3 and lost 17.
- **Do not merge unranked placements.** On one board the lead then picked the wrong base.
- **Do not average.** A part halfway between two good spots serves neither. Whole blocks move over, or nothing.
- Do not judge a pair in one order only, or rank from numbers alone, or let a placer, a lead or yourself be the judge.
- Do not resume a finished agent for the next step: it is no longer blind.
