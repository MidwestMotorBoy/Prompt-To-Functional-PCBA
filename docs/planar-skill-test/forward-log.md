# Skill and tool log

No tool was changed (`diff -r` against a copy taken at the start is empty). Workarounds live in `work/`.

## Serious

1. **A hosted bias winding collides with any other winding that has an inside joint, and the skill does not say so.** SKILL.md section 3 offers `"BIAS": {"with": "P", ...}` with no limit except the spiral pair. With a secondary of 2 + 1 turns, all five first candidates failed: `In3.Cu: winding BIAS is 0.000 mm from via of joint S1, needs 0.50`. The bias track next to the leg uses a fixed `yi` (`by = yi + b / 2` in `section()`) and does not step round foreign vias, though the main turns do. Workaround: secondary as one turn per layer. This limit steered the whole design. The skill should say: "with a hosted bias, every other winding must be one turn per layer".
2. **`ilim` gives nonsense for a forward converter.** `loss()` computes `B = L x ilim / (N x Amin)` for every topology. In a forward the primary current is mostly reflected load, which makes no flux. Probe with `"ilim": 8` (`cand/probe.json`): 726 mT and the warning "at the current limit the flux is over 80 %"; the real peak is 94 mT. SKILL.md step 2.2 ("at the current limit and not only at full load") says the same without exception, and adds "never ignore a warning". I left `ilim` out.
3. **`"bias"` is silently ignored outside flyback.** The documented op.json key does nothing for `forward`: a probe with 3 A of bias current gave `"BIAS": 0.0` and no warning. I drew the current by hand (`heat_board.py`, `loss_with_bias.json`): 1 mW at 30 mA, harmless here, wrong for a real auxiliary output.
4. **No help with the bias voltage over the input range.** The skill gives turns only ("a 12 V bias comes out as 10 or 15"). How it is rectified decides whether 9 to 14 V is possible: on-time peak follows Vin, off-time peak follows 1/(1-D), peak to peak is flatter, a choke gives a constant. I derived all of it by hand. It belongs in `waveforms.md`.
5. **Start-up and transient flux check is missing for the forward.** Step 2.2 asks for the full-pulse check on "hard-switched bridges" only. Here one 65 % pulse at 75 V gives 0.56 T, yet `loss` says 94 mT and no warnings. The controller's volt-second limit is a hard requirement the skill never mentions.
6. **`coretest E22/PLT22-3C95` fails on the skill's own main core.** Output: +12.1, +6.3, +6.7, +10.1, +8.0 %, `core test: FAIL: over 10 % off, look for a misread dimension`. SKILL.md says "0 to +9 %" for E18 "and similar for E22"; the payoff README says "within 9 %". Either the limit, the claim or the record is wrong. I went on because the gapped-row error is small beside the film tolerance.
7. **The isolation section sends you to a tool that refuses the job.** Section 6: "For anything else [than functional] take the distances from `tools/spacing`". Its README: "basic and reinforced insulation are refused". It serves only the functional case, and all its values are marked provisional. There is no command that answers "how far for 100 V?"; I read `tables.json` by eye.
8. **Core loss at 300 kHz rests on borrowed data.** The E22 `loss_fit` takes `a` from 3C96 on another core and assumes `b`. Between 200 and 400 kHz the core is half to three quarters of the loss at the maker's limit, so the ranking of candidates depends on it. The 3C95 sheet I could reach (dtsheet) reads as scrambled text; I found nothing better.

## Minor

9. **Leakage multiplier.** "Allow 2.5 to 5 times": here 76 nH became 123 nH, 1.6 times. The range comes from tightly interleaved windings; with 0.434 mm P to S the turns dominate.
10. **`check` passes in silence with a thin inside joint.** 3 vias carried 3.6 A rms, over the skill's 1 A a via. The count is printed, the current is not compared. `"rules": {"inner_cols": 4}` fixed it at no loss, but SKILL.md never names that key; it is only in the `wind.py` header.
11. **A hosted bias beside three turns** shrank the primary to 0.19 mm on E22 (5:4 and 5:3 with default `inner_cols`). The message names the width, not the cause. `inner_cols: 2` rescued 5:4.
12. **`"to": "in"`**, needed for a 2 + 1 winding, is missing from SKILL.md, which only says "An odd count is a pair of different sizes".
13. **Time.** "`loss --quick` (about 25 s each)": nine candidates with ten points each took 4 min 56 s, three at a time.
14. **`footprint` and the picture are mirrored.** The picture has +y up, KiCad +y down, so terminals at the top of `T_ACF.png` are at the bottom of the board. Nothing warns of it.
15. **No board template.** Section 5 describes pours, `.kicad_pro`, `.kicad_dru` and stack-up in words and points to example boards that are absent here. I wrote `make_board.py` and `finish.py` from scratch. The keep-out opens only 2 mm past each pad, so pours must leave straight out; the skill does not say that. A 40-line generic script in `tools/planar` would save every user this.
16. **`heat3d.py` job examples** (`heat.sh`, `heat_job.py`) are in the same absent designs. The docstring was enough, but copying watts from `loss` into the job had to be scripted (`heat_board.py`).
17. **KiCad's DRC does not see a bridged slit**, as the skill warns. Confirmed: only a missing-library warning on the copy (after its keep-out was removed), while `drawn.sh` failed correctly. That advice (trap 15) is good.
18. **P to core to S** (0.28 mm here) is less than the 0.5 mm asked on a layer. `check` prints the parts but passes unless you know to add `core_mm`.
19. **Bought part.** Step 0 asks for one with the same ratings, but no tool or list helps; web search found the Coilcraft part. `cores.json` prices are in CAD, ZAR and EUR for one core set.
20. **Price and stock** in `cores.json` for the E half and plate matched the DigiKey pages. `selftest` passed in 46 s.
