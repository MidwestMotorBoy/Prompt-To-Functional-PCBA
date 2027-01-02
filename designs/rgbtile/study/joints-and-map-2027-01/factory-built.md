# Factory-built joint (2027-01-01 evening)
Logan: factory-built, snaps cleanly, cheaper than $280 for 10, and not dependent on hand alignment. May solder a few parts such as the ESP module. Calculated, nothing measured.

**Pick: phone-battery spring connector against a 6 mm SMT solder post.**
- Spring: Hanbo BAT-03P30H54Y, C56124464, locating pegs, 3 fingers at 3 mm. $0.056 at 100, 800 in stock. Nose 3.8 mm above the board, 1.92 +/-0.15 free, 0.65 at working position. **Drawing gives no current, resistance or cycles.** Same type with ratings: G-Switch C22464779, 2 A, 12 V, 500 V test, $0.21 at 50, 827 in stock.
- Post: Sinhoo SMTWE2060MTJ C2928185 (5,493 in stock, $0.107), 4.35 x 6.0 mm tinned steel; its 2.8 mm stub sits in a board hole. The simulation used 4.3 mm. The 5.56 mm M3 posts (C2915637, C5221846) are too wide for 6 mm spacing.
- Why it was rejected before: brass blocks are only 3 mm tall and the nose is 3.8 to 5.2 mm up. The post solves height and gives +/-1.5 mm sideways.
- `scripts/tolerance/leafpost.py`: joints with an open contact 0.02 % good print, 1 % rough print, 0.24 % rough print with better tile alignment.
- To solve in layout: post stub hole against the board edge, so the post front can sit near the tile face; post spacing (6 mm pitch leaves 1.65 mm between posts).
- Cost of 10 parks with module soldered by Logan: boards $148; plus factory-built USB-C board $39, or USB-C on every park $19. Factory pogo pins: $235 for the boards.
- Rejected: factory side pogo pins $0.30 to 0.58 each (C54799688, C5203983, C54930008); two-pin side pogo C49451497 $0.46, 1 A.
