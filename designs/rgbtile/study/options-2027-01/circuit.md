# Circuit and concept: cutting parts cost (circuit)
No board was measured. Base: park boards $155.2 / $240.2 for 10 / 19 parks (3 parks: $92.8). Changes include loading fees, joints and 35 % duty. Scripts: `cost.py` (every line), `opt.py`, `opt2.py`, `link_sim.py` (run from the repo root).

## 1. Answers

**Where $15.52 a park goes (10 parks)**
| Item | $ | Item | $ |
|---|---|---|---|
| Wi-Fi module | 2.70 | U5 level shifter | 0.65 |
| Bare board (guess) | 1.62 | L1 | 0.62 |
| 12 brass blocks | 1.53 | AMS1117 | 0.55 |
| JLCPCB setup | 1.31 | Fuse F1 | 0.49 |
| 16 LEDs | 1.31 | Thermistor RT1 | 0.44 |
| AP63205 | 1.13 | Five 22 uF | 0.37 |
| 12 spring pins | 1.08 | Four side P-FETs | 0.36 |
| All other small parts | 1.36 | | |

- **Detect circuits are not where the money is.** All four, without contacts, cost about $1.10 a park. Their HERE and DETECT contacts add about $0.87.
- **Fees are.** Seven parts carry $4.14 each per order with duty. U5 and RT1 can lose theirs.
- **The ESP-12F is near the floor.** Bare ESP8266EX/ESP8285/ESP32-C3 chips cost as much as the module before crystal, antenna and fees.
- **The one big idea is fewer radios.** It is the only one that cuts cost and power together, and it breaks an owner decision.

## 2. Options (cost change for 3 / 10 / 19 parks)
Parks per 1.5 A feed stay at 19 unless stated.

| What changes | Cost | Heat | Given up, strongest objection | Effort | Conf. |
|---|---|---|---|---|---|
| **A. One Wi-Fi unit at the power board, parks as wired slaves** (PY32F002A, $0.17; data over HERE/DETECT). *Departs from "ESP8266 in every park"* | -16 / -34 / -59 | park 0.93 to about 0.50 W; about 40 parks per feed: pin limit and first-park heat both allow it (estimate) | one failed unit takes all control; no WLED app or effects unless rewritten; new firmware for both ends; slaves updated by wire | layout, much firmware | cost high, rest low |
| **B. Trim**: U5 to 74HC14 on two diodes, RT1 to an MMBT3904, 12 of 16 LED capacitors and C10 out | -8 / -10 / -12 | same | see lines below | layout, small firmware | medium |
| - U5 to 74HC14 (C5605, no fee) | -3.6 / -3.9 / -4.2 | same | about 0.3 V input margin, from thresholds I remember; data sheet was blocked | layout | medium |
| - U5 to one diode in LED 1's supply | -5 / -6 / -8 | same | as little as 0.1 V margin on paper | layout | low |
| - RT1 to MMBT3904 | -4.2 / -4.2 / -4.2 | same | needs calibration at a known room temperature, or can be about 10 C off | layout, firmware | medium |
| - 12 of 16 LED capacitors out | -0.4 / -1.2 / -2.2 | same | supply noise; LED sheet p.8 shows a circuit without any | omit parts | medium |
| Blocks by hand | -4 / -4 / -4 | same | 12 joints a park | none | high |
| **Handed sides**: two all-pin, two all-block, 4 contacts each | -2.5 / -7 / -13 | joint loss up to double | tiles cannot be turned; no second contact in parallel | layout, print | medium |
| Two Schottky inputs, two switched outputs | -4 / -14 / -24 | +0.4 to 0.5 W at 1 A | power flows only away from one corner; about 0.45 V lost a tile | layout | reject |
| TPS54202 for AP63205 | -2 / -4 / -7 | similar (G) | other pinout, 500 kHz, needs about 10 uH | layout | medium |
| 12 / 9 LEDs | -0.8 / -2.6 / -5; 9: -1.4 / -4.6 / -8.7 | same | coarser light | layout | high |
| Button out | -0.9 / -1.4 / -2.1 | same | no local reset; first flashing by bridging J8 | omit | high |
| D1 out | -0.4 / -0.7 / -1 | same | loses the reverse-supply clamp: keep | omit | reject |
| F1 out | -4 / -5 / -5 | same | a fault inside one park gets the charger's 45 W under PLA: keep | omit | reject |

