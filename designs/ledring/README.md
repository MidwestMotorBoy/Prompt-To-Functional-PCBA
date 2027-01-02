# ledring: round LED light board, 130 mm, 5 V USB-C

36 white LEDs in three switched groups of 12, for the base of a 3D printed PLA model. Two layers, 1.6 mm, 1 oz, white mask, black print.
Asked for by Logan 2026-12-31. **Nothing has been ordered or built.** All numbers are calculated.

![board](layout/pics/board.png)

## How it works

USB-C 5 V, F1 (1.1 A resettable), then the 5 V pour. Every LED anode sits in that pour. Its cathode, the pad that carries the heat, has its own
copper patch, then its own 100 ohm resistor, then the ring of its group. AO3400A MOSFETs Q1 to Q3 connect the rings to ground when SW1 puts
5 V on their gates. The rings are ordered so that a resistor steps over a ring wherever two would cross; only two short group links run on the bottom.

| | Value | From |
|---|---|---|
| LED current | 20.7 mA at 5.0 V (18.4 at 4.75 V, 22.9 at 5.25 V) | LED curve in the maker's sheet: 2.83 V at 20 mA; fuse about 0.13 ohm |
| Total | 0.75 A, 3.7 W | 36 x the above |
| Resistor heat | 43 mW of 100 mW | |
| Fuse margin | holds 1.1 A at 23 C, 0.92 at 40 C, 0.83 at 50 C, 0.80 at 60 C | SMD1206B110TFT sheet |
| Temperature rise, bare board, still air | 14 C at the warmest spot, 10 C average | tools/copper/thermal.py, good to about 19 %; counts all LED power as heat (light leaving not subtracted) and 0.2 W of copper loss, both too high |
| Inside a closed base | roughly 20 to 25 C above the room | hand estimate: board to inner air as above, about 8 C from the base's outside to the room, 1 to 2 C through 2 mm of PLA. Not simulated: the base's shape is not known |
| Balance | each group: 2, 4 and 6 LEDs on the three rings, centre of light within 2 mm of the board centre | layout/geometry.py |
| Tallest part | USB-C, 3.26 mm; switch 2.3 mm; its shell pins (1.01 mm) end inside the board | makers' drawings |

## Differences from the request

1. LEDs at 132.9 and 227.1 degrees on the outer ring moved 4.2 degrees, to 128.7 and 231.3, to clear mounting holes.
2. LED colour is sold as 6000 K nominal, 5700 to 6500 K. The same maker's 6500 K bin (C210319) runs 6000 to 7000 K. No 2835 part with a proven
   CRI of 80 and a 6000 to 6500 K bin was found in stock.
3. The LED heat vias go to separate patches on the bottom, so the ground pour has 36 windows and two group links in it. It stays one piece.
   The patches change the calculated peak by only about 0.1 C; `make_board.py --no-islands` builds the board without them.
4. The cutout's two inner corners have a 1 mm radius, for the fab's router bit.
5. The USB-C mouth stands 0.46 mm past the board edge into the cutout, as its maker's drawing asks.

## Parts checked against the makers' sheets (2026-12-31)

- LED HL-AM-2835H421W-S1-08-HR3, C210318: 90 mA maximum, CRI 80 minimum, 2.6 to 3.2 V at 60 mA, large pad = cathode, same as KiCad's pad 1. C210318 is the 6000 K order code by JLC's own listing.
- DSHP03TSGER, C3293143: drawing read is KingTek's DSHP03TSGER; the order code is kangshen's part of the same number. ON is away from the printed numbers, so towards the board's centre.
- TYPE-C-31-M-12, C165948; SMD1206B110TFT, C269119; SMF5.0A, C19077497.
- SMF5.0A works to 5.0 V and starts to conduct at 6.4 V; USB may sit at 5.25 V: leakage under 1 mA.

## Open

1. A plain USB-A port or an old computer port may only supply 0.5 A: use a 5 V, 1 A or larger supply.
2. If every LED came from the lowest voltage bin and the supply sat at 5.25 V, the total could reach 0.98 A, and F1 could trip in a hot base.
3. Heat inside the closed base is a hand estimate. Vents, or the 2/3 setting, lower it.
4. JLC's placement preview: check LED, D1, Q1 to Q3, J1 and SW1 rotations. Lead-free HAL is set as the finish.

## Checks

KiCad electrical check 0 errors (two warnings: ground and 5 V have no power flag; the rest say the container lacks KiCad's libraries). Design rules 0 errors,
0 unconnected. Pads against netlist 0 differences. Offline gerber check pass, 8 warnings, all the 0.20 mm ring of the USB-C shell slots (JLC minimum 0.18).

## Rebuild

`SYMBOL_DIRS=<KiCad symbols> ./build.sh`, `layout/make_board.sh`, `layout/heat.sh`, `../../tools/fab/make_fab.sh layout/ledring.kicad_pcb out/netlist.json fab ledring`
