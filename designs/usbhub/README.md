# USB Hub: a test-set board whose hard part is high-speed pairs

Made 2026-12-27 for the layout test set, at Logan's request: "experiments with high-speed differential pairs ... have
the challenge be to implement a USB hub". This folder is the circuit as code and its checks. The layout pack is
`tools/layout/boards/usbhub`. It is a clean start: only the five connectors and the four holes are placed.
**Nothing has been ordered or built.**

What makes this board different from the others: **five 90 ohm USB 2.0 high-speed pairs (480 Mbit/s)**, one from a
USB-C receptacle and four from USB-A receptacles, each through a flow-through ESD array into one 0.5 mm pitch QFN.
At 480 Mbit/s the edges are about 500 ps, so a run longer than about 15 mm behaves as a transmission line: width,
gap, the reference plane, skew and vias matter, which they did not on the full-speed USB Dev board. There is no
switching converter (zero hot loops) and no current above 0.5 A.

## The prompt (as assumed)

> A bus-powered four-port USB 2.0 high-speed hub: USB-C upstream, four USB-A downstream along one edge, per-port
> power switching with over-current flags, ESD protection at every connector, about 70 x 40 mm, 4 layers (F.Cu, In1
> GND plane, In2 mixed, B.Cu), all parts on top, JLCPCB-buildable footprints.

Nobody was asked the questions a requirements stage would ask, so these answers are assumed. To change one, edit
`top.py`:

- **Hub controller: Microchip USB2514B** (QFN-36 6 x 6 mm, 0.5 mm pitch, KiCad symbol `USB2514B_Bi`). Chosen over
  the FE1.1s and CH334 because its vendor publishes a schematic checklist that could be read in this session, and
  because its pin-out puts all four downstream pairs on one side of the package (pads 1-9) and the upstream pair on
  the next side (pads 30-31). The circuit follows Microchip's **USB2514B QFN schematic checklist (Rev A)**, read
  through a web fetch on 2026-12-27:
  - VDDA33 (pads 5, 10, 29, 36) through a ferrite bead from 3V3, 10 nF at each pin, 4.7 uF bulk on each side of the
    bead; VDD33 (pads 15, 23) 10 nF each.
  - CRFILT (14) and PLLFILT (34): 10 nF "as close to the pin as possible, without vias" plus 1 uF each, never tied.
  - RBIAS (35): 12.0 kohm 1 % to ground. 24 MHz crystal with two 18 pF capacitors (no external feedback resistor).
  - RESET_N from a supervisor, not an RC (the checklist advises against an RC): TPS3839 on 3V3.
  - Bus-powered: VBUS_DET tied to VDD33 through 10k; upstream VBUS through a 2 A ferrite bead with no bulk on the
    cable side and 4.7 uF on the regulator side.
  - Straps: CFG_SEL1 = 1 (10k up), CFG_SEL0 = 0 (100k down): default configuration, bus-powered, individual port
    power switching and sensing. NON_REM1 = NON_REM0 = 0 (100k down): every port removable. BC_EN (on the PRTPWR
    pins) not pulled up: battery charging off.
  - PRTPWR1-4 drive active-high enables, OCS_N1-4 read active-low fault flags: TPS2054B quad switch, 10k pull-ups.
- **Differences from the checklist, each on purpose:** 47 uF ceramic per downstream port instead of 150 uF (open
  item 3); shields tied straight to GND instead of a chassis net with a link part (open item 4).
- USB: USBLC6-2SC6 at every connector, wired flow-through. No series resistors on the data lines (the USB2514B has
  its terminations inside). Rd 5.1k on each CC pin: the hub is a 5 V sink with no PD.
- Power: VBUS -> 2 A bead -> 5V -> AP7361C (3V3) and the TPS2054 (four port VBUS rails). Operating point: hub 0.12 A
  on 3V3 (UNVERIFIED: about 0.1 A for the USB2514B with four high-speed ports active, from memory), at most 0.5 A
  from the cable in all.
- Board: 72 x 42 mm, four M2 holes, 4 layers (JLC04161H-7628, the same template stack as USB Dev). USB-C on the left
  edge in the lower half, four USB-A receptacles (CNCTech 1001-011-01101, SMD signal pins, plated shell legs) with
  their mouths at the top edge, 15 mm apart.

## Circuit (58 parts, 41 nets, three blocks in `top.py`)

