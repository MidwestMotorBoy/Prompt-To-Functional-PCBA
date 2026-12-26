# hbridge_sensor: verdicts on issues 1-7

Sources: designs/hbridge/top.py, designs/sensor/top.py, their README.md files, /home/user/ds/*.txt (pdftotext of the PDFs in
/mnt/user-data/uploads/claude-remote/datasheets), /mnt/project-files/datasheet-limits/testboard_packets/*.md, and the repo
limits json files. PR 26 (6qb6g7) and PR 27 (sor8ku): `git show ... | diff` against main for both boards. PR 26 changes only
LCSC numbers (R210-R213, C301/C201, D402/D501). PR 27 does not change either top.py. PR 30 (les0xn) changes no design, but
designs/hbridge/bringup/plan.md mentions some of these issues; that is noted under each one.

| # | Board | Issue | Verdict |
|---|---|---|---|
| 1a | hbridge | LMR16006Y at 2.1 MHz, 24-39 V to 3.3 V, minimum on-time | **REAL** (does not work as designed: it can't hold fixed 2.1 MHz switching above about 22 V; it doesn't damage anything) |
| 1b | sensor | LMR16006X at 0.7 MHz, 26.4-46 V to 5 V | **NOT REAL** (1.8x margin or more) |
| 2 | hbridge | R201 1M on IDRIVE | **NOT REAL** (a valid table setting). The note's "300 mA sink" is wrong: the setting gives 200 mA. There is a small threshold margin, shown below |
| 3 | hbridge | SMBJ24CA standoff vs 25 V; Q101 -40 V vs the 38.9 V clamp | **MARGIN** (25 V is 1 V over the standoff and 1.7 V under the breakdown minimum; Q101 has 1.1 V, or 2.8 %) |
| 4 | hbridge | 3 mohm shunt, gain 20, ADC range, 30 mV in spec? | **MARGIN** (30 mV is inside the specified 10-50 mV band at +/-20 %; uses 13.5 % of the ADC range) |
| 5 | hbridge | CSD18540Q5B on Infineon TDSON-8-1 | **UNCONFIRMED** (the TI datasheet isn't staged; the pin mapping is consistent) |
| 6 | sensor | R401 10R 0603 into a shorted cable | **REAL** (0.27 W in each 0603 for a shorted EXC+ to EXC- pair, 2.7x the 0.1 W rating; up to 0.6-1.1 W for EXC+ to a grounded conductor) |
| 7 | sensor | SP3485 without fail-safe bias, with 120R termination | **NOT REAL** for this receiver (the truth table gives RO = 1 for open or shorted inputs). Parametric margin note below |

---

## 1a. hbridge U301 LMR16006YDDCR (Y = 2.1 MHz): REAL

Part: top.py `U301 ... "LMR16006YDDCR"`, block docstring "LMR16006Y 2.1 MHz". The ordering table (lmr16006.txt line 1085,
marking D02Y) confirms that YDDCR is the 2.1 MHz version.

Datasheet (lmr16006.txt, SNVSA24 section 7.6 Switching Characteristics, page 5):
- fSW LMR16006Y: 1785 min, 2100 typ, 2415 max kHz.
- TON_MIN: 80 ns typ at fSW = 2.1 MHz. No min or max is given ("ensured by design").

Required on-time: D = (VOUT + VD) / (VIN + VD), with VOUT = 3.29 V and VD about 0.45 V for the SS16 (diode drop from memory;
with VD = 0 every on-time below is about 10 % shorter):

| VIN | D | ton at 2.1 MHz | ton at 2.415 MHz (fSW max) | ton at 1.785 MHz |
|---|---|---|---|---|
| 12 V | 0.300 | 143 ns | 124 ns | 168 ns |
| 22 V | 0.167 | 79 ns (break-even) | 69 ns | 93 ns |
| 24 V (nominal) | 0.153 | 73 ns | 63 ns | 86 ns |
| 25 V (declared normal_v) | 0.147 | 70 ns | 61 ns | 82 ns |
| 39 V (declared max_v, TVS clamp) | 0.095 | 45 ns | 39 ns | 53 ns |

Above about 22 V, which covers the 24 V nominal and the 25 V declared high line, the needed on-time is below the 80 ns typical
TON_MIN. At 39 V it is about half of it. So the part can't switch every cycle at 2.1 MHz over the top of the supply range.

What the part then does is not in the datasheet. The following is inferred from the control scheme in section 8.3.1 (fixed
frequency, peak current mode): each forced 80 ns pulse delivers more energy than the load needs, so VOUT rises. The loop then
skips pulses: either COMP falls, or the OVTP (section 8.3.6) disables the high side when FB is above 108 % of VREF. The bound
is 3.29 V x 1.08 = 3.55 V. Average regulation is kept, but with irregular, lower-frequency ripple and subharmonic noise in the
band the 2.1 MHz choice was meant to avoid. Nothing is driven past a rating, so this is a functional problem, not a damaging
one. At the blank-board load it is in ECO mode anyway (section 8.4.2: sleep below an 80 mA peak). At the 0.15 A design load
with 10 uH the ripple at 24 V is 0.14 A peak to peak, so the part is in CCM and the minimum on-time does bind.

The team's own criterion agrees. The sensor board's U201 note says "the Y version's 90 ns would be at its minimum" (at 26.4 V
to 5 V). The hbridge is a harder case (3.3 V out, 24-25 V in) and uses the Y anyway.

PRs: not changed by PR 26 or PR 27. The PR 30 plan (S4C.3V3.ripple) mentions only light-load skipping, not the on-time limit.

Fix: change U301 to LMR16006XDDCR (0.7 MHz: same SOT-23-6 pinout, ordering table line 1073) and L301 to 22 uH. That gives
ton = 219 ns at 24 V and 136 ns at 39 V. With 10 uH kept, the ripple would be 0.41 A peak to peak at 24 V, still under ILIMIT.

Side note, not flagged: SHDN is tied straight to VM. That is allowed (SHDN recommended 0-60 V, absolute maximum 65 V, section
7.3). The 100 k series resistor in section 8.3.4 is a recommendation only.

## 1b. sensor U201 LMR16006XDDCR (X = 0.7 MHz): NOT REAL

Part: sensor top.py `U201 "LMR16006XDDCR"`, VOUT 5.05 V (56k / 10k).

fSW LMR16006X: 595 / 700 / 805 kHz (section 7.6). The datasheet gives TON_MIN only for 2.1 MHz (80 ns typ); it is taken here
as the same circuit's limit.

| VIN | D (VD 0.45 V) | ton at 700 kHz | ton at 805 kHz |
|---|---|---|---|
| 26.4 V (normal_v) | 0.205 | 293 ns | 254 ns |
| 46 V (declared max_v) | 0.118 | 169 ns | 147 ns |

The worst case is 147 ns, which is 1.8x the 80 ns. top.py's note "on time at 26.4 V in is 270 ns" agrees. Not changed by any PR.

## 2. hbridge R201 1M IDRIVE to GND: NOT REAL (valid setting); the note's current is wrong

drv8701.txt, SLVSCX5B section 7.3.6, Table 5 (page 20): ">500 kΩ to GND, High-Z | 3 V ±5% | 100 mA source | 200 mA sink |
HS OCP ON". The electrical characteristics (section 6.5, pages 7-8) agree: "RIDRIVE > 500 kΩ ±5% to GND: 100 (source) / 200
(sink)". 1 M is over 500 k, so the setting is valid and is the same as leaving the pin open (section 7.3.6: "If this pin is
left unconnected, then the 100-mA source and 200-mA sink setting are selected").

What is wrong is the documentation. top.py's R201 note and README ("100 mA source / 300 mA sink") give 300 mA sink. The 300 mA
row is "68 kΩ ±5% to AVDD" (150 / 300 mA). PR 30's plan already flags this (S4F.NFAULT.dc: "top.py says 300 mA sink") and
uses 200 mA in its gate-time calculation.

Threshold margin, from the arithmetic on Figure 27 (page 20: internal 190 k to AVDD, 310 k to GND, comparator thresholds 0.1 /
1.3 / 2.5 / 3.7 / 4.3 V). The internal resistors are typical, with no tolerance given:
- Open pin: 4.8 V x 310 / 500 = 2.98 V, the middle of the 2.5-3.7 V window.
- 1 M to GND: 310 k || 1 M = 236.6 k, ratio 0.555. That gives 2.66 V at AVDD 4.8 V typ and 2.44 V at AVDD 4.4 V min (section
  6.5: AVDD 4.4 / 4.8 / 5.2 V). If the thresholds are fixed (not ratiometric), a low-AVDD part could fall to the 25 / 50 mA
  setting.
- The datasheet's own 33 k and 200 k rows also come out about 7 % under their table voltages with these typical values. So
  this is a weak inference, not a violation.

Suggested change (optional): mark R201 DNP, or remove it. The open pin selects the same 100 / 200 mA with the most margin.
Correct the top.py and README note to 200 mA sink.

## 3. hbridge D101 SMBJ24CA and Q101 SQJ409EP: MARGIN

Neither datasheet is staged. Numbers:
- SMBJ24CA clamp: 38.9 V at full pulse current, 16 A IPP (title of the DigiKey ST SMBJ24CA-TR listing, found by web search:
  https://www.digikey.com/en/products/detail/stmicroelectronics/SMBJ24CA-TR/654457). top.py also quotes 38.9 V.
- Standoff VR 24 V (the part name).
- VBR 26.7 V min / 29.5 V max at 1 mA, and IR 1 uA max at VR: JEDEC SMBJ series values from memory, UNVERIFIED (search
  snippets did not show them).
- SQJ409EP: -40 V VDS (search result titles "P-Channel 40 V 60A", DigiKey/Vishay; the repo's limits/SQJ409EP.json has the same
  number from the KiCad description).

Standoff against the input: top.py declares normal_v 25 V and the README says "25 V maximum in steady state". 25 V is 1 V
(4 %) above the 24 V VR, so leakage there is not specified. It is still 1.7 V below the 26.7 V breakdown minimum, so the TVS
does not conduct. Leakage is in the microamps, far below the 1 mA VBR test point: no dissipation and no load on the supply.
At the 24 V nominal, VIN equals VR: inside the rating, with no margin. MARGIN, not a violation. PR 30's plan already sets the
bench OVP at 24 V and notes "constraints give VIN a 25 V normal, above that working voltage".

Q101 against the clamp:
- Forward surge, or motor regeneration pumping VM: Q101 is on (VGS = -15 V from D102 through R101), so VDS is only I x RDS(on),
  a few hundred millivolts. VM follows VIN up to the 38.9 V clamp.
- The worst case for VDS is a reverse surge with VM discharged. VIN reaches -38.9 V at full IPP, so VDS = -38.9 V against the
  -40 V rating: a 1.1 V (2.8 %) margin, which a surge above IPP or trace inductance would use up.
- A reverse surge with VM charged: VGS goes negative from VM, Q101 turns on, and the bulk capacitors discharge into the TVS
  (README open item 2). That is a current stress, not a VDS stress.
- A steady reversed supply of -24 V: VDS = -24 V, a 40 % margin.

No rating is exceeded at the specified clamp, so this is MARGIN. Not changed by any PR; README open item 2 and PR 30's S4B and
S4H.M.vm already describe it.

Suggested change: a -60 V P-FET in the same PowerPAK SO-8 footprint, or an ideal-diode controller with an N-FET (README item
2). If 25 V steady is a hard requirement, a 26 V standoff TVS (SMBJ26CA, clamp about 42 V from memory) would need the -60 V FET.

## 4. hbridge 3 mohm shunt, DRV8701 gain, ADC range: MARGIN

drv8701.txt, section 6.5 Electrical Characteristics, page 8:
- AV: 18 / 20 / 22 V/V for 50 < VSP < 200 mV, and 16 / 20 / 24 V/V for 10 < VSP < 50 mV.
- VOFF: 50 typ, 250 max mV.
- CSO: 1 nF max.

Absolute maximum (section 6.1): SP, SN -0.5 to 1 V continuous. Recommended VREF: 0.3 V min, with footnote "Operational at
VREF = 0 to 0.3 V, but accuracy is degraded".

Arithmetic, from top.py values:
- 10 A x 3 mohm = 30 mV. That is inside the 10-50 mV specified band (gain +/-20 %) and far inside the 1 V absolute maximum.
  So it is **in spec**.
- Below 3.33 A (VSP < 10 mV) the gain is not specified. The tighter +/-10 % band starts at 16.7 A.
- SO at 10 A = 0.05 + 20 x 0.030 = 0.65 V typ (0.85 V at VOFF max). ISENSE = SO x 3.3 / (1.5 + 3.3) = 0.6875 x SO, which is
  0.447 V typ, about 13.5 % of a 3.3 V ADC.
- The 0-10 A span is 0.4125 V, about 512 counts of 12 bits, or 19.5 mA per count.
- VOFF can be up to 250 mV, equal to 4.2 A. It has to be calibrated per board, which PR 30's S4E.SO.zero does.
- The 1.5 k / 3.3 k divider only protects against SO going up to AVDD (5.2 V gives 3.575 V, a fault level of about 79 A).
- Chopping limit: ICHOP = (VREF - VOFF) / 0.06. The specified-accuracy VREF minimum of 0.3 V gives 4.2 A typ. Limits below
  about 4 A run with "degraded accuracy". PR 30's 3 A bring-up limit at VREF 0.23 V is in that region.
- C208 10 nF sits behind R205 1.5 k, not on SO, so the 1 nF CSO limit is not violated.

Verdict: within every limit. Accuracy margin is poor: +/-20 % gain plus up to 4 A of offset, and 13.5 % of the ADC range is
used. PR 30's plan (S6.ISENSE.gain) already says "whether 3 mohm is too small"; no PR changes the shunt.

Suggested change (optional): R207 10 mohm 2512 (1 W at 10 A against the LR2512 2 W rating). That gives 100 mV at 10 A (the
+/-10 % band from 5 A), SO 2.05 V, ISENSE 1.41 V (43 % of the ADC). Keep the divider, or change it to 1 k / 2.2 k (AVDD max
5.2 V x 0.6875 = 3.575 V is unchanged).

## 5. hbridge CSD18540Q5B on Package_TO_SOT_SMD:TDSON-8-1: UNCONFIRMED

The CSD18540Q5B datasheet (SLPS498) is not in /mnt/user-data/uploads/** (the manifest has csd25402q3a only) or in
/home/user/ds, so TI's land pattern can't be compared.

What can be checked:
- The netlist (designs/hbridge/out/netlist.json) maps S to pads 1, 2 and 3, G to pad 4, and D to pad 5. That matches the usual
  TI SON 5x6 (Q5B) pinout: S 1-3, G 4, D 5-8 plus the exposed pad.
- The footprint in tools/layout/boards/hbridge/template/board.kicad_pcb ("TDSON-8-1, 5.15x5.9mm", Infineon PG-TDSON-8-1) has:
  pins 1-4 at 1.27 mm pitch, 0.85 x 0.5 mm, at x = -2.9; drain pad 5 at 4.55 x 4.41 mm; four unnumbered 0.75 x 0.5 drain
  fingers at x = +2.905.
- Both are JEDEC-style 5x6 power SON outlines and are commonly treated as cross-compatible. TI's pad and solder-mask
  dimensions were not checked.

The pin assignment is consistent; the land-pattern dimensions are not confirmed. No PR changes it. To close it: compare against
the "Recommended PCB Pattern" page of SLPS498, or switch to a TI-pattern footprint built from that drawing.

## 6. sensor R401 / R402 10R 0603 as the excitation current limit: REAL

Circuit (sensor top.py): AVDD (LP5907 3.3 V) -> R401 10R -> EXC_P (J401 pin 3), and EXC_N (J401 pin 2) -> R402 10R -> GND.
Both are 0603 (0603WAF100JT5E; 0.1 W is the usual 0603 thick-film rating, from memory). The shield is tied to GND only through
1 nF and 1 M.

| Fault | Current | Power in each 10R | Against 0.1 W |
|---|---|---|---|
| EXC+ shorted to EXC- (adjacent pins 3 and 2 of J401, or the cable pair) | 3.3 / 20 = 165 mA | 0.272 W | 2.7x over |
| EXC+ shorted to a grounded conductor (EXC- side bypassed, equipment ground) | 3.3 / 10 = 330 mA demanded, limited by the LP5907 | R401 0.62 W at 250 mA, 1.09 W at 330 mA | 6-11x over |
| Normal, 350 ohm bridge | 8.9 mA | 0.8 mW | fine |

What AVDD can deliver: the LP5907 recommended IOUT is 0-250 mA (testboard_packets/LP5907.md, page 4, section 5.3). So it is
expected to supply at least 165 mA, and up to 250 mA. Its short-circuit current limit is not in the staged pages, and web
search gave only links, no number (about 500 mA typ from memory, UNVERIFIED). The 165 mA case is inside the LP5907's
recommended operating range, so the regulator holds AVDD and the full 0.27 W lands in each resistor. LP5907 dissipation in the
165 mA case is (5.0 - 3.3) x 0.18 A, about 0.3 W in SOT-23-5. A sustained short overheats R401 and R402 until they drift or
open. The protection the README names ("they limit the current into a shorted cable") does not survive the fault it is for.
Not changed by any PR.

Suggested change: R401 and R402 as 2010 (0.5 W) or 2512 parts. Alternatively, raise the value (for example 33 R 1206: 50 mA,
82 mW, inside 0.25 W) at a cost of about 0.6 V of excitation. That cost is acceptable because the measurement is ratiometric
and Kelvin-sensed.

## 7. sensor SP3485 without fail-safe bias, 120R termination via JP601: NOT REAL (receiver is fail-safe)

sp3485.txt, Receiver description and Table 2, Receive Function Truth Table (page 7, Rev 2.0.2):
- "The receiver is equipped with a fail-safe feature that guarantees the receiver output will be in a HIGH state when the input
  is left unconnected."
- Table 2: RE = 0, VA - VB = -50 mV gives RO = 1; -200 mV gives RO = 0; "Open/Shorted" gives RO = 1.

An idle bus that is terminated but not biased has VA - VB = 0 V through the 120 R. That is the "shorted" case of the table and
is above -50 mV, so RO stays high and the UART sees idle, not a break or framing errors.

Parametric caveat (page 2, Receiver DC Characteristics): "Differential input threshold -0.2 min / 0.2 max V", hysteresis
20 mV. Read alone, this would not guarantee 0 V. The truth table is the vendor's explicit statement of the -50 mV and shorted
behaviour, so this report takes it as fail-safe, with at least 50 mV of noise margin on an idle line.

Remaining points:
- Other nodes with non-fail-safe receivers, and the line during a driver turnaround, still rely on the master's bias (README:
  "the bus master is assumed to bias the line"). That is a system assumption, not a fault of this board.
- R601 (DE pull-down) with ~RE tied to DE keeps the receiver enabled in reset. R602 holds RO high while transmitting.

Not changed by any PR. No fix needed. Optional: footprints for 680 R bias resistors (A to 3V3, B to GND), fitted only when this
board is the end node.

---

## Facts for memory (where each was learned)

- The hbridge U301 is LMR16006Y (2.1 MHz) and the sensor U201 is LMR16006X (0.7 MHz) (top.py of each board). TON_MIN is 80 ns
  typ, specified only at 2.1 MHz (lmr16006.txt section 7.6).
- DRV8701 IDRIVE > 500 k to GND or open selects 100 mA source / 200 mA sink (drv8701.txt Table 5). The hbridge top.py and
  README say 300 mA sink, which is wrong.
- The SP3485 truth table gives RO = 1 for open or shorted inputs and for -50 mV (sp3485.txt Table 2).
- No CSD18540Q5B datasheet is staged in uploads.
- Nothing in user memory was used or needed for this task.
