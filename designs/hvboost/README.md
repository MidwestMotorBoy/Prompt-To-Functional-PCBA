# HV Boost: the fourth board through the flow (a high-voltage test-set board)

Made 2026-12-16 as a layout test: a small high-voltage switching supply, where spacing by voltage, an output-side
hot loop and megohm feedback nodes matter more than current. This folder is the circuit as code and its checks. The
layout pack is `tools/layout/boards/hvboost`. It is a clean start: only the connectors and the holes are placed.
**Nothing has been laid out for keeps, ordered or built.**

## Safety: read this first

**This is a paper design for a hazardous voltage.** The output is 171 V DC (up to 225 V in a fault) with about
2.1 uF behind it (about 30 mJ at 171 V) and 4.3 W of continuous power. Touching it can injure. Nobody has reviewed
this circuit: it was written by an AI agent in one session, from datasheet figures of which several are marked
UNVERIFIED.

- **The owner does a zero-trust safety review before anything is built**: every part rating, every spacing, the
  fault cases below and the build and bring-up method. Treat every number in this folder as a claim to check.
- **The spacings are functional spacings, not safety isolation.** The 1.25 mm and 0.6 mm rules come from IPC-2221B
  table 6-1 (conductor spacing inside one circuit). The board has **no isolation barrier**: the output shares its
  ground with the 12 V input, the MCU, the I2C header and the SWD header. Anything plugged into those headers is
  connected to the ground of a 171 V supply. No creepage or clearance to a user-accessible part is claimed, and no
  enclosure is designed.
- **The output is never at 0 V while 12 V is connected.** A boost stage passes its input to its output through
  the inductor and the diode: with the converter off, HV sits at the input voltage minus a diode drop (8-15 V).
- **After switch-off the output capacitors hold their charge**: the bleeder (440 kohm) gives a time constant of
  about 0.66 s with the other dividers in parallel; below 50 V after about 1 s, below 10 V after about 2 s (computed,
  not measured; and only if the bleeder resistors are intact). The red LED D204 is lit by the output itself from
  about 20 V up, without firmware. Do not trust either: measure before touching.
- What the design does for fail-safe behaviour (claims to review, not proof):
  - The converter is off unless the MCU drives EN high **and** the arming jumper JP201 is fitted (`SHDN` is pulled
    down by 100k: no 3.3 V, no firmware, a floating pin or no jumper = off).
  - Two independent paths limit the output: the feedback divider (171 V) and the 180 V TVS D202 through R218 into
    FBX (about 200-225 V). D203 clamps FBX to the 3.3 V rail if R212 opens or D202 shorts, and U403 (a TL431 shunt set to 3.63 V)
    keeps that current from lifting the rail past the MCU's rating.
  - Feedback faults: a shorted resistor in the top string lowers the output (114 V with one of three shorted). An
    open top resistor or a shorted R212 takes FBX to 0 V and the controller drives the output up: only the D202 path
    stops it then (225 V or less). An open R212 lifts FBX, the output falls, D203 clamps FBX.
  - The outputs are off while the MCU pins float (10k base pull-downs).
  - Fuse F101 on the input; a reversed supply conducts through TVS D101 and blows the fuse.

## The prompt (as assumed)

> A small high-voltage boost supply: 12 V in, about 170 V at 25 mA out (nixie tubes or similar), a boost controller
> with an external FET, ultrafast diode, HV ceramics, current-sense resistor, feedback divider, a small MCU that
> enables the supply and switches HV outputs, screw terminals. 4 layers, about 50 x 30 mm, all parts on top, JLCPCB
> assembly.

Nobody was asked the questions a requirements stage would ask, so these answers are assumed. To change one, edit
`top.py`:

- Input 12 V nominal, **9-16 V** in steady state. Surges are clamped by an SMBJ16A at 26 V (after the fuse).
- Output **171 V, 25 mA** (4.3 W). 171.0 V is what the 3 x 360k / 10.2k divider gives with the 1.6 V reference.
- Controller **LT3757** (MSOP-10 with exposed pad), **100 kHz** (RT 140k), low-side N-FET drive from its 7.2 V
  INTVCC, peak current mode with a 100 mV sense threshold.
