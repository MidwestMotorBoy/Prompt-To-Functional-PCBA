# H-Bridge: the third board through the flow

Made 2026-12-15 to test whether the layout kit and skills carry over to a board nobody has laid out: a different
kind of circuit from the battery bank (Monolith) and the USB-PD board (PD Tap). This folder is the circuit as code
and its checks. The layout pack is `tools/layout/boards/hbridge`. It is a clean start: only the connectors and
holes are placed. **Nothing has been laid out, ordered or built.**

## The prompt (as assumed)

> A controller for a 12-24 V brushed DC motor, 10 A continuous, with a discrete H-bridge: a gate-driver IC with a
> current-sense amplifier, four N-channel MOSFETs in 5x6 mm packages, a low-side shunt, bulk electrolytic and
> ceramic bus capacitors, reverse-polarity protection and a TVS on the input, a small 3.3 V buck from the motor
> supply, an STM32G0 MCU, CAN with a termination option, a quadrature encoder input, SWD, a power LED and a fault
> LED. Screw terminals on the board edges. 4 layers, about 60 x 45 mm, all parts on top, JLCPCB assembly.

Nobody was asked the questions a requirements stage would ask, so these answers are assumed. To change one, edit
`top.py`:

- Supply 12-24 V nominal, **24 V maximum in steady state** (no 24 V lead-acid charging at 28.8 V). 24 V is the
  SMBJ24CA's working voltage: above it the TVS starts to leak, so a supply that sits higher needs a different clamp.
  A higher-voltage TVS is not a drop-in: the next size up (SMBJ26CA) clamps at about 42 V, over the 40 V FETs and
  the 40 V rows of the P-FET and buck. Surges are clamped by the SMBJ24CA at 38.9 V. That clamp level is the `max_v`
  of every supply-side net. (Until 2026-12-26 this said 25 V, above the TVS working voltage; the bring-up plan found it.)
- Gate driver: **DRV8701E** (PH/EN interface: PWM on EN, direction on PH). It drives the high-side gates from a
  **charge pump** (VCP, CPH/CPL), not from bootstrap capacitors. The prompt named the DRV8701 and also said
  "bootstrap supplies". The two do not fit together, so the named part was kept. Its charge pump allows 100 % duty.
- Current limit: the driver's own chopping, set by the MCU's DAC on VREF. The trip current is VREF / (20 x 3 mohm),
  so a 20 A limit needs VREF = 1.2 V. VREF is pulled low at reset, which means no drive current until firmware sets it.
- Bridge FETs: CSD18540Q5B (60 V, 2.2 mohm, SON 5x6). Gate current set to 100 mA source / 300 mA sink (R201 = 1M).
  4.7 ohm gate resistors.
- Reverse-polarity protection: an SQJ409EP P-FET (-40 V) with a 15 V gate-clamp zener.
- 3.3 V rail: LMR16006X buck (60 V, 0.7 MHz, needs an external Schottky), 22 uH. Not the 2.1 MHz Y version: 3.3 V from
  24-39 V needs a 45-73 ns on-time at 2.1 MHz, under its 80 ns typical minimum (changed 2026-12-26).
- MCU: **STM32G0B1KBT6** (LQFP-32). It is the smallest STM32G0 with FDCAN. The CAN transceiver is an SN65HVD230
  (3.3 V). There are two JST-XH connectors for a daisy chain, a 120 ohm termination behind solder jumper JP401,
  and a PESD1CAN clamp.
- Encoder: a 5-pin header (3V3, GND, A, B, I) with 10k pull-ups and a 1k / 1 nF filter on each channel. The encoder
  runs from 3.3 V.
- Board: 62 x 46 mm, four M3 holes, 4 layers (F.Cu, In1.Cu GND, In2.Cu power and signals, B.Cu), 2 oz outer and
  1 oz inner copper. Supply terminal on the left edge, motor terminal on the right edge, CAN and SWD on the bottom
  edge, encoder on the right edge.

## Circuit (80 parts, 54 nets, four blocks in `top.py`)

| Block | Parts |
|---|---|
| Power input (1xx) | MKDS 3 terminal, SMBJ24CA, SQJ409EP reverse-polarity FET with a 15 V zener and 47k, 2 x 220 uF 50 V electrolytic (10 x 10.5), VM divider 100k / 7.5k to the ADC |
| H-bridge (2xx) | DRV8701E (VQFN-24): VM, charge-pump, AVDD and DVDD capacitors; IDRIVE 1M; VREF 100k / 10 nF; pull-ups on nFAULT and SNSOUT. 4 x CSD18540Q5B with 4.7 ohm gate resistors. Per half bridge, 10 uF 1206 + 100 nF bus ceramics. 3 mohm 2512 shunt with 10 ohm / 1 nF Kelvin filter into SP/SN. SO output divided 1.5k / 3.3k to keep the ADC pin under 3.6 V. MKDS 3 motor terminal |
| Buck 3V3 (3xx) | LMR16006XDDCR, SS16, 22 uH FNR4030S, 33k / 10k divider (3.29 V), 2.2 uF + 100 nF in, 22 uF + 100 nF out |
| MCU (4xx) | STM32G0B1KBT6 with decoupling and NRST capacitor; SN65HVD230 + PESD1CAN + 120 ohm / JP401 + 2 x JST-XH 3-pin; encoder header with 3 x (10k pull-up, 1k, 1 nF); SWD header; green power LED, red fault LED (GPIO) |

