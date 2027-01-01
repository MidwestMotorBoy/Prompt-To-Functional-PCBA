# Options study, 2027-01-01: lower cost, more parks
Seven separate studies (one file each), then two skeptics. Where they differ, this page wins. Summary for reading: the Claude Doc "Park lights: options for lower cost and more parks". Nothing measured.

- **Limit:** one pin is labelled 1.5 A. The first park's PLA reaches 45 C at about 1.06 A, 50 C at 1.53 A (25 C room, one side open). So about 19 parks a feed.
- **More parks:** two electrically separate halves on one charger (tape over HERE, DETECT, 20 V and GND contacts at the seam), 60 W, about 38 parks. NOT one joined group with two feeds: a feed lost unnoticed puts 1.9 A (30 parks) to 2.6 A (38) on the other, plastic 60 to 80 C. A 1.5 A polyfuse a feed does not solve it. A second board must have no USB socket of its own, or that socket goes live. A lost GND contact alone does the same and is not seen in the 20 V wires.
- **Wi-Fi sleep while lit:** WLED 16.0.1 calls `delay(1)` only with the light off. `if (!noWifiSleep) delay(1);` in our add-on should take a park from 46 to 32 to 38 mA at 20 V. Inferred from other firmware, not measured.
- **Cost:** hand-soldering the blocks (bagged C41374298), F1 and U5 saves about $15 for 10 parks. L1 has its pads underneath: not recommended. Bare boards cost about $5 for 10 (published), not $12.
- **Lock-out:** fails below about 14 V on the bus. Parks light from 12.8 V. Charger must offer 20 V.
- **Rejected by the skeptics:** 74HC14 or 74HC08 for U5 (about 0.2 V margin), MMBT3904 for RT1 (10 C error), a firmware group budget as a safety limit.
- **Wired slaves under one Wi-Fi unit:** about -$34 for 10 parks before any development; only if Logan asks.
- `rgbpower/sim/start.py` still models an 8 milliohm side transistor; redo it with HL3407A before relying on its line voltages.