- **Discontinuous conduction** by choice: L = 33 uH. The duty cycle stays moderate (see below), the diode turns off
  at zero current (no reverse-recovery spike on a 171 V node), and the loop has no right-half-plane zero to fight.
- Two switched outputs, open collector (MJD340, 300 V NPN), each returns a load fed from HV. The count was reduced
  to two so that the board stays small.
- MCU **STM32G030F6P6** (TSSOP-20) on a 3.3 V HT7533 LDO: enable, two outputs, output-voltage measurement through
  its own 3 x 1M / 43k divider, I2C header, SWD header, status LED.
- Board **66 x 40 mm**, four M2.5 holes, 4 layers (F.Cu, In1.Cu GND plane, In2.Cu mixed, B.Cu), 1 oz. Supply
  terminal on the left edge, load terminal (GND, OUT1, OUT2, HV) on the right edge, SWD and I2C headers on the
  bottom edge. The prompt's 50 x 30 mm does not hold these parts with their spacings: the courtyards alone are
  1664 mm2 (58 x 34 mm was tried first and was 84 % full before any 1.25 mm gap).

## Circuit (64 parts, 41 nets, four blocks in `top.py`)

| Block | Parts |
|---|---|
| Input (1xx) | MKDS 1,5 2-pin terminal, 2 A slow fuse (1206), SMBJ16A after the fuse, 100 nF, 10 uF 50 V, 100 uF 35 V electrolytic |
| Boost (2xx) | LT3757 with VIN 100 nF + 10 uF, INTVCC 4.7 uF, RT 140k, SS 100 nF, compensation 68k + 22 nF. Enable: MCU pin, arming jumper JP201, 10k / 100k / 100 nF into SHDN. L201 33 uH (12 x 12 mm), Q201 IPD50R380CE (500 V, DPAK) with 4.7 ohm gate resistor, D201 ES1G (400 V, SMA), C208 100 nF 250 V (1206), C209 / C210 1 uF 250 V (1812). R207 47 mohm sense resistor with 22 ohm / 1 nF filter. Feedback 3 x 360k (1206) over 10.2k. Over-voltage: D202 SMAJ180A + R218 10k (1206) into FBX, D203 1N4148W from FBX to 3V3; U403 TL431 shunt clamp on 3V3 (10k / 22k, 3.63 V). Bleeder 2 x 220k (1206). "High voltage present" LED: 2 x 180k (1206), red LED, 22k across it |
| HV outputs (3xx) | 2 x MJD340 (DPAK) with 1k base resistor and 10k pull-down; MKDS 1,5 4-pin terminal: GND, OUT1, OUT2, HV |
| MCU (4xx) | HT7533-1 (SOT-89) with 1 uF in and 10 uF out; STM32G030F6P6 with 4.7 uF + 100 nF and NRST 100 nF; HV monitor 3 x 1M (1206) / 43k / 10 nF; SWD header (5-pin), I2C header (4-pin), green status LED with 1k |

## Design decisions and numbers

All computed by hand in this session; nothing was simulated or measured.

**Duty cycle and currents (discontinuous conduction, 100 kHz, 33 uH, 80 % efficiency assumed: 5.4 W in).**
Peak current `Ipk = Vin x D x T / L`; the average input current is `Ipk x (D + D2) / 2`, with D2 the diode's share
of the period, `D2 = L x Ipk / ((Vout - Vin) x T)`.

| Input | D | Ipk | D2 | Inductor rms | FET rms | Diode rms |
|---|---|---|---|---|---|---|
| 9 V | 0.65 | 1.76 A | 0.036 | 0.84 A | 0.82 A | 0.19 A |
| 12 V | 0.48 | 1.74 A | 0.036 | 0.72 A | 0.70 A | 0.19 A |
| 16 V | 0.36 | 1.72 A | 0.037 | 0.62 A | 0.59 A | 0.19 A |

- D + D2 is 0.68 at 9 V: the stage stays discontinuous over the whole input range (it would turn continuous near
  6 V in at full load, or near 54 mA out at 9 V).
- **Current limit**: 47 mohm with the 100 / 110 / 120 mV threshold gives 2.13 / 2.34 / 2.55 A. The minimum is 20 %
  above the 1.76 A the load needs at 9 V. The inductor's saturation current must be above 2.55 A (open item 3).
- A continuous-conduction design at D = 0.95 was rejected: 9 V to 171 V needs 95 % duty, at the edge of what a
  controller does, and the diode would recover hard at 171 V.

