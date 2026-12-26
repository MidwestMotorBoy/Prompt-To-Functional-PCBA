# rules/domains.py: voltage propagation and supply domains (review note 06, R2)

Written 2026-12-26 in the cloud container. The held-out design was not opened, and the bench was never run with
`--with-held-out`. Every rule works from pin types, pin names, part classes, values and topology. None of them is
keyed on a ref or net name from one board.

## What it does

There are two lower-bound propagations over the netlist. A lower bound means "this net reaches at least X V in some
state". Both run to a fixpoint in under 0.1 s per design (0.3 s on Monolith when four benches run at once).

- **V** starts from every declared `max_v`, plus the sources below. It is a consistency check: a net declared well
  under what its neighbours push into it is a finding.
- **P** starts from sources only. Declared values are not used, except for cell nets. It gives what the rails really
  run at, and it is used for TVS stand-off, regulator back-feed and the zener orientation tie-break.

**Sources**
- A connector whose value names a voltage ("12-24V IN"), on its single non-ground net.
- USB VBUS pins: 5 V.
- A regulator output:
  - the `expect()` target when `at=` is a FB/FBX/VFB/ADJ pin, put on the far net of the top resistor;
  - the voltage in a fixed regulator's part number (AP2112K-3.3, LP5907-3.3, HT7533, AMS1117-3.3);
  - an IC `power_out` pin on a net named for a voltage (an internal LDO on `.._3V3`).
- The literal top voltage of a divider `expect` ("39 * Rbot / (Rtop + Rbot)").
- Cell and battery nets, taken as declared.
- Bootstrap nets: switch node + 2.5 V, or + the feed diode.

**Paths**
- These pass the voltage on: resistors up to 100 ohm, inductors, ferrites and fuses. Nothing passes out of a switch
  node through an inductor or diode. Nothing passes into a net tied to ground through a resistor under 1 ohm.
- FET and BJT channels pass it both ways (the switch is closed in some state). A switch node passes on its P value,
  not its ringing.
- Diodes pass it forward, less 0.4 V (Schottky) or 0.7 V.
- A resistor network sets each node that has no driver by the conductance-weighted average. This covers dividers,
  pull-ups and chains. When a node has two or more independent drivers, they are taken one at a time from their real
  source (P), with the rest at 0 V.
- A logic IC (every supply declared at or below 5.5 V) drives its output, I/O and reset nets to its supply, unless the
  net is a divider tap.
- An integrated converter's SW pin reaches its input.

