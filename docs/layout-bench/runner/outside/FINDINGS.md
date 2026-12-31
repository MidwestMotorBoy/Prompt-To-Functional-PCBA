# Outside benchmarks: PrimePCB and pcba-bench

Run 2026-12-28. Logan approved downloading and running both graders in the cloud container. Both were read before they
were run, and ran in Docker with no network.

## PrimePCB (evolvent-ai/PrimePCB at 704cfeb, Apache-2.0)

50 two-layer place-and-route tasks. A board passes only if every check passes (DRC, connectivity, exact 3-D fit, path
and loop budgets, SPICE with the layout's R/L/C). Published first-attempt pass rates: best system 52 %, Claude Fable
5.2 20 %, Claude Opus 5.5 12 %.

**Our verifier build.** Ubuntu 25.10 instead of the benchmark's Debian image (`primepcb/build_image.sh`). Checked on its
own reference boards: 9 of 10 pass (0007, 0008, 0012, 0013, 0014, 0021, 0022, 0042, 0048). The 0046 reference fails one
DRC check here (two GNDA zones of equal priority intersect), so **0046 cannot be scored on this build**. The unfinished starting
boards of 0007 and 0013 both fail, as they should.

**Runs.** Opus 5.6 sub-agents, one attempt each, the task's published time limit, no access to the verifier or references.

| task | parts | kit | minutes | checks passed | verdict |
|---|---|---|---|---|---|
| 0007 ideal-diode power OR | 13 | no | 7 | 118 / 118 | PASS |
| 0007 | 13 | skills offered | 11 | 118 / 118 | PASS |
| 0013 boost converter | 15 | no | 17 | 92 / 92 | PASS |
| 0013 | 15 | skills offered | 9 | 92 / 92 | PASS |
| 0008 buck + inductive driver | 20 | no | 28 | 111 / 111 | PASS |
| 0017 instrumentation amplifier | 69 | no | 15 | 275 / 275 | PASS |
| 0042 dual VCA (no published system solved it) | 69 | no | 26 | 268 / 288 | not passed: all 20 SPICE cases stop with "timestep too small" on our copper; the reference simulates |
| 0046 haptic knob (no published system solved it) | 21 | no | 11 | 111 / 118 | not scorable here; the verifier's R/L/C extractor also stopped on our ground copper |

**What this shows**
- Opus 5.6 passes 4 of the 5 scorable boards, 6 of 7 attempts. That is far above the published Claude rates, but it is
  **not a leaderboard number**: I picked the boards (mostly power), one attempt each, a different agent harness and a
  different image. How often published systems passed these particular boards is not in the repository.
- **The kit made no difference because it was not used.** Both agents with the kit read the skills and ran no kit tool:
  it needs a board pack and four layers, and saves in KiCad 10 format. This is not evidence that the kit is
  useless on its own boards; it shows it does not carry over to an arbitrary two-layer board.
- Every agent said it believed its board passed, including the two that did not. Self-reports are not a gate.
- Leak check: in the first four runs no moved part is closer than 1.8 mm to its reference position. The references were on the same machine
  then, and the agents' transcripts were not available to audit. They were moved away before the last four.

**What the agents had to write themselves on every board**, so candidates for the kit: pin-to-pin path length and
layer-change budgets, victim/aggressor gap and adjacent length, a removable-bend search, a STEP solid fit check, layout
R/L/C into ngspice, and a pack-less two-layer mode.

## pcba-bench (2AMLogic/pcba-bench at f64c3c5, MIT)

Prompt-to-fab-files benchmark, scored by three judge models from three vendors. Only its deterministic grader was run.

- **Grader self-test:** 7 of 7 planted faults caught on two published submissions. The eighth needs a parts-catalogue lookup and
  was skipped (no network).
- **Its fab check on our 30 kitab1 boards** (each with its own project file and today's rules): every board fails on one
  item, the annular ring. Our 0.45 / 0.30 mm vias have a 0.075 mm ring and the grader wants 0.10 mm on four layers. I did not
  confirm which figure JLC applies to vias; a via of 0.50 / 0.30 mm would meet both.
- Other findings: hvboost boards break the high-voltage edge distances added after they were made (3 of 6 boards; one
  more has a single clearance error); on one hvboost board the wider clearance splits the HV pour, which leaves one open connection.
- A full scored run is not possible here: it needs judges from three vendors, and the published runs use a logged-in CLI.

Pictures, boards and verifier reports: `/mnt/project-files/layout-bench/primepcb1/`.
