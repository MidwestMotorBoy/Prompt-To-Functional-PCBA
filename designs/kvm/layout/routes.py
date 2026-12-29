# The board's pairs, read by pairs.py. Coordinates are page millimetres; the pads come from the placement.
def conn(name, layerset, ref_c, pins, esd, near, far, lead=0.33):
    """connector pads -> array -> under the array. near / far: the array's pads (P, N) on the connector side / other side"""
    c = Chain(name + "P", name + "N", **layerset)
    c.link(pad(ref_c, pins[0]), pad(esd, near[0]), pad(ref_c, pins[1]), pad(esd, near[1]), lead)
    return through(c, esd, (near[0], far[0]), (near[1], far[1]))


A1, A2, B1, B2 = (10, 9), (1, 2), (7, 6), (4, 5)          # array channel 1-2: connector side, far side; channel 4-5
# ---- HDMI inputs: straight down, one 45 degree run, straight into the switch; every pair keeps its order
TM = {"D2": ((1, 3), 1, A1, A2), "D1": ((4, 6), 1, B1, B2), "D0": ((7, 9), 2, A1, A2), "CK": ((10, 12), 2, B1, B2)}
SW = {"H1": {"D2": (38, 37), "D1": (36, 35), "D0": (34, 33), "CK": (32, 31)}, "H2": {"D2": (29, 28), "D1": (27, 26), "D0": (25, 24), "CK": (23, 22)},
      "HO": {"D2": (5, 6), "D1": (7, 8), "D0": (10, 11), "CK": (12, 13)}}
for h, j, u in (("H1", "J501", 1), ("H2", "J502", 2)):
    for q, (pins, k, near, far) in TM.items():
        c = conn("%s_%s" % (h, q), HD, j, pins, "U5%d%d" % (u, k), near, far)
        s = mid(c.e[c.P], c.e[c.N]); p, n = (pad("U501", x) for x in SW[h][q]); e = mid(p, n); y0 = 114.55; dy = abs(e[0] - s[0])
        c.go((s[0], s[1] + 0.1), (s[0], y0), (e[0], y0 + dy), (e[0], 124.9 if y0 + dy < 124.8 else y0 + dy + 0.05), tune=True).to(p, n)
# ---- HDMI output: rows to the left on top, columns up to the connector on the bottom, the via pairs swap the two lines
for q, (pins, k, near, far) in TM.items():
    i = list(TM).index(q); u = "U53%d" % k; c = Chain("HO_%sP" % q, "HO_%sN" % q, **HD)
    p, n = (pad("U501", x) for x in SW["HO"][q]); s = mid(p, n); y = 130.9 + 1.1 * i; a, b = pad(u, far[0]), pad(u, far[1]); e = mid(a, b)
    c.start(p, n).go((s[0], s[1] + 0.2), (s[0], y), (e[0] + 0.9, y), tune=True).corner(e[0], y, "B.Cu")
    c.go((e[0], y - 0.2), (e[0], 116.0), tune=True).vias("F.Cu", gnd=2).go((e[0], 115.2), (e[0], 114.5)).to(a, b)
    through(c, u, (far[0], near[0]), (far[1], near[1])).link(pad("J503", pins[0]), pad(u, near[0]), pad("J503", pins[1]), pad(u, near[1]), 0.33)
