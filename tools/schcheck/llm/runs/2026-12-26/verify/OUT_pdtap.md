# pdtap: reviewer issues checked against datasheets (agent pdtap)

Sources: `designs/pdtap/top.py` (HEAD), its board `layout/pdtap.kicad_pcb`, drawn sheet `out/sheets/output.kicad_sch`,
`/home/user/ds/csd25402q3a.txt` + PDF (SLPS454B), `/home/user/ds/tps54302.txt` (SLVSDG6C).
Open PRs: PR 26 (6qb6g7) changes only LCSC numbers for D101 (C353466), D301 (C2925443), R301, D401: same part
types, no value changes. PR 27 (sor8ku) adds only `sim.json` for pdtap, no top.py change. PR 30 (les0xn) bring-up plan
mentions issues 1, 2 and 5 (noted per item); it does not change the circuit.

Summary: 1 REAL, 2 REAL (clamp vs VIN abs max; standoff part is MARGIN), 3 NOT REAL, 4 MARGIN, 5 NOT REAL (large SOA margin),
6 MARGIN (1-2 % over the headline 3 A, inside the current limits).

---

## 1. R101 (1k 0603) feeding CH224K VDD from 20 V VBUS: REAL

- Arithmetic: CH224K VDD is held by its internal shunt at 3.3 V (3.24/3.3/3.36 V, 0-30 mA, CH224DS1 section 7 p.7
  as read through a web copy and quoted in PR 30's plan.md; the CH224K PDF itself is not available here).
  P(R101) = (20 - 3.3)^2 / 1k = 0.279 W at 20 V; (21 - 3.3)^2 / 1k = 0.313 W at the declared VBUS max of 21 V
  (`declare(vbus, max_v=21)`).
- Rating: R101 is 0603WAF1001T5E (UniOhm 0603 thick film), a 1/10 W (0.1 W) part. That rating is the series
  standard and the LCSC/Tayda listings for 1k 0603 1/10 W; the UniOhm PDF was not read here (WebSearch returned listings
  only, no snippet). 0.28-0.31 W = 2.8-3.1x the 0.1 W rating; even a 0.25 W "high power" 0603 would be exceeded at 21 V.
- The CH224K side is fine: shunt current 16.7 mA (17.7 mA at 21 V) is inside the 0-30 mA shunt range, and the shunt keeps
  VDD under its 3.6 V abs max. So the IC is not the problem, the resistor is.
- WCH's own recommended VDD resistor for >5 V VBUS: UNCONFIRMED. WebSearch (standard) found the datasheet copies
  (uelectronics.com, xonlink, components101) but returns no text; vendor fetch is not allowed. top.py itself says the 1k
  is "from WCH reference drawings, not confirmed against the PDF".
- PRs: not changed. PR 30 plan.md flags it ("R101 runs at about 0.28 W at 20 V", tests S4B.I.R101, S4B.TEMP.R101) as an
  open design item.
- Fix: raise R101 and the package together, e.g. 2.0k-2.2k 1206 (0.25 W): 17.7^2/2.2k = 0.14 W, 57 % of rating; first
  confirm the CH224K operating current is under (4.75 - 3.36)/2.2k = 0.63 mA at vSafe5V, otherwise feed VDD from a
  small 3.3 V LDO on VBUS. Do not tie VDD to the board 3V3: the CH224K shunt (3.24 V min) would sink current from the
  AP2112's 3.3 V output.

## 2. D101 SMAJ20A on VBUS: clamp vs TPS54302 VIN abs max REAL; standoff vs 21 V MARGIN

- Design declares VBUS normal 20 V, max 21 V (`declare(vbus, ..., max_v=21, normal_v=20)`, comment "20 V contract +5 %").
- SMAJ20A numbers (Littelfuse not available here; WebSearch standard: DigiKey listings for Littelfuse/Bourns/Yageo SMAJ20A
  all titled "32.4V Clamp 12.3A Ipp"): VRWM 20 V, VBR 22.2 V min / 24.5 V max (standard SMAJ table; the 22.2 V min is
  also what PR 30 used, marked unverified), VC 32.4 V at Ipp 12.3 A (10/1000 us).
- Clamp: TPS54302 abs max VIN 30 V, SW 30 V (tps54302.txt p.4, 5.1 Absolute Maximum Ratings "VIN -0.3 30");
  recommended VIN max 28 V (5.3). 32.4 V > 30 V: at the TVS's rated surge the buck input is 2.4 V over abs max.
  Linear interpolation VBR(max) 24.5 V -> 32.4 V at 12.3 A: VIN crosses 30 V at about 8.6 A of surge, 28 V at about 5.4 A.
  So the TVS protects the buck only for surges well under its own rating. REAL (the protection does not hold the
  protected pin inside its abs max).
- Standoff: 21 V is 1 V over VRWM 20 V but 1.2 V under VBR min 22.2 V, so the diode leaks more than its spec'd IR (spec
  is only guaranteed at <= 20 V) but does not conduct. VRWM is a selection rating, not an abs max: MARGIN (no margin to VRWM
  at 20 V nominal, -5 % at 21 V; +5.7 % to VBR min). Note a SMAJ22A/24A fixes the standoff but raises VC (35.5 / 38.9 V),
  making the clamp problem worse: no SMAJ part satisfies both with a 30 V buck.