**Clamps**
- A diode into a sourced rail caps the node at that rail + 0.7 V.
- A TVS or zener to ground caps it at about its breakdown (1.25 × the TVS stand-off, or the zener's nominal voltage).
- An LED to ground caps it at 1.8 V, and a base-emitter junction to ground at 1 V.

**Left out on purpose**
- Thermistors (they can go nearly open).
- Averaging at a net that has an IC `passive` pin, because the pin may sink current (FBG, ILIM, a detect pin).
- An IC `power_in` pin passes nothing on.

**Findings** (each prefix can be waived on its own; the text is fixed for a given fault)

| prefix | what |
|---|---|
| `vprop:` | the declared max_v is below 0.9 × the propagated voltage − 0.05 V |
| `vcap:` / `vabs:` | a capacitor rating, or an abs_max row from the limits files (`follows` rows included), is below the propagated voltage. Only on nets already found by `vprop`, so intent's own findings and waivers are not repeated |
| `vreg:` | a regulator's target, or a fixed part's voltage, disagrees with any of: the voltage in the output net's name (more than 12 % apart); the declared max_v (above it, or below half of it); a rec_max or abs_max row of a load on the net; another source joined to the net (P above 1.15 × target + 0.2 V) |
| `vclamp:` | a TVS stand-off below 0.9 × the rail's running voltage (P, capped by `normal_v`), or above 1.6 × max(running, declared) + 1 V. A clamp between two nets is checked against their difference |
| `polarity:` | each of these: <br>• a TVS, zener or diode conducting from a rail into ground <br>• a zener or TVS forward-biased between two nets (by V; by P when V cannot tell them apart) <br>• a diode from a switch node to ground <br>• an LED with its anode on ground <br>• a polarised capacitor with + on the lower net <br>• a bootstrap diode pointing out of the bootstrap net <br>• a diode pointing from a load net into a regulator output |
| `vsupply:` | an IC `power_in` pin that no source reaches through any conducting path (a series diode turned round, a supply pin moved onto a signal net) |
| `domain:` | an IC input or I/O pin with no limits row whose net is above 1.1 × the IC's highest supply + 0.5 V |
| `strap:` | a regulator EN/ON/RUN, any SHDN, or an active-low SLEEP/PD input tied straight to ground |

## Bench, development designs

Command: `bench.py run --out /tmp/sb_domains` (seed 1, n 5).

### Good builds: unwaived findings (false alarms) per gate

| design | struct | constraints | intent | domains | pins |
|---|---|---|---|---|---|
| hbridge | 0 | 0 | 0 | 0 | 0 |
| hvboost | 0 | 0 | 0 | 0 | 0 |
| monolith | 0 | 0 | 0 | 0 | 0 |
| pdtap | 0 | 0 | 0 | 0 | 0 |
| sensor | 0 | 0 | 0 | 0 | 0 |

### Real faults caught, by class

Benign mutants are left out. The pins column is the other thread's gate, as it stood at the time of the run.

| class | n | struct | constraints | intent | domains | pins | old gates | all gates |
|---|---|---|---|---|---|---|---|---|
| miswire | 25 | 5 | 7 | 7 | 2 | 12 | 14 | **20** |
| open | 25 | 25 | 6 | 5 | 0 | 15 | 25 | **25** |
| pin_swap | 25 | 0 | 8 | 7 | 5 | 12 | 11 | **18** |
| rating | 12 | 0 | 0 | 12 | 0 | 11 | 12 | **12** |
| remove | 25 | 6 | 2 | 5 | 3 | 10 | 12 | **19** |
| value | 25 | 0 | 0 | 7 | 2 | 2 | 7 | **10** |
| decl_expect | 17 | 0 | 0 | 0 | 14 | 0 | 0 | **14** |
| decl_vmax | 25 | 0 | 0 | 0 | 21 | 0 | 0 | **21** |
| part_choice | 9 | 0 | 0 | 0 | 9 | 0 | 0 | **9** |
| polarity | 23 | 0 | 1 | 1 | 23 | 0 | 1 | **23** |
| strap | 21 | 0 | 0 | 3 | 10 | 16 | 3 | **19** |
| support | 22 | 5 | 6 | 1 | 0 | 18 | 10 | **21** |
| all | 254 | 41 | 30 | 48 | 89 | 96 | 95 | **211** |

### Catches attributed to domains

"Sole" means that no other gate caught the fault.

| class | seed 1, n 5 | seed 1, n 8 | seed 2, n 8 | seed 3, n 8 |
|---|---|---|---|---|
| decl_vmax | 21/25 (sole 21) | 37/40 (37) | 32/40 (31) | 35/40 (34) |
| decl_expect | 14/17 (sole 14) | 17/21 (17) | 17/21 (17) | 17/21 (17) |
| part_choice | 9/9 (sole 9) | 9/9 (9) | 9/9 (9) | 9/9 (9) |
| polarity | 23/23 (sole 22) | 29/29 (27) | 29/29 (27) | 29/29 (27) |
| strap | 10/21 (sole 1) | 9/24 (1) | 11/24 (1) | 12/24 (1) |
| miswire | 2/25 (sole 0) | 5/40 | 6/40 | 3/40 |
| pin_swap / remove / value | 5 / 3 / 2 | 6 / 4 / 6 | 6 / 3 / 7 | 4 / 3 / 6 |

There were zero domains findings on every good build, in every run. The good builds are the same in every seed.

## Misses in the target classes, and why

**decl_vmax**

The misses are nets whose voltage the circuit alone cannot set:
- USB-C CC lines (8 V, or 5.5 V on Monolith).
- A PD sink's VDD fed through a resistor into the IC's shunt regulator (a `power_in` pin, so it is not averaged).
- A detect pin fed through a series resistor from VBUS (an IC `passive` pin).
- An RF pin (passive).
- Internal-regulator outputs with no voltage in the name (DVDD, REGN).
- IC-sourced pins: RT, IDRIVE, SS, ILIM, a gauge FUSE pin, TS pins.
- A charge pump (VCP = VM + 10.5 V, which only the datasheet knows).
- VIN_SNS: the divider gives 2.74 V and the lowered value is 2.8 V, so the declaration was generous and is still
  above the circuit.

Each of these needs a datasheet fact per pin, such as an output-level row in the limits files.

**decl_expect**

Four of the 21 misses move a divider "ceiling" or "full scale" target down (ISENSE 3.575 → 2.5 V, VM / VIN
full scale → 1.8 V, SHDN 3 → 1.8 V). That is a loss of ADC range or a threshold change, not a voltage hazard.
- Target ÷ tap max_v would split them from the good builds only by 0.69 against 0.73, so the rule leaves it out.
- Every upward move is caught, and so is every regulator (FB) target change in either direction.

**strap**

The misses keep the voltage domain: a pull-down moved to the IC's own rail (CAN Rs, an EN pull-down, an EEPROM
address pin), or an I2C/UART pull-up moved to ground (the pins gate catches those).
- GPIO or ADC pins tied to PPHV, and SYNC tied to VIN, sit on the IC's own highest supply and have limits rows, so
  intent catches them.
