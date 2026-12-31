# Transformer from three 4-layer boards

**Chosen by the owner on 2026-12-30. Nothing has been ordered; the owner places every order.** JLC has not confirmed this build. The older versions (`xfmr/`, `xfmr/jlc/`, `xfmr/two6/`) are unchanged.

**Order three of these boards for each supply.** All three are the same and lie the same way up. Fifteen boards cost $67.36, seventy-five $160.75, before shipping (JLC quote page, 2026-12-30).

- 4 layers, 73 x 179 mm, 1.6 mm, 1 oz outside **and 1 oz inside**, HASL, FR4 with CTI of at least 175.
- Choose "Specify Stackup: Yes" and **JLC041611-7628H**: 0.505 / 0.40 / 0.505 mm between the copper layers, 1.54 mm in all. It showed no stack fee. Similar stacks do: read the line "Stackup fee".
- L1 to L2 and L3 to L4 are the barrier between mains and output: 0.505 mm, 0.455 mm at minus 10 %. JLC's default stack has only 0.2 mm there and **must not be used**.
- Ask before paying: **at least 0.4 mm must remain from L1 to L2 and from L3 to L4 after pressing.** No copper may be added anywhere (no balancing or thieving copper).

## Putting it together

1. One sheet of 0.2 mm polyimide film between each two boards, cut to **`film.dxf`** (`film.py`), two per transformer. It is needed: the facing copper is mains on both sides, but up to 390 V apart. Bare boards or solder mask alone are not enough. The film reaches 0.2 to 0.3 mm into the core slots and 0.5 mm nylon washers at the four screws keep the boards **0.5 mm** apart. Keep the film at least 5 mm from the output pins' end.
2. Pin headers from below through all three boards, soldered at the top board and the bottom board: Samtec TSW-104-09-G-D (2x4) at P1 and P2, MTSW-103-09-G-D-245 (2x3) at S1 to S4. Solder the middle board too: put it on the pins and solder it before the film and the top board go on. **Joints between boards must stay flatter than 0.4 mm.** The stack is 5.6 mm, 6.1 mm at plus 10 %; the pins come out at least 3.4 mm above it. Trim them.
3. Big core: **two E64/10/50-3C92 halves**, no plate. The window is 10.2 mm; the stack does not fit a half with a plate (5.1 mm). Leave about 1.3 mm between the lower half's back and the boards, so the core hangs 6.4 mm below as before, 4.6 mm above the main board.
4. Small core: **two E32/6/20/R-3C95 halves** with 0.40 mm film between all legs, two layers of the same 0.2 mm film. The gap must be at mid height and the boards in the middle of the window, or one board takes more current.
5. Nylon screws through the boards into the spacers: M3 x 12 instead of M3 x 6.

**The main board stays as it is.** Each board is a complete 8 : 5 + 5 transformer with the pins of the first one: S1 = SEC_1, S2 and S3 = SEC_MID, S4 = SEC_2.

Checks on the finished copper of the three boards together (`drawn.sh`): turns 8 : 5 + 5, no shorted turns, leakage 2.04 to 2.09 uH with one half shorted (first board 2.64), series inductor 4.55 uH with 0.40 mm film (4.07). The sum that the bridge sees is the same within 2 %. KiCad: 0 rule errors, 0 open connections. Mains to output 8.7 mm along the surface, and 8.7 mm from one board to the next (8 needed, so 0.7 mm is left for boards that sit askew). Offline gerber check: pass.
Current (`sim/planar_xfmr_3x4.py`, `sim/planar_ind_3x4.py`): the three windings share within 1 %. In the inductor the middle board carries up to 58 % of the current; that is in the losses.
Losses (`sim/board_compare.py`): at 200 V 5 A the transformer copper loses 8.6 W (two 6-layer boards 5.6 W), at 400 V 2.5 A 2.2 W (1.4 W). The inductor's copper adds about 1.7 W at 200 V 5 A (1.1 W); the table in `sizing.py` counts only its DC part, for every version. Core loss is taken as for the first core; the 3C92 curve at 150 kHz was not read.
Heat (`sim/xfmr_heat.py`, rise above the air): winding 42 K at 200 V 5 A and core 66 K at 400 V 2.5 A in still air; 29 K and 45 K with 2 m/s of air. The main board below is not in the model.
A high-voltage test between P1/P2 and S1 to S4 belongs on every assembled stack before use; the voltage depends on the insulation class, which is still open.
Core and slot: the core may be 51.8 mm deep and so is the slot. Try the core in a board first.
