# Voltage spacing: designs/hvboost/spacing.json

**PROVISIONAL, not signed off.** NOT READ FROM THE STANDARD ITSELF. The creepage rows match a published reproduction of the IEC 60664-1 table row by row and a second one at the rows compared; the clearance rows are partly from memory (each table's 'status' says which). The owner checks the rows a board uses against the purchased standard and signs off its spacing.json.

IEC 60664-1 (insulation coordination, low-voltage systems). Table numbers: edition 3 (2020), with edition 2 (2007) in brackets where they differ.

Policy: `{"altitude_m": 2000, "edge": "outer", "freq_hz": 100000, "inner": "PD1", "insulation": "functional", "material_group": "IIIa", "pollution_degree": 2, "standard": "IEC 60664-1"}`. Functional insulation only, not a safety-isolation claim.

| Domain | V peak / rms | Outer layers | from creepage | from air clearance | Inner layers | Board edge | Nets |
|---|---|---|---|---|---|---|---|
| HV | 250 / 250 | **1 mm** | 1 mm (PD2, 250 V row) | 0.04 mm (steady peak, 330 V row, raised to the printed-wiring minimum) | **0.56 mm** (creepage PD1, 250 V row) | 1 mm | HV, HV_SW, OUT1, OUT2 |
| HVmid | 150 / 150 | **0.4 mm** | 0.4 mm (PD2, 160 V row) | 0.04 mm (steady peak, 330 V row, raised to the printed-wiring minimum) | **0.25 mm** (creepage PD1, 160 V row) | 0.4 mm | FB_A, FB_B, BLD_M, LED_HV_M, MON_A, MON_B, OVP_A |

The board-edge distance is this tool's choice (the outer value); the standard asks nothing there unless a conductor is beyond the edge.

Inner layers: IEC 60664-1 has no table for conductors inside the laminate (they are bridged by solid insulation, not air or a surface). This tool uses the pollution degree 1 creepage value there. That is the tool's choice, after the way the IEC product standards treat a bonded joint (from memory, not checked).

## Rows to check

- IEC 60664-1 Table F.5 (ed. 2: Table F.4), printed wiring material columns. Status: from memory, then compared 2026-12-29: every row equals the reproduction in Weidmueller, 'Measurement of clearance and creepage distances according to VDE, IEC and UL' (read through a web text extraction that rebuilt some rows; its table is the 1997 VDE 0110-1 / IEC 664-1 text); 10, 100, 250, 400 and 1000 V equal electrical4less 'Band-2-2019 Technischer Anhang' (EN 60664-1 Table F.4).
- IEC 60664-1 Table F.8 (ed. 2: Table F.7a), case A. Status: from memory; only the rows to 500 V were compared (IS 15382-1:2003, the Indian adoption of IEC 60664-1:2002, Table 7a), read 2026-12-29.
- IEC 60664-1 Table F.2, case A. Status: from memory; equals the pollution degree 1 column in electrical4less 'Band-2-2019 Technischer Anhang' (values and the printed-wiring footnote), read 2026-12-29.

Sign-off: none yet

## Gate
- warning net OVP_A: max_v 225 V is over its domain HVmid (150 V) (waived: 1.6 V in normal running and a few volts while D202 conducts; at HV only if D202 has failed short (the supply is then already in a fault). Kept in HVmid by the design's stated exception; the safety review decides.)
- warning 100 kHz switching: IEC 60664-1 covers up to 30 kHz; IEC 60664-4 (above that) is not in the tables
