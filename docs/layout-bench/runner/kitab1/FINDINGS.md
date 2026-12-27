# kitab1: did the kit changes since 6cf407f help on the small boards?

Run 2026-12-26/27. This was the first study through `bench.py`, and the first paired, repeated bench.

## Setup

- **Arms.** `old` = kit 6cf407f (the kit of small-board rounds r3 and r4). `new` = kit 597d73d (main after PR 23).
  That is 40 commits and 59 files of the kit and skills: route plans, per-net-pair clearance in the planner and
  router, `layout.sh nets`, room/MOUTH checks, judge and merge, the placement-team skill, and router join fixes.
- **Subjects and boards.** Opus 5.5 (Agent tool, `model: opus`) on the five small boards, 3 repeats per arm,
  30 runs in all, with the same prompt (suite/prompt.txt, sha256 f29cc9ff...).
- **Waves.** 5 waves of 6 runs. Each wave held whole pairs: both arms on the same board and repeat. 4 cores and
  15 GB were shared.
- **Leak scan.** 0 hits on all 30 checkouts, against the repository and the finished boards of rounds r1 to r4.
- **Grading.** Every final board was regraded by the lead with one grader: repository 597d73d, `grade.sh --hot`,
  run one at a time while no subject was running. This is before PR 31's thermal model, so the `rise` margins
  are on the old sheet model.
- **Restarts.** The machine restarted twice. Agents resumed from PROGRESS.md. Wall times come from file times,
  because the Agent tool's duration restarts on a resume.

## Result

**30 of 30 runs pass the gate** (pass^3 = 1.00 for both arms). **On every measured line, the two kits cannot be
told apart:**

| line | new - old (mean over boards) | 95 % interval, these boards | run-to-run sigma |
|---|---|---|---|
| automatic points, % | -0.14 | -1.38 to +1.10 | 1.63 |
| worst loop / budget | +0.002 | -0.035 to +0.038 | 0.042 |
| loss / budget | -0.006 | -0.060 to +0.047 | 0.070 |
| rise / budget | +0.005 | -0.013 to +0.023 | 0.024 |
| worst pickup / budget | +0.12 | -0.22 to +0.46 | 0.39 |
| minutes | -0.5 | -9.2 to +8.3 | 11.5 |

Full tables: `STATS.md`; one row per run: `runs.tsv`.

- **What this means.** The kit changes since 6cf407f neither helped nor hurt what the small-board grade measures,
  to within about ±1.3 points. They may still help in ways the grade does not see (closing opens, kit messages,
  placement-team use), but on this grade they are worth zero.
- **One real budget miss.** new-r1-hbridge picked up 7.7 mV on SNS_P against a 3 mV budget (ratio 2.58). The
  gate does not cover noise, so the run still passes. Every other run met every budget.
- **Size of difference this design can see.** With sigma 1.6 points and 5 boards, 3 runs per arm detects about
  2 points at 80 % power. 1 point needs 9 runs per arm per board (90 runs for a two-arm study); 0.5 point needs 34.
  Single-run comparisons, as in rounds r1 to r4, can only see about 5 points or more.

## Earlier comparisons, measured again with these numbers

- **Same kit, 10 days apart.** The old arm today against rounds r1 to r3 (Opus 5.5, same layout kit, older grader):
  +0.6 points, interval -0.6 to +1.8. This is drift, and it is inside the noise.
- **Opus 5.6 against Opus 5.5 on small boards.** r4 (one Opus 5.6 run per board) against r1 to r3: +2.2 points,
  interval +0.4 to +3.9. Against today's 15 Opus 5.5 runs instead: +1.7, interval -0.3 to +3.7, which is not
  settled. The direction holds, but the size is soft, because one run per board is not enough.
- **Opus 5.6 against Opus 5.5 on Monolith.** Thirteenth against twelfth run, 3 runs each: total +4.9 of 75,
  interval 0.0 to +9.7, right at the edge. Loss -0.19 W, interval -0.25 to -0.13, settled.

## What the subjects reported (GAPS.md, 30 runs, old / new count)

| gap | old | new |
|---|---|---|
| a `box`/`zone` in copper.txt deletes earlier hand tracks of other nets (docs say planner tracks only) | 11 | 12 |
| the planner leaves every net under 1 A to the router, so the switch node, VIN, HV and 5V come back as power opens on small boards | 11 | 7 |
| the coupling solve never measures most budget victims, yet Noise scores 10/10 | 9 | 7 |
| diff_pair soft rules cannot be met: no pair routing | 9 | 7 |
| `layout.sh hot` or the grade's coupling solve killed for lack of memory (4-6.6 GB per loop); `--jobs 1` needed | 6 | 5 |
| `hcheck` checks against the last `place`, so it is stale after a part move and refuses on a fresh fork | 4 | 6 |
| the router ignores the HV and mid-voltage clearances (hvboost) | 3 | 4 |
| the router ignores `no_cross` areas | 3 | 2 |
| picture review was a self-review (no sub-agents allowed in a bench run) | 15 | 15 |

All are still present on 597d73d. The first four cost the most time across boards.

Boards, grades, GAPS.md and PROGRESS.md of every run: `/mnt/project-files/layout-bench/kitab1/`. Pictures (signal
tracks, F.Cu and In2 copper, old row above new row): `/mnt/project-files/layout-bench/kitab1/pictures/`.