- PRs: PR 26 only changes D101's LCSC number (same SMAJ20A). PR 30 plan sets bench OVP to 20.0 V because of the VRWM and
  notes a real contract can sit at 21 V ("a design item (TVS choice)").
- Fix: pair a VBUS TVS with VRWM >= 21-22 V with a buck rated >= 40 V VIN (or add a PD-rated eFuse/OVP front end);
  with the TPS54302 kept, a 30 V clamp at real surge currents is not reachable with an SMA TVS.

## 3. Q301 CSD25402Q3A pinout: NOT REAL (not reversed)

- Datasheet (csd25402q3a.pdf p.1 "Top View", rendered image; text lines 41-50 of csd25402q3a.txt): pins 1, 2, 3 = D,
  pin 4 = G, pins 5, 6, 7, 8 = S, and the exposed pad is labelled S (connected to pins 5-8). p.4 thermal drawings also show
  the large pad as SOURCE.
- KiCad symbol `Transistor_FET:CSD25402Q3A` (copied in out/sheets/output.kicad_sch): pins 1, 2, 3 = D, 4 = G, 5 = S.
- Footprint `Package_SON:VSON-8_3.3x3.3mm_P0.65mm_NexFET` on the board: pads 1-3 net 5V_OUT, pad 4 SW_GATE, pad 5 is one
  custom copper pad that covers the exposed pad and the pin 5-8 fingers, net 5V_SW (the other unnamed pads are F.Paste only).
- top.py: `q["S"] += v5s` (5V_SW, the supply side), `q["D"] += vout`, gate to R305/R306/C308. Source on the supply, drain to
  the load is the correct high-side P-FET orientation; the body diode (drain->source) points from 5V_OUT back to 5V_SW, as
  PR 30 says. Map matches the datasheet. README open item 4 can be closed.
- PRs: no change.

## 4. D301 SMAJ5.0A on the 5.08 V output: MARGIN

- Output: 5.08 V nominal (expect 5.08 V +-2 % -> max 5.18 V); declared max 5.5 V.
- SMAJ5.0A (standard SMAJ table; Littelfuse PDF not available, WebSearch gave listings only): VRWM 5.0 V, IR 800 uA max at
  5.0 V, VBR 6.40 V min at 10 mA, VC 9.2 V at 43.5 A.
- 5.08-5.18 V is 2-4 % over VRWM (10 % at the declared 5.5 V) but 1.2 V (at 5.18 V) / 0.9 V (at 5.5 V) under VBR min, so
  the diode is in leakage, not breakdown: expect around 1 mA (IR is already up to 0.8 mA at 5.0 V; more when hot), a few mW.
  Negative tempco of VBR at -40 C takes it only a few % lower, still > 5.5 V. No conduction risk; cost is ~1 mA wasted and a
  ~0.03 % error on the 3 A current reading (D301 is after the shunt). Leakage with Q301 off is harmless.
- PRs: PR 26 only changes the LCSC number (Liown SMAJ5.0A); PR 30 has "Stop if ... D301 gets warm".
- Suggested (optional): SMAJ6.0A (VRWM 6.0 V, VBR 6.67 V min, VC 10.3 V; standard SMAJ table, not read from a PDF here)
  gives standoff margin over the 5.5 V declared max; its clamp is still under Q301's 20 V VDS and the 25 V caps.

## 5. Q301 turn-off through R305 x C308 and SOA: NOT REAL (large margin)

