# Averaged converter models

Every model has `NAME`, `PARAMS` (name -> unit and meaning), `deck(p, analysis="loop"|"startup", fstart, fstop)` and
`validity(p, op)`. The `loop` deck prints its operating point as `RESULT` lines and writes `loop.txt` (T from
Middlebrook voltage injection) and `plant.txt` (control-to-output). `startup` runs a large-signal start and prints
`vmax`, `ipkmax`, `vend`, `tss`. `validity()` returns `valid`, `margin` and `why`. The decks are plain ngspice text.
The known-answer tests are in `tests/ka_models_ccm.py` (run `python3 tools/sim/sim.py selftest`).

All three new models share the following:
- **Power stage.** An averaged switch with the inductor current as a state. The diode interval
  `d2 = min(1-d, 2*L*fs*iL/(v_on*d) - d)` comes from Sun, Mitchell, Greuel, Krein and Bass, "Averaged modeling of PWM
  converters operating in discontinuous conduction mode", IEEE Trans. Power Electronics 16(4), 2001. In CCM this is
  Erickson's averaged switch (R. W. Erickson and D. Maksimović, *Fundamentals of Power Electronics*, 2nd ed.,
  ch. 7), which is the same as Vorperian's PWM switch in CCM. In DCM the inductor current cannot go negative.
- **Inductor resistance.** It has a floor of `DCR_MIN` = 0.1 mΩ. With no resistance at all, Vin, L and the switch's
  voltage source form a loop of voltage sources, and the DCM operating point does not converge.
- **Operating-point guard.** The `loop` deck prints `vl`, the DC voltage across L. `validity()` rejects an
  operating point with |vl| > 1e-3·Vin. When gmin and source stepping fail, ngspice falls back to a "transient op"
  that is not a DC solution, and the deck has no other way to tell.

## boost_pcm_ccm: boost, peak current mode, CCM

**Equations used** (Ri = `rs`, Se = `sramp` in V/s referred to the sense pin, vcs = (Vc − Vc0)/A, m1 = Vin/L,
Sn = Ri·m1, Dss = 1 − Vin/Vout):

    d = min(vcs − Ri·iL·He + Ri·m1·Dss·Ts/2,  vcs) / ((Sn + Se)·Ts)       (second term: DCM, valley at 0)
    He(s) = 1 − s·Ts/2 + s²/ωn²,  ωn = π·fs   (Qz = −2/π)

- **Linearised form.** This is Ridley's model, d = Fm(vcs − Ri·He·iL + kf·vin + kr·vout), with Fm = 1/((Sn+Se)Ts),
  kf = Ts·Ri/(2L) and kr = D'²·Ts·Ri/(2L). Ridley's own sign convention puts the minus inside kf and kr.
- **Sampling term.** He(s) is built from the inductor voltage (s·iL = vL/L) and its derivative (a 1 F capacitor
  into a 0 V source).
