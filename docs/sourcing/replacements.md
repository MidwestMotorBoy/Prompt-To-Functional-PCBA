# Replacements for out-of-stock / low-stock parts (offline research, 2026-12-26)

Data: `parts.db` (tools/sourcing) (scraped 2026-12-26 12:00 UTC, prices updated 2026-12-24; price column = JLC unit price as stored).
Stock = `parts.stock` in that snapshot. "Gone" = `events.event='gone'` (stock fell below 10).
The research itself made no live calls. The lead session later checked the dead codes live (`tools/sourcing/live_checks.json`) and applied the drop-ins (see README.md).
Board wiring was read from `designs/<board>/top.py` and the pin-to-net map in `designs/<board>/out/netlist.json`.

Verdict scale: **drop-in** (same footprint and pinout, ratings same or better, only the LCSC/MPN fields change) /
**footprint-compatible, needs value/config change** / **needs a redesign**.

---

## 1. pdtap U101 CH224K (C970725, ESSOP-10): use CH224A

**Status in the db:** C970725 is not in `parts` or `soldout`. Events: gone 2026-09-15, back 2026-10-24 (150), gone 2026-10-27. Max stock seen was 851 (Sep). The live check says 0.

**Candidates (all WCH, extended):**

| LCSC | MPN | pkg | stock | price | fit |
|---|---|---|---|---|---|
| **C42459160** | **CH224A** | ESSOP-10 | 43 470 | 0.44 | same pads and pins; 4 support parts change (below) |
| C46061833 | CH224Q | DFN-10-EP 2x2 | 11 864 | 0.46 | new footprint |
| C3975094 | CH224D | QFN-20 | 9 685 | 0.34 | new footprint and pinout |
| C5125736 | CH221K | SOT-23-6 | 29 907 | 0.30 | new footprint; resistor-only config |
| C24833806 / C7471904 | HUSB238A / HUSB238 | QFN-16 / DFN-10 3x3 | 5 847 / 14 231 | 0.74 / 0.58 | new footprint and config scheme |
| C603176 | IP2721 | TSSOP-16 | 173 | 0.87 | new footprint; low stock |
| C5244513 | AP33772 | WQFN-24 | 54 | 2.72 | needs I2C host; low stock |

CH224A history: gone on 04-02, 07-03 and 07-14; stock has been ≥ 300 since mid-July (2 622 on 11-20, 967 on 12-01, 43 470 now).

