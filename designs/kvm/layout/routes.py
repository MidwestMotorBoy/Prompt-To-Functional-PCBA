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
        c.go((s[0], s[1] + 0.1), (s[0], y0), (e[0], y0 + dy), (e[0], 122.6 if y0 + dy < 122.5 else y0 + dy + 0.05), tune=True).to(p, n)
# ---- HDMI output: rows to the left on top, columns up to the connector on the bottom, the via pairs swap the two lines
for q, (pins, k, near, far) in TM.items():
    i = list(TM).index(q); u = "U53%d" % k; c = Chain("HO_%sP" % q, "HO_%sN" % q, **HD)
    p, n = (pad("U501", x) for x in SW["HO"][q]); s = mid(p, n); y = 128.6 + 1.1 * i; a, b = pad(u, far[0]), pad(u, far[1]); e = mid(a, b)
    c.start(p, n).go((s[0], s[1] + 0.2), (s[0], y), (e[0] + 0.9, y), tune=True).corner(e[0], y, "B.Cu")
    c.go((e[0], y - 0.2), (e[0], 116.0), tune=True).vias("F.Cu", gnd=2).go((e[0], 115.2), (e[0], 114.5)).to(a, b)
    through(c, u, (far[0], near[0]), (far[1], near[1])).link(pad("J503", pins[0]), pad(u, near[0]), pad("J503", pins[1]), pad(u, near[1]), 0.33)
# ---- USB from the computers: SuperSpeed on top, USB 2.0 on the bottom under it
for k, j, rows in ((1, "J301", (122.4, 121.3)), (2, "J302", (121.3, 122.4))):
    for q, pins, near, far, sw, y in (("RX", (9, 8), A1, A2, (29, 28) if k == 1 else (25, 24), rows[0]), ("TX", (6, 5), B1, B2, (27, 26) if k == 1 else (23, 22), rows[1])):
        c = conn("U%d_%s" % (k, q), USB, j, pins, "U3%d1" % k, near, far); s = mid(c.e[c.P], c.e[c.N]); p, n = (pad("U301", x) for x in sw); e = mid(p, n)
        c.go((s[0], s[1] + 0.12), (s[0], y), (e[0], y), (e[0], 124.8), ch=0.5, tune=True).to(p, n)
    # USB 2.0: from the two inner contacts down between the SuperSpeed contacts, sideways, up at the array
    x = pad(j, 2)[0]; r = 0.97; u = "U3%d2" % k; a, b = pad(u, 6), pad(u, 7); e = mid(a, b); s1 = 1 if k == 1 else -1
    c = Chain("U%d_DP" % k, "U%d_DN" % k, **USB); c.L = "B.Cu"; p, n = pad(j, 3), pad(j, 2)
    c.start(p, n).tail([(p[0], p[1] + 0.3), (p[0] + r, p[1] + 0.3 + r), (p[0] + r, n[1] + 0.4), (p[0] + 0.205, n[1] + 0.4 + r - 0.205)], [(n[0], n[1] + 0.9), (n[0] - 0.105, n[1] + 1.005)])
    c.go((x + 0.05, 115.5), (x + 0.05, 117.4), (e[0], 117.4), (e[0], 118.2), ch=0.5).vias("F.Cu", gnd=0).go((e[0], 118.75), (e[0], 119.1)).to(a, b)
    through(c, u, (6, 5), (7, 4)); a, b = c.e[c.P], c.e[c.N]
    if k == 1:
        p, n = pad("U301", 31), pad("U301", 32); f = mid(p, n)
        c.go((e[0], 120.6), (e[0], 123.45), (f[0], 123.45), (f[0], 124.8), ch=0.5, tune=True).to(p, n)
    else:
        p, n = pad("U301", 33), pad("U301", 34); f = mid(p, n)
        c.go((e[0], 120.55), (e[0], 121.0)).vias("B.Cu").go((e[0], 121.6), (e[0], 123.0), (f[0], 123.0), (f[0], 124.2), ch=0.4, tune=True).vias("F.Cu", gnd=0).to(p, n)
