# PD Tap: the second board through the flow

Made 2026-12-10 to find out how much of the prompt-to-PCBA flow is tied to the Monolith board. Everything here was
produced in one cloud session with the repo's own tools. **Nothing has been ordered and nothing has been built.**
Where the flow broke or needed a Monolith-specific workaround: `docs/second-board/FINDINGS.md`.

## The prompt

> I want a small board I can plug a USB-C PD charger into and get a solid 5 V at 3 A on a screw terminal. A
> microcontroller should measure input voltage, output voltage, output current and temperature, be able to switch the
> output off, and talk over I2C or UART. Status LEDs and a button. JLCPCB assembly, parts on one side.

Answers assumed for the questions a requirements stage would ask (nobody was asked; change them in `top.py`):
PD request 20 V (resistor option for 9 / 12 / 15 V); output switched by the MCU and off at reset; no reverse feed;
runs unpowered-safe from a plain 5 V source (output stays off); 58 x 36 mm, four M2.5 holes, connectors on the edges.

## Circuit (60 parts, 38 nets, four blocks in `top.py`)

| Block | Parts |
|---|---|
| PD input | USB-C 16-pin receptacle, TVS2200 flat-clamp TVS, CH224K sink controller (CFG1 open = 20 V) |
| Buck | TPS54302, 10 uH, 10 uF + 100 nF in, 2 x 22 uF out, 100k / 13.3k = 5.08 V |
| Output | 10 mohm shunt + INA180A2 (1.5 V at 3 A), CSD25402Q3A P-FET switch with 1 ms soft start, screw terminal, dividers and NTC to the ADC |
| MCU | AP2112K-3.3, STM32G030F6P6, SWD header, I2C/UART header, two LEDs, button |

## What was run, and the result

| Stage | Command | Result |
|---|---|---|
| Circuit as code | `./build.sh` (kernel of `spikes/01-blocks-as-code`) | 60 parts, 38 nets |
| Intent gate | in `build.sh` (`spikes/02-seeded-faults/intent_check.py`, `limits/`) | no findings; 1 waiver (CH224K VBUS detect pin, open item 1) |
| Drawn sheets | in `build.sh` | KiCad's netlist of the sheets equals the code netlist, 0 differences; `out/sheets/pdtap.pdf` |
| ERC | in `build.sh` | 4 errors, all "power pin not driven" (the drawer puts no power flags on the sheets) |
| Review packet | `tools/review/review_packet.py` | written (`out/review_packet.md`); no independent reviewer was run, see open items |
| First board | `tools/import/netlist_to_board.py` + `place/park.py` | 5 fixed parts and 4 holes placed, 55 parts parked; pin/pad check clean |
| Placement | `layout.sh moves`, `place` (pack `tools/layout/boards/pdtap`) | check 0 FAIL, 3 WARN; 0 DRC errors; planned loss 0.017 W |
| Route | `layout.sh route` | 0 unconnected, 0 DRC errors, 1 minute |
| Cleanup | `layout.sh clean` | still 0 / 0 |
| Grade | `layout.sh grade --hot --no-coup` | gate pass; hot loop 0.69 nH (limit 3.75), first capacitor 0.27 nH; rubric points are not meaningful off Monolith |
| Fab files | `tools/fab/make_fab.sh` | pre-fab gate pass (DRC 0 / 0 refilled, board pads = netlist); gerbers, BOM, CPL, order notes in `fab/` |

Rebuild the layout: `LAYOUT_BOARD=pdtap tools/layout/layout.sh init x example`, then `place`, `route`, `clean`
(2 minutes in all). The board is `layout/pdtap.kicad_pcb`; pictures `fab/pdtap-top.png`, `layout/copper_view.png`.

## Open items before anyone builds this

Datasheet PDFs could not be downloaded in the cloud container (hosts blocked), so facts came from KiCad's library
symbols and from web-page summaries. Each limits file says which numbers are unverified.

1. CH224K: value of R102 (series resistor on the VBUS detect pin) and R101 (VDD feed, 1k) not confirmed against the
   datasheet drawing. The gate flags the pin (13.5 V limit against 21 V); waived in writing in `top.py`.
   R101 is a 1206 rated 0.75 W since 2026-12-26: at 20 V it dissipates about 0.28 W, which an 0603 (0.1 W) cannot
   take. If the datasheet asks for a different value, recheck that power.
2. L201: the part named (SRP7028A-100M) is rated 3.5 A, too little for 3 A out with a 4 to 6 A current limit. Pick a
   10 uH part of 5 A or more with a live stock lookup; the footprint may change.
3. Closed 2026-12-26: D101 was an SMAJ20A, which clamps near 32 V at full surge, above the buck's 30 V input rating
   (itself unverified). It is now a TVS2200 (works to 22 V, clamps at 27.7 V; WSON-6, so the board needs a re-layout).
4. Q301 pin map (drain on pins 1 to 3, source on the tab) is KiCad's library symbol; check against the datasheet.
5. Seven BOM lines have no LCSC number; stock was not checked for any part (no distributor API in this session).
6. 6-layer, 2 oz stack copied from Monolith because the router is fixed to it. This board would be a 4-layer board.
7. Silkscreen references overlap; via-in-pad on power pads (needs filled vias or moving them); CPL rotations unchecked.
8. No independent schematic review, no bring-up plan, no firmware.
