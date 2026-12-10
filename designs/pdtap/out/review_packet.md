# Design review packet

59 parts, 38 nets. Everything below is generated from the build; nothing here is a judgement.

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
| U101.VBUS | PD_VBUS_DET | 21 | 13.5 | abs max | p.0 | -56 % |
| U101.CC1 | CC1 | 8 | 8 | abs max | p.0 | 0 % |
| U101.CC2 | CC2 | 8 | 8 | abs max | p.0 | 0 % |
| U101.DM | PD_DPDM | 3.6 | 3.6 | abs max | p.0 | 0 % |
| U101.DP | PD_DPDM | 3.6 | 3.6 | abs max | p.0 | 0 % |
| U101.PG | PD_OK_N | 3.6 | 3.6 | abs max | p.0 | 0 % |
| U101.VDD | PD_VDD | 3.6 | 3.6 | abs max | p.0 | 0 % |
| U402.NRST | NRST | 3.6 | 4 | abs max | p.0 | 10 % |
| U402.PA0 | ISENSE | 3.6 | 4 | abs max | p.0 | 10 % |
| U402.PA10/PA12 | SDA | 3.6 | 4 | abs max | p.0 | 10 % |
| U402.PA13 | SWDIO | 3.6 | 4 | abs max | p.0 | 10 % |
| U402.PA14/PA15 | SWCLK | 3.6 | 4 | abs max | p.0 | 10 % |
| U402.PA2 | UART_TX | 3.6 | 4 | abs max | p.0 | 10 % |
| U402.PA3 | UART_RX | 3.6 | 4 | abs max | p.0 | 10 % |
| U402.PA4 | VIN_SNS | 3.6 | 4 | abs max | p.0 | 10 % |
| U402.PA5 | NTC | 3.6 | 4 | abs max | p.0 | 10 % |
| U402.PA6 | OUT_EN | 3.6 | 4 | abs max | p.0 | 10 % |
| U402.PA7 | PD_OK_N | 3.6 | 4 | abs max | p.0 | 10 % |
| U402.PA8/PB0/PB1/PB2 | LED_G | 3.6 | 4 | abs max | p.0 | 10 % |
| U402.PA9/PA11 | SCL | 3.6 | 4 | abs max | p.0 | 10 % |

Capacitors with the least voltage headroom (10 lowest; ceramic capacitance also falls with DC bias):

| Part | Value | Sees, V | Headroom |
|---|---|---|---|
| C101 | 100n 50V | 21 | 58 % |
| C201 | 100n 50V | 21 | 58 % |
| C202 | 10u 50V | 21 | 58 % |
| C403 | 4.7u 10V | 3.6 | 64 % |
| C204 | 22u 25V | 5.5 | 78 % |
| C205 | 22u 25V | 5.5 | 78 % |
| C304 | 22u 25V | 5.5 | 78 % |
| C401 | 1u 25V | 5.5 | 78 % |
| C102 | 1u 25V | 3.6 | 86 % |
| C402 | 1u 25V | 3.6 | 86 % |

## 3. Set points the design declares

| Name | Formula | Parts and constants | Target | Tolerance |
|---|---|---|---|---|
| Buck 5V/5V | `VFB * (1 + Rtop / Rbot)` | Rbot=R202 (13.3k), Rtop=R201 (100k), VFB=TPS54302.VFB | 5.08 V | 0.02 |
| Output/VIN full scale | `21 * Rbot / (Rtop + Rbot)` | Rbot=R311 (15k), Rtop=R310 (100k) | 2.74 V | 0.03 |

A set point that is not in this table is not checked by anything.

## 4. Gate findings waived in the design code

- `absmax: U101.VBUS`: the datasheet asks for a series resistor from this detect pin to VBUS (R102) and the part is made to request 20 V, so the pin clamps and R102 limits the current. OPEN: R102's value is not confirmed against the datasheet drawing; confirm before fabrication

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
