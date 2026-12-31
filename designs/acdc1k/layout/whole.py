"""whole.py before.e.json after.e.json: the power pours must come out of routing in one piece. A via or a track of another net can cut a pour in two; KiCad stays silent when any thin track still joins the halves.
Compares the filled area and the number of islands (over 5 mm2) of every power pour before and after the routes went in; fails on a new island or on more than 15 % of the copper lost."""
import json, sys
NETS = "LEG_A LEG_C PFC_SW VRECT LINE_NEG SEC_1 SEC_2 SEC_MID RECT_P RECT_N VOUT CLAMP L_IN L_F L_1 L_2 L_3 N N_1 N_2 BUS BUS_BR".split()
def area(q): return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(q, q[1:] + q[:1]))) / 2
def tab(f):
    d = {}
    for z in json.load(open(f))["zones"]:
        if z["net"] in NETS:
            for r in z["fill"]:
                A = area(r["ring"]) - sum(area(h) for h in r.get("holes", []))
                if A > 5: d.setdefault((z["net"], z["layer"]), []).append(A)
    return d
a, b = tab(sys.argv[1]), tab(sys.argv[2]); bad = 0
for k in sorted(a):
    n0, n1, A0, A1 = len(a[k]), len(b.get(k, [])), sum(a[k]), sum(b.get(k, []))
    if n1 != n0 or A1 < .85 * A0: bad += 1; print("CUT %s on %s: %d pieces, %.0f mm2 before; %d pieces, %.0f mm2 after" % (*k, n0, A0, n1, A1))
print("power pours whole: %d of %d" % (len(a) - bad, len(a))); sys.exit(bad > 0)
