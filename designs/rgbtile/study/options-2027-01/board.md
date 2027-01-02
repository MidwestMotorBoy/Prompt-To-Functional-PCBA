# Park board: what limits the current passing through
Calculated on the rev L copper (Sol/T of first_park.py); nothing measured, so each temperature rise can be a third off. Costs: side.py model, park boards only. Scripts in /tmp/opt/board: split.py, var.py, sense.py, trunk.py, net.py, soa.py, dw.py, cost.py.

## Answers
**1. The park's own 1.01 W is the main heat, not the current.** Own load: LEDs 0.43 W, module 0.26, 3.3 V linear regulator 0.17, buck and coil 0.12, fuse 0.03. Passing 1 A adds only 0.20 W.

Side 1 in, side 2 out, 25 C room. Temperatures: one side open / four closed (the first park always has the power board on one side, so "one open" is nearer). "Rim" is the warmest PLA. For 30 C add about 4.5.

| Through | Side transistors W | Contacts W (this half) | 20 V + side copper, top/bottom mW | GND, top/bottom mW | Vias mW | Sensor C | Hottest C | PLA rim C |
|---|---|---|---|---|---|---|---|---|
| 0 | 0 | 0 | 0 | 0 | 0 | 42/44 | 51/54 | 41/44 |
| 1 A | 0.13 | 0.05 | 13/2 | 1/3 | 1 | 46/49 | 54/56 | 45/47 |
| 1.5 A | 0.28 | 0.12 | 28/4 | 2/6 | 1 | 50/54 | 61/65 | 50/53 |
| 2 A | 0.49 | 0.21 | 49/6 | 3/10 | 3 | 56/60 | 75/79 | 57/60 |
| 3 A | 1.10 | 0.46 | 109/14 | 7/22 | 6 | 73/79 | 112/118 | 76/81 |
| 5 A | 3.0 | 1.3 | 299/39 | 20/62 | 16 | no | no (>200) | no |

At 3 and 5 A the transistor's rise in resistance is not included, so real values are worse; 3 A already passes its 150 C limit inside.
**Limits with one side open:** rim 45 C at 1.06 A, 50 C at 1.53 A. In a 30 C room the rim is about 46 C with *nothing* passing through. If one pin of a pair carries all: rim +1.5 C at 1 A, +3 C at 1.5 A.

**2. The dimming limit is not tripping on a harmless spot.** The hottest spot (regulator, or the input transistor above about 1 A) is harmless to PLA. The sensor sits elsewhere and follows the rim within about 1 to 2 C when power enters side 1 or 2. Through side 3 or 4 it reads up to 3.6 C low at 1.5 A. Do not raise the limit; feed side 1 or 2. Dimming works, but only on own heat: 1 A, four closed, LEDs to a tenth: rim 47 to 40 C. At 2 A it stays at 51 C.

**3. Voltage** (0.20 ohm a joint both ways, 1.0 W a park; in brackets 1.2 W):

| Parks | Line, fed at end | Line, fed in middle | Block, one feed |
|---|---|---|---|
| 19 | 18.0 (17.6) V | 19.4 | 19.8 |
| 30 | 13.9 (11.5) V | 18.5 | 19.6 |
| 50 | collapses | 15.7 (14.4) | 19.3 |
| 100 | collapses | collapses | 18.4, needs 5.4 A |

Converters start at 12.8 V. The detect lock-out breaks first: simulated, a ground pin on DETECT is held off at 14 V and above, but can turn the side ON at 13 V and below. Gate drive falls from 6.1 V at 20 V to 4.2 V at 14 V (still on). Rule: last park at least 16 V, the tested range.

**4. Side switch above 1.5 A.**
- Steady heat breaks first (over 2 A).
- Switch-off under load is mild: at 3 A, 4 W peak, 10 mJ, +26 K inside. The parks' capacitors hold the far side up.
- Switch-on into one dark park: +14 K. Ten dark parks wired straight to one side: 11 to 15 W, +93 to +118 K, so about 140 to 165 C inside against 150 allowed. In a chain they start one by one, which avoids this.

## Options
Amps = through current at rim 45 / 50 C, 25 C room, one side open. **The 1.5 A pin still caps every row except feeds and wires.**