| Block | Parts |
|---|---|
| Upstream (1xx) | USB-C 16-pin receptacle (HRO TYPE-C-31-M-12), 2 x 5.1k Rd, USBLC6-2SC6, 2 A ferrite bead, AP7361C-33E with 4.7 uF in and out, green LED + 1k |
| Hub (2xx) | USB2514B, VDDA33 bead, 4 x 10 nF VDDA33, 2 x 10 nF VDD33, 2 x 4.7 uF bulk, CRFILT and PLLFILT 10 nF + 1 uF each, 12k RBIAS, 24 MHz crystal (3225) + 2 x 18 pF, TPS3839 supervisor + 100 nF, five strap resistors |
| Downstream (3xx) | TPS2054B quad switch + 2 x 100 nF, 4 x 10k fault pull-ups; per port: USB-A receptacle, USBLC6-2SC6, 47 uF + 100 nF on the port's VBUS |

Layout facts declared in the code (written to `out/constraints.json`): currents (VBUS and 5V 0.5 A, 3V3 0.12 A,
each VBUS_DNx 0.5 A), sensitive nets (XTALIN, XTALOUT, RBIAS, PLLFILT), every decoupling capacitor's pin
(`serves`), heat (U102 0.23 W). **Hot loops: none.**

Budgets and layout rules (`budgets.json`): 64 rules, 19 hard. Per pair (five pairs): hard skew 3.8 mm, 4 vias per
net, 90 ohm +-15 % along 60 % of the length; soft skew 1.27 mm (TI SPRAAR7 Appendix A), 2 vias, side by side at the
class gap along 60 %, 90 ohm along 80 %, plane under every track, nothing cutting the plane under it, ESD array first
on the line with its ground via, and no other pair within 0.76 mm (SPRAAR7 3.4). Crystal recipe, RBIAS, and CRFILT /
PLLFILT 10 nF within 1.5 mm (hard).

## What was run

| Stage | Command | Result |
|---|---|---|
| Circuit as code | `./build.sh` (kernel of `spikes/01-blocks-as-code`) | 58 parts, 41 nets |
| Intent gate | in `build.sh` (`limits/`, `limitsmap.json`) | no findings; 6 waivers printed (the ESD arrays' 5 V working voltage against 5.5 V VBUS; connectors) |
| Drawn sheets | in `build.sh` | KiCad's netlist of the 3 sheets equals the code netlist, 0 differences; `out/sheets/usbhub.pdf` |
| ERC | in `build.sh` | 0 errors. `symbols/usbhub.kicad_sym` holds three stock KiCad symbols with the supply-feeding pins typed power_out (USB-C VBUS and GND, the ferrite bead's far side, the TPS2054's four outputs) |
| Start board | `./make_start_board.sh` | 5 connectors and 4 holes placed, 53 parts parked; pin/pad check clean |

To rebuild: `SYMBOL_DIRS=<KiCad symbols folder> ./build.sh`, then `./make_start_board.sh`.

## Open items before anyone builds this

No datasheet PDF was read; the checklist is the only vendor page read. Every limit is marked UNVERIFIED in its file.

1. **The pair impedance is a field-solver result on an unverified stack.** 0.25 / 0.15 mm on the JLC04161H-7628
   numbers gives 91.3 ohm (`tools/layout/si`); JLCPCB's own calculator was not reachable. At 480 Mbit/s this is
   the first thing to confirm before ordering (JLC's controlled-impedance option).
2. **USB2514B power figures, absolute maxima and the TPS2054B / TPS3839 limits are from memory.** The TPS3839 variant
   (threshold and delay) must be checked against the USB2514B's reset timing.
3. **Port VBUS capacitance:** the checklist asks 150 uF per port; 47 uF ceramic is fitted. A 150 uF electrolytic or
   polymer part per port would need room at each connector.
4. **Shield and chassis:** shields tie straight to GND. The checklist puts shields on a chassis ground joined to
   digital ground through one link part (resistor, capacitor or bead) for EMI flexibility.
5. **Bus-powered limits:** four ports behind one 0.5 A cable. Each switch limits near 0.5 A, so one port can take the
   whole budget; the USB 2.0 rule for a bus-powered hub is 100 mA per port. A self-powered option (barrel jack,
   CFG_SEL straps to 00, VBUS_DET divider) is not drawn.
6. **Part numbers:** no LCSC code for the USB2514B, TPS2054B, TPS3839, the two ferrite beads, the 47 uF capacitors
   or the USB-A receptacles. Codes for the passives and the crystal (C9006) are from memory. Stock was not checked.
7. **Footprints not checked against drawings:** the USB-A receptacle's position at the edge (its mouth sits 0.5 mm
   beyond the outline), the QFN-36 exposed pad (KiCad's 3.7 x 3.7 mm default).
8. No independent schematic review, no bring-up plan, no firmware (the hub needs none in this strap mode).
