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
3. Header pins at P1, P2 and S1 to S4 go through both boards. LINK: a 2x4 header soldered through both boards, cut flush. It joins the two halves of the primary.
4. The pins need about 4 mm of tail above the header body (the present ones have 3 mm). The longer header is not chosen.
5. Big core as before (E64/10/50 with plate): the stack is about 3.4 mm in a 5.1 mm window. **Small core: two E32/6/20 halves** with a 0.46 mm film gap, because the 3.2 mm window with a plate is too low.

**Main board: swap S2 and S4 before using this version.** S1 = SEC_1, S2 = SEC_2, S3 = S4 = SEC_MID. On the present main board S2 is SEC_MID and S4 is SEC_2, and this transformer would then short half of its output winding.

Checks on the finished copper of the two boards together (`drawn.sh`): turns 8 : 5 + 5, no shorted turns, leakage 2.70 uH with one half shorted (8-layer board 2.64), series inductor 4.16 uH, 5.8 mohm. KiCad, each board: 0 rule errors, 0 open connections.
Losses (`sim/board_compare.py`): transformer copper 5.6 W at 200 V 5 A (8-layer 5.5 W), 1.4 W at 400 V 2.5 A. Core loss is the same. The heat of the two inner faces is not modelled.
A high-voltage test between P1/P2 and S1 to S4 belongs on every assembled pair before use; the voltage depends on the insulation class, which is still open.
