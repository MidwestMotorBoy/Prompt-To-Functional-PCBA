# Other joints, a map of the set, and no fuse (2027-01-01)
Logan: rely on upstream USB protection instead of fuses; consider connectors other than pogo pins against the full tolerance stack; find ways for the set to know its own map. Seven agents, two skeptics. **All calculated, simulated or read; nothing measured.**

## Joint
- Needed (ordinary printer, 99.7 %): sideways +/-1.0, height +/-0.95, 1.5 mm of working depth, 2 degrees. Causes: bump play, board bow, base warp, screw play (`tolerance.md`). Print scale matters most: at 0.6 % uncorrected PETG shrinkage 42 % of pins bottom out if travel is 1.6.
- A plug fixed to the board cannot join a tile dropped into a corner, and gives +/-0.5 at best (`mated.md`). Phone-battery leaf springs lack depth (`leaf.md`). Floating magnets work on paper at 2 to 3 times the price (`custom.md`).
- **Snap together: keep the pin, replace the three blocks by one upright gold-plated card, 4 mm tall** (`skepA.md`). Price of the card and its solder joint are guesses. Full travel of C2826552 is NOT on its sheet; similar pins suggest 1.6 to 1.7 mm. Press one to its stop first; under 1.6 mm use YTC1P-5025-01 C5221291 (1.9 working, but 12 V label and 100 mOhm).
- **Plug by hand: JST XH 4-way** (`links.md`): takes every error, 3 A, $1.25 to 1.45 a park. Cycles, pull-out force not on JST's sheet.

## Map
- **Live:** hybrid in `skepB.md`, 16 no-fee parts a park, $2.35 / $4.37 for 10 / 19 parks: 27k returns through a transistor base (listen, GPIO14, 12, 5, 4), one shared PING line through diodes onto DETECT (talk, GPIO16 through 10 nF). Needs a breadboard test and five new routes. The power board needs a third block to appear on the map.
- **Tap map:** firmware and a page only, $0, blind to parks moved while unplugged (`mapsoft.md`).

Live stock through the APIs, 2027-01-01: C2826552 5,799 at $0.0523 (150); C157925 63,424 at $0.0687 (150); C22464779 827; C56124462 800; AVX 009155003541006 5,907 at Digi-Key, $1.04 at 100.
