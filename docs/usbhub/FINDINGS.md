# High-speed pair experiments on the USB Hub test board (2026-12-27)

Logan asked for experiments with high-speed differential pairs, with a USB hub as the challenge on a prototype
board. Read as USB 2.0 High Speed (480 Mbit/s, 90 ohm pairs). Nothing was ordered or built.

## What was made

- **New test board `designs/usbhub`**: USB2514B four-port bus-powered hub, USB-C upstream, four USB-A ports along
  the top edge, USBLC6 ESD at every connector, TPS2054B port switches, AP7361C, TPS3839 reset, 24 MHz crystal.
  58 parts, 72 x 42 mm, 4 layers, five 90 ohm pairs. Circuit from Microchip's USB2514B QFN schematic checklist.
  Intent gate clean, sheets equal the code netlist, ERC 0 errors. `budgets.json`: 64 rules (19 hard), pair limits
  from TI SPRAAR7 (skew 1.27 mm soft / 3.8 mm hard, 2 vias soft / 4 hard, 90 ohm +-15 % along 60 % hard / 80 % soft).
  Layout pack `tools/layout/boards/usbhub` (clean start: only connectors and holes fixed).
- **Pair router (`tools/layout/route/pairs.py`)**: runs may change layer through a via pair with a ground stitch via
  beside it (multi-layer band search, `EROUTE_PAIR_VIAS=1`, on for the usbhub pack only), square skew bumps on the
  shorter line after a run (0.25 mm target), retry with failed pairs first, the pieces outside the coupled run at
  the class track width (set to the 45 ohm single line), a high via price for pair nets in the signal pass, ports
  chosen away from the connector side of an ESD array, a price for running over another net's pour on the layer
  under B.Cu, and hand-drawn pair copper left alone. Six unit tests.
- **Loss model (`tools/copper/roles.py`)**: ferrite beads are series parts; with `IC_PASS_TERMINALS=1` (usbhub
  pack) a chip pin that carries current between power nets (the port switch, the LDO) counts as a series terminal.
  The bench board read 0.001 W before this; the real figure is about 0.07 W.

## Results

| Board | Who drew the pairs | Hard rules | Soft rules | Pair skew (mm) UP / DN1 / DN2 / DN3 / DN4 |
|---|---|---|---|---|
| h1b, Opus 5.5 bench (1 h 10) | Opus, by hand, router pair pass off | **19 / 19** | **35 / 45** | 0.83 / 0.04-0.12 on all four |
| p1 first route (h1b placement, router pairs) | router | 17 / 19 | 24 / 45 | 1.82 / 0.45 / 0.84 / 0.95 / 0.18 |
| p1 second route (after fixes) | router | 16 / 19 | 19 / 45 | 0.71 / 2.52 / 0.71 / 8.68 / 1.76 |

Opus drawing the pairs by hand still beats the router on this board. The router experiments show where:

1. **The hub's pin order is a real layout puzzle.** The USB2514B's pairs come out in the mirror order of the
   connectors, so a direct run needs a crossover. Opus found the trick a person uses: leave the chip away from the
   ports and U-turn on B.Cu, which swaps the lines' sides with no crossover. The first pair pass had no vias and so
   could never do this; with via pairs the router now finds the same U-turn on its own (all five pairs laid on the
   first route, four of five on the second).
2. **B.Cu needs a ground reference under it.** In2 carries 5V and GND pours; a pair on B.Cu over the 5V strip or a
   gap failed the hard "plane under every track" check twice on the first route. Pricing other nets' pours on In2
   fixed it: zero plane failures on the second route. A board pack with pairs on B.Cu should pour GND on In2.
3. **The coupled run is not the whole pair.** The router tunes skew to 0.00-0.10 mm on the run it lays, but the
   grader measures pad to pad, and the signal pass then adds the connector-to-ESD links and chip-end pieces with
   their own vias and lengths. That is where the skew comes back (DN1 1.8 mm left after bumps, 2.5 mm graded) and
   where the extra vias come from (DN2: 5 vias on one line, a hard fail). Next step: lay the whole pad-to-pad path
   of a pair in the pair pass (ESD links included) and tune skew on that, not on the run alone.
4. **The router is not stable from run to run on this board.** The second route left DN3 uncoupled ("no breakout
   from U201.6": its neighbours took the escape), so the signal pass drew it as two loose lines: 8.7 mm skew and
   0 % at 90 ohm, both hard fails. With 0.5 mm pitch the escape order decides everything; the pass needs to reserve
   each pair's breakout before laying any run, or rip a neighbour when one fails.
5. **Rules that are wrong, not the boards.** The 0.76 mm pair-to-pair spacing (SPRAAR7) fails at every 0.5 mm
   pitch fan-out on both the hand and router boards: it needs an exemption near the chip. 0.15 mm uncoupled stubs
   under the flow-through ESD arrays read as 148 ohm; they are a few tenths of a mm and should not count against
   the share.
6. **Grader and kit gaps found by the bench agent**: pair pass laid duplicate copper over hand-drawn pairs (fixed:
   hand pairs are left alone), `ROUTE_LAYERS` undocumented (now in the skill), loss model blind to the port switch
   path (fixed), duplicate hand tracks not flagged, a traceback on `L pads U301` (open).

## What the default kit changes for other boards

Off unless a pack asks: via pairs (`EROUTE_PAIR_VIAS`), `IC_PASS_TERMINALS`. On for every board with pairs: skew
bumps, retry order, class-width uncoupled pieces, pair-net via price, port choice away from connectors, the In2
reference price. Ferrite beads as series parts applies to every board (the sensor board has two). USB Dev and the
sensor board were not re-routed after these changes.

## Where things are

- Design and checks: `designs/usbhub` (README has the open items before anyone builds it).
- Pack: `tools/layout/boards/usbhub`. Bench board and router runs were in the session container only
  (`/home/bench/hub1/runs/h1b`, `/home/runs/p1`); rules outputs copied next to this file.
