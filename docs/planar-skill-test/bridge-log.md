# Skill and tool log

Ordered by how much damage each could do. "Did" is what I did instead.

## Wrong or misleading

1. **Core loss ignores the wave shape** (`wind.py loss`). `core_W_typ` depends only on the swing, so 40 V and 60 V both print 0.159 W. In a hard-switched bridge the flux moves in only 46 to 69 % of the period. Improved Steinmetz gives 1.16x at 40 V and 1.67x at 60 V, which moves the worst core point to 60 V. waveforms.md never mentions it. Did: `work/shape.py`; `loss_*.json` are uncorrected, `loss_shape_corrected.json` is right. Fix: compute iGSE in `loss` from the volt-second wave.
2. **`share_of_parallel_layers_200kHz` misleads for a transformer.** SKILL.md: "`solve` prints the share of each; far from equal means you paid for copper that idles." It printed F.Cu 0.26, B.Cu 0.80 (magnitudes, not even adding to 1). That is each winding excited alone, i.e. magnetising current near the gap. With balanced ampere-turns the real split is 0.49 to 0.51. Following the text would have thrown away the best stack. Did: solved it with `zac()` by hand. Fix: print the share under transformer current.
3. **E22's loss exponent looks too low.** It has `"a": 1.45`, "assumed". The maker's 3C96 limits for the E18 set (0.36 W at 100 kHz 200 mT, 0.14 W at 400 kHz 50 mT) with b = 2.6 give a = 1.9. At 250 kHz that is 1.5 times more loss. The E22 row's own `loss_max_W` (1.24 W at 100 kHz 0.2 T, 1.18 W at 500 kHz 0.1 T) implies a = 1.1, so one row is probably misread. Did: used 1.9 for my records; left E22 alone.
4. **"Set the board's copper-to-edge rule to 0.25 mm or less"** fails at 0.25: KiCad measures 0.2487 to 0.2491 mm because `footprint` simplifies the outlines. Did: 0.24.
5. **"pads named J1, J2 are inner joints and get no net"** gives 16 false hole-clearance errors in KiCad 10 (4 vias x 4 layers, "actual 0.0000 mm"). Giving J1 its own net removes them but leaves 3 "unconnected" items, as KiCad does not follow the net-less polygon. Did: net PRI_MID plus the tool change below; DRC is then 0 / 0.
6. **"Bmax_T: material sheet, saturation at 100 C"** gives 0.41 T (at 1200 A/m), but the core set is guaranteed only 0.32 to 0.33 T at 250 A/m. The 80 % warning at 0.328 T happens to land there, with no margin. Did: kept 0.41 for consistency and reported against 0.33.
7. **`window_h`: "leg height of the E half (smallest)"**, yet the E14 and E22 records appear to hold nominal values, and the AL test needs nominal. `check` therefore overstates `room_in_window_mm`. Did: nominal plus a `tolerance_note`. Fix: two fields.

## Missing or could not do

8. **Two spiral pairs in one chain cannot be drawn on this core.** "spirals go in pairs" suggests 2+2+2+2 on four layers works. It stopped with "tabs on end +y are only 0.78 mm wide" and then, for every rule I tried (8 variants on each of E18 and E32), "falls into pieces: too many turns or an inside joint cuts it" or "holds a closed ring". From reading `section()`: the inside joint must sit across the centre leg (the cut is clamped to +-(xi - 0.45)), while `tabs()` pushes the two joints apart by more than the leg is wide. The message names neither cause nor fix. Did: 4+4 turns, each section on two parallel layers. This decided the winding and cost the most design time. The skill should say "one spiral pair per end".
9. **No duty, turns or flux calculator for a bridge.** `design.py` is buck only. The op.json for a centre-tapped bridge has to be invented, including how magnetising current splits between the halves in the dead time. Did: `work/mkop.py`, assuming an equal split. A generator per topology would prevent sign errors.
10. **op.json depends on Lm, which only `solve` gives**, and the skill does not say to go back. My E32 candidate drew "flux swing from the currents (192 mT) and from the volt-seconds (53 mT) disagree" because it used the E18 Lm. Not rerun: the effect is a small copper overestimate.
11. **Nothing on start-up flux, flux walking or a blocking capacitor.** These set the gap in a hard-switched bridge. The gap formula starts from a wanted L, which this converter does not have. Did: chose the film from DC offset tolerance.
12. **`heat` cannot use `core_W_limit`**, though the skill says "Size the cooling for it". `wind.py` hard-codes `core_W_typ`. Did: called `heat3d.run` directly (`heat_bare_*_limit.json`). `heat.json` is the typical, uncorrected case.
13. **Primary to core to secondary distance is not checked** (the skill admits it). Here the sum can be 0.25 mm if the core touches a slot wall. I only reported it.
14. **No board script template.** The skill points to `designs/planarllc/layout/heat.sh` and `make_board.sh`, absent here. Did: wrote `board/make_board.py`, `stackup.py` and `build.sh`. pcbnew saved no .kicad_pro in the container, so the first DRC silently used KiCad's defaults (edge 0.5 mm); I wrote the file by hand.
15. **No picture of a finished board.** "Zoom into every winding terminal on every layer in a render" has no tool. Did: `board/render.py` from `items.json`.