# ---- USB-C cells. Local coordinates: receptacle origin, mouth towards +y; the front edge as is, the rear edge turned half round.
# Left to right at the receptacle: RX1 TX1 | D | RX2 TX2. The A row (TX1, D, RX2) leaves on top; the B row (RX1, TX2 and the second
# D contacts) goes through vias between the two pad rows, under the A row on the bottom, and comes up again before the arrays.
def cell(n, pre, k, swap=False):
    j = "J%d0%d" % (pre, k); b = "%d%d" % (pre, k); ox, oy = next((f["x"], f["y"]) for f in B_FPS if f["ref"] == j); s = 1 if pre == 4 else -1
    T = lambda x, y: (round(ox + s * x, 4), round(oy + s * y, 4)); m = "U%s4" % b; ends = {}; vx = 0.55 if pre == 4 else 0.5
    for q, pins, u, near, far, sx in (("TX1", ("A2", "A3"), "U%s1" % b, (4, 5), (7, 6), 0), ("RX2", ("A11", "A10"), "U%s3" % b, (2, 1), (9, 10), 0),
                                      ("RX1", ("B11", "B10"), "U%s1" % b, (1, 2), (10, 9), -1), ("TX2", ("B2", "B3"), "U%s3" % b, (5, 4), (6, 7), 1)):
        c = Chain("%s_%sP" % (n, q), "%s_%sN" % (n, q), **USB)
        if not sx: c.link(pad(j, pins[0]), pad(u, near[0]), pad(j, pins[1]), pad(u, near[1]), 0.42)
        else:                                                     # P is the outer contact on both sides
            c.start(pad(j, pins[0]), pad(j, pins[1])).tail([T(sx * 2.25, -2.42), T(sx * 2.33, -2.5)], [T(sx * 1.75, -2.5)])
            c.v[c.P].append(c.e[c.P]); c.v[c.N].append(c.e[c.N]); c.L = "B.Cu"
            c.go(T(sx * 2.04, -2.95), T(sx * 2.04, -3.15), T(sx * 3.85, -4.96), T(sx * 3.85, -5.05), ch=0).vias("F.Cu", gnd=0).to(pad(u, near[0]), pad(u, near[1]))
        through(c, u, (near[0], far[0]), (near[1], far[1])); ends[q] = c
    c = ends["TX1"]; c.link(c.e[c.P], pad("C%s3" % b, 2), c.e[c.N], pad("C%s4" % b, 2), 0.42)
    c = ends["TX2"]; c.link(c.e[c.P], pad("C%s5" % b, 2), c.e[c.N], pad("C%s6" % b, 2), 0.42)
    ends["RX2"].go(T(2.35, -7.75), T(2.35, -9.9), T(0.7, -11.55), T(0.7, -12.5), ch=0, tune=True).to(pad(m, 19), pad(m, 18))
    ends["RX1"].go(T(-3.85, -7.75), T(-3.85, -12.4), T(-2.35, -13.9), T(-1.5, -13.9), ch=0, tune=True).to(pad(m, 14), pad(m, 15))
    for q, i, x, e, p in (("1", (3, 4), -2.25, -0.1, (16, 17)), ("2", (5, 6), 3.75, 1.5, (21, 20))):
        c = Chain("%s_MT%sP" % (n, q), "%s_MT%sN" % (n, q), **USB); d = abs(x - e)
        c.start(pad("C%s%d" % (b, i[0]), 1), pad("C%s%d" % (b, i[1]), 1)).go(T(x, -10.05), T(x, -10.1), T(e, -10.1 - d), T(e, -12.5), ch=0, tune=True).to(pad(m, p[0]), pad(m, p[1]))
    # USB 2.0: on top through the array, down, and on the bottom under the switch chip. The second contacts join on the bottom.
    c = Chain(n + "_DP", n + "_DN", **USB); u = "U%s2" % b; c.link(pad(j, "A6"), pad(u, 2), pad(j, "A7"), pad(u, 4), 0.42); through(c, u, (2, 9), (4, 7))
    if swap: c.go(T(0, -7.85), T(0, -7.9), ch=0).vias("B.Cu", swap=True, gnd=0); EX.append(("GND", "via", 0, [T(0.62, -8.375)])); y = -9.35
    else: c.tail([T(-0.5, -7.55), T(-0.32, -7.73), T(-0.32, -7.95)], [T(0.5, -7.55), T(0.32, -7.73), T(0.32, -7.95)]); c.v[c.P].append(c.e[c.P]); c.v[c.N].append(c.e[c.N]); c.L = "B.Cu"; y = -8.45
    EX.extend([(n + "_DN", "F.Cu", 0.15, [pad(j, "B7"), T(-0.25, -2.42), T(-0.33, -2.5)]), (n + "_DN", "via", 0, [T(-0.33, -2.5), T(0.5, -4.0)]),
        (n + "_DN", "B.Cu", 0.15, [T(-0.33, -2.5), T(-0.33, -3.17), T(0.5, -4.0)]),
        (n + "_DP", "F.Cu", 0.15, [pad(j, "B6"), T(0.25, -2.5)]), (n + "_DP", "via", 0, [T(0.25, -2.5), T(-0.5, -4.68)]),
        (n + "_DP", "B.Cu", 0.15, [T(0.25, -2.5), T(0.25, -2.75), T(0.95, -3.45), T(0.95, -4.33), T(0.6, -4.68), T(-0.5, -4.68)]),
        (n + "_CC2", "F.Cu", 0.15, [pad(j, "B5"), T(0.75, -2.42), T(0.83, -2.5)]), (n + "_CC2", "via", 0, [T(0.83, -2.5), T(1.0, -5.3)]),
        (n + "_CC2", "In3.Cu", 0.15, [T(0.83, -2.5), T(1.0, -2.67), T(1.0, -5.3)]), (n + "_CC2", "F.Cu", 0.15, [T(1.0, -5.3), pad(u, 5)]),
        (n + "_CC2", "F.Cu", 0.15, [pad(u, 5), pad(u, 6)]), (n + "_CC1", "F.Cu", 0.15, [pad(j, "A5"), pad(u, 1), pad(u, 10)]),
        ("3V3", "F.Cu", 0.15, [pad(m, 8), T(vx, -16.65)]), ("3V3", "via", 0, [T(vx, -16.65)])])
    for sx, a, bb, g in ((-1, "A4", "B9", ("A1", "B12")), (1, "A9", "B4", ("A12", "B1"))):
        EX.extend([(n + "_VBUS", "F.Cu", 0.15, [pad(j, bb), T(sx * 1.25, -2.15), T(sx * 1.3, -2.2), T(sx * 1.3, -2.72), T(sx * 1.5, -2.92), pad(j, a)]),
            (n + "_VBUS", "F.Cu", 0.3, [pad(j, a), T(sx * 1.5, -4.85)]), (n + "_VBUS", "via", 0, [T(sx * 1.5, -4.2), T(sx * 1.5, -4.85)]),
            ("GND", "F.Cu", 0.3, [T(sx * 3.0, -1.915), T(sx * 3.0, -3.215), T(sx * 4.3, -3.215)]), ("GND", "via", 0, [T(sx * 3.0, -2.56)])])
    EX.extend(("GND", "F.Cu", 0.2, [pad(m, i), T(x, (pad(m, i)[1] - oy) * s)]) for i, x in ((12, 0.2), (13, 0.2), (28, 2.8), (29, 2.8)))   # ground pins straight into the chip's own pad
    return T, m, c, y
