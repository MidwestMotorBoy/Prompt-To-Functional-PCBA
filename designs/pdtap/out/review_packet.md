# Design review packet

75 parts, 40 nets. Everything below is generated from the build; nothing here is a judgement.

## 1. What the gate did not check

Parts with no limits file (their pins were not checked against anything):

- `Connector:Screw_Terminal_01x02`: J301
- `Switch:SW_Push`: SW401

Limits files that are waivers (declared not to need limits, or open):

- CONN: connectors and headers: no silicon; contact ratings are in SPEC.md

Nets with no declared voltage (0); ratings on them are unchecked:

none

Connected IC pins with no limit row (absolute, recommended or no_limit) in their limits file; the gate fails on these (norow):

- none

## 2. Thinnest voltage margins (20 lowest)

| Pin | Net | Net voltage, V | Limit, V | Kind | Source | Margin |
|---|---|---|---|---|---|---|
| U301. | INA_OUT | 3.6 | 0.3 | abs max | p.7 | -1100 % |
| U201.BOOT | BOOT | 26.5 | 5.5 | abs max | p.6 | -382 % |
| U201.VCC | BUCK_VCC | 5.5 | 5.5 | abs max | p.6 | 0 % |
| U402.VDD | 3V3 | 3.6 | 3.6 | recommended | p.41 | 0 % |
| U302.VBIAS | 5V_SW | 5.5 | 5.7 | recommended | p.5 | 4 % |
| U302.VIN | 5V_SW | 5.5 | 5.7 | recommended | p.5 | 4 % |
| U101.CFG1 | PD_CFG1 | 3.6 | 3.8 | abs max | p.0 | 5 % |
| U101.DM | PD_DPDM | 3.6 | 3.8 | abs max | p.0 | 5 % |
| U101.DP | PD_DPDM | 3.6 | 3.8 | abs max | p.0 | 5 % |
| U302.VBIAS | 5V_SW | 5.5 | 6 | abs max | p.5 | 8 % |
| U302.VIN | 5V_SW | 5.5 | 6 | abs max | p.5 | 8 % |
| U302.VOUT | 5V_OUT | 5.5 | 6 | abs max | p.5 | 8 % |
| U401.VIN | 5V | 5.5 | 6 | recommended | p.3 | 8 % |
| U402.NRST | NRST | 3.6 | 4 | abs max | p.40 | 10 % |
| U402.PA0 | ISENSE | 3.6 | 4 | abs max | p.40 | 10 % |
| U402.PA10/PA12 | SDA | 3.6 | 4 | abs max | p.40 | 10 % |
| U402.PA13 | SWDIO | 3.6 | 4 | abs max | p.40 | 10 % |
| U402.PA14/PA15 | SWCLK | 3.6 | 4 | abs max | p.40 | 10 % |
| U402.PA2 | UART_TX | 3.6 | 4 | abs max | p.40 | 10 % |
| U402.PA3 | UART_RX | 3.6 | 4 | abs max | p.40 | 10 % |

Capacitors with the least voltage headroom (10 lowest; ceramic capacitance also falls with DC bias):

| Part | Value | Sees, V | Headroom |
|---|---|---|---|
| C101 | 100n 50V | 21 | 58 % |
| C102 | 1u 50V | 21 | 58 % |
| C201 | 220n 50V | 21 | 58 % |
| C202 | 10u 50V | 21 | 58 % |
| C308 | 4700p 50V | 12 | 76 % |
| C403 | 4.7u 16V | 3.6 | 78 % |
| C204 | 22u 25V | 5.5 | 78 % |
| C205 | 22u 25V | 5.5 | 78 % |
| C206 | 1u 25V | 5.5 | 78 % |
| C207 | 22u 25V | 5.5 | 78 % |

## 3. Set points the design declares

| Name | Formula | Parts and constants | Target | Tolerance |
|---|---|---|---|---|
| Buck 5V/5V | `VFB * (1 + Rtop / Rbot)` | Rbot=R202 (24.9k), Rtop=R201 (100k), VFB=LMR33630.VFB | 5.02 V | 0.035 |
| Output/VIN full scale | `21 * Rbot / (Rtop + Rbot)` | Rbot=R311 (15k), Rtop=R310 (100k) | 2.74 V | 0.03 |

A set point that is not in this table is not checked by anything.

## 4. Gate findings waived in the design code

- `clamp: D301 (SMAJ5.0A)`: OPEN: no 5 V TVS clamps below U302's 6 V absolute maximum. D301 takes the energy of a surge at the terminal; C304 and, through U302's body diode, the 5 V rail's capacitors slow it. An inductive or hot-plugged load is not covered
- `exclusive: Buck 5V/5V: the node at U201.FB also carries C209`: C209 is the empty place for TI's feed-forward capacitor across R201; not fitted, and no direct current would flow in it
- `standoff: D301 (SMAJ5.0A)`: the rail is 5.02 V nominal, 5.17 V at most with VFB and 1 % resistor tolerance, under the 6.4 V minimum breakdown; it costs leakage (up to 0.8 mA at 5.0 V), not a clamp. max_v 5.5 V is the declared ceiling, not a working voltage

## 5. Questions the reviewer answers, with a datasheet page for each answer

Answer each for every IC and protection part, starting with the parts in sections 1 and 2.

1. Does any table other than absolute maximum and recommended conditions limit a pin here? Look for tested tolerance, hot-plug, short-circuit, surge and ESD rows, and for footnotes under the tables.
2. Does a fault put more on a pin than the declared net voltage: a neighbouring pin shorted in a connector, a clamp's let-through voltage, an inductive kick, a reversed or hot-plugged input?
3. For each set point in section 3: is the formula the datasheet's, with every internal resistance and offset, and does the worst case over part tolerance stay inside what the load can take?
4. Which behaviour is set by firmware or a configuration memory and not by parts? What does the circuit do with that memory blank or wrong?
5. When one set point moves, which others move with it because they share a divider or a pin?
6. Is every part still sensible in its normal running state, not only safe at the maximum: capacitor bias, regulator dropout, minimum load, start-up order, enable pins and their defaults?
7. Is anything that the application notes require missing: a capacitor value range, a pull resistor, a required diode, a layout-critical part?
8. Does each declared net voltage in the code match what the circuit can really produce?

Write findings to `findings.json` (see `review_check.py`). A finding without a datasheet page and quote is an opinion and is rejected by the check.
