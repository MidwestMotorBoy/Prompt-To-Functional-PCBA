# H-Bridge: the third board through the flow

Made 2026-12-15 to test whether the layout kit and skills carry over to a board nobody has laid out: a different
kind of circuit from the battery bank (Monolith) and the USB-PD board (PD Tap). This folder is the circuit as code
and its checks. The layout pack is `tools/layout/boards/hbridge`. It is a clean start: only the connectors and
holes are placed. It was laid out, reviewed on 2026-12-27 (`docs/design-reviews/2026-12-27`) and changed after the review:
see "Changes 2026-12-27 after review" at the end. The board is in `layout/`. **Nothing has been ordered or built.**

## Rules for whoever uses or programs it

- **Fuse.** The board has none. Put a 15 A fast fuse, 32 V DC or more, in the + supply lead. A shorted FET pair or TVS
  otherwise sits straight across the supply.
- **24 V maximum** on the supply terminal. J101 (left) and J201 (right) are the same part: read the print. A supply on J201
  powers the board through a body diode and is shorted as soon as the driver brakes.
- **Do not hot-plug a stiff 24 V source.** The bank is 880 uF with about 3 mohm: the inrush is limited by the leads only.
  Switch the supply on, or add a soft start. Not simulated or measured.
- **PWM mode: drive/brake only (CTL-004).** Hold one IN high and put the PWM on the other: low = drive, high = brake. Never hold
  one IN low and PWM the other: in the off time the motor current then returns into VM through two body diodes, the bulk bank
  sees 10 A rms at 10 A and 50 % duty against its 8.9 A rating, and the diodes burn 4 to 8 W. Both IN low only to stop or on a fault.
- **When the firmware stops (FLT-004).** TIM1 keeps its last duty without the core. Switch on the independent watchdog, stop TIM1
  on debug halt, and wire the clock failure (CSS) to TIM1's break, with idle levels low on CH1 and CH3N.
- **Stopping.** IN1 = IN2 = 0 coasts, IN1 = IN2 = 1 brakes. Braking shorts the motor through the two low-side FETs: the
  current is back-EMF over motor resistance, it does not pass the shunt, ISENSE reads zero and the 20 A limit does not act.
  Firmware must lower the duty no faster than the motor slows, never reverse at speed, brake only at low speed, and coast
  on a fault or above 26 V on VM (the SMBJ24CA may conduct from 26.7 V). The driver's own chopping off-time (about 25 us) is also a brake.
- **PWM pins.** IN1 = PB1 = TIM1_CH3N, IN2 = PA8 = TIM1_CH1. Not TIM3_CH4 on PB1: TIM3 counts the encoder.
- **Current reading.** Trigger the ADC from TIM1 near the end of the on-time. On-times under about 3 us cannot be read.
- **Current limit.** VREF = 0.955 x DAC (R214, R202), DAC buffer on. The buffered DAC does not go below about 0.2 V, so
  the limit cannot be set to zero: use NSLEEP or coast.
- **Clock.** HSE bypass, 8 MHz from Y401, for the FDCAN.
- Print on the test pads: AV = AVDD, DV = DVDD, nFLT = NFAULT, SNSO = SNSOUT, nSLP = NSLEEP, ISNS = ISENSE, MA / MB = motor A / B.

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
- Gate driver: **DRV8701P** (two PWM inputs, IN1 and IN2: drive, brake and coast; the E version fitted until 2026-12-27 has
  no coast). It drives the high-side gates from a **charge pump** (VCP, CPH/CPL), not from bootstrap capacitors. The prompt
  named the DRV8701 and also said "bootstrap supplies". The two do not fit together, so the named part was kept. Its charge
  pump allows 100 % duty.
- Current limit: the driver's own chopping, set by the MCU's DAC on VREF. The trip current is (VREF - VOFF) / (gain x 3 mohm).
  VREF = 1.2 V gives 19.2 A typical, 14.4 A (gain 22, VOFF 250 mV) to 22.2 A (gain 18, VOFF 0). Measure VOFF at zero current and correct VREF. VREF is pulled low and the driver sleeps at reset.