B_FPS = [dict(ref=r, x=B.P[r][0], y=B.P[r][1]) for r in B.fp]
# ---- computers: transmit and receive on top to the switch in its pin order, USB 2.0 on the bottom under them
for k in (1, 2):
    T, m, d, y = cell("U%d" % k, 3, k, swap=k == 2)
    for q, x, p, sw, row in (("TX", 1.1, (6, 7), (29, 28) if k == 1 else (25, 24), 121.65), ("RX", -0.1, (9, 10), (27, 26) if k == 1 else (23, 22), 122.55)):
        c = Chain("U%d_%sP" % (k, q), "U%d_%sN" % (k, q), **USB); a, b = pad(m, p[0]), pad(m, p[1]); e1, e2 = (pad("U301", i) for i in sw); s, e = mid(a, b), mid(e1, e2); s = (s[0] + (-0.012 if q == "TX" else 0.012), s[1]); w = abs(e[0] - s[0])   # room for the 3.3 V via between them
        c.start(a, b)
        if k == 1: c.go((s[0], s[1] + 0.6), (s[0], 121.6), (e[0], 121.6 + w), (e[0], e[1] - 0.75), ch=0, tune=True)
        else: c.go((s[0], s[1] + 0.6), (s[0], row), (e[0], row), (e[0], e[1] - 0.75), ch=0.6, tune=True)
        c.to(e1, e2)
    x = T(-1.35, 0)[0]; p, n = (pad("U301", i) for i in ((31, 32) if k == 1 else (33, 34)))
    if k == 1: d.go(T(0, y), T(0, y - 0.2), T(-1.35, y - 1.55), (x, 121.9), (175.0, 121.9), (175.0, 122.95), ch=0.6, tune=True).vias("F.Cu", gnd=0); f = 175.25
    else: d.go(T(0, y), T(0, y - 0.2), T(-1.35, y - 1.55), (x, 125.0), (173.85, 125.0), (173.85, 124.2), ch=0.5, tune=True).vias("F.Cu", gnd=0, out=0.31)
    d.d = (0, 1)
    if k == 1: d.tail([(d.e[d.P][0], 123.4), (f + 0.155, 123.4 + abs(f + 0.155 - d.e[d.P][0]))], [(d.e[d.N][0], 123.4), (f - 0.155, 123.4 + abs(f - 0.155 - d.e[d.N][0]))]).tail([(f + 0.155, 124.25)], [(f - 0.155, 124.25)])
    d.to(p, n)
