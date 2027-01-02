# Load: less power per park
No board was measured. Scripts: `model.py`, `cost.py` in this folder.

## 1. Answers
**One park, lit at the 80 mA cap: 0.93 W, 46 mA at 20 V** (calculated). In mW: LED light 323, ESP8266 248 (75 mA), AMS1117 156, AP63205 116, idle LED controllers 48, side circuits 29, fuse 6. Full white: 1.05 W, 52 mA. The module and its regulator take 43 %.
- AP63205 at 87 % is interpolated, +-3 points: the data sheet shows about 92 % (12 V) and 86 % (24 V), for the 500 kHz version.
- Module sheets: 71 to 80 mA average, 120 to 170 sending, 15 to 20 modem sleep.

**All radios peaking at once is not real.** Radios on one channel take turns. Even if they ignored each other, at 5 % sending time (guess) 30 parks exceed 7 senders under 1 in 10,000 of the time. One sender adds 28 mA. Allow 90 mA (3 senders) per group, not 15 mA per park. Local capacitors bridge only tens of microseconds; averaging over parks does the work. Pins heat over seconds (estimate), and a 45 W charger gives 2.25 A.

**Parks.** Typical: at the cap, 20 V. Worst: 19 V charger, 0.5 V cable loss, full white, 84 % efficiency, 3 senders, no further margin. At 1.5 A the joint passes 30 W, so **45 W or 100 W adds no park while one joint feeds the group**; those columns need a stronger joint or several feeds. Today's 19 hold (about 1.2 A worst).

## 2. Options
Same light and color unless stated. Parks are typical / worst.

| Option | mA | 1.5 A joint | 45 W | 100 W | Cost 10 / 19 | Given up, risk | Effort | Confidence |
|---|---|---|---|---|---|---|---|---|
| Present | 46 / 59 | 32 / 23 | 48 / 36 | 107 / 83 | | | | medium |
| **A. Modem sleep while lit** | 32 / 45 | 46 / 31* | 69 / 48 | 154 / 110 | $0 | commands lag 0.1 to 0.3 s, broadcast sync can drop, no live streaming (expected, not measured) | firmware | medium |
| **B. 4.2 V LED rail** (LMR51420, ME6211, no U5) | 38 / 48 | 39 / 29 | 59 / 45 | 131 / 102 | -$2.6 / -$3.0 | blue, green may fade; data margin 0.3 V | layout | medium-low |
| B2. 4.5 V rail, U5 kept | 40 / 51 | 37 / 27 | 55 / 42 | 123 / 96 | +$4 / +$5.6 | within ratings | layout | medium |
| C. 3.3 V buck | 39 / 50 | 38 / 28 | 57 / 43 | 128 / 97 | +$4.3 / +$3.0 | noise; little gain after A | layout | medium |
| D. LED TZ-5050S2 C26167850, cap lowered 22 % | 41 / 52 | 36 / 27 | 55 / 41 | 122 / 94 | -$2.4 / -$4.5 | its sheet claims 27 % more light; unproven | parts list | low |
| E. RGBW LED C5348912 | 34 / 57 | 44 / 24 | 66 / 37 | 146 / 85 | +$23 / +$44 | gains only for white (2.4x per mA) | parts list, LEDs turned | medium |
| F. 12 LEDs | 46 / 58 | 32 / 24 | 49 / 37 | 109 / 84 | -$2.6 / -$5 | coarser, no real saving | layout | high |
| **A + B** | 26 / 34 | 57 / 42* | 85 / 64 | 191 / 146 | -$2.6 / -$3.0 | both | layout | medium-low |

*The add-on must cut LEDs to 35 mA (A) or 25 mA (A+B) while Wi-Fi is down, because then all radios stay awake. Without that, A's worst case stays 23.

- **Heat:** a park's own heat falls with its watts: A -30 %, B -18 %, A+B -44 %. At a full 1.5 A the first park's pass-through heat is unchanged, so the 45 C plastic limit still binds.
- **Rows:** at 0.13 ohm a joint (estimate) the last of 28 in a row gets 17.2 V, and 40 collapse. Feed in the middle.
- **Rejected:** WS2815 (12 V) idles at up to 0.38 W a park and gives less light per watt. WS2812B-V6 idles near zero but gives a third less light. LEDs in series from 20 V save about 0.2 W but lose single-LED control. More LEDs at lower level gain nothing, since dimming is by pulses.

**Group budget (firmware, $0, medium confidence).** LED mA per park that keeps the joint at 1.35 A, worst case (heat still asks for 80):

| Parks | 19 | 24 | 30 | 36 | 45 |
|---|---|---|---|---|---|
| Radio awake | 101 | 59 | 27 | 6 | none |
| A | 154 | 112 | 80 | 59 | 37 |
| A + B | 160 | 148 | 110 | 84 | 58 |

Fail-safe: start at the level for the largest allowed set. Go brighter only while all expected parks reported within a minute. Use the larger of "number typed in" and "parks heard". Drop back when Wi-Fi is lost. The hole: a powered park that is not on Wi-Fi is covered only by the typed number. WLED's own device list is unsuitable: 24 entries on ESP8266, keyed by the last part of the IP address, and it includes other WLED lights.

**Supply voltage as overload sign: no.** Chargers may sit 1 V off, while 1.5 to 2 A moves the first park by about 0.13 V. It can catch a row sagging below 17 V and bad joints. That takes one 220k resistor (+$0.1 a set), RT1 fed from a spare GPIO, a layout change and firmware.

## 3. Top 2
1. **A.** Measure the average 20 V current of one lit park for 10 minutes, with and without `delay(1)` in the add-on. Expect 46 to 32 mA. Strongest objection: a busy network keeps radios awake.
2. **B at the next layout.** Measure each color's brightness at 5.0, 4.5 and 4.2 V; the sheet promises full function only from 4.5 V. LMR51420's light-load efficiency is assumed, not read.

Above about 30 parks on one joint, add the group budget.

## 4. Wrong in the present design
- **Modem sleep is on in WLED but probably has no effect while lit**: `wled.cpp` line 133 runs the needed `delay(1)` only when the light is off. Elsewhere that delay took the ESP8266 from [80 to 15-20 mA](https://tasmota.github.io/docs/Energy-Saving/) and [230 to 70 mW](https://hackaday.com/2022/10/28/esp8266-web-server-saves-60-power-with-a-1-ms-delay). Inferred for WLED.
- 80 mA is 14 % of full white (576 mA), not a third.
- At full white WLED's limiter lets through about 89 mA, not 80.
- `limits/HL3407A.json` says 14 mOhm at 4.5 V; the data sheet says under 68.
- A 100 W charger on one joint only raises fault power.

Read: LCSC data sheets of C22461793, C26167850, C5181320 (also covers C5348912), C52941391, C5446699; Diodes DS41326; both ESP-12F sheets; WLED 16.0.1 source.