**Voltage stress and margins.** "Fault" is the output at 225 V, the most the D202 path lets it reach.

| Part | Net | Stress normal / fault | Rating | Margin at fault |
|---|---|---|---|---|
| Q201 IPD50R380CE, drain-source | HV_SW | 172 V / 226 V + ringing (35 V at the 8 nH loop limit) | 500 V | 1.9 x |
| D201 ES1G, reverse | HV to HV_SW | 171 V / 225 V | 400 V | 1.8 x |
| C208 100 nF, C209 / C210 1 uF (X7R) | HV | 171 V / 225 V | 250 V | 1.1 x (68 % of rating in normal use) |
| R209-R211 360k 1206 (feedback) | HV, FB_A, FB_B | 57 V / 75 V each | 200 V working | 2.3 x |
| R213, R214 220k 1206 (bleeder) | HV, BLD_M | 86 V / 113 V each, 33 mW | 200 V working, 0.25 W | 1.8 x |
| R215, R216 180k 1206 (LED) | HV, LED_HV_M | 84 V / 111 V each, 40 mW | 200 V working | 1.8 x |
| R401-R403 1M 1206 (monitor) | HV, MON_A, MON_B | 56 V / 74 V each | 200 V working | 2.7 x |
| D202 SMAJ180A | HV to OVP_A | 169 V / conducts | 180 V working voltage | conducts from 200-222 V |
| R218 10k 1206 | OVP_A to FBX | about 0 V; a few volts while D202 conducts | 200 V working | see fault note |
| Q301, Q302 MJD340, collector-emitter | OUT1, OUT2 | 171 V / 225 V (off) | 300 V | 1.3 x |
| J301 MKDS 1,5/4-5,08 | HV, OUT1, OUT2 | 171 V / 225 V between poles | 250 V (UNVERIFIED) | 1.1 x |
| L201 SWRB1205S | HV_SW | 172 V on the winding against the core and the shield | no voltage rating found | open item 4 |
| R205, gate of Q201 | G_SW | 7.2 V (INTVCC) | +-20 V gate | 2.7 x |

"200 V working" for a 1206 thick-film resistor is the usual maker figure (limiting element voltage); it is a property
of the series bought, so the BOM lines say "200 V working" and the buyer checks it. 0603 resistors (usually 75 V)
are used only on nets under 11 V.

Fault note for R218: if D202 fails short, OVP_A is at HV, FBX is held at 3.9 V by D203 and the controller stops. HV
then falls to the input voltage, and R218 carries about 1.2 mA into the 3.3 V rail. At the start of the fall it is
17 mA: U403 sinks it and holds 3V3 at 3.71 V or less (MCU abs max 4.0 V). During the fall R218 sees up
to 170 V (2.9 W) for the discharge time of 2.1 uF through 10 kohm: about 20 ms, 30 mJ in total.

**Losses** (9 V in, full load): Q201 about 0.8 W (conduction 0.82 A rms in 0.38 ohm x 1.5 hot = 0.39 W; turn-off
0.25 W; output capacitance 0.1 W), L201 about 0.3 W (estimate), D201 0.05 W, R207 0.04 W, U401 0.2 W at 16 V in.

**Output**: ripple about 25 mA x 10 us / 2.1 uF = 0.12 V plus the ESR step; with the X7R capacitance loss under bias
(open item 5) expect several times that. Stored energy `C x V^2 / 2` = 30 mJ at 171 V with the nominal 2.1 uF.

**Feedback error budget**: 1.6 V +-2 % reference (1.569-1.631 V), 1 % resistors, and D202's leakage at 171 V (1 uA
through 10.2k = 10 mV = 0.6 %) give about +-4 % (164-178 V).

**Footprints were chosen for their pad gaps**: every pad pair with more than 30 V between the pads sits at least
1.5 mm apart (1206: 1.8 mm, SMA: 1.5 mm, 1812: 2.7 mm, TO-252-2: 2.0 mm between tab and the leads, MKDS 5.08 mm:
2.48 mm). That is why the transistors are in DPAK and not SOT-223 or SOT-23, and the high-value resistors are 1206.

## Layout facts declared in the code (written to `out/constraints.json`)