# ---- USB switch -> hub: TX on top, RX under it, USB 2.0 under both
c = Chain("UM_TXP", "UM_TXN", **USB); p, n, a, b = pad("U301", 11), pad("U301", 12), pad("U201", 56), pad("U201", 55); s, e = mid(p, n), mid(a, b)
c.start(p, n).go((s[0], s[1] + 0.75), (s[0], 129.6), (e[0], 129.6 + e[0] - s[0]), (e[0], e[1] - 0.75), ch=0, tune=True).to(a, b)
c = Chain("UM_RXP", "UM_RXN", **USB); p, n, a, b = pad("U301", 15), pad("U301", 16), pad("U201", 59), pad("U201", 58); s, e = mid(p, n), mid(a, b)
c.start(p, n).go((s[0], s[1] + 0.75), (s[0], 129.35)).vias("B.Cu").go((s[0], 129.85), (s[0], 130.1), (e[0], 130.1 + s[0] - e[0]), (e[0], 131.85), ch=0, tune=True).vias("F.Cu", gnd=-1).go((e[0], 132.4), (e[0], e[1] - 0.75), tune=True).to(a, b)
c = Chain("UM_DP", "UM_DN", **USB); p, n, a, b = pad("U301", 8), pad("U301", 7), pad("U201", 53), pad("U201", 54); s, e = mid(p, n), mid(a, b)
c.start(p, n).go((s[0], s[1] + 0.75), (s[0], 129.35)).vias("B.Cu", gnd=0).go((s[0], 129.9), (s[0], 132.65), (e[0], 132.65), (e[0], 133.2), ch=0.5, tune=True).vias("F.Cu", gnd=0).to(a, b)
# ---- hub -> device ports: TX on top all the way; RX changes to the bottom and passes under TX, because the hub and the port chip
# have the two in opposite order; USB 2.0 on the bottom
HP = {1: dict(D=(1, 2), TX=(3, 4), RX=(6, 7)), 2: dict(D=(9, 10), TX=(11, 12), RX=(14, 15)), 3: dict(D=(17, 18), TX=(19, 20), RX=(22, 23)), 4: dict(D=(24, 25), TX=(26, 27), RX=(29, 30))}
for k in (1, 2, 3, 4):
    T, m, d, y = cell("P%d" % k, 4, k); left = k < 3
    for q in ("TX", "RX", "D"):
        c = Chain("P%d_%sP" % (k, q), "P%d_%sN" % (k, q), **USB) if q != "D" else d
        p, n = (pad("U201", i) for i in HP[k][q]); s = mid(p, n); X = T({"TX": 1.16, "RX": -0.2, "D": -1.35}[q], 0)[0]
        if q == "D":                                              # drawn from the port up to the hub
            c.go(T(0, y), T(0, y - 0.2), T(-1.35, y - 1.55), *([(X, s[1]), (173.0, s[1])] if left else [(X, 148.7), (s[0], 148.7), (s[0], 146.0)] if k == 4 else [(X, 148.0), (s[0], 148.0 - abs(X - s[0])), (s[0], 146.0)]), ch=1.0 if left else 0.6, tune=True)
            c.vias("F.Cu", gnd=0).to(p, n); continue
        a, b = (pad(m, i) for i in ((7, 6) if q == "TX" else (10, 9))); e = mid(a, b); c.start(p, n)
        if q == "TX":
            if left: c.go((s[0] - 0.75, s[1]), (X, s[1]), (X, e[1] - 0.6), ch=1.0, tune=True)
            elif k == 4: c.go((s[0], s[1] + 0.75), (s[0], 148.0), (X, 148.0), (X, e[1] - 0.6), ch=0.6, tune=True)
            else: c.go((s[0], s[1] + 0.75), (s[0], 148.4), (X, 148.4 + X - s[0]), (X, e[1] - 0.6), ch=0, tune=True)
        else:
            if left: c.go((s[0] - 0.75, s[1]), (170.2, s[1]), tune=True).vias("B.Cu", gnd=2).go((169.7, s[1]), (X, s[1]), (X, T(0, -17.55)[1]), ch=1.0, tune=True)
            else:
                c.go((s[0], s[1] + 0.75), (s[0], 147.0), tune=True).vias("B.Cu", gnd=1)
                if k == 3: c.go((s[0], 147.6), (s[0], 148.0), (X, 148.0 + abs(X - s[0])), (X, T(0, -17.55)[1]), ch=0, tune=True)
                else: c.go((s[0], 147.4), (s[0], 147.95), (X, 147.95), (X, T(0, -17.55)[1]), ch=0.6, tune=True)
            c.vias("F.Cu", gnd=0)
        c.to(a, b)
# Resistor and test pads far from a pour: a via in the pad to the 3V3 (In3) or 5 V (In2) layer, as at the capacitors
for net, pads in (("3V3", "R415.1 R412.1 R422.1 R425.1 R435.1 R432.1 R205.1 R106.1 R442.1 R445.1 TP603.1"), ("5V", "R414.2 R424.2 R434.2 R444.2 R102.1 R107.1")):
    EX.extend((net, "via", 0, [pad(*q.split("."))]) for q in pads.split())
# U324's four slow pins sit in a pocket between the chip and computer 2's pairs: a row of vias lets all four out
for net, num, x in (("U2_CC2", 1, 187.75), ("U2_CC1", 2, 188.35), ("U2_PORT", 4, 188.95), ("U2_VDET", 5, 189.55)):
    p = pad("U324", num); EX.extend([(net, "F.Cu", 0.15, [p, (p[0], 120.6), (x, 120.94)]), (net, "via", 0, [(x, 120.94)])])
