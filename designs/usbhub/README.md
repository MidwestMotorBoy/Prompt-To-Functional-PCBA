# USB Hub: a test-set board whose hard part is high-speed pairs

Made 2026-12-27 for the layout test set, at Logan's request: "experiments with high-speed differential pairs ... have
the challenge be to implement a USB hub". This folder is the circuit as code and its checks. The layout pack is
`tools/layout/boards/usbhub` (start board: five connectors and four holes placed); the laid-out board is in `layout/`.
**Nothing has been ordered or built.**

What makes this board different from the others: **five 90 ohm USB 2.0 high-speed pairs (480 Mbit/s)**, one from a
USB-C receptacle and four from USB-A receptacles, each through a flow-through ESD array into one 0.5 mm pitch QFN.
At 480 Mbit/s the edges are about 500 ps, so a run longer than about 15 mm behaves as a transmission line: width,
gap, the reference plane, skew and vias matter, which they did not on the full-speed USB Dev board. There is no
switching converter (zero hot loops) and no current above 0.5 A.

## The prompt (as assumed)

> A bus-powered four-port USB 2.0 high-speed hub: USB-C upstream, four USB-A downstream along one edge, per-port
> power switching with over-current flags, ESD protection at every connector, about 70 x 40 mm (now 80 x 42 mm), 4 layers (F.Cu, In1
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
  - CRFILT (14) and PLLFILT (34): 10 nF "as close to the pin as possible, without vias" plus 100 nF each, never tied
    (data sheet DS00001692 table 3-2 p.14: up to 0.1 uF; the two together are 0.11 uF nominal).
  - RBIAS (35): 12.0 kohm 1 % to ground. 24 MHz crystal with two 18 pF capacitors (no external feedback resistor).
  - RESET_N from a supervisor, not an RC (the checklist advises against an RC): TPS3839G33 on 3V3. It trips at
    3.003 V at least, above the hub's 3.0 V minimum supply.
  - Bus-powered: VBUS_DET tied to VDD33 through 10k; upstream VBUS through a 3 A ferrite bead with no bulk on the
    cable side and 4.7 uF on the regulator side.
  - Straps: CFG_SEL1 = 1 (10k up), CFG_SEL0 = 0 (100k down): default configuration, bus-powered, individual port
    power switching and sensing. NON_REM1 = NON_REM0 = 0 (100k down): every port removable. BC_EN (on the PRTPWR
    pins) not pulled up: battery charging off.
  - PRTPWR1-4 drive active-high enables, OCS_N1-4 read active-low fault flags: TPS2054B quad switch, 10k pull-ups.
- **Differences from the checklist, each on purpose:** 47 uF ceramic per downstream port instead of 150 uF (open
  item 3); shields tied straight to GND instead of a chassis net with a link part (open item 4).
- USB: USBLC6-2SC6 at every connector, wired flow-through. No series resistors on the data lines (the USB2514B has
  its terminations inside). Rd 5.1k on each CC pin: the hub is a 5 V sink with no PD.
- Power: VBUS -> 3 A bead -> 5V -> AP7361C (3V3) and the TPS2054 (four port VBUS rails). Operating point: hub
  0.16 A on 3V3 (data sheet DS00001692E table 6-4: 85 mA with one high-speed port, 25 mA for each further one), at
  most 0.5 A from the cable in all. That leaves about 0.34 A for the four ports together, less than four devices of
  100 mA. Each TPS2054B switch limits at 0.7 to 1.3 A and flags after 4 to 15 ms, so a shorted port can pull more than
  the host port allows before the hub cuts it off.
- Board: 80 x 42 mm, four M2 holes in the corners, 4 layers (JLC04161H-7628, the same template stack as USB Dev). Four
  USB-A **receptacles** (GCT USB1046-GF-0190-L-B-A, SMD signal pins, plated shell legs) along the top edge, 17 mm apart,
  footprint edge line on the board edge. Port 4 is at the left of the drawing, port 1 at the right (port 1 is at the left
  for a person who looks into the ports). USB-C on the **right** edge in the lower half.

## Circuit (75 parts, 41 nets, three blocks in `top.py`)

| Block | Parts |
|---|---|
| Upstream (1xx) | USB-C 16-pin receptacle (HRO TYPE-C-31-M-12), 2 x 5.1k Rd, USBLC6-2SC6, 3 A ferrite bead, AP7361C-33E with 4.7 uF in and out, green LED + 1k, 5 test points (GND x2, VBUS, 5V, 3V3) |
| Hub (2xx) | USB2514B, VDDA33 bead, 4 x 10 nF VDDA33, 2 x 10 nF VDD33, 2 x 4.7 uF bulk, CRFILT and PLLFILT 10 nF + 100 nF each, 12k RBIAS, 24 MHz crystal (3225) + 2 x 18 pF, TPS3839 supervisor + 100 nF, five strap resistors, 4 test points (VDDA33, RESET_N, SCL, SDA) |
| Downstream (3xx) | TPS2054B quad switch + 2 x 100 nF, 4 x 10k fault pull-ups; per port: USB-A receptacle, USBLC6-2SC6, 47 uF + 100 nF on the port's VBUS, two test points (switch enable PRTPWR, port 5 V) |

Layout facts declared in the code (written to `out/constraints.json`): currents (VBUS and 5V 0.5 A, 3V3 0.16 A,
each VBUS_DNx 0.5 A), sensitive nets (XTALIN, XTALOUT, RBIAS, PLLFILT), every decoupling capacitor's pin
(`serves`), heat (U102 0.31 W). **Hot loops: none.**

Budgets and layout rules (`budgets.json`): 64 rules, 19 hard. Per pair (five pairs): hard skew 3.8 mm, 4 vias per
net, 90 ohm +-15 % along 60 % of the length; soft skew 1.27 mm (TI SPRAAR7 Appendix A), 2 vias, side by side at the
class gap along 60 %, 90 ohm along 80 %, plane under every track, nothing cutting the plane under it, ESD array first
on the line with its ground via, and no other pair within 0.76 mm (SPRAAR7 3.4). Crystal recipe, RBIAS, and CRFILT /
PLLFILT 10 nF within 1.5 mm (hard).

## What was run

| Stage | Command | Result |
|---|---|---|
| Circuit as code | `./build.sh` (kernel of `spikes/01-blocks-as-code`) | 75 parts, 41 nets |
| Intent gate | in `build.sh` (`limits/`, `limitsmap.json`) | no findings; waivers printed (the ESD arrays' 5.25 V working voltage against 5.5 V VBUS; connectors and test points) |
| Drawn sheets | in `build.sh` | KiCad's netlist of the 3 sheets equals the code netlist, 0 differences; `out/sheets/usbhub.pdf` |
| ERC | in `build.sh` | 0 errors. `symbols/usbhub.kicad_sym` holds three stock KiCad symbols with the supply-feeding pins typed power_out (USB-C VBUS and GND, the ferrite bead's far side, the TPS2054's four outputs) |
| Start board | `./make_start_board.sh` | 5 connectors and 4 holes placed, 70 parts parked; pin/pad check clean |

To rebuild: `SYMBOL_DIRS=<KiCad symbols folder> ./build.sh`, then `./make_start_board.sh`; the layout: `layout/rebuild.sh`.

## Layout (`layout/usbhub.kicad_pcb`)

The hub is turned so that its downstream pins face the ports in the receptacles' own order. All five pairs run on F.Cu
over the In1 ground plane with no via and no crossing; that is why the USB-C receptacle sits on the right edge.

| | this board | board before the review |
|---|---|---|
| Size | 80 x 42 mm | 72 x 42 mm |
| Unconnected / DRC errors | 0 / 0 | 0 / 0 |
| Rules met, hard and soft | 19 of 19, 40 of 45 | 19 of 19, 40 of 45 |
| Vias per downstream data line | 0 | 2 |
| Copper loss at the declared currents | 0.021 W | 0.017 W |

Soft rules not met: the four "0.76 mm to the next pair" rules, only at the hub's 0.5 mm pins where the pairs start side by
side, and C212 (PLLFILT 100 nF) at 3.35 mm from its pin instead of 3 mm. Computed skew: downstream 0.02 mm at most,
upstream 1.13 mm.

## Changes 2026-12-27 after review

| Finding | What was done |
|---|---|
| C1 / L1 USB-A parts were plugs | Real receptacles, C6307429, KiCad footprint; edge line on the board edge; ESD arrays, port parts and all pairs laid out anew for the mirrored pin order |
| C2 crystal code was 25 MHz | C70590 (24 MHz, 12 pF) |
| C3 supervisor below the hub's minimum | TPS3839G33DBZR, 3.003 V minimum threshold |
| C4 power budget | Hub 0.16 A, LDO heat 0.31 W, switch limit 0.7 to 1.3 A stated. The bus-powered design itself is unchanged: open item 5 |
| C5 / L6 no test points | 17 test points. None on CRFILT: the checklist asks for that net without vias or extra copper |
| L2 port pitch 15 mm | 17 mm; the board grew from 72 to 80 mm |
| L3 USB-C mouth behind the edge | Body front 0.46 mm in front of the edge, from four public footprints (`tools/review/mating.json`), not from the maker's drawing |
| L4 copper under the USB-C shell | The VBUS link is on B.Cu, outside the shell. CC2 leaves the pads on the board side and runs on B.Cu, so it no longer crosses the shell wall. The short D+ link stays on F.Cu under the shell: moving it needs two vias in the pair |
| L5 vias in the hub pad's paste windows | Eight ground vias between the windows, none inside one |
| Order codes, limits | Codes filled in for all bought parts; limits rewritten from the data sheets with page and quote |
| Second review | C210 and C212 from 1 uF to 100 nF; CC2 moved from under the shell; references that stood nearer to another part hidden; label "0.5A MAX INCL. HUB" |
| Port inrush (verifier's note) | Not changed. 47 uF per port is charged from the 5V node; estimated 72 uC against the 50 uC USB allows. Measure at bring-up |
| Labels, thermal relief | Function at every connector, names at the test points, relief at the connector legs |

## Open items before anyone builds this

The data sheets of the USB2514B, TPS2054B, TPS3839, AP7361C and USBLC6-2 were read (quotes in `limits/`). Nothing on this
board was tested on hardware.

1. **The pair impedance is a field-solver result on an unverified stack.** 0.25 / 0.15 mm on the JLC04161H-7628
   numbers gives 91.3 ohm (`tools/layout/si`); JLCPCB's own calculator was not reachable. At 480 Mbit/s this is
   the first thing to confirm before ordering (JLC's controlled-impedance option).
2. **USB2514B RBIAS, CRFILT, PLLFILT and TEST pins** have no rating in the data sheet: that limits row stays UNVERIFIED.
3. **Port VBUS capacitance:** the checklist asks 150 uF per port; 47 uF ceramic is fitted. A 150 uF electrolytic or
   polymer part per port would need room at each connector.
4. **Shield and chassis:** shields tie straight to GND. The checklist puts shields on a chassis ground joined to
   digital ground through one link part (resistor, capacitor or bead) for EMI flexibility.
5. **Bus-powered limits:** four ports behind one 0.5 A cable. Each switch limits at 0.7 to 1.3 A, so one port can take
   more than the whole budget; the USB 2.0 rule for a bus-powered hub is 100 mA per port. A self-powered option (barrel jack,
   CFG_SEL straps to 00, VBUS_DET divider) is not drawn.
6. **Stock:** the USB-A receptacle C6307429 had 16 pieces in the catalogue snapshot of 2026-12-27; five boards need 22 with
   spares. The supervisor (337) and the quad switch (243) are also low. Look again before ordering.
7. **Footprints not checked against the makers' drawings:** the USB-A and USB-C receptacles (KiCad library footprints).
   The QFN-36 exposed pad, 3.7 x 3.7 mm, is confirmed by the data sheet drawing (DS00001692 p.48). No fiducials are fitted: ask the assembly service.
8. No independent schematic review, no bring-up plan, no firmware (the hub needs none in this strap mode).