- Bridge FETs: CSD18540Q5B (60 V, 2.2 mohm, SON 5x6). Gate current set to 100 mA source / 200 mA sink (R201 = 1M).
  4.7 ohm gate resistors.
- Reverse-polarity protection: an SQJ409EP P-FET (-40 V) with a 15 V gate-clamp zener.
- 3.3 V rail: LMR16006X buck (60 V, 0.7 MHz, needs an external Schottky), 22 uH. Not the 2.1 MHz Y version: 3.3 V from
  24-39 V needs a 45-73 ns on-time at 2.1 MHz, under its 80 ns typical minimum (changed 2026-12-26).
- MCU: **STM32G0B1KBT6** (LQFP-32). It is the smallest STM32G0 with FDCAN. It has an 8 MHz oscillator for CAN. The transceiver is an SN65HVD233
  (3.3 V, bus pins -36 to +36 V). There are two JST-XH connectors for a daisy chain, a 120 ohm termination behind solder jumper JP401,
  and a PESD1CAN clamp.
- Encoder: a 5-pin header (3V3, GND, A, B, I) with 10k pull-ups and a 1k / 1 nF filter on each channel. The encoder
  runs from 3.3 V.
- Board: 76 x 46 mm (62 mm until 2026-12-27: a 14 mm strip for the bulk bank), four M3 holes, 4 layers (F.Cu, In1.Cu GND, In2.Cu power and signals, B.Cu), 2 oz outer and
  1 oz inner copper. Supply terminal on the left edge, motor terminal on the right edge, CAN and SWD on the bottom
  edge, encoder on the right edge.

## Circuit (103 parts with 18 test points, 56 nets, five blocks in `top.py`)

| Block | Parts |
|---|---|
| Power input (1xx) | MKDS 3 terminal, SMBJ24CA, SQJ409EP reverse-polarity FET with a 15 V zener and 47k, 4 x 220 uF 50 V polymer hybrid EEHZS1H221P (10 x 16.5 mm), VM divider 100k / 7.5k to the ADC |
| H-bridge (2xx) | DRV8701P (VQFN-24): VM, charge-pump, AVDD and DVDD capacitors; IDRIVE 1M; VREF 100k / 10 nF; pull-ups on nFAULT and SNSOUT. 4 x CSD18540Q5B with 4.7 ohm gate resistors. Per half bridge, 10 uF 1206 + 100 nF bus ceramics. 3 mohm 2512 shunt with 10 ohm / 1 nF Kelvin filter into SP/SN. SO output divided 1.5k / 3.3k with 470 pF (0.48 us) to keep the ADC pin under 3.6 V. MKDS 3 motor terminal |
| Buck 3V3 (3xx) | LMR16006XDDCR, SS16, 22 uH FNR4030S, 33k / 10k divider (3.29 V), 2.2 uF + 100 nF in, 22 uF + 100 nF out |
| MCU (4xx) | STM32G0B1KBT6 with decoupling and NRST capacitor; 8 MHz oscillator; 4.7k from the DAC to VREF; SN65HVD233 + PESD1CAN + 120 ohm / JP401 + 2 x JST-XH 3-pin; encoder header with 3 x (10k pull-up, 1k, 1 nF); SWD header; green power LED, red fault LED (GPIO) |
| Test points | 17 pads of 1 mm and one 2 mm plated hole for a ground clip |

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
| Circuit as code | `./build.sh` (kernel of `spikes/01-blocks-as-code`) | 103 parts, 56 nets |
| Intent gate | in `build.sh` (`limits/`, `limitsmap.json`) | no findings, 1 waiver (a connector). On the first version a mutation test (GL1 13 V, VM 48 V, NFAULT 6 V, Q201 VGS 21 V) gave the 5 expected findings |
| Drawn sheets | in `build.sh` | KiCad's netlist of the sheets equals the code netlist, 0 differences; `out/sheets/hbridge.pdf` |
| ERC | in `build.sh` | 3 errors, all "power pin not driven": the drawer puts no power flags on the sheets |
| Layout | `layout/rebuild.sh <work folder>` | the numbers at the end of this file. Run a second time without the grade step on 2026-12-28, with the same copper as the graded run: again 0 unconnected, 0 DRC errors |
| Start board | `tools/import/netlist_to_board.py` + `place/park.py` + `place/apply.py` | `make_start_board.sh`: 6 connectors and 4 holes placed, 97 parts parked; pin/pad check clean |

