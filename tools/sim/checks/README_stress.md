# `kind: "stress"`: switching-transient stress benches

`checks/stress.py` runs one bench per sim.json entry (`"bench": ...`) over the product of its `corners`, and returns
the usual rows (check, metric, corner, value, limit, limit_text, pass, hard, margin, note). Information rows have
`pass: null` and `hard: false`. Deck generators are in `models/sw_node.py` and `models/hotplug.py`. The known answers
are in `tests/ka_stress.py` (`python3 tools/sim/sim.py selftest`). Each deck takes about 0.1-3 s of CPU.

| bench | what it simulates | hard rows | soft / info rows |
|---|---|---|---|
| `switch_node` | Low-side FET + diode boost cell over 2 switching cycles, started from the operating point (output cap held at vout during the DC solution, inductor at 0 A), turned off at a peak current (the current limit or a load). Ideal gate pulse through the driver resistance, the gate resistor and the FET's internal Rg. VDMOS FET (kp from the Miller plateau, rd for Rds(on)). Coss linear (Co(er)) or a junction fit to `coss_curve`. Diode with Vf, Cj(V), tt. Hot-loop L lumped between the FET die and the output cap. | `vds_peak_V` < derate x V(BR)DSS; `diode_vr_peak_V` < derate x VRRM | `overshoot_V` (vds peak - vout, includes Vf) against an aim; `ring_freq_Hz`; `ipk_A` |
| `hotplug` | A stiff source steps on through the cable L/R and the fuse resistance onto the input node's capacitors (each with ESR/ESL), with the TVS as a breakdown diode. Optional precharge path (the inductor and diode of a stage that is off, into its output caps). 300 us. | node peak < every rating on the node: explicit `ratings` (`PART:PIN` abs max) plus every capacitor on the net, by the voltage in its value | `inrush_peak_A`; `i2t_A2s` (checked against `fuse.i2t_a2s` if given, else reported only); `tvs_peak_A` against Ipp; `precharge_out_peak_V` |

Values: numbers, `Design.resolve()` strings (`R207`, `C208+C209+C210`, `LT3757.INTVCC`), `{"ref": ..., "scale": k}`,
or `limits:<part>/<key>/...`. Ratings: `PART:PIN` (limits abs_max), a capacitor ref, or a number. Corner entries can be
`{"v": value, "label": "..."}`. A full example is in `designs/hvboost/sim.json`. Run only these: `python3 tools/sim/sim.py gate designs/hvboost --only stress`.

Limits of the method:
- **Lumped hot loop.** The whole loop L sits in one place, with no package inductance unless you add it to the value.
  The node is a die node: a probe on the package pins would see less.
- **FET model.** It is not a vendor model. Coss is linear unless a curve is given, and the superjunction FET's very
  nonlinear Coss is not captured from Co(er). Cgd shape is assumed. No avalanche model: a peak above V(BR)DSS is
  reported, not clamped.
- **Turn-off ring.** A clean, almost lossless ring at `I x sqrt(L/Coss)`. Real copper and core losses damp it more,
  so the peak is on the high side.
- **Peak current.** Peak-current turn-off is an open-loop on-time from the L/R closed form. There is no comparator
  delay, no blanking and no slope compensation. When the target cannot be reached in one discontinuous cycle, the
  on-time is capped and the row says so.
- **No startup overshoot.** That belongs to the averaged model.
- **Hot-plug parts.** Capacitors are ideal C + ESR + ESL, with no frequency-dependent ESR. The TVS is a breakdown diode
  with no thermal model. The fuse is a fixed resistor, so it never opens.
