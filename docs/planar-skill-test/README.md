# Test of the planar-magnetics skill, 2026-12-29

Three fresh Opus 5.6 agents each designed a transformer from `skills/planar-magnetics` and the tools alone. The example boards were kept from them.
Everything is calculated; nothing was built.

| | Flyback | Full bridge | Active clamp forward (retest after fixes) |
|---|---|---|---|
| Task | 18-32 V to 5 V 5 A, bias, 4 layers | 40-60 V to 3.3 V 20 A, a core not in the list | 36-75 V to 12 V 7 A, bias |
| Result | E22, 4 : 1 : 3, 0.85 W | E18, 8 : 1 + 1 on 8 layers, 1.36 W | E22, 4 : 3 : 3 on 6 layers, 1.77 W |
| Leakage, turns alone / finished copper | 40 / 189 nH | 89 / 434 nH | 76 / 123 nH |
| Agent had to change a tool | yes, two-winding layers | yes, 3 lines | no |
| Time | 14 min | 16 min | 27 min |

Loss is at the worst input with the maker's core loss limit, recomputed with the final tool. The flyback report gives less because it was written before core loss followed the wave shape and with a lower exponent.
Checked afterwards: duty, volt-seconds, flux and currents by hand; turns, inductance and resistance of all three boards from their finished copper (`drawn.sh`), all within 15 % of the design.

`*-report.md` and `*-log.md` are the agents' own words. Fixed since: everything in the logs marked serious or misleading, except the items below.

Still open: 3C95 loss data at 200 to 400 kHz is borrowed from 3C96; no tool measures primary-to-secondary distance inside a finished footprint again (the generator checks it); a hosted
bias needs every other winding at one turn per layer; `tools/spacing` refuses basic and reinforced insulation; only rectangular centre legs.