**Side-switch ideas**
| Idea | Cost | Verdict |
|---|---|---|
| One shared switch and detect | -2 / -6.5 / -12 | One joined side makes the other three open sides live. Breaks "dead until joined" |
| One microcontroller detects for all | +4 / +4 / +5 | Dearer: its fee eats the saving |
| ESP8266 detects | at most -1 / -3 / -5.5 | Wi-Fi code cannot promise 20 ms; every restart or update darkens all parks behind it |
| N-FETs in the ground | -0.2 / -0.5 / -0.9 | Open sides keep live 20 V; any other ground path (programming cable, grounded screw, second joint) bypasses the switch |
| Hall switch and magnet | +2 / -1 / -5 | Loose magnets wake a side and cling to the contacts |
| Reed switch | not modeled | $0.45 or more each, four a park |
| Input sides with no switch | none | Without a diode they are live when open |
| No lock-out, or no fast-off | -$1.7, or -$2.8, for 10 parks | Lock-out protects against metal. Without fast-off: 28 to 52 A at bounce (earlier simulation) |

**Other Wi-Fi (catalogue, one piece; ESP-12F $2.15)**
- CB3S (BK7231N) $2.41: +9 / +16 for 10 / 19. WB3S $2.65, Ai-WB2-07S $2.15, ESP32-C3 modules from $2.28, C6 from $4.00. No stocked RTL8710 or LN882H module found.
- HJ-W800 $1.61 (100 in stock) and ESP-F1 $1.66 (316): about -$2 for 10. ESP-F1's flash size not checked; 1 MB would rule out updates over Wi-Fi.
- Bare ESP8285 +31 / +52, ESP32-C3FH4 +41 / +69, with the antenna still to design.
- ESPHome drives LED strips on BK7231 and LN882H; WLED would be lost.

**Discrete LEDs:** RGB parts at $0.021 with SM16703P drivers (5 to 24 V) could run from 20 V in strings. Not priced in the model; single-LED control is lost.

**Option A's data link, simulated** (`link_sim.py`, generic transistors, 9,600 baud both ways, 0.8 and 3 V swing, 7 runs): HERE's 27k goes to a data pin with 830 ohm to ground. The side still turns on in 20 to 62 ms, gate drive moves by at most 0.25 V, off in 5 to 19 ms. The receiver sees 0.27 V or 1.0 V. So no fourth contact is needed. Not simulated: LED and converter noise, many parks in a row, a stuck data pin, the lock-out with data running. Each park's name would come from the chip's unique number, shown in Home Assistant by the one Wi-Fi unit.

**A's cost** counts $5 (guess) for the one Wi-Fi unit and a second supply at the power board; the parks carry no module.

**A's park count:** worst-case 59 mA a park less about 25 mA for radio and regulator leaves 34 mA, so 1.35 A carries 40. Halving the park's own heat puts the first park's sensor near 44 to 45 C at 1.35 A, from the fit 43.7 + 5.3 x I^2 in the connect study.

## 3. Top 2
1. **B plus blocks by hand: -12 / -14 / -16**, no change to how the set works. *Settle with:* lower the data voltage into one 74HC14 and LED chain at 60 C until it fails; it should still work at 2.9 V.
2. **A, only if the owner accepts one shared Wi-Fi unit. With B's capacitor trim and blocks by hand: -20 / -39 / -66.** *Settle with:* bit errors across three joined boards on a bench at full LED load.

## 4. Found in the present design
- RT1 and U5 each cost more in loading fee than in parts.
- 25 of 140 parts are 100 nF; 16 sit at LEDs whose sheet does not require them.
- The LED sheet contradicts itself: 3.5 to 5.5 V supply, but full function only from 4.5 V.

Read: LED sheet [C22461793](https://datasheet.lcsc.com/datasheet/pdf/75475c9ac3e13a1370ce0fbf216dbb94.pdf?productCode=C22461793), [TPS54202](https://datasheet.lcsc.com/datasheet/pdf/c54d631a25a6612a4ec70fd75ffb0681.pdf?productCode=C191884), ESPHome [Beken](https://esphome.io/components/light/beken_spi_led_strip/) and [LN882](https://esphome.io/components/light/ln882x_spi_led_strip/) pages (titles only). Prices: offline catalogue. Park watts: load study. Not read: PY32F002A, 74HC14, SM16703P, ESP-F1 sheets.