`symbols/hbridge.kicad_sym` holds the DRV8701P symbol, which KiCad's library does not have. It is written by
`symbols/make_symbols.py` from the datasheet's pin table. `build.sh` adds this folder to `SYMBOL_DIRS`.

To rebuild: `SYMBOL_DIRS=<KiCad symbols folder> ./build.sh`. The KiCad libraries are copied out of the
`kicad/kicad:10.0` image (`docker create` and `docker cp /usr/share/kicad/symbols`), as the PD Tap README says.

## Open items before anyone builds this

Limits marked UNVERIFIED in their files have not been read in a datasheet.

1. **Gate drive:** the DRV8701 uses a charge pump, not bootstrap capacitors (see the answers above). If bootstrap
   is a hard requirement, this needs a different driver, for example 2 x half-bridge drivers plus a separate
   current-sense amplifier.
2. **Reverse protection:** the P-FET is rated -40 V and the clamp is 38.9 V. There is no margin for a 24 V
   lead-acid system or for a higher clamp. The simple P-FET also does not block a reverse transient while VM is
   charged. An ideal-diode controller (for example LM74700) with an N-FET is the better part if this matters.
3. **Loss in Q101:** at 10 A it dissipates about 0.7 W at 7 mohm. Check the copper and the temperature.
4. **Unconfirmed pin data:**
   - STM32G0B1 FDCAN1 on PA11 / PA12 is AF3 in ST's table 13 (DS13560). The oscillator's pin order and ratings
     (`limits/OSC8M.json`) are from memory: its datasheet could not be read from here. The VQFN-24 exposed-pad size of the DRV8701 is not
     confirmed (footprint EP 2.45 mm).
   - The wire-entry side of the MKDS terminal footprints is assumed to be +y local, as PD Tap assumed; check it
     against the drawing.
5. **Part numbers:** every fitted part has an LCSC code and passes the sourcing gate against the offline snapshot. Stock was
   not checked live. JP401 and the test points are copper, not parts.
6. **The shunt amplifier's VSP overcurrent (1 V) is far above any real current with 3 mohm.** Overcurrent
   protection relies on the VDS monitor (1 V across a 2.2 mohm FET is about 450 A: in effect none) and on the
   chopping limit. Consider a lower VDS threshold option or a firmware trip.
7. **JLC 2 oz outer copper:** check the minimum spacing for 2 oz against the 0.15 mm rules of the pack (the
   router's rules are fixed at 0.15 mm).
8. **Bulk capacitors:** the frequency factor (0.60 at 20 to 30 kHz) was paired by order in a scrambled text of Panasonic's
   PDF. Look at the table in RDD0000C1244.pdf before ordering. At the next lower band's 0.50 the bank still carries 7.4 A.
9. No firmware. No measurement on hardware. The bring-up plan is in `bringup/`.
10. **Fab options:** 4 layers, 1.6 mm, **2 oz outer**, 1 oz inner, ENIG, vias tented. The loss figures need the 2 oz.
11. The three "power pin not driven" ERC errors remain: the supplies reach the chips through connectors, FETs and an inductor.

## Bulk bank: why it carries 10 A

All of this holds for drive/brake PWM only, see the rules above.

The bridge takes a 0 to 10 A square wave from VM. Its rms ripple is I x sqrt(D(1-D)): 5.0 A at 50 % duty, 3.0 A at 10 %.
`ripple.py` divides it over the cans, harmonic by harmonic, and takes nothing off for the ceramics or the supply leads.

| | Before | Now |
|---|---|---|
| Parts | 2 x Rubycon 50TZV220M10X10.5 | 4 x Panasonic EEHZS1H221P (C385885) |
| Maker's rating per can | 0.67 A at 100 kHz (distributor page) | 3.7 A at 100 kHz and 125 C, 13 mohm, 4000 h (Panasonic's model page, read 2026-12-27) |
| Bank rating at 20 kHz | under 1.3 A | 8.9 A (factor 0.60) |
| Needed | 5.0 A | 5.0 A |
| Hottest can at 10 A, 50 % | 1.6 to 2.4 A, 2 to 3.5 times its rating | 1.25 A, 53 % of its rating; 1.6 A, 68 % with one can +20 % and the others -20 % |
| Energy from 24 V to the 38.9 V clamp | 0.21 J | 0.41 J |