| Change | Amps | Cost 10 / 19 parks | Given up, main reason to fail | Effort | Confidence |
|---|---|---|---|---|---|
| Now | 1.06 / 1.53 | 0 | | | |
| **Power board feeds two parks** (contacts on two opposite sides) | same per joint, **about 36 to 38 parks** | about +$0.3 a set (guess) | 45 W charger is then full; if one feed opens, the other carries all (1.9 A) in a joined group | power board layout, print | high |
| **Module radio sleeps while lit** (28 mA average guessed) | 1.47 / 1.84; own heat 1.01 to 0.73 W | $0 | slower Wi-Fi reply; gain unproven | firmware | medium |
| Two HL3407A a side | 1.28 / 1.84 | +3.0 / +5.6 | more gate capacitance to recheck | layout | high |
| 18 mOhm P-FET, SO-8 (AO4435 type, C41367295) or PDFN (C49424003) | 1.41 / 2.03 | +6.1 / +8.4; +6.8 / +9.8 | loading fee; I read only listings, not data sheets | layout | medium |
| AONR21357-ES, 12 mOhm | 1.49 / 2.15 | +11.7 / +14.9 | same gain as above, dearer; also better in a yank | rev K layout | high |
| 3.3 V buck for the linear regulator (TLV62569) | 1.24 / 1.66 | +1.9 / +2.1 | 5 more parts, switching noise; pointless if the radio sleeps | layout | medium |
| 2 oz copper (4 layers: the same) | 1.13 / 1.64 | not priced here | tiny gain | order option | high |
| Closed or wider ring, more vias | at most about 2 C: all copper is 18 mW at 1 A, vias 1 mW | 0 | antenna corner | layout | high |
| Sleep + 18 mOhm + 3.3 V buck | 2.04 / 2.51 | about +8 / +11 | needs pins above 1.5 A | layout | medium |
| Trunk: transistor bridged by a solder jumper | rim 44 C at 1.5 A, 47 C at 2 A | 0 | that side is **always live**, against Logan's rule | small layout | medium |
| Trunk: wires soldered to the pads, transistors bridged | rim 44 C at 3 A, 52 C at 5 A | cents | parks no longer come apart; live sides; 5 A needs a 100 W charger and cable | hand work | medium |
| N-FETs | not better | | high side needs a gate supply above 20 V in every dark park; switching ground instead leaves 20 V live on open sides | | high |

## Top picks
1. **Feed two parks from one power board, into side 1 or 2 of each.** Same heat and pin load per joint, twice the parks. Two feeds for 50 parks in a block: 1.3 A each on average but 1.54 A with every radio at peak, so 50 is too many until the radio sleeps. *Settles it:* 38 parks' load on two feeds, clamp meter on each; they should share within 10 %.
2. **Let the radio sleep while the LEDs are on.** WLED 16.0.1 calls the `delay(1)` it says is needed for modem sleep only when the light is off ([wled.cpp, line 130](https://github.com/wled/WLED/blob/v16.0.1/wled00/wled.cpp)). Our add-on could call it while lit. The DOIT data sheet gives 80 mA average, 15 mA in modem sleep. *Settles it:* 20 V current of one lit park, with and without the change, plus a day of Home Assistant commands.

If a better pin comes, then fit two HL3407A or an 18 mOhm part. Not before.

## Wrong in the present design
- `limits/HL3407A.json` notes "14 mOhm max at 4.5 V, 9 at 10 V". The data sheet says 68 and 55 max (53 and 40 typical). The note looks left over from the rev K part.
- `rgbpower/sim/start.py` still models an 8 mOhm transistor. Its 30-park line ends at 17.2 V; with HL3407A about 13.9 V or less. Its peak-power line measures a 1 mOhm link, so it says nothing about transistor stress.
- Lock-out was checked only from 16 to 23.7 V. With a charger that gives only 12 V, a ground pin can wake a live side. Check what the power board passes on then.
- README's "four closed" row is about 2.5 C too pessimistic for the first park.
- Sensor reads low when power enters side 3 or 4. The setup guide should name the feed side.
- PLA at 45 C or below cannot hold in a 30 C room at 80 mA, even with no current passing: own load has to drop.
