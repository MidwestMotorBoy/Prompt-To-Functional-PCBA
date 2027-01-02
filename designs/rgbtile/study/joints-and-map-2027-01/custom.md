# Magnetic and self-made contacts (custom)
(R) read, (C) calculated in `/tmp/con/custom/force.py`, (G) guessed. Nothing measured.

**Verdict: keep the pogo pins for now.** Option A beats them on tolerance, but costs 2 to 3 times as much, needs a new board edge and print, and puts small live magnets at the rim. It is the fallback if pins prove unreliable on printed tiles.

## 1. Options
### A. Floating gold pad, loose magnet behind it
A flex circuit is soldered flat to each board tab. Its six fingers (4 mm wide, 12 mm free) hang in pockets **in the print**, each with a loose 4 x 3 mm magnet behind. Facing magnets pull the gold pads together. Magnets carry no current and are never soldered.

Known method: [US8187006](https://patents.google.com/patent/US8187006) (loose magnet in an oversized pocket behind a flex pad) and [US9709258](https://patentimages.storage.googleapis.com/6c/43/30/592ffe39d15a5e/US9709258.pdf) (moving magnets take up tolerances in LED modules) (R). [Copper tape over magnets](https://jpralves.net/post/2020/01/09/magnetic-circuit-blocks.html) is the hobby version: "very reliable", no numbers (R).

| Need | Result (C) |
|---|---|
| Sideways +/-1.0 | **Pass**: 3.0 N at 1 mm; 2.2 N and 2.4 mm overlap at 1.6 |
| Height +/-0.8 | **Pass**: same pad; the pocket sets height, not the board |
| Depth 1.4 | **Pass** if each pad may come out 0.8 mm. At 2.3 mm apart the pull is 0.86 N, the flex resists with 0.01 N |
| Tilt 1 deg | **Pass** (G) |

- **Force:** 2 to 4 N a contact (C), magnet to magnet, so no standing load on solder or warm PLA: creep hardly matters. Adds about 23 N to pulling two tiles apart, roughly double today (C).
- **Resistance:** fingers 6 mOhm (C), total under 20 (G): 45 mW at 1.5 A, 0.1 W at 2.25 A. **No maker's rating**; 500 joins on thin ENIG gold is a guess.
- **Polarity:** right contacts N-S-N, left S-N-S: any side attracts any side. **One contact out of line, they repel with 8 N (C)**, which helps the README's DETECT gap. A backwards magnet means an open contact.
- **Corner:** works, lowered or slid in. Chamfer the pocket lips, or fingers can catch.
- **Open side:** dead, as today. The power board is always live.
- **Cost:** 24 magnets a park at [$0.18 for 300+](https://www.jc-magnetics.com/4mmx3mm-magnet-discs-N52) (R; in stock, minimum 50, 80 C limit) = $4.3. Flex [from $2 per five, 100 x 100 mm](https://jlcpcb.com/blog/flexible-pcb-cost) (R; extra fees apply, amounts not readable), $1 to 3 a park (G). **About $5 to 7 against $2.10**, before any magnet duty.
- **Changes:** six flat pads per tab; contacts at 5 / 11.5 / 18 mm; new cover with six lipped pockets, centered about 4 mm below the board.
- **Soldering:** 4 strips of 6 wide pads; easier than 24 parts.

**Strongest objection:** steel. A clip across a working joint can short 20 V to ground, and only the charger stops it. Cover the flex except a 3 mm gold spot. Magnets may jam in rough pockets.

### B. Same, with 0.1 x 4 mm nickel strip
About $4.5 a park (G); still passes every axis (C). Weak point is oxide: a [connector patent](https://patentimages.storage.googleapis.com/63/c8/bc/50fee7150fd816/US4934968.pdf) (R) calls nickel proven at 500 g and up, unsuitable far below. We have 200 to 400 g. Against gold it measured 1.5 to 40 mOhm at 100 g, 0.7 to 3.1 at 400 g. For the bench only.

## 2. Rejected
| Option | Why |
|---|---|
| Ready pair [C56314288](https://www.lcsc.com/datasheet/C56314288.pdf) + C56314416 (about 300 each) | Male drawing: 3 A, **12 V**, 50 mOhm, 0.8 N, 10,000 cycles; pin stands out only 1.0 mm, 2.54 mm pitch: fails depth and sideways. $11.45 a park |
| [Adafruit 5358](https://www.adafruit.com/products/5358) | $6.50 a pair, no rating on the page |
| Genderless ready pair | None found |
| Plated magnet as contact | Nickel oxide as in B; soldering can pass 80 C |
| Magnet against steel plate | Half the magnets, any polarity, but no repelling out of line |
| Fixed bronze or BeCu strips | Snag in corners; standing force creeps warm PLA |
| Coil spring or braid behind a plate | A looser home-made pogo pin |
| One carrier for three contacts | If it sticks, all three open |
| Conductive elastomer | Needs steady clamping; ratings not read |
| [Nanoleaf links](https://www.techhive.com/article/3513480/nanoleaf-unified-light-panels-will-feature-sturdier-connectors-ces-2020.html) | Loose part per joint |

littleBits and Helios: no usable source read.

## 3. Bench test
Two printed blocks, three pockets each, magnets, copper tape as stand-in for flex. At 1.5 A, offset them 0 / 1 / 1.6 mm sideways, 0.8 in height, 0 to 1.6 apart; then 200 joins and a night at 50 C. **Pass: under 75 mV, no flicker when shaken.** Run today's pin and block through the same offsets first: if they pass, stop there.
