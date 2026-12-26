# Voltage spacing: designs/hvboost/spacing.json

**PROVISIONAL. Not read from the standards. Every number here must be checked row by row against the purchased standard (edition and table named in each table's 'source') and signed off by the owner before a board relies on it. Until then the generator marks every rule it writes PROVISIONAL.**

Policy: `{"creepage": true, "edge": "outer", "inner": "B1", "insulation": "functional", "outer": "B2", "pollution_degree": 2}`. Functional spacing only, not a safety-isolation claim.

| Domain | V peak / rms | Outer clearance | Inner clearance | Creepage | Edge | Nets |
|---|---|---|---|---|---|---|
| HV | 250 / 250 | 1.25 mm (IPC-2221 B2, up to 250 V) | 0.2 mm (IPC-2221 B1, up to 250 V) | 1 mm (IEC 60664-1 PWB PD2, up to 250 V) | 1.25 mm | HV, HV_SW, OUT1, OUT2 |
| HVmid | 150 / 150 | 0.64 mm (IPC-2221 B2, up to 150 V) | 0.2 mm (IPC-2221 B1, up to 150 V) | 0.4 mm (IEC 60664-1 PWB PD2, up to 160 V) | 0.64 mm | FB_A, FB_B, BLD_M, LED_HV_M, MON_A, MON_B, OVP_A |

Tables: IPC-2221B, Table 6-1 (Electrical Conductor Spacing).; IEC 60664-1 (ed. 2.0 2007 Table F.4, printed wiring material columns; the table number may differ in ed. 3.0 2020).

Table status: IPC-2221: provisional: values from memory, cross-checked against one secondary source that says it transcribes IPC-2221C Table 6-1 (docs.rs crate pcb-toolkit 0.1.5, src/spacing.rs, read 2026-12-26). Where the two differ the larger is kept and the row says so. IEC 60664-1: provisional: values from memory only, NOT cross-checked against any source. Do not rely on them.

Sign-off: none yet

## Gate
- warning net OVP_A: max_v 225 V is over its domain HVmid (150 V) (waived: 1.6 V in normal running and a few volts while D202 conducts; at HV only if D202 has failed short (the supply is then already in a fault). Kept in HVmid by the design's stated exception; the safety review decides.)
