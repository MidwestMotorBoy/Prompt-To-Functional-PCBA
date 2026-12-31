"""closed_tile.py <folder with th.kicad_pcb, cu.json, loss.npz (made by layout/heat.sh's first steps)>: how warm the LED board and the print get in a tile. Steady state, hand model.
Print sizes from 3D Print Slop, 2026-12-31: open underneath, board 13 mm above the table, band 20 mm tall with 8 mm walls, one 44 mm opening a side; above the board ice (22 to 31 mm air, 2 to 4 mm solid)
and rock (5 mm air, 5 to 45 mm at 15 % infill); no other vents. Heat network: board to ice, rock, walls and table, each to the room. The board itself: tools/copper/thermal.py with the resulting
conductances, for hot spots, the spot of the cut-off chip (U6) and the corners that rest on the plastic ledge. All heat counts, no light subtracted. Guesses are marked."""
import json, os, sys
import numpy as np
from scipy.optimize import fsolve
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../.."); sys.path.insert(0, R + "/tools/copper"); import thermal
F = sys.argv[1]; S = 5.67e-8; L = .1016; A = L * L; AB = .0091          # tile and board area, m2
air = lambda a, b, d: max(.0265 / d, 1.2 if d > .012 else 0) + .82 * S * ((a + 273) ** 2 + (b + 273) ** 2) * (a + b + 546)       # still air gap plus radiation, W/m2K
out = lambda t, ta, c: 1.32 * c * (max(t - ta, .1) / L) ** .25 + .9 * S * ((t + 273) ** 2 + (ta + 273) ** 2) * (t + ta + 546)       # free convection plus radiation outside
def tile(P, ta, joined, ice, rock, share, vent, gap=.005, kr=.07, free=None):
    """free: sides open to the room (default 0 joined, 4 alone). board, ice in/out, rock in/out, wall in/out, table under the tile. ice, rock: plastic mm; share: part of the lid that is ice; joined: four equal neighbors; vent: W/K carried off by moving air"""
    free = (0 if joined else 4) if free is None else free; top = 1.0 + .1 * free; Ai, Ar = AB * share, AB * (1 - share); ki, kr = .17 / (ice / 1e3), kr / (rock / 1e3)            # guesses: plastic 0.17 solid, 0.07 W/mK at 15 % infill; outside area of a lone park 1.4 x its footprint
    tab = .035 + .015 * free / 4                                                                       # W/K into a 25 mm wooden table top and out below; a lone tile also spreads sideways
    W = free * L * .02
    def f(x):
        b, i1, i2, r1, r2, w1, w2, t = x; qi, qr, qt = Ai * air(b, i1, .026) * (b - i1), Ar * air(b, r1, gap) * (b - r1), AB * air(b, t, .013) * (b - t); qw = W * 5 * (b - w1)
        return [P - qi - qr - qt - qw - vent * (b - ta) * .5, qi - Ai * ki * (i1 - i2), Ai * ki * (i1 - i2) - Ai * top * out(i2, ta, 1) * (i2 - ta), qr - Ar * kr * (r1 - r2), Ar * kr * (r1 - r2) - Ar * top * out(r2, ta, 1) * (r2 - ta),
                qw - W * .15 / .008 * (w1 - w2) if W else w1 - b, W * .15 / .008 * (w1 - w2) - W * out(w2, ta, 1) * (w2 - ta) if W else w2 - b, qt - tab * (t - ta)]
    x = fsolve(f, np.linspace(ta + 25, ta + 8, 8)); assert max(map(abs, f(x))) < 1e-6; b, i1, _, r1, _, w1, _, tt = x
    up = Ai * air(b, i1, .026) * (b - i1) + Ar * air(b, r1, gap) * (b - r1) + W * 2.5 * (b - w1) + vent * (b - ta) * .25; return x, up, P - up
D, C, M = json.load(open(F + "/cu.json")), json.load(open(R + "/designs/rgbtile/out/constraints.json")), np.load(F + "/loss.npz"); st, x0, y0 = (float(M[k]) for k in ("step", "x0", "y0"))
H0 = {k: v["w"] for k, v in C["heat"].items()}
def board(ma, amps, gu, gd, ta):
    for r in H0: C["heat"][r]["w"] = ma / 240 * H0[r] if r[0] == "D" and r[1:].isdigit() and len(r) == 4 else H0[r] * {"U1": .3 + .7 * ma / 240, "L1": .5 + .5 * ma / 240}.get(r, 1)
    for i, q in enumerate(("Q1", "Q2", "Q3", "Q4")): C["heat"][q]["w"] = max(.08 * amps ** 2 if i < 2 else 0, 1e-6)          # in on one side, out on another
    return thermal.Board(PCB, D, C, M["loss"] * amps ** 2, x0, y0, st), dict(h_top=gu / AB, h_bottom=gd / AB, c_conv=1.0, eps=0.0, ta=ta)
