# OUT_hv_usb_mono: hvboost (1-4), usbdev (5-6), monolith (7-11)

Repo state: HEAD 140310e. PR branches checked: PR 26 `origin/claude/project-thread-6qb6g7`, PR 27 `origin/claude/project-thread-sor8ku`,
PR 30 `origin/claude/project-thread-les0xn`. None of the three PRs touches `spikes/01-blocks-as-code` or `spikes/02-seeded-faults`, so
issues 7-11 are the same on every branch. Scripts behind the numbers: /tmp/hvu/sim1.py (issue 1), /tmp/hvu/ts.py (issue 7).

| # | Board | Verdict | One line |
|---|---|---|---|
| 1 | hvboost | **REAL** | If D202 shorts, 3V3 goes over the 4.0 V abs max within about 1 ms, even with the MCU drawing its most current |
| 2 | hvboost | **NOT REAL / MARGIN** | README sets no number for ripple or hold-up. With bias loss the ripple is about 0.25-0.5 V (0.3 % of 171 V) |
| 3 | hvboost | **NOT REAL** | The MCU is the I2C target. README and J402 Notes both say the external bus master provides the pull-ups |
| 4 | hvboost | no change | PR 27 changes only R204/C206. Issues 1-3 are the same with it (it already models the bias loss in its loop check) |
| 5 | usbdev | **REAL on main, closed by PR 26** (V6 VIH number UNCONFIRMED) | Old part: 0.7 x VDD goes above 3.3 V once VDD > 4.71 V. V6 at 0.55 x VDD has about 0.5 V margin. The reset-time note is a firmware item only |
| 6 | usbdev | **NOT REAL (MARGIN: dim)** | About 0.3-0.65 mA. Visible as an indicator |
| 7 | monolith | **NOT REAL** (intentional) | The window is shifted on purpose: the NTC sits on the FETs. Hot 94.5 C, cold -7.5 C. Firmware must clear EN_JEITA |
| 8 | monolith | **REAL (note and part disagree)**; overstress **UNCONFIRMED** | Both block code and production board specify 0402 1/16 W. The note's 1206 0.25 W is not built |
| 9 | monolith | **REAL (on paper, low physical risk)** | Shou Han TYPE-C 16PCB1.6 IP68 says "VOLTAGE RATING: 20V MAX". VBUS is declared 22 V max, 20 V normal |
| 10 | monolith | **NOT REAL** | 10 uH + 22 uF is TI's standard combination. MARGIN on the output cap's DC-bias loss |
| 11 | monolith | **NOT REAL** (intended) | Both ports in SafeMode, I2C addresses #1 and #2 |

---

## 1. hvboost: D202 short dumps HV through R218 + D203 into 3V3. **REAL**

**Path and limits**
- D202 short puts OVP_A at HV. Current goes HV → R218 10k → FBX → D203 (1N4148W) → 3V3.
- FBX sits near 3V3 + 0.7 V, far above the 1.6 V reference. The LT3757 stops switching (FBX over-voltage lockout).
- HV then discharges through R218 into 3V3. After that, V12 keeps feeding the path through L201 and D201 (HV ≥ VIN − 0.9 V).
- R212 (10.2k, FBX to GND) takes only about 0.39 mA.
- HT7533 is a series LDO. It cannot sink current, so nothing on 3V3 absorbs the inflow except the MCU's own supply current.
- STM32G030 abs max: VDD −0.3 to **4.0 V** (DS12991 Rev 6, Table 18 "Voltage characteristics", p.40).
- MCU supply current at its highest: IDD(Run) 64 MHz, Range 1, flash, max **7.5 mA** at 85 C (Table 25, p.44). Typical at 16 MHz is 1.6 mA. Stop and Standby are µA (Tables 27-29, p.46).