- Gate network: on, gate = 5.08 x 10k/110k = 0.46 V, VGS = -4.62 V. Off: gate charges to the source through R305 100k into
  C308 100 nF (+ Ciss ~1 nF), tau ~10.1 ms; time to |VGS| = 0.9 V (VGS(th) typ, csd25402q3a.txt p.2 table, line 160:
  -0.65/-0.90/-1.15 V) = 10.1 ms x ln(4.62/0.9) = 16.5 ms delay (matches PR 30's "about 16 ms").
- C308 is gate-to-source, so it sets the delay, not the VDS slew: once VGS reaches the Miller plateau the gate current
  (|Vplateau|/100k, ~10-15 uA) goes into Cgd only. Qgd 1.1 nC at VDS -10 V (p.2 table) -> roughly 0.5 nC for a 5 V swing ->
  about 40-60 us of plateau.
- Worst cases at the design's 3 A (declare 5V_OUT current_a=3.0):
  - constant-current load: 5 V x 3 A = 15 W for ~50-100 us -> ~1.5 mJ.
  - resistive load (1.7 ohm): peak V^2/4R = 3.75 W while VGS slides from the 3 A point toward threshold; even assuming the
    whole -2.5 V -> -0.65 V tail is linear: 10.1 ms x ln(2.5/0.65) = 13.6 ms x 3.75 W <= 51 mJ (a gross upper bound).
- SOA (p.6 Figure 10, single pulse, TC = 25 C, RthJC 2.3 C/W; read from the rendered graph): at VDS = 5 V the 10 ms line is
  ~20 A (~100 W), the 1 ms line ~50 A, the DC line ~6 A (~30 W). 3.75 W for ~14 ms is ~25x under the 10 ms line; 15 W for
  100 us is far inside the 100 us line (150 A limit). On a real board (RthJA 55-175 C/W, p.3 notes) the transient energy
  above is still small: 51 mJ into the die + pad heat capacity gives a rise of a few K, nowhere near 150 C.
- Conduction at 3 A: RDS(on) 8.9 mOhm max at -4.5 V (p.2) -> 80 mW; top.py's 0.1 W heat estimate covers it.
- PRs: no change. (Related but separate: PR 30 notes Q301 has no current limit in an output short; not this issue.)
- Note: not a SOA problem, but the 16 ms turn-off delay means the switch does not act as fast protection.

## 6. TPS54302 3 A rating vs 3 A output plus the 3V3 rail: MARGIN (~1-2 % over the headline rating, inside the limits)

- 5 V rail load: 5V_OUT 3.0 A (declared) + AP2112 input = 3V3 load (linear regulator; declared 50 mA, realistic ~10-20 mA:
  MCU few mA, LEDs <= 2.7 mA each, INA180 0.26 mA, pull-ups) + dividers (~0.3 mA) -> 3.01-3.05 A.
- TPS54302 rating: "3A continuous output current" (tps54302.txt p.1 features, 6.2 "continuous output currents up to 3A").
  3.05 A is 1.7 % over (0.3-0.7 % with realistic 3V3 load).
- Hard limits (p.6 Electrical Characteristics, CURRENT LIMIT): I(LIM_HS) 4/5/6 A peak, I(LIM_LS) 3.1/4/5.5 A valley.
  Ripple: dI = (20 - 5.08) x (5.08/20) / (10 uH x 400 kHz) = 0.95 A (1.31 A at fsw min 290 kHz). At 3.05 A: peak 3.52 A
  (3.71 A at 290 kHz) vs 4 A min -> 7-12 % margin; valley 2.58 A (2.40 A) vs 3.1 A min. Regulation holds at full load.
- Thermal: top.py estimates 0.75 W in U201; RthJA 57.2 C/W on the TI EVM (p.4 5.4) -> ~43 K rise; 118.9 C/W (JEDEC) would be
  ~89 K. Board budget sets 60 K rise at the buck; fine on a well-poured board, tight otherwise (outside this issue).
- Separate, real limit nearby: L201 SRP7028A-100M rated 3.5 A (README open item 2) is below the peak 3.5-3.7 A and far below
  the 4-6 A current limit; that is the actual current-budget weak point, not the converter.
- PRs: no change.
- Suggested (optional): state the product as "3 A at the terminal including on-board load ~3.05 A from the buck" or limit
  the firmware/advertised output to 2.95 A; or move to a 3.5-4 A buck if margin is wanted.

Sources from WebSearch (standard mode, listing titles only, no page text): DigiKey Littelfuse SMAJ20A listing
(https://www.digikey.com/en/products/detail/littelfuse-inc/SMAJ20A/762284, "32.4V Clamp 12.3A Ipp"); CH224K datasheet
copies located but not readable here (https://uelectronics.com/wp-content/uploads/2025/04/ch224k-Datasheet.pdf);
LCSC C21190 / Tayda "1K Ohm 1/10W 1% 0603" listings for the R101 rating.
