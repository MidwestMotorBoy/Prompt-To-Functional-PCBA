# Genderless plug and flat block (2027-01-01 night)
Logan: keep the spring on round post as a backup, "the round surface for the spring contacts just doesn't seem like the best idea". Nothing measured.

**Corrects `mated.md`:** it said no part has an upright blade in a fork open at front, top and bottom. These do, and one part mates with itself.

| | TE 1971567-3 (6 way, 3 mm, tin) | TE 2213611-3 (gold, pegs) | Amphenol RotaConnect 10120045 (my pick) |
|---|---|---|---|
| Digi-Key stock, price at 50 | 11,446, $1.07 | 7,749, $1.57 at 250 | 6 way 10120045-600LF: 885, $0.96 at 50; the listing's other details look wrong (says crimp, in-line), confirm the part |
| Rating | 3 A, 300 V UL, 50 V TUV | same | 5 A, 125 V |
| Mating cycles | **not found** | not found | 10 or more (GS-12-1079), 20 (brochure); TE's 4 mm sister: 10 |

- Mates sideways and straight down if the boards stand 2.4 mm apart (TE brochure 7-1773456-9); 0.2 mm allows sideways only. So a tile can be lowered into a corner and lifted out of the middle.
- Turned half round, position 1 meets 6, 2 meets 5, 3 meets 4: 20V, GND, HERE, DETECT, GND, 20V works with the present side circuit.
- Amphenol drawing 10120045-400C: fingers 2.9 in slots 3.1 wide, 45 degree tips of about 0.5 mm on both parts: lead-in about +/-1.0 sideways (read off the drawing), +/-0.1 once in. Height 3.7, overlap 4.4. No maker gives a misalignment figure.
- So the board must float about 1 mm in the print and let the plugs line it up. Print change, not checked with 3D Print Slop.
- JLCPCB has almost none (C591270, 4 way, 30): needs JLCPCB global sourcing. Extra for 10 parks about $30 (Amphenol) to $35 (TE) by parts price and duty, shipping not known.
- **TE and Amphenol differ** (TE brochure drawing): TE housings only butt together, 19.0 x 10.8 mm joined, with no fingers that slot into each other, so only the metal forks line it up. The self-aligning shape is Amphenol's. Amphenol's 2.4 mm board gap and straight-down joining are not stated: its sheets say any angle from +90 to -60 degrees and "multiple mating/un-mating directions".
- Missing: Amphenol 6 way drawing, TE specs 108-106050 and 114-106050 (cycles, force, misalignment).

**Flat block:** XFCN TS7050050-0500, C46971084, 5 x 5 x 5 mm nickel-plated brass, two faces flat, two drilled; 29,366 in stock, $0.136 at 50. Replaces the post; same springs. Comes with a screw that must be dealt with. 6 mm spacing leaves 1 mm between blocks. Top is 1.2 mm above the spring nose, height need is +/-0.95. About $5 more for 10 parks.
Not usable: push-on tabs (hole where the spring lands, C55629731), M3 bridges (feet stick out 2.3 mm in front, C481441).

**Chosen by Logan 2027-01-01 20:49 (rev R).** Found while drawing it: wipe 1.25 mm, 990 g to join at most and 679 g to part at least for 4 contacts ([RS sheet](https://assets.rs-online.com/v1699047958/Datasheets/17d5183a4569cb39873240931bfd9110.pdf)); blade only about 0.8 mm past the contact point, so loose boards must be joined from above, not pushed level. That needs a channel through the full height of the base's wall. Fit and numbers: README, rev R.