Layout facts declared in the code (and written to `out/constraints.json`):

- **Currents** (`current_a`): VIN, VM, MOT_A, MOT_B and LS_SRC at 10 A; SW_3V3 at 0.6 A; 3V3 at 0.15 A.
- **Switching nets**: MOT_A and MOT_B (39 V swing, 60 ns edges), SW_3V3 (39 V, 5 ns).
- **Hot loops**:
  - `HL_HB_A`: C211 / C210 to Q201's drain, through Q202 and the shunt R207, back to GND.
  - `HL_HB_B`: the same through Q203 / Q204 and C213 / C212.
  - `HL_BUCK`: C302 / C301 to U301.VIN, through the internal switch and D301, back to GND.
- **Kelvin pair** `RSNS` on R207 (SNS_P / SNS_N).
- **Quiet nets** (listed in the pack's `QUIET_NETS`): the sense path (SNS_P, SNS_N, SO, ISENSE, VREF, VM_SNS,
  FB_3V3), the encoder and CAN nets.
- **Heat**: Q101 0.7 W, each bridge FET 0.35 W, shunt 0.3 W, buck 0.25 W.

## What was run

| Stage | Command | Result |
|---|---|---|
| Circuit as code | `./build.sh` (kernel of `spikes/01-blocks-as-code`) | 80 parts, 54 nets |
| Intent gate | in `build.sh` (`limits/`, `limitsmap.json`) | no findings, no waivers. A mutation test (GL1 13 V, VM 48 V, NFAULT 6 V, Q201 VGS 21 V) gave the 5 expected findings |
| Drawn sheets | in `build.sh` | KiCad's netlist of the sheets equals the code netlist, 0 differences; `out/sheets/hbridge.pdf` |
| ERC | in `build.sh` | 3 errors, all "power pin not driven": the drawer puts no power flags on the sheets |
| Start board | `tools/import/netlist_to_board.py` + `place/park.py` + `place/apply.py` | 6 connectors and 4 holes placed, 70 parts parked; pin/pad check clean |

`symbols/hbridge.kicad_sym` holds the DRV8701E symbol, which KiCad's library does not have. It is written by
`symbols/make_symbols.py` from the datasheet's pin table. `build.sh` adds this folder to `SYMBOL_DIRS`.

To rebuild: `SYMBOL_DIRS=<KiCad symbols folder> ./build.sh`. The KiCad libraries are copied out of the
`kicad/kicad:10.0` image (`docker create` and `docker cp /usr/share/kicad/symbols`), as the PD Tap README says.

## Open items before anyone builds this

The datasheet PDFs could not be downloaded (vendor hosts are blocked). The DRV8701 and LMR16006 numbers come from
TI's HTML document viewer. The other limits are marked UNVERIFIED in their files.

1. **Gate drive:** the DRV8701 uses a charge pump, not bootstrap capacitors (see the answers above). If bootstrap
   is a hard requirement, this needs a different driver, for example 2 x half-bridge drivers plus a separate
   current-sense amplifier.
2. **Reverse protection:** the P-FET is rated -40 V and the clamp is 38.9 V. There is no margin for a 24 V
   lead-acid system or for a higher clamp. The simple P-FET also does not block a reverse transient while VM is
   charged. An ideal-diode controller (for example LM74700) with an N-FET is the better part if this matters.
3. **Loss in Q101:** at 10 A it dissipates about 0.7 W at 7 mohm. Check the copper and the temperature.
4. **Unconfirmed pin data:**
   - STM32G0B1 FDCAN1 on PA11 / PA12 (AF9) is from memory. The VQFN-24 exposed-pad size of the DRV8701 is not
     confirmed (footprint EP 2.45 mm).
   - The wire-entry side of the MKDS terminal footprints is assumed to be +y local, as PD Tap assumed; check it
     against the drawing.
5. **Part numbers:**
   - Five BOM lines have no LCSC number: J101, J201 (MKDS 3, through-hole, hand-solder or consign), J403, J404
     (headers) and JP401 (a jumper, not a part).
   - LCSC numbers confirmed by web search this session: C90964, C5270165, C86513, C727776, C290195, C12084, C353372,
     C500615, C88818, C144394, C167879, C2126, C15771, C408259.
   - Passives are from memory or from PD Tap. Stock was not checked for any part.
6. **The shunt amplifier's VSP overcurrent (1 V) is far above any real current with 3 mohm.** Overcurrent
   protection relies on the VDS monitor (1 V across a 2.2 mohm FET is about 450 A: in effect none) and on the
   chopping limit. Consider a lower VDS threshold option or a firmware trip.
7. **JLC 2 oz outer copper:** check the minimum spacing for 2 oz against the 0.15 mm rules of the pack (the
   router's rules are fixed at 0.15 mm).
8. **Bulk capacitor ripple current:** 2 x 220 uF at 10 A PWM was not checked against the ripple rating.
9. No independent schematic review, no bring-up plan, no firmware.
