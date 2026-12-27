# `spread`: tolerance worst case and Monte Carlo

`checks/spread.py` (maths in `simlib/tolerance.py`, known answers in `tests/ka_spread.py`) evaluates every
`expect()` in `out/constraints.json`, and any threshold window that sim.json declares, over the tolerances of the
parts and datasheet facts they bind:

- **Worst case**: extreme-value analysis. The expression is evaluated at every vertex of the box of varying inputs
  (exact when it is monotonic in each input; with more than 14 inputs it uses the corner given by the sign of each
  partial derivative). If the Monte Carlo finds values outside the vertices, the row says NOT MONOTONIC and the
  worst case is widened to them.
- **Monte Carlo**: seeded and deterministic (`random.Random("<seed>:<item>")`). Each input is a split normal
  around typ with sigma = (typ - min) / k and (max - typ) / k (k = 3 by default), redrawn when it falls outside
  min..max. The rows give mean +- 3 sigma (clamped to the worst case for skewed inputs, the note says so), and the
  note gives the sample min/max and the share of samples inside the window.
- `gate: "wc"` (default) makes the worst-case rows hard and the MC rows warnings. `"mc"`, `"both"` and `"none"` are
  the other choices.

Rows per expect: `nominal` against target +- tol, then `wc_min`, `wc_max`, `mc_-3s`, `mc_+3s` against target +- tol,
and the same four again against `expects[name].window` when sim.json gives one. Rows per window: `nominal`, the four
range rows if it has `range`, and for each `require` one worst-case row and one MC row (the MC row's value is the
margin, this minus other, mean - 3 sigma).

## Where the numbers come from (each row's note names the source)

- **Parts**: a `%` in the value (`47m 1%`), a `%` in the MPN text (`1206 1 % 360k`), a tolerance letter in a known
  MPN code (UniRoyal `0603WAF1002T5E`, Yageo `RC0603FR-`, `CC0603KRX7R`, Samsung `CL10B102K`, Murata `GRM188R71H104K`,
  Fenghua `0402CG150J500NT`, inductors `...-330MT`), `+-x %` or `tolerance x %` in Notes, the dielectric (C0G 5 %,
  X7R/X5R 10 %, Y5V -20/+80 %), and last the entry's `policy` (`{"R": "1%", "C": "10%", "L": "20%"}`). Only the
  purchase tolerance: temperature drift, DC-bias loss and ageing are not in it.
- **PART.FACT**: limits facts usually hold one value. Bounds are read from the quote only when the numbers stand
  next to each other: `1.569 1.6 1.631 V` (min typ max), `18 to 22`, `0.8 min 1 typ`, in the value's unit or 10^3k off
  (`100 110 120 mV` for 0.1 V). A value that is itself the min or max of such a triple (`VSENSE_MIN`) is held there.
  With no bounds the fact is held at typ and every row that uses it says `typ only`. `facts` in the entry overrides.
- Quotes marked UNVERIFIED stay marked in the note.

## sim.json syntax

```json
{"kind": "spread", "name": "spread",
 "policy": {"R": "1%", "C": "10%", "L": "20%"},
 "mc": {"n": 4000, "seed": 1, "k": 3},
 "gate": "wc",
 "params": {"VBR":  {"quote": "TVS/standoff/SMAJ180A", "label": "VBR", "source": "why"},
            "IFB":  {"card": "LT3757/ea/fbx_bias_a", "min": 0},
            "V3":   {"typ": 3.3, "min": 3.2, "max": 3.4, "source": "ASSUMED +-3 %"}},
 "facts":   {"LT3757.VFB": {"min": 1.569, "max": 1.631, "source": "p.3"}},
 "expects": {"Boost/HV": {"window": [164, 178], "why": "README budget"}, "X/y": {"skip": "why"}},
 "windows": [
  {"id": "ovp", "name": "HV where D202 lifts FBX", "unit": "V",
   "expr": "VBR + VFB * (1 + Rs / Rbot)",
   "bind": {"VBR": "param:VBR", "VFB": "LT3757.VFB", "Rs": "R218", "Rbot": "R212"},
   "range": [190, 240],
   "require": [{"gt": "expect:Boost/HV", "mode": "independent", "label": "regulation max"},
               {"lt": "rating:C208"}, {"lt": "absmax:IPD50R380CE/D"}, {"lt": "net_max:HV"},
               {"lt": "V3 + 0.3", "hard": false, "why": "an expression over this window's bind names"}]}]}
```

Bindings (in `bind` and as `gt`/`lt` values): a part reference; `PART.FACT`; `param:NAME`; `card:CARD/path`
(controller card min/typ/max); `expect:NAME` and `window:ID` (that expression, on the same inputs: a part shared by
both sides is one variable); `rating:REF` / `rating_a:REF` (the `250V` / `2.6A` in a part's value); `absmax:PART/PIN`;
`net_max:NET` (declared max_v); `limit:PART/path/0/max_v` (any number in a limits file, list indices allowed); a
number. Facts come in the fact's own unit, as `kernel.expect()` uses them (`ISENSE_BIAS` is 65, in uA). Parts bound
in an expect whose unit is `pF`, `nF`, `uH`, `kohm` come in that unit.

`mode: "joint"` (default) evaluates this - other on one set of inputs, the right comparison when both sides are on
one board. `"independent"` compares the worst case of each side, the literal "minimum of A above the maximum of B".

## Limits of the method

- Static, DC only: no ripple, transient overshoot, loop dynamics, comparator delay or ringing (other checks own
  those). A threshold window says nothing about how fast the output gets there.
- Monte Carlo treats every tolerance as k-sigma normal and every input as independent. Resistors from one reel, and
  a datasheet min/max that is a test limit rather than a 3-sigma point, make the real spread different.
- The vertex search is exact only for expressions monotonic in each input; the MC cross-check catches the rest only
  as well as N samples can.
- The bounds are only as good as the limits files: a typ-only fact is held at typ, so a row that depends on one is
  optimistic, and says so.