Voltage: 50 V, against 24 V supply and 38.9 V at the TVS clamp, the highest VM may reach when a motor pumps it up.
Sharing: two cans in a row on each VM arm, joined by one pour on F.Cu and In2.Cu that starts at Q101. At 20 kHz a can is
38 mohm, nearly all of it its capacitance, and the copper between the cans is under 1 mohm, so capacitance sets the split.
Five times more copper resistance and inductance in `ripple.py` changes the hottest can by 1 %.

## Changes 2026-12-27 after review

| Finding | What was done, or why not |
|---|---|
| Bulk capacitors (blocks) | Four EEHZS1H221P, see above. The board is 14 mm wider |
| C1, no coast | DRV8701P (C114178): IN1 / IN2 on two channels of TIM1. The brake current is still not limited by any part: firmware rules above, CTL-003 |
| C2, CAN clock | Y401, 8 MHz CMOS oscillator (C717687) into PC14 / OSC_IN, which is where the 32-pin package has it |
| C3, DAC load | R214 4.7k between PA4 and C207. The pin sees only its track |
| C4, slow filter | C208 470 pF: 0.48 us instead of 10.3 us |
| C5, CAN wires at 24 V | SN65HVD233DR, bus pins -36 to +36 V, same pins; LBK (pin 5) to ground |
| C6, no fuse | Not fitted. Printed on the board, requirement SRC-005 and the first rule above |
| C7, 5 V encoders | Not done: the owner must say which encoder. 3V3 is printed at the pin |
| C8, terminal order number | 1711725 |
| L1, VIN under H1 | No VIN copper within 4.0 mm of the hole's centre (an M3 washer reaches 3.5 mm) |
| L2, no names | `labels.json`: supply, polarity, motor A / B, every header pin, LEDs, jumper, test pads. 61 references are hidden: no room, or nearer to another part |
| L3, 2 oz not on the order | The fab tool's notes now carry it; also open item 10 |
| L4, no test points | 18, among them a ground clip hole and ground pads near each motor node |
| L5, one ground via at U201 | Nine in the exposed pad |
| L6, solid joins | Four 0.5 mm spokes at the ground pins of J401 to J404 and the clip hole. J101 stays solid for the 10 A, so it needs a strong iron |
| Order notes | The fab tool was fixed after the review; the package made here has the DFM result in it |
| TVS rule (old soft-rule failure) | D101's ground pad has three more vias beside it |
| Second review, 2026-12-28 | PWM mode rule, stop on a hung firmware, trip formula with offset, 26 V, 24 V and 15 A texts, sink current 200 mA |
| Vias in small pads | The copper planner set 61 ground and supply vias inside small solder pads. `layout/viagap.py` moves them beside the pads |
| Text beside the wrong part | `tools/fab/refcheck.py`: a function text must be nearest to its own part, a reference that is nearer to another part is hidden |
| C401 | MPN text now names the 16 V part behind the code |

The layout by the kit's own grade (field solvers and KiCad's DRC, no hardware):

| | Reviewed board | Now |
|---|---|---|
| Size, parts | 62 x 46 mm, 80 | 76 x 46 mm, 103 |
| Unconnected, DRC errors | 0, 0 | 0, 0 |
| Hard rules, soft rules | 0 of 0, 8 of 9 | 0 of 0, 10 of 10 |
| Hot loops buck / A / B | 1.29 / 2.77 / 2.06 nH | 1.26 / 2.74 / 2.06 nH |
| Copper loss at 10 A | 0.278 W | 0.301 W |
| Hottest copper rise, still air | 44.4 K | 41.4 K |
| Noise on ENC_I_IN (encoder index before its filter), budget 330 mV | 36 mV | 345 mV, 4 % over; 2.5 of 10 mV after the filter |
