# tools/sim: circuit simulation gate (ngspice)

A thin command line tool that turns a design's own netlist, a controller card and a small `sim.json` into ngspice
decks, runs them locally, and checks the results against pass rules. It answers questions the intent gate (ratings)
and the layout solvers cannot: is the regulator loop stable at every corner, does start-up overshoot, does every
divider still hit its window with real tolerances, how high does the switch node ring, what does hot-plug do to the
input. **Nothing is sent anywhere**: never run a design through a hosted simulator or a third-party MCP endpoint.

```
apt-get install ngspice                                   # ngspice 42 (Ubuntu 24.04); any 40+ works
python3 tools/sim/sim.py selftest                         # 38 known-answer tests, about 7 s
python3 tools/sim/sim.py gate designs/hvboost             # every check in designs/hvboost/sim.json, about 20 s
python3 tools/sim/sim.py gate designs/hvboost --only loop startup
python3 tools/sim/sim.py gate designs/hvboost --set R204=56k C206=27n   # try values before editing top.py
```

Exit 0 = every hard row passed, 1 = a hard row failed, 2 = a deck or the tool broke (never read 2 as a pass).
Results: `<design>/out/sim/results.json` (one row per check, metric and corner: value, limit, margin, pass, hard,
note) and every deck with ngspice's own output in `<design>/out/sim/decks/` (with `--set`: `out/sim_set/`).
The printed summary gives the worst corner of each metric; warnings (`hard: false`) never fail the gate.

## Checks (`kind` in sim.json)

| kind | what | pass rule (defaults) | file |
|---|---|---|---|
| `loop` | averaged model, Middlebrook injection at the feedback pin, AC sweep at every corner | PM >= 45 deg, GM >= 10 dB, fc <= fs/10, Vout within 1 %, model valid (DCM/CCM as the model needs), Qp at fs/2 <= 2 for CCM current mode | `checks/loop.py` |
| `startup` | the same model, large-signal start with soft start, current limit, EA current limits, over-voltage lockout | peak < a rating or the net's `max_v` (hard), peak < the controller's lockout (warning), settles within 1 % | `checks/startup.py` |
| `spread` | every `expect()` in `constraints.json` plus declared threshold windows, worst case and seeded Monte Carlo | inside the expect's tolerance and any window | `checks/spread.py`, `README_spread.md` |
| `stress` | short switching transients: switch-node turn-off ring with the layout's hot-loop L; input hot-plug with cable L, caps, TVS | peaks under derated ratings; ring overshoot aim (warning); I2t (information) | `checks/stress.py`, `README_stress.md` |

Models (`models/`, equations and sources in `models/README_models.md`): `boost_pcm_dcm`, `boost_pcm_ccm`,
`buck_pcm_ccm` (Ridley sampling term, slope compensation, RHP zero), `buck_vmc` (averaged switch valid in CCM and DCM,
type II/III or gm amplifier), `sw_node`, `hotplug`. Each has known-answer tests against closed forms in `tests/`.

## Controller cards (`cards/<PART>.json`)

The constants a loop model needs that are inside the controller: error-amplifier gm and output resistance, reference
min/typ/max, VC-to-sense gain, current limit, over-voltage lockout, soft-start current. Every value has its data sheet
page and a short paraphrase. A value the data sheet does not give is marked `assumed` and used as a corner, never as
a fact; `spread_policy` holds the assumed spreads of typ-only values. Write a new card from the data sheet page itself
(not a summary). Encrypted or LTspice-only vendor models are not used in the gate: the averaged model plus a card is
the gate; a vendor model run on the owner's PC is an optional confirmation.

## Writing sim.json for a new board

1. Which blocks need it: every regulator with external compensation (`loop` + `startup`), every board (`spread`),
   hard-switched stages and input ports (`stress`). A regulator with internal compensation needs only `spread`.
2. Bind parts by reference (`"cout": "C208+C209+C210"`, `"rload_fixed": "R213+R214||R401+R402"`), never by copying
   values: a change in `top.py` must reach the simulation.
3. Corners: input range, full load and the lightest load the board can have (on-board dividers only), output
   capacitance nominal and DC-bias derated, `"card"` for the controller spreads.
4. A failure that is a design finding stays a failure: fix the design (try with `--set`), do not loosen the limit.
   Record a deliberate exception in the entry's `why`.

Known limits: averaged models hold below about fs/10 (they leave out the DCM inductor pole near fs/pi and switching
ripple); `stress` uses behavioural FET/diode models from limits facts (linear Coss corners, no avalanche); `spread`
uses purchase tolerance only (no drift, DC-bias loss or ageing); typ-only facts are held at typ and said so.