PCB = thermal.load_copper(F + "/th.kicad_pcb")
def case(name, ma=240, amps=.85, ta=25, joined=True, ice=3, rock=20, share=.6, vent=0, show=True, gap=.005, kr=.07, free=None):
    B, kw = board(ma, amps, 1, 1, ta); P = float(sum(v["w"] for v in C["heat"].values()) + B.loss.sum()); x, qu, qd = tile(P, ta, joined, ice, rock, share, vent, gap, kr, free); kw.update(h_top=qu / (x[0] - ta) / AB, h_bottom=qd / (x[0] - ta) / AB)
    T, _ = B.solve(**kw); at = lambda x, y: float(T[0, int((y + 100 - y0) / st), int((x + 150 - x0) / st)]) + ta; led = max(float(T[0][m > 0].max()) for r, (l, m, w) in B.heat.items() if len(r) == 4 and r[0] == "D") + ta
    v = dict(P=P, board=x[0], U6=at(23.6, -18), LED=led, hot=T.max() + ta, corner=max(at(sx * 34, sy * 34) for sx, sy in ((1, 1), (1, -1), (-1, 1))), rock=x[3], ice=x[1], table=x[7])
    if show: print(f"{name:50}" + "".join(f"{q:7.1f}" for q in v.values()), flush=True)
    return v
if __name__ == "__main__":
    print(f"{'case':50}" + "".join(f"{q:>7}" for q in ("heat W", "board", "U6", "LED", "hottest", "corner", "rock in", "ice in", "table")))
    case("alone, 240 mA", amps=.12, joined=False); case("alone, 240 mA, air through the openings (guess)", amps=.12, joined=False, vent=.02)
    case("four neighbors, 240 mA, next to power"); case("four neighbors, 240 mA, 0.3 A through", amps=.3); case("  thick rock 45 mm, 40 % ice", rock=45, share=.4); case("  thin rock 5 mm, 80 % ice", rock=5, share=.8)
    for ma, am in ((160, .62), (120, .5), (80, .38), (0, .15)): case(f"four neighbors, {ma} mA everywhere", ma=ma, amps=am)
    case("four neighbors, 240 mA, vents 0.03 W/K", vent=.03); case("four neighbors, 240 mA, vents 0.06 W/K", vent=.06); case("four neighbors, 120 mA, 30 C room", ma=120, amps=.5, ta=30); case("four neighbors, 240 mA, 30 C room", ta=30)

    print("\nhollow park: 5 mm PLA shell, 20 mm of air under it (3D Print Slop, 2026-12-31). Cap that keeps the PLA at 45 C, cap that keeps U6 2 C under its 50 C trip, and PLA temperature when U6 trips")
    HOL = dict(rock=5, gap=.020, kr=.17); MA = (0, 80, 160, 240)
    for nm, j, k in (("", 0, {}), ("", 1, {}), (", shell k 0.12 (guess)", 1, dict(kr=.12)), (", all rock", 1, dict(share=0))):
        for ta in (25, 30):
            r = [case("", ma=m, amps=.15 + .7 * m / 240 if j else .03 + .09 * m / 240, ta=ta, joined=bool(j), show=False, **{**HOL, **k}) for m in MA]; g = lambda q, v, w: float(np.interp(v, [e[q] for e in r], w)); pla = [e["rock"] for e in r]
            print(f"{('four neighbors' if j else 'alone') + nm:38} {ta} C | PLA at 80/160/240 mA " + " ".join(f"{e['rock']:.1f}" for e in r[1:]) + " | U6 " + " ".join(f"{e['U6']:.1f}" for e in r[1:]) + " | corner " + " ".join(f"{e['corner']:.1f}" for e in r[1:]) + f" | cap PLA {g('rock', 45, MA):.0f} mA, U6 48 C {g('U6', 48, MA):.0f} mA | PLA at U6 50/52/55/60: " + " ".join(f"{g('U6', v, pla):.1f}" for v in (50, 52, 55, 60)), flush=True)