**Charge and energy**
- 3V3 capacitance: C402 10 µF + C403 4.7 µF + C404 0.1 µF = **14.8 µF** nominal (about 10 µF after X5R bias).
- Starting current into 3V3: (171 − 4.0) V / 10 kΩ = **16.7 mA**, minus 0.39 mA in R212, so about **16.3 mA**. That is twice the MCU's maximum draw.
- The rail rises at about 1.1 V/ms (16 mA / 14.8 µF). It goes from 3.3 V to 4.0 V in about 0.65 ms. The HV time constant is about 21 ms (10k x 2.1 µF), so HV has barely moved by then.
- HV stored charge from 171 V down to VIN (~11 V):
  - nominal 2.1 µF: Q = 336 µC, E = ½CV² = 30.7 mJ
  - with typical X7R bias loss (0.69 µF, see issue 2): Q ≈ 110 µC, E ≈ 10 mJ
- With no sink, that charge would lift 14.8 µF by 7.5 V (bias-reduced case) to 22.7 V (nominal case).

**Time-step model** (/tmp/hvu/sim1.py: LDO holds the floor at 3.3 V; MCU modelled as a resistor; bleeder and divider strings included):

| HV caps | 3V3 caps | MCU load | Peak 3V3 | Over 4.0 V after |
|---|---|---|---|---|
| 2.1 µF | 14.8 µF | 7.5 mA (max) | 4.9 V | 1.4 ms |
| 2.1 µF | 14.8 µF | 1.6 mA | 10.3 V | 0.7 ms |
| 2.1 µF | 14.8 µF | Stop | 17 V; stays ~17 V, fed from V12 through L201/D201 | 0.65 ms |
| 0.69 µF | 10 µF | 7.5 mA | 4.4 V | 1.1 ms |
| 0.69 µF | 14.8 µF | 1.6 mA | 6.6 V | 0.8 ms |
| 0.69 µF | 10 µF | Stop | 11 V, steady | 0.45 ms |

The rail goes over 4.0 V in every case, including the MCU at its 7.5 mA maximum. In Stop or Standby the steady feed from V12 holds it far above 4.0 V indefinitely.

The README states the fault but understates it. Open item 10 says "about 1.2 mA steady, more for milliseconds … the rail can rise", and the R218 fault note says "1.2 mA into the 3.3 V rail". The arithmetic shows 16 mA at the start and a sure abs-max violation.

**PRs:** none change it.
- PR 26: LCSC numbers only (U201, R205, D401).
- PR 27: R204/C206 only.
- PR 30 bring-up plan: checks D203's orientation and forward drop (S1.D.D203) but has no step for this fault.

**Fix:** stop D203 from dumping into 3V3. Either:
- clamp FBX to GND with a ~4.7-5.1 V zener (it carries ≤17 mA, under 0.1 W) and remove D203's connection to 3V3, or
- add a 3.6-3.9 V shunt clamp on 3V3 rated for 17 mA peak.

In both cases R218 still has to survive about 2.9 W for about 20 ms.

## 2. hvboost: 250 V X7R output caps at 171 V. **NOT REAL** (no requirement is violated); **MARGIN**

**Parts** (top.py): C208 "1206 X7R 100 nF 250 V", C209 and C210 "1812 X7R 1 µF 250 V". These are generic: no maker part number and no LCSC number, so no maker curve exists. 171 V is 68 % of the 250 V rating.

**Typical X7R class figures** (a class figure for mid-voltage 1206/1812 X7R, NOT this part): about 25-50 % of nominal capacitance kept at 70 % of rated DC voltage. PR 27's `sim.json` uses 0.33 for the same parts ("typical maker curves … UNVERIFIED").

| Kept fraction | Effective C (of 2.1 µF) |
|---|---|
| 0.25 | 0.53 µF |
| 0.33 | 0.69 µF |
| 0.50 | 1.05 µF |

**Ripple** at 25 mA, 100 kHz, DCM:
- The diode conducts for D2·T ≈ 0.36 µs. Between pulses the load drains the caps for about 9.6 µs.
- ΔV = 25 mA x 9.6 µs / C = **0.46 / 0.35 / 0.23 V** for the three cases above.
- ESR step: 1.76 A x ~5 mΩ ≈ 9 mV, negligible.
- That is ≤0.27 % of 171 V. The README estimated 0.12 V nominal and "several times that" with bias loss, which agrees.
- At no load a minimum-on-time pulse carries ½·33 µH·(16 V·220 ns / 33 µH)² ≈ 0.19 µJ, which moves HV by about 2 mV.