- CLK tied to the ADC's own AVDD is legal electrically.
- A DNP strap resistor moved is a real no-op.

**polarity**

There were no misses at seed 1, n 5. Across the other seeds, two diode-OR feed diodes into a gate-drive rail were
turned round (D411 or D511 type) and still caught: the anode net has `power_in` loads and no source of its own.
D101 (SMBJ24CA) turned round is bidirectional and is counted as benign.

**miswire**

Most moved pins do not change any net's voltage. The ones caught are the ones that do: a FET source onto 3V3, or a
FET pin onto a gate net. The pins gate carries most of this class.

## Limits of the rule

- **Declared values are seeds for V.** A rail declared well above its signals produces `vprop` on every signal it
  drives. That is a real inconsistency in the declarations, but it can be a large cascade. A stress test that raised
  every max_v by 30 % gave 0 findings, except Monolith: cells over-declared at 21.8 V against a 16.8 V charger
  target, which is a genuine conflict. Raising 20 % of the nets by 15 % gives cascades whenever a rail is pushed above
  the MCU's 4.0 V abs max. Intent flags those designs too.
- **Logic ICs are those whose supplies are all declared at or below 5.5 V.** Their I/O nets are driven to the supply
  unless the net is a divider tap. A logic IC pin on a net that is deliberately held lower (an op-amp output declared
  below the rail, say) would need a waiver. That did not happen on any dev design.
- **USB VBUS is 5 V as a source unless something else says more** (a divider `expect` literal, or `normal_v`). A PD
  sink with a 20 V TVS and no other statement is protected by the "far above" check using max(running, declared max).
- **Diode orientation:** pin 1 is K, pin 2 is A, for `Device:D*` / `D_TVS` / `D_Zener` (or the K and A pin names if
  the symbol has them). `Dual` and multi-pin diode packages are skipped. Bidirectional means a value ending in `CA`
  only, so PESD…B and similar are treated as unidirectional (this matches the bench's mutator).
- **Fixed-regulator voltage** is read from `-3.3` / `_3.3` / `3V3` / `HT7533`-style part numbers, only on parts
  whose lib or value says Regulator or LDO. Other codings (XC6206P332, MCP1700-3302) are not read.
- **`domain:` never fired on the dev designs.** Intent's norow rule gives every connected IC pin above 0 V a limits
  row, and pins with rows are checked by `vabs` instead. It applies to ICs with only a waiver file.
- **Only the lower bound is used.** There is no "unpowered state" (rail-off back-powering) analysis yet. That is the
  second half of R2.
