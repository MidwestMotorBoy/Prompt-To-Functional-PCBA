# Bench runner and statistics

Two tools for deciding whether a kit, skill or model change really helps, instead of reading one run per side.

- `bench.py`: plans paired, repeated runs on pinned kit commits, starts them, regrades them with one grader and
  collects one table.
- `stats.py`: paired comparison with intervals, pass@k and pass^k, run-to-run noise, and how many runs a
  difference of a given size needs.

Standard library only. `history.tsv` holds earlier bench results in the same row format (small-board rounds r1 to r4,
Monolith twelfth and thirteenth runs), so they can be compared the same way.

## The protocol

1. **Pin the kit.** Every arm names a commit (`@<ref>`); `plan` resolves it to a full hash and builds each checkout
   with that commit's own `make_checkout.sh`. Other threads change the kit all the time, so never bench "main".
2. **Pair.** Every arm runs on the same boards, with the same prompt (its sha256 is in the manifest), the same caps,
   and in the same wave as its pair, so both sides of a comparison share the machine at the same time. Waves are
   shuffled with a fixed seed.
3. **Repeat.** Three runs per arm and board is the minimum for a run-to-run noise figure. The runs-needed lines in
   `STATS.md` say how many more a given difference needs.
4. **One grader.** The lead regrades every final board with one repository commit (`grade`, which writes the
   grader commit beside each grade). Never mix grades from before and after a grader change, for example the
   multilayer thermal model on PR 31: regrade both arms instead.
5. **Report intervals, not means.** A change is kept only when its 95 % interval on these boards excludes zero in
   the right direction, and the gate's pass^3 did not fall.
6. **Leak scan.** Run `leakscan.py` on every checkout against the repository and the earlier finished boards of
   the same design before starting (see below).

## Quick start

```
cd docs/layout-bench/runner
python3 bench.py plan /home/bench/s1 --arms old=agent:opus@6cf407f,new=agent:opus@597d73d --reps 3 --wave-size 6 --seed 1
python3 bench.py show /home/bench/s1 --wave 1        # run ids and prompt files
# agent backend: for each run of the wave
python3 bench.py record /home/bench/s1 <run id> --start now
#   ... the lead starts one Agent per run, all of a wave in one message:
#   "Your task and all its rules are in the file <run dir>/prompt.txt. Read that file first and follow it exactly."
python3 bench.py record /home/bench/s1 <run id> --tokens N --tool-uses N --duration-ms N --status ok --final-run <run>
# cli backend instead: python3 bench.py launch /home/bench/s1 --wave 1
python3 bench.py grade /home/bench/s1 --jobs 2       # after the runs; one heavy job at a time
python3 bench.py collect /home/bench/s1              # runs.tsv, STATS.md, stats.json
```

Arms are `<name>=<backend>:<model>[:<effort>][@<git ref>]`. Backends:

- `cli`: `bench.py launch` starts `claude -p --output-format stream-json --model M [--effort E]
  --max-budget-usd B`, each run pinned to its own cores (`taskset`), with sub-agents and web tools switched off
  (`--disallowedTools Task Agent WebSearch WebFetch`), so the bench rules are enforced, not just asked for. Cost
  is real: `total_cost_usd` and `modelUsage` from the result message. The budget cap is hard. It needs a signed-in
  `claude` or an API key. The cloud containers have neither, so this backend runs on Logan's PC or any machine
  that has one.
- `agent`: the lead starts each run with its own Agent tool, as the bench has always done. The usage block the
  Agent tool returns has no cost, and its token figure is about the size of the agent's context at the end (it
  sits near 300 k whether a run took 20 minutes or 2 hours), so it is kept only as `agent_tokens_k`. Wall time
  comes from the newest file the subject wrote, because the Agent tool's duration restarts when the machine
  restarts and the agent resumes. There is no hard cost cap: the prompt's caps and wall time are the only limits.

## Leak scan

```
L=docs/layout-bench/leakscan.py
for d in /home/bench/s1/*/*/; do b=$(basename $d)
  python3 -I $L $d/repo --repo=$PWD $(for f in /mnt/project-files/testset/suite/r*/$b/moves.txt; do echo $f:old; done)
done
```

## stats.py

```
python3 stats.py runs.tsv --a old --b new [--metric pct ...] [--k 3] [--delta 1]
```

For each metric it prints the per-board means and sd, the pooled run-to-run sigma, and the paired difference
B - A blocked on board, with:

- a 95 % t interval for these boards. Run-to-run noise is the only noise; it is pooled over all arm-board cells.
  With 1 to 3 runs per cell this is the honest one: a bootstrap of so few runs is far too narrow;
- with 5 or more boards, a bootstrap interval over boards: would the gain carry to other boards like these;
- an exact sign-flip p over boards. With 5 boards its smallest possible value is 0.0625, so it can never show
  significance alone;
- runs per arm per board needed to see a difference of 0.5, 1, 2 or 3 points at 80 % power.

For the gate it prints pass rate, pass@k (at least one of k runs passes) and pass^k (all k pass), unbiased from c
passes in n runs, averaged over boards. pass^k is the one that matters for a flow people rely on.

Higher is better for `pct` and `total`; lower is better for the margins (`loop`, `loss`, `rise`, `noise`) and for
`minutes`, `tool_uses` and `cost_usd`.

The pooled sigma assumes both arms are about as noisy. When one arm is much steadier (Opus 5.6 on Monolith: sd
0.55 against 2.99), the interval is a little too wide for that arm and a little too narrow for the other.

## Studies run with this runner

- [kitab1](kitab1/FINDINGS.md) (2026-12-26): kit 6cf407f vs 597d73d, Opus 5.5, 5 small boards x 3 repeats. No measurable difference (-0.14 points, 95 % interval -1.4 to +1.1); all 30 runs pass; run-to-run sigma 1.6 points.
- [Outside benchmarks](outside/FINDINGS.md) (2026-12-28): Opus 5.6 on PrimePCB (4 of 5 scorable boards pass, one attempt each, boards picked by hand) and the pcba-bench fab check on our boards.