- **fs/2 double pole.** Closing the current loop gives a double pole at fs/2 with Qp = 1/(π(mc·D' − 0.5)),
  where mc = 1 + Se/Sn.
- **Other effects.** The RHP zero, the ESR zero and the output pole come from the averaged switch itself.
- **Error amplifier and injection.** Same as boost_pcm_dcm: a gm stage with Ro and Rc+Cc(+Cp) on VC,
  T = −V(fb)/V(fbx), and plant = V(out)/V(vc).

**Sources:** R. B. Ridley, "A new, continuous-time model for current-mode control", IEEE Trans. Power Electronics
6(2), 1991. Ridley, *Power Supply Design*, vol. 1 (control). Tan and Middlebrook, "A unified model for
current-programmed converters", IEEE TPEL 10(4), 1995 (the same sampling effect, written as a high-frequency pole).
Erickson and Maksimović ch. 12.

**Known answers:**
- The deck matches the exact solution of the equations above to 0.001 dB at 100 Hz to fs/2.
- It is within 0.06 dB / 0.8° of Ridley's factored boost formula,
  Gvc = (R·D'/2Ri)·(1+s·C·Resr)(1 − s·L/(R·D'²))/(1 + s·R·C/2)·Fh(s), from 10 kHz to fs/2. Below the output pole
  that formula is about 1 dB high, because it drops kf and kr.
- The measured peaking at fs/2 equals Qp within 1 % for Qp = 0.76, 2.5 and the unstable case.

**Validity:**
- CCM: iL > ΔI/2 and d2 = 1 − d, checked from the operating point.
- mc·D' > 0.5. Otherwise the poles are in the right half plane: subharmonic oscillation, `valid` = False.
  `qp` and `subharmonic_risk` (Qp > 2) are also returned.
- The duty must be off its clamps.
- `margin` = min(CCM ripple margin, mc·D' − 0.5).
- In DCM the model says it is not valid. Use boost_pcm_dcm there.

**Leaves out:**
- Losses other than the inductor resistance (no switch Rds or diode drop).
- Leading-edge blanking and minimum on/off time.
- The sense filter, and the current-sense gain spread beyond A.
- The Vin-to-Vout path is not swept, because the deck holds Vin constant.
- He(s) is a small-signal correction. The startup analysis leaves it out and clamps vcs at `vlim`.
- When Vout ≤ Vin, the diode is taken to conduct for the whole off time, with no diode drop.

## buck_pcm_ccm: buck, peak current mode, CCM

**Equations used:** the same modulator, with m1 = (Vin − Vout)/L and Dss = Vout/Vin. Linearised:
Fm = 1/((Sn+Se)Ts), kf = (D·Ts·Ri/L)(1 − D/2), kr = Ts·Ri/(2L) (Ridley's buck gains).
- In CCM the switch gives v(sw) = d·Vin and i(in) = d·iL.
- In DCM it gives v(sw) = d·Vin + (1−d−d2)·Vout and i(in) = iL·d/(d+d2).
- Soft start: `ss_mode` 'vc' clamps VC as in boost_pcm_dcm; 'ref' makes SS the EA reference.

**Sources:** Ridley 1991. Erickson and Maksimović ch. 12. The factored check formula is Ridley's:
Gvc = (R/Ri)·1/(1 + R·Ts(mc·D' − 0.5)/L)·(1 + s·C·Resr)/(1 + s/ωp)·Fh(s), with ωp = 1/(R·C) + Ts(mc·D' − 0.5)/(L·C).

**Known answers:**
- The deck matches Ridley's equations solved exactly to 0.001 dB.
- It is within 0.06 dB / 0.3° of the factored formula from 10 kHz to fs/2.
- The measured Qp equals the formula for Qp = 0.58 and 2.5. With no ramp at D = 0.66, mc·D' = 0.34 and the model is
  flagged not valid. Note that the loop phase margin in that case is still 95°. Only `validity()` catches it.

**Validity:** the same checks as boost_pcm_ccm. **Leaves out:** the same items as boost_pcm_ccm. Also, there is no
diode-emulation or synchronous-rectifier option: the stage always runs DCM at light load.

## buck_vmc: buck, voltage mode, CCM and DCM

**Equations used:**
- PWM: d = (V(comp) − vvalley)/vramp, clamped to [0, dmax], so Fm = 1/vramp.
- The Sun et al. averaged switch above, valid in CCM and DCM.
- CCM plant: Gvd = Vin·Z/(sL + DCR + Z), with Z = Rload ∥ (ESR + 1/sC) ∥ (compensator input) (Erickson ch. 8).
- DCM plant at low frequency: Gd0 = (2V/D)(1−M)/(2−M) and ωp = (2−M)/((1−M)·R·C), with operating point
  M = 2/(1 + √(1 + 4K/D²)) and K = 2L/(R·Ts) (Erickson ch. 5 and 11).

**Compensator:**
- `ea` = 'opamp' (default). Op-amp with DC gain `aol` and a single pole at `gbw`/`aol`, output clamped to
  [vomin, vomax], with anti-windup diodes in startup only. Z1 = rtop ∥ (r3 + c3) from out to the inverting input,
  rbot to ground, and Z2 = (r2 + c1) ∥ c2 from the inverting input to the output. That is type III; with c3 = 0 it
  is type II.
- `ea` = 'gm'. Transconductance stage with Ro and rc + cc (+cp) on COMP. An optional r3/c3 across rtop adds a
  feed-forward zero.
- Injection is at the EA output into the PWM input (zero to infinite impedance, so the break is exact):
  T = −V(comp)/V(compx), and plant = V(out)/V(compx).
- Startup: SS ramps the reference. An optional peak current limit `ilim` sets the duty at which the peak reaches
  ilim, in CCM or DCM.

**Sources:** Erickson and Maksimović chs. 5, 7, 8, 9 and 11. Sun et al. 2001. V. Vorperian, "Simplified analysis
of PWM converters using the model of the PWM switch", parts I and II, IEEE Trans. AES 26(3), 1990. Type III
compensator: the standard op-amp topology, e.g. Venable, "The K factor", Powercon 10, 1983.

**Known answers:**
- The plant and type III loop match the closed forms to 0.001 dB / 0.03°, with finite op-amp gain included, at two
  corners (DCR 0 / Vramp 1 V and DCR 50 mΩ / Vramp 3 V).
- The gm variant matches its own closed form.
- The DCM duty matches the closed form within 0.3 %.
- The DCM plant matches Gd0/(1 + s/ωp) within 0.01 dB. The LC double pole is gone (−91° at 3·f0, against −174° in
  CCM).
- Removing c3 drops the phase margin from 43° to −20°.

**Validity:** `valid` while the duty is off its clamps and the operating point is a real DC solution. `mode` (CCM or
DCM) and `ccm_margin` are reported. `margin` = distance of D from its clamps.

**Leaves out:**
- PWM sampling delay. Natural-sampled trailing-edge PWM adds a little phase near fs/2; this model treats it as ideal.
- Input-voltage feed-forward.
- Op-amp output impedance, slew rate and second poles.
- Switch and diode losses.
- The DCM high-frequency pole of the Sun model is kept, but it was checked only at low frequency.

## boost_pcm_dcm (reference model)

The large-signal DCM energy-balance model. See its module docstring. For a boost that runs CCM at heavy load and DCM
at light load, run both models over the corners: each one marks the corners where it is not valid.