# ---- USB switch -> hub
c = Chain("UM_RXP", "UM_RXN", **USB); p, n, a, b = pad("U301", 11), pad("U301", 12), pad("U201", 59), pad("U201", 58); s, e = mid(p, n), mid(a, b)
c.start(p, n).go((s[0], 129.6), (s[0], 131.0), (e[0], 131.0 + e[0] - s[0]), (e[0], 134.2), ch=0, tune=True).to(a, b)
c = Chain("UM_TXP", "UM_TXN", **USB); p, n, a, b = pad("U301", 15), pad("U301", 16), pad("C201", 2), pad("C202", 2); s = mid(p, n)
c.start(p, n).go((s[0], 129.6), (s[0], 131.3), tune=True).to(a, b)
c = Chain("UH_TXP", "UH_TXN", **USB); p, n, a, b = pad("C201", 1), pad("C202", 1), pad("U201", 56), pad("U201", 55); s, e = mid(p, n), mid(a, b)
c.start(p, n).go((e[0], 133.7), (e[0], 134.5), tune=True).to(a, b)
c = Chain("UM_DP", "UM_DN", **USB); p, n, a, b = pad("U301", 8), pad("U301", 7), pad("U201", 53), pad("U201", 54); s, e = mid(p, n), mid(a, b)
c.start(p, n).go((s[0], 129.5), (s[0], 129.8)).vias("B.Cu", gnd=0).go((s[0], 130.5), (s[0], 131.6), (180.85, 131.6), (180.85, 132.85), tune=True).vias("F.Cu", gnd=0, out=0.34)
c.d = (0, 1); c.to((e[0] + 0.155, 134.45), (e[0] - 0.155, 134.45)).to(a, b)
# ---- hub -> USB-A stacks. i = 0: left stack J401, ports 1 (lower socket) and 2 (upper); 1: right stack J402, ports 3 and 4
for i, j in ((0, "J401"), (1, "J402")):
    lo, up = 2 * i + 1, 2 * i + 2; ox, oy = pad(j, 1); io = "U40%d" % (3 + i)
    hp = {1: dict(TX=(3, 4), RX=(6, 7), D=(1, 2)), 2: dict(TX=(11, 12), RX=(14, 15), D=(9, 10)), 3: dict(TX=(19, 20), RX=(22, 23), D=(17, 18)), 4: dict(TX=(26, 27), RX=(29, 30), D=(24, 25))}
    for k in (lo, up):
        u = "U4%d1" % k; near = k == up
        for q, far, con in (("TX", A2, A1), ("RX", B2, B1)):          # hub side pads of the array face up here
            p, n = (pad("U201", x) for x in hp[k][q]); s = mid(p, n); ea, eb = pad(u, con[0]), pad(u, con[1]); e = mid(ea, eb)
            first = "HD%d_TX" % k if q == "TX" else "P%d_RX" % k; c = Chain(first + "P", first + "N", **USB); c.start(p, n)
            if q == "TX":                                             # through the coupling capacitors
                ca, cb = pad("C2%d1" % k, 1), pad("C2%d2" % k, 1); m = mid(ca, cb)
                if i: c.go((s[0], 144.4), (s[0], 145.2 if k == lo else 145.9), (m[0], (145.2 if k == lo else 145.9) + abs(s[0] - m[0])), (m[0], ca[1] - 0.5), ch=0, tune=True).to(ca, cb)
                else: c.go((173.6, s[1]), (m[0], s[1]), (m[0], ca[1] - 0.5), ch=1.0, tune=True).to(ca, cb)
                c = Chain("P%d_TXP" % k, "P%d_TXN" % k, **USB); ca, cb = pad("C2%d1" % k, 2), pad("C2%d2" % k, 2); c.start(ca, cb)
                c.go((e[0], ca[1] + 0.45), (e[0], ea[1] - 0.4)).to(ea, eb)
            elif i: c.go((s[0], 144.4), (s[0], 147.0), (e[0], 147.0 + abs(s[0] - e[0])), (e[0], ea[1] - 0.4), ch=0, tune=True).to(ea, eb)
            else: c.go((173.6, s[1]), (e[0], s[1]), (e[0], ea[1] - 0.4), ch=1.0, tune=True).to(ea, eb)
            through(c, u, (con[0], far[0]), (con[1], far[1])); x = mid(c.e[c.P], c.e[c.N])[0]
            if near:                                                  # upper socket: on top all the way
                p, n = (pad(j, a) for a in ((18, 17) if q == "TX" else (15, 14))); f = mid(p, n)
                c.go((x, 151.0), (x, 151.5), (f[0], 151.5 + abs(f[0] - x)), (f[0], p[1] - 1.3), ch=0, tune=True).to(p, n)
            else:                                                     # lower socket: on the bottom, between the upper socket's pins
                c.go((x, 151.0), (x, 151.4)).vias("B.Cu", gnd=0)
                if q == "TX":
                    g = ox + 0.5; c.go((x, 152.3), (x, 154.0), (g, 154.0 + g - x), (g, oy - 4.2), (g + 0.6, oy - 3.6), (g + 0.6, oy - 2.6), ch=0, tune=True)
                    c.tail([(c.e[c.P][0] - 1.0, c.e[c.P][1] + 1.0), pad(j, 9)], [(c.e[c.N][0], oy - 1.9), pad(j, 8)])
                else:
                    g = ox + 6.5; c.go((x, 152.1), (x, 152.3), (x + 1.45, 153.75), (x + 1.45, 155.4), (x + 1.95, 155.9), (g - 0.5, 155.9), (g, 156.4), (g, oy - 4.2), (g - 0.6, oy - 3.6), (g - 0.6, oy - 2.6), ch=0, tune=True)
                    c.tail([(c.e[c.P][0], oy - 1.9), pad(j, 6)], [(c.e[c.N][0] + 0.9, c.e[c.N][1] + 0.9), pad(j, 5)])
        # USB 2.0: on the bottom from the hub to the shared array; D+ and D- change places on the way up
        c = Chain("P%d_DP" % k, "P%d_DN" % k, **USB); p, n = (pad("U201", x) for x in hp[k]["D"]); s = mid(p, n)
        a, b = (pad(io, x) for x in ((9, 10) if k == lo else (6, 7))); e = mid(a, b)
        z = s[0] - 0.7 if k == lo else s[0]
        if i: c.start(p, n).go((s[0], 144.3), (s[0], 144.5), (z, 144.5 + s[0] - z), (z, 144.7 + s[0] - z), ch=0).vias("B.Cu", gnd=0).go((z, 146.0), (z, 146.4), (e[0], 146.4 + e[0] - z), (e[0], 153.0), ch=0, tune=True)
        else: c.start(p, n).go((173.7, s[1]), (173.2, s[1])).vias("B.Cu", gnd=0).go((172.4, s[1]), (e[0], s[1]), (e[0], 153.0), ch=1.0, tune=True)
        c.vias("F.Cu", swap=True, gnd=0).to(a, b)
        if k == lo:                                                   # lower socket: on top through the middle of the pin field
            p, n = pad(j, 3), pad(j, 2); through(c, io, (9, 2), (10, 1)); a, b = c.e[c.P], c.e[c.N]; q = ox + 3.5
            # one line in each gap beside the shield contact, together below it, apart again to their pins
            c.tail([(a[0], 157.45), (p[0], 157.45 + p[0] - a[0]), (p[0], oy - 4.45), (q + 0.155, oy - 4.45 + p[0] - q - 0.155), (q + 0.155, oy - 2.69), (p[0], oy - 2.69 + p[0] - q - 0.155), p],
                   [(n[0], oy - 4.45), (q - 0.155, oy - 4.45 + q - 0.155 - n[0]), (q - 0.155, oy - 2.69), (n[0], oy - 2.69 + q - 0.155 - n[0]), n])
        else:                                                         # upper socket: on the bottom, one line in each gap
            p, n = pad(j, 12), pad(j, 11); through(c, io, (6, 5), (7, 4)); a, b = c.e[c.P], c.e[c.N]
            c.d = (0, 1); va, vb = (a[0] + 0.05, a[1] + 0.75), (b[0] - 0.05, b[1] + 0.75); c.tail([va], [vb]); c.v[c.P].append(va); c.v[c.N].append(vb); c.L = "B.Cu"
            c.tail([(va[0], va[1] + 0.3), (p[0], va[1] + 0.3 + abs(p[0] - va[0])), p], [(vb[0], vb[1] + 0.3), (n[0], vb[1] + 0.3 + abs(n[0] - vb[0])), n])
