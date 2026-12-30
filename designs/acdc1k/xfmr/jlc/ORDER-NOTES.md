# Transformer board, JLC version, for comparison

**Nothing has been ordered. The owner places every order.** This is a second version. The first one is in `xfmr/` (`fab/transformer`) and is unchanged. JLC has not confirmed this build.

- 8 layers, 73 x 179 mm, JLC's standard stack **JLC082022-7628B**, about 2.05 mm, 2 oz outer and inner copper, ENIG, FR4 with CTI of at least 175.
- Between the layers, top to bottom: 0.3555 / 0.15 / 0.191 / 0.15 / 0.191 / 0.15 / 0.3555 mm, from JLC's impedance calculator on 2026-12-30. JLC states 10 % tolerance.
- The primary is on L1 and L8, the secondary on L3 to L6. **L2 and L7 are empty between them on purpose.** L1 to L3 and L6 to L8 are the barrier between mains and output: 0.3555 + 0.15 = 0.5055 mm of solid insulation, 0.455 mm at minus 10 %. The barrier is prepreg plus core.
- Ask before paying: **at least 0.4 mm must remain from L1 to L3 and from L6 to L8 after pressing**, and **no copper may be added on L2 or L7** (no balancing or thieving copper). Added copper there breaks the insulation. Ask too whether the empty areas on L2 and L7 bow the board or thin the prepreg.
- Cores and pins as in the first version. E32 film gap 0.46 mm.

Checks on the finished copper (`drawn.sh`): turns 8 : 5 + 5, no shorted turns, leakage 2.51 uH with one half shorted (first version 2.64), series inductor 4.10 uH (4.07). KiCad: 0 rule errors, 0 open connections.
Losses (`sim/board_compare.py`): at 200 V 5 A the transformer copper loses 8.2 W instead of 5.5 W; at 400 V 2.5 A 2.0 W instead of 1.4 W. Core loss is the same.
A high-voltage test between P1/P2 and S1 to S4 belongs on every board before use; the voltage depends on the insulation class, which is still open.
