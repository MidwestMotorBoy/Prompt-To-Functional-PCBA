# Sourcing gate results, 2026-12-26

These are the results of `tools/sourcing/gate.py` on the five test boards and Monolith, for an order of 5 boards. The
catalogue snapshot is pcbparts-mcp, scraped 2026-12-26 12:00 UTC. Ten flagged codes were checked live through the KiCad
MCP (`tools/sourcing/live_checks.json`). Nothing was ordered or quoted. Per-board reports: [hbridge](hbridge.md),
[hvboost](hvboost.md), [pdtap](pdtap.md), [sensor](sensor.md), [usbdev](usbdev.md), [monolith](monolith.md). The chip
replacement research is in [replacements.md](replacements.md).

## What was wrong before this change

| Board | Line | Problem | Found by |
|---|---|---|---|
| pdtap | U101 CH224K C970725 | 0 in stock (live). Sold out twice since October | snapshot + live |
| hvboost | U201 LT3757AEMSE#PBF C671464 | sold out since 2026-12-06 | snapshot |
| usbdev | U301 SHT40 C1550099 | **wrong code**: C1550099 is SN74ALS112AD, a TI flip-flop | live |
| usbdev | D301 WS2812B-2020 C965555 | 0 in stock (live) | snapshot + live |
| pdtap | D301 SMAJ5.0A C35521 | code not found at JLC | live |
| pdtap | R301 10 mΩ CSRF1206 C346479 | 1 in stock (live) | snapshot + live |
| pdtap | D101 SMAJ20A C114005 | **wrong code**: C114005 is an SMBJ45A | MPN check |
| hbridge, hvboost | R210-R213, R205 4.7 Ω C23140 | **wrong code**: C23140 is 33 Ω (the MPN 0603WAF470KT5E is C23164) | value check |
| hbridge, sensor | C301, C201 2.2 µF 50 V C13832 | **wrong code**: C13832 is 1 µF 100 V (CL31B225KBHNNNE is C50254) | value check |
| 5 boards | green LED C72043, blue LED C72041 | 0 in stock (live). Both left the basic list in 2025 | snapshot + live |
| Monolith | U401/U501 TPS25751DREFR C30169739 | 0 in stock (live). Sold out since 2026-10-26, and no other code exists | snapshot + live |

The gate pays off most on the wrong codes. The intent check can't see them, because it reads values from the design,
not from the code. A wrong gate resistor (33 Ω for 4.7 Ω) or the wrong TVS would have been assembled without anyone noticing.

## Applied (only the LCSC/MPN fields changed; nets, footprints and constraints are unchanged)

| Board | Refs | Old | New |
|---|---|---|---|
| hbridge, hvboost | R210-R213, R205 | C23140 | C23164 0603WAF470KT5E (basic) |
| hbridge, sensor | C301, C201 | C13832 | C50254 CL31B225KBHNNNE (basic) |
| hbridge, hvboost, pdtap, sensor, usbdev | green LED | C72043 | C965804 XL-1608UGC-04 (same 520-535 nm, Vf 3.3 V) |
| usbdev | D302 blue LED | C72041 | C965807 XL-1608UBC-04 |
| pdtap | D101 | C114005 | C353466 SMAJ20A |
| pdtap | D301 | C35521 | C2925443 SMAJ5.0A (preferred) |
| pdtap | R301 | C346479 CSRF1206FT10L0 | C7467248 FRM121WFR010TM (1 W, ±50 ppm, better TCR) |
| usbdev | U301 | C1550099 | C2909890 SHT40-AD1B-R2 (same MPN, address 0x44) |
| usbdev | D301 | C965555 WS2812B-2020 | C52917434 WS2812B-2020-V6 (same pinout; check the reset time in firmware) |
| hvboost | U201 | C671464 #PBF | C671465 LT3757AEMSE#TRPBF (same part on reel; 120 in stock, so it's thin) |

`designs/*/out/netlist.json` and `designs/pdtap/fab/pdtap-bom.csv` were updated to match. The drawn sheets, PDFs,
`.net` files and board templates still show the old codes until the next `build.sh` run, which needs Docker. Those
codes are only text fields, so connectivity is the same.

## Not applied: these need a design decision

- **pdtap CH224K → CH224A (C42459160, 43k in stock).** Same ESSOP-10 pads and pins, but four support parts change:
  R101 and R102 become 0 Ω, R103 becomes a fitted 120k for 20 V, and C102 needs a rating of 35-50 V. The pin-1
  limits change too (VHV, 32 V). Details and the datasheet section are in [replacements.md](replacements.md) §1. Until
  this lands, pdtap can't be built at JLC.
- **Monolith TPS25751DREFR:** JLC has no in-stock version. Buy it from a distributor and consign 2 per board, or ask for
  a JLC sourcing quote. The S variant drops the 20 V power switch and would need a redesign.
- **hbridge low stock** (each still passes for 5 boards, so these are warnings):
  - CSD18540Q5B ×4: 42 left, sold out 7 times since October. The fallback CSD18532Q5B needs a thermal recheck.
  - SQJ409EP: 35 left. The fallback is SQJ409EP-T1_BE3, pending a package check.
  - 3 mΩ 2512 shunt: 21 left. C728307 (Yageo) is a drop-in on value, power and TCR, but its land pattern hasn't been checked.
- **Lines with no LCSC code at all:** hvboost 22, sensor 15, pdtap 4, usbdev 4, Monolith 5. For passives the gate already
  lists matching basic parts. Filling them in is the BOM-optimizer step, not part of this change.

## Assembly estimate, 5 boards (parts at snapshot prices; lines with no code are not counted)

| Board | SMT lines | extended | Economic | Standard |
|---|---|---|---|---|
| hbridge | 35 | 13 | $208 | $245 |
| hvboost | 18 | 6 | $109 | $142 |
| pdtap | 24 | 10 | $77 | $107 |
| sensor | 18 | 6 | $67 | $101 |
| usbdev | 22 | 9 | $89 | $120 |
| Monolith | 70 | 41 | $403 | $408 |

Economic is cheaper on every board. The gap shrinks as the number of extended lines grows. On Monolith, 41 extended
lines cost $126 in Economic loading, against $107 for loading every line in Standard. Standard is the only choice
where Economic's process limits rule a board out, and this estimate doesn't model those limits.