- **Currents** (`current_a`): VIN and V12 0.7 A; HV_SW and SW_SRC 2.0 A (peak, for track width); HV 0.03 A;
  3V3 0.02 A. The rms values for the loss model are in `budgets.json` (`modes`).
- **Switching net**: HV_SW (172 V swing, 20 ns edges). It is the largest noise source on the board by far.
- **Hot loop** `HL_BOOST`, on the **output** side: C208 (then C209, C210) to D201's cathode, through D201 to the
  switch node, through Q201 and the sense resistor R207 to GND, back to the capacitors.
- **Kelvin pair** `RSNS` on R207: CS_P and the controller's ground (single-ended sense).
- **Quiet nets** (`kind: sensitive`, and the pack's `QUIET_NETS`): FBX, CS_P, HV_MON; in the pack also VC, VC_RC, RT,
  SS, SDA, SCL, NRST.
- **Heat**: Q201 0.8 W, L201 0.3 W, U401 0.2 W, D201 0.05 W, R207 0.04 W.
- **max_v on every net**: HV, OUT1, OUT2 and OVP_A 225 V; HV_SW 250 V; FB_A and MON_A 150 V; BLD_M and LED_HV_M 113 V;
  FB_B and MON_B 75 V; the rest 28 V or less.
- **Drawing**: `draw_as("boost", ...)`. The drawer has no boost template, so the block is drawn the general way.

`budgets.json` (read by the grade) holds what the layout must keep: the two voltage clearances with their table rows
(1.25 mm for HV, HV_SW, OUT1, OUT2; 0.6 mm for the divider mid-nodes and OVP_A), the keep-outs at the holes, the
feedback and decoupling distances, the loss, temperature, loop-inductance and pickup limits, each with its reason.
The same two clearances are in the pack as net classes `HV` and `HVmid` and as rules in `board.kicad_dru`.

OVP_A is in the 0.6 mm group although its `max_v` is 225 V: it carries that voltage only when D202 has failed short.
In normal use it is at 1.6 V. This is a decision for the safety review (the 1.25 mm group would cost little).

## What was run

| Stage | Command | Result |
|---|---|---|
| Circuit as code | `./build.sh` (kernel of `spikes/01-blocks-as-code`) | 64 parts, 41 nets |
| Intent gate | in `build.sh` (`limits/`, `limitsmap.json`) | no findings; 3 waivers with reasons (TVS working voltage against the net's own clamp level for D101 and D202; R218 and D203 on the feedback node) and the connector waiver |
| Drawn sheets | in `build.sh` | KiCad's netlist of the sheets equals the code netlist, 0 differences; `out/sheets/hvboost.pdf` |
| ERC | in `build.sh` | 0 errors, 171 warnings. **Two of the warnings are "power pin not driven" (U201 VIN and the GND symbol), which KiCad rates as errors; `build.sh` lowers that one rule to a warning**, because the drawer puts no power flags on the sheets, and prints them on every build. Any other error fails the build |
| Start board | `./make_board.sh` | 64 parts, 4 holes, 41 nets, 66 x 40 mm; 4 connectors and 4 holes placed, 60 parts parked, 4 keep-outs |
| Smoke run of the layout kit | `tools/layout/layout.sh` init, moves, place, route, clean, grade --hot (outside the repo) | gate pass: 0 unconnected, 0 DRC errors, HL_BOOST 1.58 nH, copper loss 0.005 W, rise 41.7 K, smallest high-voltage spacing 1.249 mm (rule 1.25). It needed every high-voltage net routed by hand: see the findings file |

The smoke run is not in the repo (the pack must hold no placement). Its board, input files and grade are in the
project files under `testset/hvboost/smoke/`, and what the kit could not do is in `testset/hvboost/FINDINGS.md`.

`symbols/hvboost.kicad_sym` holds the MJD340 (pins 1 B, 2 C, 3 E; the tab is the collector) and ES1G symbols,
written by `symbols/make_symbols.py`. To rebuild: `SYMBOL_DIRS=<KiCad symbols folder> ./build.sh`, then
`./make_board.sh`.

## Open items before anyone builds this

The datasheet PDFs could not be downloaded, apart from a summary of the LT3757 sheet (its numbers are from that
summary, not read from the page). The other limits are marked UNVERIFIED in their files (13 marks in 7 files).

1. **Safety review by the owner** (see the top). Decide there: the spacing standard that applies to the real use,
   coating, the enclosure, isolation of the I2C and SWD headers, a cover over the HV terminal, a discharge method.
2. **Loop compensation is now set by the simulation gate** (`python3 tools/sim/sim.py gate designs/hvboost`,
   2026-12-26, LT3757 constants from the data sheet: gm 230 uS, Ro 5 Mohm, current-mode gain 5.5 V/V). The first
   values, 10k + 47 nF, had 47 deg phase margin at full load but 21 deg with both outputs off (only the on-board
   dividers load HV, about 1 mA) and 13 deg at the worst corner; 47 nF was also above the data sheet's 470 pF-22 nF
   range. Now **68k + 22 nF** (both JLC basic parts, C23231 and C21122): PM 51.7 deg or more and crossover 8.1 kHz or
   less at all 192 corners, start-up peak 175 V, under the 178 V lowest over-voltage lockout. 56k + 27 nF also passes
   (PM 48 deg) but 27 nF is an extended part. The gate's tolerance rows still fail (feedback window tighter than the
   parts allow, current limit at 9 V, clamp vs max_v): see `out/sim/results.json` after a run.
3. **Inductor**: the saturation current of SWRB1205S-330MT was not read from a datasheet. It must be above 2.55 A
   (the highest current limit). The footprint was taken from KiCad's library by name.
4. **Inductor insulation**: a shielded drum inductor has no stated voltage rating between winding and core; at
   172 V and 20 ns edges this needs the maker's word or a different part.
5. **Capacitance under bias**: 1 uF 250 V X7R in 1812 loses a large part of its capacitance at 171 V (often half or
   more). Ripple, loop response and hold-up were computed with the nominal value.
6. **Unconfirmed part data**: IPD50R380CE output capacitance (45 pF energy-related, sets the loop limit in
   `budgets.json`), gate charge and the DPAK pin order; MJD340 pin order and gain at 25 mA; ES1G; SMAJ180A breakdown
   range and leakage; HT7533 input limit; the STM32G030 I2C pins (PA9 / PA10 remap, as on PD Tap); MKDS 1,5 voltage
   rating and the wire-entry side of its footprint (assumed +y local, as on the other boards).
7. **Part numbers**: no LCSC number for F101, D101, D201, D202, C103, C203, C208-C210, C401, C402, the 1206
   high-voltage resistors, R203, R207, R208, R212, R217, R404 and the through-hole connectors. Found by web search
   this session: C671464 (LT3757A), C536786 (IPD50R380CE), C140579 (MJD340), C169386 (inductor). Stock was not
   checked. The LCSC part for U201 is the LT3757**A**.
8. **Fuse**: the part is not chosen; its I2t must be under D101's forward surge rating for the reverse-supply case.
   C103's ripple-current rating was not checked.
9. **No input under-voltage lockout**: SHDN is driven from the MCU pin, so the converter runs down to the
   controller's own start voltage (2.9 V) if firmware keeps EN high. At low input the current limit (2.13 A) is what
   bounds the input current.
10. Closed 2026-12-26: **D203 fed fault current into the 3.3 V rail** (17 mA at the start of a D202 short, about 1.2
    mA after; the LDO cannot sink it, so the rail passed the MCU's 4.0 V abs max in about 1 ms). U403, a TL431 shunt
    on 3V3 set to 3.63 V, now takes that current; it is off in normal use. A zener from FBX to ground was the other
    option, but its leakage (3 uA at 2 V, spec) would add up to 3 V of output error.
11. **Outputs are not short-circuit proof.** A short from OUTx to HV with the transistor on is limited only by the
    supply's power and the transistor's gain. There is no current limit per output and no flyback path for an
    inductive load.
12. **No spacing rule from high-voltage copper to the board edge** (the kit reads one edge clearance for all nets),
    and no slot or coating is used. The holes H2 and H4 have enlarged keep-outs for the screw heads.
13. **The I2C header has no pull-ups** (the bus master provides them) and no protection.
14. **Thermal**: Q201's 0.8 W needs copper on its tab, which is the switching node. The 45 K limit in `budgets.json`
    is a board-model figure; junction temperature was not computed from a verified thermal resistance.
15. No independent schematic review, no bring-up plan, no firmware.
