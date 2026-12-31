# Transformer from two 6-layer boards

**Nothing has been ordered. The owner places every order.** This is a third version, for comparison. The 8-layer boards in `xfmr/` and `xfmr/jlc/` are unchanged. JLC has not confirmed this build.

**Order two of these boards for each supply.** Both are the same board; one is turned over.

- 6 layers, 73 x 179 mm, JLC's standard stack **JLC061622-1080**, about 1.59 mm, 2 oz outer and inner copper, ENIG, FR4 with CTI of at least 175.
- Between the layers, top to bottom: 0.1375 / 0.35 / 0.231 / 0.35 / 0.1375 mm, from JLC's impedance calculator on 2026-12-30. JLC states 10 % tolerance.
- Primary on L1 and L6, secondary on L3 and L4. **L2 and L5 are empty between them on purpose.** L1 to L3 and L4 to L6 are the barrier between mains and output: 0.1375 + 0.35 = 0.4875 mm, 0.439 mm at minus 10 %.
- Ask before paying: **at least 0.4 mm must remain from L1 to L3 and from L4 to L6 after pressing**, and **no copper may be added on L2 or L5**. Ask too whether the empty areas thin the prepreg.

## Putting the two together

1. Lower board: the side marked "LOWER BOARD: THIS SIDE UP" faces up. Upper board: "UPPER BOARD: THIS SIDE UP" faces up. L6 of one then lies on L6 of the other.
2. 0.2 mm polyimide film between them, over the whole winding.
3. Header pins at P1, P2 and S1 to S4 go through both boards. LINK: a 2x4 header pushed in from the top and soldered at both boards, its upper pins cut off. It joins the two halves of the primary.
4. Headers: Samtec TSW-104-08-G-D (2x4) for P1, P2 and LINK, TSW-103-08-G-D (2x3) for S1 to S4. 5.84 mm into the socket, 2.54 mm body, 5.08 mm up through the boards. The stack is 3.4 mm, 3.7 mm at plus 10 %, so at least 1.3 mm comes out on top. DigiKey 2026-12-30: 1176 and 9575 in stock, $1.08 and $0.95 each, about $6 per supply at five. The height above the main board stays 11 mm.
5. Big core as before (E64/10/50 with plate): the stack is about 3.4 mm in a 5.1 mm window. **Small core: two E32/6/20 halves** with a 0.46 mm film gap, because the 3.2 mm window with a plate is too low.

**Main board: swap S2 and S4 before using this version.** S1 = SEC_1, S2 = SEC_2, S3 = S4 = SEC_MID. On the present main board S2 is SEC_MID and S4 is SEC_2, and this transformer would then short half of its output winding.

Checks on the finished copper of the two boards together (`drawn.sh`): turns 8 : 5 + 5, no shorted turns, leakage 2.70 uH with one half shorted (8-layer board 2.64), series inductor 4.16 uH, 5.8 mohm. KiCad, each board: 0 rule errors, 0 open connections.
Losses (`sim/board_compare.py`): transformer copper 5.6 W at 200 V 5 A (8-layer 5.5 W), 1.4 W at 400 V 2.5 A. Core loss is the same.
Heat (`sim/xfmr_heat.py`, still air, rise above the air around it): at 200 V 5 A the winding reaches 30 K (8-layer PCBWay board 29 K, 8-layer JLC board 43 K); at 400 V 2.5 A the big core reaches 65 to 70 K (67 to 72 K). The faces between the boards are within 1 K of the outer ones, even with only air between them. With 2 m/s of air the core rises 44 to 48 K. The main board below is not in the model.
A high-voltage test between P1/P2 and S1 to S4 belongs on every assembled pair before use; the voltage depends on the insulation class, which is still open.