## Unclear, or a guess

16. **Cut-out numbers** came as a bare list ("10.4 min.; 4.25 min.; 13.5 max.; 2.5 min.; 18.5 min.; 21.5 min."). I matched them by the E22 pattern. The plate is 2.4 mm overall with, I assume, a 2.0 mm slot floor; `plate` does not say which it wants. Did: 2.0.
17. **AL test:** +11.7 % at 0.17 mm, over "within about 10 %". `box3d` uses mur 3000, while the closed set's effective value is about 1500; with that it is +7.3 %. `solve` therefore reads high for small gaps, and this film design is one. The test should use the record's own `AL_ungapped`.
18. **"A one-turn spec"** for that test is not supplied. Did: `coretest/run.py`.
19. **`maker_gapped` does not exist for 3C95.** Used the 3C90 rows of the same shape. The skill should say this is fine.
20. **3C95 loss curves** are pictures my web reader could not read, so exponents remain a guess.
21. **`"temp"`** scales only the resistance; `window.py` fixes conductivity at 80 C. Small effect.
22. **`tools/spacing`** marks every value PROVISIONAL. Not used, because the task gives its own distances.
23. `solve` and `loss` print "Transforming over 1000 vertices to C_CONTIGUOUS" on stderr: harmless noise.

## Network and sources

24. The CERN data sheet host refused a direct download from the container (403), so data sheets were read only through the web reader. One reading put a 3C95 loss figure under "400 kHz/50 mT"; the second source showed it belongs to 100 kHz 200 mT at 100 C.
25. E32 record: no cut-out drawing or clamp data found and plate stock not read. Marked COMPARISON ONLY in `cores.json`. Do not build from it.

## Own mistakes

26. My first shape factor was wrong by 2^1.9 (it gave 0.31 to 0.45); caught because the factor must exceed 1 at these duties, then fixed and heat rerun.

## What worked

Selftest passed first time (48 s). `check` never passed a bad winding here. On a sabotaged board `short_check` found the bridged turn on four layers and KiCad's DRC did not.

## Tool changes

`cores.json`: records `E18/PLT18-3C95` and `E32/PLT32-3C95` added, existing records unchanged.

`wind.py`, `footprint()`: one pad bar over the vias of an inside joint (only when the joint uses an outer layer):

```diff
334a335,337
>         for n, v in s.nodes.items():                        # one bar over the vias of an inside joint, so that the rule check sees them joined (give J1, J2 a net of their own on the board)
>             l = next((l for l in ("F.Cu", "B.Cu") if l in v["layers"]), None)
>             if v["inside"] and l: r = unary_union([Point(z).buffer(VP / 2 - .01) for z in v["vias"]]).bounds; o.append('\t(pad "%s" smd rect (at %s %s) (size %s %s) (layers "%s") (zone_connect 2))' % (num[n], q((r[0] + r[2]) / 2), q((r[1] + r[3]) / 2), q(r[2] - r[0]), q(r[3] - r[1]), l))
```
