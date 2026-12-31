# Transformer board: what to ask the board maker

**Nothing has been ordered. The owner places every order.** Send this build to the maker before paying: it is not a standard stack, and nobody has confirmed it.

- 8 layers, 73 x 179 mm, about 2.46 mm thick, FR4 with CTI of at least 175, **2 oz (70 um) copper on every layer, inner layers too**.
- Between the layers, top to bottom: 0.20 / **0.45** / 0.20 / 0.20 / 0.20 / **0.45** / 0.20 mm.
- The two 0.45 mm layers (L2 to L3, L6 to L7) are the barrier between mains and output. **At least 0.4 mm solid insulation must remain there after pressing.** Ask for a core there, not prepreg. This is a safety requirement.
- Holes: smallest 0.40 mm. No via plugging needed.
- Cores: TDK B66295G0000X187 with B66295K0000X187, and E32/6/20 with PLT32/20/3.2 in 3C95 with a 0.46 mm film gap. The cores are clamped on, nothing is wound.

If the maker offers another build, the leakage and the insulation change: run `xfmr/drawn.sh` again with the new thicknesses in `drawn_job.json`.
Checks on the finished copper: turns 8 : 5 + 5, no shorted turns, leakage 2.47 uH, series inductor 4.07 uH. Offline gerber check: pass, with the 6-layer 2 oz rule set, as there is none for 8 layers.
A high-voltage test between P1/P2 and S1 to S4 belongs on every board before use; the voltage depends on the insulation class, which is still open.