**Hold-up:** the README sets none. Its prompt says "about 170 V at 25 mA", with no ripple or hold-up number.
- With 0.69 µF, HV droops 5 % (8.5 V) in 0.23 ms at 25 mA (0.72 ms nominal).
- Stored energy is about 10 mJ instead of 30 mJ. That also makes issue 1 and the discharge hazard a little smaller.

**Loop:** PR 27's compensation gate already includes the bias loss (cout_derate 0.33) and reports PM ≥51.7 deg at all 192 corners.

The only numeric limit anywhere is PR 30's bring-up step S4E.V.ripple, "≤ 2 V" at no load. The estimate is far under it.

**Verdict:** no README requirement exists to violate, and every computed number has large margin (ripple 0.2-0.5 V against a 2 V bring-up limit).
- Real residual: the capacitance is unknown until a maker part is chosen. That is README open item 5.
- Suggestion: name a part with a published DC-bias curve, e.g. a 250 V C0G or a 450 V X7R. Not needed for compliance.

## 3. hvboost: no I2C pull-ups on J402. **NOT REAL**

- J402 Notes (top.py): "GND, 3V3, SDA, SCL; the bus master provides the pull-ups".
- README open item 13: "The I2C header has no pull-ups (the bus master provides them) and no protection."
- The MCU docstring calls J402 an "I2C control header". So the STM32 is the target and the external device is the master that supplies the pull-ups.
- With nothing plugged in, firmware can enable the internal pull-ups: RPU 25/40/55 kΩ (DS12991 Table 48, p.61). That keeps SDA/SCL from floating.
- Nothing is violated.
- Two related points are already open items: the bus shares the HV ground (safety, open item 1), and the PA9/PA10 remap is unverified (open item 6).

**PRs:** no change. PR 30's plan tells you to unplug the I2C master before enabling HV.

## 4. hvboost: PR 27 (R204/C206). **No change to 1-3**

- PR 27 changes compensation from 10k + 47 nF to 68k + 22 nF (C23231, C21122) and adds `sim.json`.
- Issue 1 (fault path through R218/D203, converter stopped), issue 2 (switching ripple set by C_out and load) and issue 3 (I2C) do not depend on the VC network.
- PR 27 actually closes part of issue 2's "loop response with nominal C" concern: its loop check uses the 0.33 derate.
- PR 26's hvboost changes are LCSC/MPN only and touch none of issues 1-3.

## 5. usbdev: WS2812B data at 3.3 V. **REAL on main; closed by PR 26**, if the V6 VIH figure holds (UNCONFIRMED)

**VDD of the LED**
- VBUS (Type-C default 4.75-5.5 V) − PTC (~0.1-0.2 V at 0.35 A) − B5819W (~0.3-0.45 V) ≈ **4.1-5.1 V**.
- At the declared 5.25 V operating point it is about 4.7-4.9 V.

**Main** (WS2812B-2020, `limits/WS2812B-2020.json`: VIH_RATIO 0.7, UNVERIFIED from memory)
- VIH = 0.7 x 4.9 = **3.43 V**, above the 3.3-3.37 V GPIO high level.
- The pixel fails once VDD > 3.3 / 0.7 = **4.71 V**, which covers most of the normal range.
- The top.py note ("3.3 V is above 0.7 x VDD = 3.2 V") assumed VDD = 4.6 V.
- RP2040 VOH at a µA load is about IOVDD (no VOH row in the RP2040 packet).

**PR 26** swaps to WS2812B-2020-V6 (LCSC C52917434). Its note gives DIN high threshold 0.55 x VDD.
- At VDD 5.15 V that is 2.83 V, about 0.5 V of margin under 3.3 V.
- At VDD 4.1 V it is 2.26 V.