**Pin evidence.** WCH CH224 datasheet V2.1, section 4, tables 4-1 and 4-2 ([PDF](https://atta.szlcsc.com/upload/public/pdf/source/20250227/6D68A1393FFD6E9F0B2393231A5DDBA5.pdf)). ESSOP-10 pin by pin, CH224A vs CH224K:
0 (EP) GND/GND · 1 **VHV**/VDD · 2 CFG2(/SCL)/CFG2 · 3 CFG3(/SDA)/CFG3 · 4 DP · 5 DM · 6 CC2 · 7 CC1 · 8 VBUS · 9 CFG1 · 10 PG.
The board's netlist uses the same numbering: 1 PD_VDD, 2/3 NC, 4+5 PD_DPDM, 6 CC2, 7 CC1, 8 PD_VBUS_DET, 9 PD_CFG1, 10 PD_OK_N, 11 (EP) GND.
Section 7 says CH224A "兼容 CH224K 引脚，多数情况下可在不更改 PCB 的情况下通过更换外围器件进行替换" (pin-compatible with CH224K; it can usually replace it without a PCB change by changing the support parts).

**Differences (datasheet 7.1–7.3):**
- Pin 1 is VHV, a 32 V input with an internal high-voltage LDO, not the 3.3 V shunt-regulated VDD of the CH224K.
- The VBUS pin "需要短接至 VHV" (must be shorted to VHV) and is rated 32 V. It is not fed through a series resistor.
- CFG2 and CFG3 have internal pull-ups of about 10 kΩ. In single-resistor mode they stay floating, which is what the board already does.
- CFG1 is rated 3.8 V on the CH224A, against 8 V on the CH224K.
- The single-resistor table differs. On the CH224A (5.2.1): 6.8k = 9 V, 24k = 12 V, 56k = 15 V, **120k = 20 V**, 210k = 28 V. The datasheet does not say what an open CFG1 selects on the CH224A, whereas on the CH224K open selects 20 V.
- PG is the same: open drain, active low, 32 V absolute maximum.

**Verdict: footprint-compatible, needs a value/config change.** Per datasheet 7.2.1, replacing a CH224K in single-resistor mode means:
1. R101 (1k, VBUS to pin 1): change to **0 Ω**.
2. R102 (10k, VBUS to pin 8): change to **0 Ω**. Pin 8 then sits on VBUS together with pin 1.
3. R103: change from "DNP 24k" to **fitted 120k 1 %**, which is the 20 V request. Don't leave CFG1 open on the CH224A. Update the Notes table to the CH224A values (6.8k/24k/56k/120k/210k).
4. C102 (1 µF on pin 1) now sees VBUS. It is a 25 V 0603 part (CL10A105KB8NNNC), and a hot plug can reach about 27 V. Change it to a 1 µF part rated 35–50 V; the datasheet only says "注意耐压" (mind the voltage rating).
5. Kernel declarations: `volts()` for PD_VDD becomes 21 V, and the `waive("absmax: U101.VBUS")` about R102 can be dropped. The symbol pin 1 name changes from VDD to VHV.

Prefer the CH224A over the CH224Q, which WCH recommends for new designs: the CH224Q is in a 2x2 DFN-10, so it needs a new footprint.

## 2. hvboost U201 LT3757AEMSE#PBF (C671464, MSOP-10-EP): use C671465, the same part on tape and reel

**Status:** in `soldout` since 2026-12-06 (23 before). It has gone four times this year (06-01, 08-19, 09-24, 12-06) and never held more than 23. The other LT3757A codes are sold out too: AHMSE#PBF C671466 (11-13), AEDD#PBF C671462 (12-22), AIMSE#TRPBF C671471 (12-23).

| LCSC | MPN | stock | price | note |
|---|---|---|---|---|
| **C671465** | **LT3757AEMSE#TRPBF** | 120 | 6.72 | same silicon, grade and package; tape and reel. Gone twice (05-11, 08-11); restocked 501 on 09-26 |
| C117124 | LT3757IMSE#PBF | 994 | 6.26 | non-A, I grade. No gone events all year; stock never below 190 |
| C580135 | LT3757EMSE#TRPBF | 480 | 6.49 | non-A, E grade. No gone events |
| C671481 | LT3757IMSE#TRPBF | 194 | 5.81 | non-A, I grade, reel |
| C117410 | LT3757EMSE#PBF | 39 | 5.83 | low stock |
| C580137 | LT3758AEMSE#TRPBF | 16 | 13.30 | 100 V sibling; low stock, 2x price |

**Evidence:** ADI LT3757/LT3757A datasheet ([PDF](https://wcm-cce.cldnet.analog.com/media/en/technical-documentation/data-sheets/lt3757-3757a.pdf)), p.2. The MSE pinout is 1 VC, 2 FBX, 3 SS, 4 RT, 5 SYNC, 6 SENSE, 7 GATE, 8 INTVCC, 9 SHDN/UVLO, 10 VIN, 11 EP = GND. That matches the netlist exactly (U201.1 VC … U201.10 V12, pins 5 and 11 on GND).
- One datasheet covers both versions. The only stated difference is "The LT3757A has improved load transient performance compared to the LT3757" (p.1, p.14). The electrical table has no separate A rows: SENSE limit 100/110/120 mV and FBX 1.569/1.6/1.631 V (p.3) are the same.
- #PBF and #TRPBF differ only in packing.
- E grade is guaranteed at 0–125 °C and characterised at −40 °C. I grade is guaranteed at −40 to 125 °C, so I is equal or better.

**Verdict:** C671465 (LT3757AEMSE#TRPBF) is a **drop-in**: change only the LCSC field. The MPN suffix becomes #TRPBF.

The fallback, C117124 LT3757IMSE#PBF, uses the same footprint and pins and has deep, steady stock. Fitting the non-A part makes the existing Notes accurate; the symbol is already "LT3757EMSE". The only cost is slower no-load-to-heavy-load transient response, and the compensation (R204/C206) is "starting values, not simulated" anyway. I rate it drop-in for pins and ratings and flag only the transient behaviour, which doesn't matter for a 25 mA nixie supply.

## 3. usbdev U301 SHT40-AD1B-R2 (C1550099): use C2909890, the same MPN

**Status:** C1550099 is not in `parts`, `soldout` or `events`. In this db it never had ≥ 10 stock, so it may be a stale or wrong code; the lead session can check it live.

| LCSC | MPN | stock | price | I2C addr | note |
|---|---|---|---|---|---|
| **C2909890** | **SHT40-AD1B-R2** (Sensirion) | 5 974 | 1.65 | 0x44 | same MPN; no gone events |
| C2848306 | SHT40-AD1B-R3 | 14 666 | 1.84 | 0x44 | same die; R3 = larger reel |
| C7461861 | SHT41-AD1B-R2 | 8 352 | 3.24 | 0x44 | better accuracy; gone once (08-24) |
| C5221601 | SHT45-AD1B-R2 | 3 777 | 5.69 | 0x44 | best accuracy |
| C7461849 / C7461852 | SHT40-BD1B / -CD1B | 1 701 / 1 410 | — | 0x45 / 0x46 | **different address**: avoid |
| C7461846 | SHT40-AD1F-R2 | 3 907 | 2.55 | 0x44 | F = PTFE filter membrane; different body/cap |
| C48887140 | GXHT40AD (GXCAS) | 2 138 | 0.82 | 0x44 (claimed) | clone; not verified |

The board wires pins 1 SDA, 2 SCL, 3 VDD, 4 VSS (netlist U301). That is the SHT4x DFN-4 order in Sensirion's datasheet, and the "A" in AD1B fixes address 0x44.

**Verdict:** **drop-in**: C2909890 is the same Sensirion MPN, so only the LCSC field changes. The JLC listing calls the package "DFN-4-EP". The board footprint is the KiCad `..._SHT4x_NoCentralPad`, so the die pad is left unsoldered as now.

## 4. usbdev D301 WS2812B-2020 (C965555): use WS2812B-2020-V6 C52917434

**Status:** C965555 is not in `parts` or `soldout`. Events show 12 gone/new cycles from May to September; the last was gone on 2026-09-15 (46 before). Effectively unavailable since then.

| LCSC | MPN | stock | price | note |
|---|---|---|---|---|
| **C52917434** | **WS2812B-2020-V6** (Worldsemi) | 756 430 | 0.091 | same maker; current revision |
| C5349955 | XL-2020RGBC-2812B (XINGLIGHT) | 160 101 | 0.101 | second source; pinout not verified here |
| C55109522 | WS2812C-2020-V6 | 636 008 | 0.099 | C = lower current; pinout not checked |
| C2890036 | SK6805-EC20 | 24 646 | 0.110 | pinout not checked |

**Evidence:** WS2812B-2020-V6 datasheet V1.2 ([TME PDF](https://www.tme.com/Document/f57342b0dc3e7d573aa1f8b6b5942fcf/WS2812B-2020-V6_V1.2_EN.pdf)). The pin table is 1 DO, 2 GND, 3 DI, 4 VDD. That matches the board's netlist: D301.1 NC (DOUT), .2 GND, .3 GP12, .4 5V.
- VDD is 3.3–5.3 V.
- DIN high threshold V_IH = **0.55·VDD**. The original part's 0.7·VDD is what the board's Note worries about, so the V6 adds margin: at 4.6 V, 0.55 × 4.6 = 2.5 V against the 3.3 V GPIO.
- A 100 nF capacitor is recommended; C302 is already fitted.
- I could not read the package drawing from the PDF text, so the 2.0x2.0 body and pad sizes are not checked here.

**Verdict:** **drop-in** for pins and electrical ratings: only the LCSC/MPN fields change. Two items are still open:
- Check the land pattern against the V6 drawing.
- Check the reset/latch timing in firmware. I believe V5/V6 parts need a longer reset low (about 280 µs) than the original 2020's 50 µs, but I could not read that from the PDF text, so confirm it.

The stock was 0 for long stretches in Mar–Aug; it was restocked heavily afterwards.

## 5. pdtap D301 SMAJ5.0A (C35521): use C2925443 (preferred)

**Status:** C35521 is not in `parts`, `soldout` or `events`; another stale or wrong code. One other SMAJ5.0A, C698961, sold out on 2026-12-14.

| LCSC | MPN / maker | type | stock | price |
|---|---|---|---|---|
| **C2925443** | SMAJ5.0A / Liown | **p** | 75 229 | 0.039 |
| C19077523 | SMAJ5.0A / hongjiacheng | **p** | 74 801 | 0.040 |
| C113952 | SMAJ5.0A / MDD | e | 358 130 | 0.041 |
| C83329 | SMAJ5.0A / Littelfuse | e | 41 045 | 0.110 |

All are 400 W (10/1000 µs), VRWM 5.0 V, VBR 6.4 V min, VC 9.2 V at 43.5 A, unidirectional, SMA (DO-214AC). These figures are from the db desc fields.

**Verdict:** **drop-in**. Same SMA footprint and the same standard rating set; the cathode band is pad 1, which the board puts on 5V_OUT. Check the orientation in JLC's placement preview, as with any TVS.

A note on the existing design, not the swap: a VRWM-5.0 V part on a 5.08–5.5 V rail sits above its working voltage, so leakage can approach the 800 µA I_R spec. An SMAJ5.0A is marginal there; an SMAJ6.0A would give margin. That is a design call for the lead session.

## 6. pdtap R301 CSRF1206FT10L0 (C346479): use a 10 mΩ 1206 1 W, 50 ppm alloy part

**Status:** C346479 is not in `parts`, `soldout` or `events`. Sibling codes are in stock: CSRF1206FT5L00 (C346482) is "1W 5mΩ … ±100ppm" and CSRF0805FT10L0 is 500 mW. So the original is taken as **1 W, ±100 ppm/°C**. That rating is inferred from the series; I did not read it in a datasheet.

| LCSC | MPN / maker | power | TCR | stock | price |
|---|---|---|---|---|---|
| **C201276** | STE1206M1W0R010F / Walter | 1 W | ±50 ppm | 121 850 | 0.049 |
| **C7467248** | FRM121WFR010TM / FOJAN | 1 W | ±50 ppm | 331 567 | 0.030 |
| C46961737 | RE1206F1R010 / jieerrui (alloy) | 1 W | ±50 ppm | 100 225 | 0.051 |
| C2961483 | MFJ06HR010FT / Fenghua | 1 W | ±50 ppm | 38 254 | 0.038 |
| C844910 | WSLP1206R0100FEA / Vishay | 1 W | ±75 ppm | 22 244 | 0.45 |
| C346769 | CSR1206FT10L0 / Stackpole | 0.5 W | ±100 ppm | 5 017 | 0.23 |

Avoid the thick-film 10 mΩ parts (RL1206FR-070R01L, 1206W3F100MT5E): their TCR is ±1500 ppm/°C. The Stackpole CSR1206 is only 0.5 W.

**Verdict:** **drop-in** (value 10 mΩ 1 %, 1 W or more, same 1206 footprint). Pick C201276 or C7467248 for the low TCR at the lowest price. The dissipation is 0.09 W at 3 A, far inside any of them.

I did not check pad geometry. Metal-strip 1206 shunts sometimes recommend longer pads than the generic 1206 land, so look at the chosen part's drawing; the Kelvin taps R302/R303 should tap the pad's inner edge.

## 7. Monolith U401/U501 TPS25751DREFR (C30169739, WQFN-38 REF): no in-stock replacement

**Status:**
- C30169739 is not in `parts`. Events show steady stock of 263–974 from February to September, 40 on 10-20, and **gone on 2026-10-26**. There is no row in `soldout`.
- No other LCSC code for TPS25751DREFR exists in the db.
- TPS25751ADREFR (C55162188) cycled new/gone four times (10-16 to 12-23) and is in `soldout` since **2026-12-23** (20 before). The project already decided against the A part: the repo's `.claude/skills/component-sourcing/SKILL.md` says it is pin-identical but needs a new GUI configuration bundle, its datasheet drops the BQ25756, and the decision was to stay on D and not mix revisions.
- TPS25750DRJKR (C2868209) sold out on 11-27.

| LCSC | MPN | pkg | stock | fit |
|---|---|---|---|---|
| C22460852 | TPS25751SRSMR | VQFN-32 4x4 (RSM) | 2 652 | different package, and **no integrated 20 V 5 A bidirectional switch** |
| C55019396 | TPS25752ASRSMR | VQFN-32 | 30 | different part and package |

**Evidence:** TI product page ([ti.com/product/tps25751](https://www.ti.com/product/tps25751)): "Integrated 20V, 5A, 16mΩ bi-directional load switch (TPS25751D only)". Both variants have the 5 V 3 A source switch. The packages are RSM 32-pin 4x4 and REF 38-pin 6x4. The db listing and the MPN suffix tie S to RSM and D to REF.

**Verdict:** **needs a redesign** if it has to come from JLC stock. The swap to TPS25751S means:
- a new footprint (VQFN-32 4x4 replaces the 2-EP WQFN-38);
- an external back-to-back N-FET power path with gate drive on PPHV, plus its sense and layout;
- a new configuration bundle;
- re-running the review rules (OVP ceiling, PPHV capacitance).

That is too much for a sourcing swap. The recommended path is to keep the D part and buy TPS25751DREFR from a distributor (TI, DigiKey or Mouser) as **consigned parts** (2 per board), or ask JLC for a sourcing quote; the lead session should check distributor lead times. Don't fit TPS25751A, per the project's decision.

## 8. hbridge: low-stock power parts

### 8a. Q101 SQJ409EP-T1_GE3 (C727776): 35 in stock, falling (2 709 on 12-03 → 35 on 12-25), no gone events
Needed: P-channel, −40 V, about 7 mΩ at 10 V, PowerPAK SO-8L, VGS ±20 V. The gate is clamped to −15 V by D102.

| LCSC | MPN | pkg | V | Rds(on)@10V | Qg | stock | price |
|---|---|---|---|---|---|---|---|
| **C7083966** | **SQJ409EP-T1_BE3** (Vishay) | PowerPAK SO-8(L) | −40 | 5.8 mΩ (listing) | 170 nC | 91 | 1.69 |
| C5924516 | SQJ409EP-T2_GE3 | same | −40 | same die | — | 23 | 1.08 |
| C6495662 | SQJ415EP-T1_GE3 | PowerPAK SO-8L | −40 | 14 mΩ | 95 nC | 3 131 | 0.95 |
| C604586 | NVMFS5A160PLZT1G (onsemi) | SO-8FL | −60 | 5.8 mΩ | 160 nC | 1 433 | 3.38 |
| C5208053 | NCEP40P80G (NCE) | DFN5x6 | −40 | 6.3 mΩ | 57 nC | 4 982 | 1.41 (gone 3x this year) |

- **SQJ409EP-T1_BE3** is the same Vishay MPN with a different suffix. "BE3" is to my knowledge a Vishay alternate-site/material code, but I did not confirm that. It has no stock events in the db, i.e. stable. JLC lists the package as "PowerPAKSO-8" against "-SO-8L" for the GE3, so check the BE3 datasheet's package drawing. **Verdict: drop-in, pending that check.** 91 units covers about 90 boards.
- SQJ415EP is the same package and voltage at 2x the Rds(on): 1.4 W at 10 A against 0.7 W. It is footprint-compatible, but needs a thermal recheck (`heat("Q101", 0.7…)` becomes 1.4 W). It is a fallback only.
- The onsemi SO-8FL and NCE DFN5x6 parts have the same S-S-S-G / drain-tab pinout, but the land patterns differ from PowerPAK SO-8L (which has gull-wing feet). **Footprint change**: not recommended.

### 8b. Q201–Q204 CSD18540Q5B (C86513): 42 in stock, 4 per board, very volatile
History: gone seven times since October (10-13, 11-16, 11-26, 12-04, 12-06, …). It was restocked with 964 on 12-23 and fell to 310, 242 and **42 by 12-26**.
Needed: N-channel, 60 V, 2.2 mΩ max at 10 V (1.8 typ), Qg 41 nC, SON 5x6 (board footprint is the KiCad `TDSON-8-1`).

| LCSC | MPN | V | Rds(on)@10V typ/max | Qg / Qgd | stock | price | history |
|---|---|---|---|---|---|---|---|
| **C882766** | **CSD18532Q5B** (TI) | 60 | 2.5 / 3.2 mΩ | 44 / 6.9 nC | 997 | 1.84 | gone 2x |
| C148250 | BSC028N06NS (Infineon) | 60 | 2.8 mΩ (listing) | 49 nC (listing) | 12 622 | 1.03 | no gone events; ≥ 326 all year |
| C501503 | BSC0702LS (Infineon) | 60 | 2.7 mΩ | — | 32 722 | 1.12 | gone 4x |
| C5379811 | TPH2R608NH (Toshiba) | 75 | 2.1 mΩ | 72 nC | 13 908 | 0.90 | gone 1x |
| C19626234 / C55107000 / C49108747 | CSD18540Q5B clones (Tokmas / JSM / ElecSuper) | 60 | 1.5–2.3 mΩ | 85–102 nC | 6 461 / 2 289 / 1 597 | 0.74–0.92 | clones: Qg 2x the original |

**Evidence:** CSD18532Q5B datasheet ([ti.com/lit/gpn/csd18532q5b](https://www.ti.com/lit/gpn/csd18532q5b)): 60 V, VGS ±20 V, RDS(on) 2.5 typ / 3.2 max mΩ at 10 V, Qg 44 nC typ, Qgd 6.9 nC, Qrr 111 nC, VGS(th) 1.5–2.2 V. Package: SON 5x6, DNK0008A "VSON-CLIP".
- The pin table came through garbled in the text extract, so **the pinout is not verified from the PDF**. TI's Q5B parts all use pins 1–3 S, 4 G, 5–8 D, and so does the CSD18540Q5B, which is also a 5x6 SON (Q5B), but confirm the pin drawing.
- The CSD18540Q5B figures (1.8/2.2 mΩ, 41 nC) are from the board's limits file (KiCad library description) and memory, not from a PDF read today.

**Verdict for CSD18532Q5B:** footprint and pinout compatible, same maker and package family, about the same Qg and Qgd (so the DRV8701 IDRIVE setting stays). R_DS(on) is about 40 % higher: conduction loss per FET at 10 A goes from about 0.22 W to about 0.32 W at max. It is not strictly "ratings same or better", so **footprint-compatible but needs a value change**: update the `heat()` estimates for Q201–Q204 from 0.35 W to about 0.45 W and rerun the thermal check. If the thermal margin allows, only the LCSC/MPN fields change.

BSC028N06NS is the steadiest stock and an Infineon TDSON-8, the exact footprint family the board uses. It has 2.8 mΩ, so its thermal hit is a bit larger than the CSD18532Q5B's; take it as the second choice.

Avoid the clones: their Qg is about 2x, which slows the switching edges at IDRIVE 100/300 mA, and their datasheets give typical values only.

### 8c. R207 LR2512D-2W-3mR-1% (Milliohm, C500615): 21 in stock (1 253 → 73 → 26 → 21 in December)
Needed: 3 mΩ, 1 %, 2512, 2 W or more, TCR about 50 ppm. The listing gives 25–50 ppm/°C. The DRV8701 amplifier gain and VREF scaling depend on the exact 3 mΩ value.

| LCSC | MPN / maker | power | TCR | stock | price |
|---|---|---|---|---|---|
| **C728307** | PA2512FKE7W0R003E / YAGEO | 2 W | ±50 ppm | 11 196 | 0.164 |
| **C459666** | RLP25FEER003 / TA-I | 2 W | ±50 ppm | 9 105 | 0.064 |
| C5375415 | HoYLR2512-2W-3mR-1% / Milliohm (same maker) | 2 W | not listed | 9 309 | 0.047 |
| C7467252 | FPM253WFR003TML / FOJAN | 3 W | ±50 ppm | 16 091 | 0.043 |
| C154686 | LR2512-23R003F4 / RALEC | 3 W | ±25 ppm | 6 302 | 0.138 |
| C5224162 | SEWF2512F3L00P9 / RESI | 4 W | ±25 ppm | 22 438 | 0.322 |

**Verdict:** **drop-in** on value, size, power and TCR: only the LCSC/MPN fields change. Pick C728307 (Yageo) or C459666 (TA-I). C154686 (RALEC) is the choice if 25 ppm matters.

I could not read the original's datasheet (the LCSC datasheet URL returns a JavaScript shell), so terminal length and land pattern are **not compared**. Low-ohm metal-strip 2512 parts often have wide terminations; check the chosen part's land pattern against `R_2512_6332Metric`, and keep the Kelvin taps (R208/R209) on the inner pad edge.

---

## Open items
1. Live-check C671465, C2909890, C52917434, C42459160, C2925443, C201276 / C7467248, C7083966, C882766 / C148250 and C728307 / C459666. In particular: C1550099, C35521 and C346479 never appear in this db, so confirm the original codes are really dead before switching.
2. CH224A: confirm the 0 Ω / 120k / 50 V cap changes against the datasheet's reference drawing (section 7.2.1 says "R1, R2 short or 0 Ω, Rset to the CH224A value"); I read it from the text only.
3. WS2812B-2020-V6: confirm the land pattern and the reset timing in firmware.
4. SQJ409EP-T1_BE3: confirm the package drawing is PowerPAK SO-8L.
5. CSD18532Q5B: confirm the pinout from the PDF drawing and rerun the H-bridge thermal check with 3.2 mΩ max.
6. TPS25751DREFR: distributor lead time and consignment, or a JLC sourcing quote.
7. Pad geometry of the 10 mΩ 1206 and 3 mΩ 2512 shunt replacements.

## Sources
- WCH CH224 datasheet V2.1: https://atta.szlcsc.com/upload/public/pdf/source/20250227/6D68A1393FFD6E9F0B2393231A5DDBA5.pdf
- CH224 overview: https://done.land/components/power/powersupplies/usb/usbtriggers/ch224/
- ADI LT3757/LT3757A: https://wcm-cce.cldnet.analog.com/media/en/technical-documentation/data-sheets/lt3757-3757a.pdf
- Worldsemi WS2812B-2020-V6 V1.2: https://www.tme.com/Document/f57342b0dc3e7d573aa1f8b6b5942fcf/WS2812B-2020-V6_V1.2_EN.pdf
- TI TPS25751 product page: https://www.ti.com/product/tps25751
- TI CSD18532Q5B datasheet: https://www.ti.com/lit/gpn/csd18532q5b