**WebSearch** (standard mode, 3 queries): the results confirm the part and datasheet exist (TME "WS2812B-2020-V6_V1.2_EN.pdf", LCSC/JLC C52917434). The search tool returned only titles and URLs, no text from the datasheet, so the **0.55 x VDD figure could not be read and stays UNCONFIRMED**. Fetching the PDF is outside the brief.

**Two loose ends in PR 26**
- It does not update `designs/usbdev/limits/WS2812B-2020.json`, which still says VIH_RATIO 0.7. A rule run on PR 26 would still flag it until that file is changed.
- **Reset time:** Tom Verbeure's "WS2812B Reset Old and New" (search result title) says the newer WS2812B parts need a much longer reset low, from memory ≥280 µs against ≥50 µs. It does not matter for the hardware (one LED, DOUT not connected). It does matter for firmware: hold DIN low at least the V6 reset time between frames, or updates merge into the same frame. The PR 30 usbdev plan has no step for it.

**Fix:** none in hardware beyond PR 26. Update the limits file to the V6 figure from its datasheet, and add the latch delay as a firmware requirement.

Sources: [TME WS2812B-2020-V6 V1.2 EN](https://www.tme.com/Document/f57342b0dc3e7d573aa1f8b6b5942fcf/WS2812B-2020-V6_V1.2_EN.pdf), [LCSC C52917434](https://www.lcsc.com/product-detail/C52917434.html), [WS2812B reset old and new](https://tomverbeure.github.io/2019/10/13/WS2812B_Reset_Old_and_New.html). Titles only, no numbers were returned.

## 6. usbdev: blue LED D302 from GP13 through 1k. **NOT REAL (MARGIN: dim but visible)**

- The part on main is "0603 blue LED" (C72041). PR 26 makes it XL-1608UBC-04 (C965807). WebSearch shows DigiKey listing it as "Blue 465nm … 3V 0603", i.e. Vf about 3 V at its test current. No Vf curve was returned.
- At sub-mA current an InGaN blue drops about 2.6-2.9 V (typical class figure, not this part).
- I = (3.3 − Vf) / 1 kΩ ≈ **0.4-0.65 mA**, and 0.3 mA even at Vf 3.0 V. RP2040 drive (4 mA default) is not a limit.
- At about 0.5 mA, a 0603 blue gives roughly 1-3 % of its 20 mA intensity. That is a few mcd: visible as an indoor indicator, dim in daylight.
- No limit is crossed.

**Optional:** 470 Ω gives about 1-1.4 mA.

Source: [DigiKey XL-1608UBC-04](https://www.digikey.com/en/products/detail/xinglight/XL-1608UBC-04/25673330) (title only).

## 7. monolith: BQ25756 TS network (1.8k REGN-TS, 5.6k TS-GND, 10k B3435 NTC). **NOT REAL (intentional)**; firmware dependency

**TS as % of REGN** (/tmp/hvu/ts.py; NCP15XH103 as a beta curve, B 3380 and 3435 give the same to 0.4 %):

| Temp | NTC | Design TS | BQ25756 threshold (charge mode, SLUSEN5A p.10-11) | TI example 5.24k/30.31k |
|---|---|---|---|---|
| 0 C | 28.2-28.7k | **72.2 %** | VT1_RISE 73.25 % (72.75-73.85) | 73.6-73.8 % |
| 10 C | 18.2-18.4k | **70.4 %** | VT2_RISE 68.25 % | 68.5 % |
| 25 C | 10k | 66.6 % | (normal below VT2_FALL 66.95 %) | 58.9 % |
| 45 C | 4.85-4.90k | **59.2 %** | VT3_FALL 44.75 % | 44.4-44.6 % |
| 60 C | 2.98-3.04k | **52.1 %** | VT5_FALL 34.375 % | 34.1-34.5 % |

Where this network actually trips:

| Threshold | Trips at |
|---|---|
| Cold | −7.5 C |
| Cool | 19.3 C |
| Warm | 74 C |
| Hot | 94.5 C |

- Reprogramming REG0x1B (p.46) cannot pull "hot" back to 60 C. The lowest hot option, 41.2 % ("50 C"), is reached only at about 81 C.
- So as a *cell* JEITA window it would be badly wrong.

**Why it is intentional**
- The production board (`tools/battery-bank/groundup/base.json`) gives the intent:
  - TH401 Notes: "beside FETs".
  - R515/R415 Notes: "TS RT1 … With R416 5.6k and the 10k B3435 FET NTC: hot 94.5 C, warm 74 C, cool 18.8 C, cold -7 C; open NTC reads 75.7 % of REGN (above VT1_RISE max 73.85 %, caught as cold in charge mode)".
  - My arithmetic gives the same numbers.
- Cell temperature is handled by the BQ40Z50 (TH101/TH104 on the cells).
- The block-as-code copy (`blocks/usb_port.py` lines 192-198) lost these notes, which is likely why reviewers flagged it.

**Residual (firmware, not a hardware limit)**
- EN_JEITA resets to 1 (REG0x1C, p.46-47), and JEITA_ISETC resets to 01b = 20 % ICHG.
- With this network the "cool" region is any FET temperature below about 19 C. A cold-start charge would run at 20 % ICHG until firmware clears EN_JEITA.
- The repo's battery-protection-config skill already says "The charger's own JEITA stays off if its NTC sits on FET copper".

**PRs:** none.

**Suggestion:** copy the production notes into usb_port.py and record "firmware clears EN_JEITA" as a requirement. If a cell window were ever wanted, the eq. 6/7 values for NCP15XH103 are RT1 ≈ 5.1k, RT2 ≈ 27-29k.

## 8. monolith: R101-R104 0402 vs note "1206 (0.25 W)". **REAL (note and specified part disagree); overstress UNCONFIRMED**

**What the design specifies**
- `blocks/cells_gauge.py` lines 131-138: value 100, footprint "0402", LCSC C25076, MPN 0402WGF1000TCE (UNI-ROYAL 0402, 1/16 W = 62.5 mW, class figure).
- The production board base.json has the same: `Resistor_SMD:R_0402_1005Metric`, C25076.
- Only the Notes say "1206 (0.25 W): survives the open-cell fault current until CUV opens DSG (review #7)". The fix the note describes was never carried into the part fields, on either the block code or the production board.

**Fault dissipation** (per resistor, open cell with load current bypassing through two 100 Ω inputs and the gauge's input structure)
- I = (V_gap − ~0.7 V) / 200 Ω and P = I²·100 Ω:

| V_gap | I | P per resistor |
|---|---|---|
| 4.2 V (one cell) | 17.5 mA | 31 mW (fits 0402) |
| 5.7 V | 25 mA | 62.5 mW (0402 limit) |
| 8.4 V | 38.5 mA | 148 mW (over 0402, fits 1206) |
| 10.7 V | 50 mA | 250 mW (1206 limit) |

- Cell balancing (about 10 mA class) gives about 10 mW, which is fine.
- How large V_gap gets depends on the BQ40Z50's internal input/ESD path and the CUV delay. The BQ40Z50 datasheet is not in /home/user/ds (only its limits json) and the "review #7" calculation is not in the repo. So whether the 0402 actually overheats cannot be shown here: **UNCONFIRMED**.

**PRs:** none.

**Fix:** either change R101-R104 to 1206 100 Ω (e.g. 1206W4F1000T5E) on block code and board, or delete the note and record a fault calculation showing 0402 is enough.

## 9. monolith: J401/J501 USB-C 20 V rating vs VBUS 22 V. **REAL (paper exceedance); low physical risk**

**Which connector**
- `blocks/usb_port.py`: value "TYPE-C 16PCB1.6 IP68", footprint `MonolithDev:USB_C_Receptacle_ShouHan_TYPE-C_16PCB1.6_IP68`, LCSC C55629729.
- So the sheet that applies is **usb-c-16pcb1.6-ip68.txt**. The 0.8 mm variant is "History" per batterybank_README.md.

**Rating** (usb-c-16pcb1.6-ip68.txt, p.1 notes)
- "1.CURRENT RATING: 5.0 A MAX", "2.VOLTAGE RATING: 20V MAX", "RATING 20V5A".
- "5.DIELECTRIC WITHSTAND VOLTAGE, AC 100V FOR 1 MINUTE".
- The 0.8 mm variant says the same 20 V. `spikes/02-seeded-faults/limits/USB_C_Receptacle.json` records it as rec_max 20 V, p.1.

**Design:** `declare(vbus, max_v=22, normal_v=20)`. The ACOV stop is 22.5 V.
- Normal 20 V uses 100 % of the rating.
- PD 20 V with source tolerance (±5 %, 21 V, USB PD spec from memory) and the 22 V declared ceiling exceed "20V MAX" by 5-10 %.

**Physical risk:** low. 20 V is the Type-C standard-power class rating, and the insulation is tested at 100 V AC (141 V peak) for 1 minute. It is still a datasheet-number exceedance under the strict rule.

**PRs:** none.

**Fix:** waive it, citing the Type-C 20 V class rating and the 100 VAC withstand, or pick a receptacle rated ≥ 24-48 V (EPR-rated).

## 10. monolith: TPS62177 with 10 µH. **NOT REAL**

- TPS62177 datasheet (SLVSB35C), Table 2 "Recommended LC Output Filter Combinations", p.14:
  - **10 µH with 22 µF is "the standard value and recommended for most applications"** (footnote 2).
  - 10 µH is also marked for 47/100/200 µF. 22 µH is marked only for 100-200 µF.
- Table 3 (p.15) lists only 10 µH inductors as tested. The EVM/typical application uses 10 µH (LPS4012).
- Design: L201 10 µH FNR4030S100MT with C207 22 µF 25 V 0805, an exact match.

**Inductor current** (eq. 6-7, η 0.9, 16.8 V in, L_min 8 µH, f 1 MHz)
- ΔIL = 0.36 A, so IL(max) = 0.5 + 0.18 = 0.68 A at the 0.5 A declared load.
- The switch current limit is 1.0 A typ / 1.2 A max (ILIMF, p.5).
- FNR4030S100MT's Isat is not in the repo: UNCONFIRMED. Ask for ≥ 0.82 A (IL max + 20 %), and ideally ≥ 1.2 A to ride the current limit.

**MARGIN:** Table 2's footnote assumes ±20 % on L and C. A 22 µF 25 V X5R 0805 at 3.3 V typically keeps only about 50-70 % (class figure), i.e. 11-15 µF. That is below the 17.6 µF the footnote covers, though still above the 10 µF column. Consider a 1206 or a second 22 µF.

**PRs:** none.

## 11. monolith: U401 vs U501 ADCIN1 strapped differently. **NOT REAL (intended)**

- `blocks/usb_port.py` line 70: `pd["ADCIN1"] += ldo_3v3 if adcin1_high else gnd`; ADCIN2 is GND on both. `top.py` passes adcin1_high=True for port 1 (U401) and False for port 2 (U501). The docstring says "It sets the I2C target address, so the two ports must differ."
- TPS25751 (SLVSH93A) Table 8-2, p.39: ADCINx tied to LDO_3V3 decodes as 7, tied to GND as 0.
- Table 8-6, p.45:

| Port | ADCIN1, ADCIN2 | Mode | Address index |
|---|---|---|---|
| U401 | (7, 0) | SafeMode | #1 |
| U501 | (0, 0) | SafeMode | #2 |

- Table 8-5, p.43: #1 = 0x20, #2 = 0x21 (7-bit). Both are available during boot.
- SafeMode is "recommended when the application loads the patch from EEPROM", and each port has its own M24512 EEPROM on I2Cc (p.44: one EEPROM per device, 0x50).
- Both controllers share the I2Ct bus (SDA/SCL) with the MCU, so different addresses are required, and this strapping gives exactly that with the same dead-battery behaviour.

**PRs:** none.

---

### Notes for the caller
- Issue 1 is the only clear hardware bug among 1-6. README open item 10 knows about it but quotes 1.2 mA where the inrush is about 16 mA.
- Issue 7's reviewer finding comes from a lost note. The production base.json documents the FET-sensor intent.
- Issue 8's mismatch is in the production board too, not only the spike.
