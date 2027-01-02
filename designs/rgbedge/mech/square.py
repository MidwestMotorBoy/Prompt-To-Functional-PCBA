"""square.py <out folder>: 3D file (STEP) of the LED board for the 4 inch square tile. Boxes at data sheet sizes, parts under 1.1 mm left out except the contacts. Needs cadquery; run both layouts first.
Frame: millimeters, seen from above, X right, Y up, Z = 0 is the table. Tile frame: origin at the tile's middle."""
import cadquery as cq, json, os, sys, zipfile
H = os.path.dirname(os.path.abspath(__file__)); out = sys.argv[1]; os.makedirs(out, exist_ok=True); Z0, T = 13.0, 1.6; TOP = Z0 + T
SIZE = {"LED_WS2812B": (5, 5, 1.6), "ESP-12E": None, "TSOT-23-6": (2.9, 1.6, 1.0), "SOT-23": (2.9, 1.3, 1.1), "SOT-23-5": (2.9, 1.6, 1.3), "SOT-23-6": (2.9, 1.6, 1.3), "L_Changjiang_FXL0420": (4.2, 4.2, 2.0), "C_1206": (3.2, 1.6, 1.6), "SSOP-10-1EP": (4.9, 3.9, 1.6), "D_SMA": (4.6, 2.9, 2.3), "SOT-223-3": (6.5, 3.5, 1.7), "D_SOD-123": (2.7, 1.6, 1.2), "SOIC-8": (4.9, 3.9, 1.7), "Fuse_1812": (4.5, 3.2, 1.5), "C_0805": (2, 1.25, 1.35), "Fuse_1206": (3.2, 1.6, 1.0),
  "D_SOD-123": (2.7, 1.6, 1.2), "SW_SPST_TS-1088": (3.9, 3.0, 2.0), "CP_Elec_6.3x7.7": (6.6, 6.6, 7.7), "D_SMB": (4.6, 3.6, 2.4), "Vishay_PowerPAK_1212-8": (3.3, 3.3, 0.8), "SSOP-10": (4.9, 3.9, 1.7), "HTSSOP-20": (6.5, 4.4, 1.2)}
gold, white, black = cq.Color(.85, .65, .2), cq.Color(.95, .95, .95), cq.Color(.2, .2, .2)
def make(b, name, dy):
    G = json.load(open(f"{H}/../../{b}/layout/geo.json")); C = json.load(open(f"{H}/../../{b}/out/netlist.json"))["comps"]; P = lambda q: (q[0], -(q[1] + dy)); A = cq.Assembly(name=name)
    O = G["outline"]; w = cq.Workplane("XY").moveTo(*P(O[0][0])); rest = list(O)
    if len(O[0]) == 3:                        # arcs first, then lines: walk them in turn
        n = len(O) // 2; rest = [e for i in range(n) for e in (O[i], O[n + i])]
    for e in rest[:-1]: w = w.threePointArc(P(e[1]), P(e[2])) if len(e) == 3 else w.lineTo(*P(e[1]))
    s = w.close().extrude(T).translate((0, 0, Z0))
    for x, y in G["holes"].values(): s = s.cut(cq.Workplane("XY").circle(2.15).extrude(9).translate((*P((x, y)), Z0 - 2)))
    A.add(s, name="board", color=white)
    def put(shape, x, y, a, nm, col): A.add(shape.rotate((0, 0, 0), (0, 0, 1), a).translate((*P((x, y)), TOP)), name=nm, color=col)
    box = lambda x, y, z: cq.Workplane("XY").box(x, y, z, centered=(True, True, False))
    for r, (x, y, a, *back) in G["place"].items():
        f = C[r]["footprint"].split(":")[1]
        if back:                                          # on the underside: turned over about its own long axis, the antenna end keeps its direction; bare pads are left out
            if f.startswith("ESP-12"): A.add(box(16, 24, .8).union(box(12.2, 15, 3.5).translate((0, -3.5, 0))).rotate((0, 0, 0), (0, 1, 0), 180).rotate((0, 0, 0), (0, 0, 1), a - 180).translate((*P((x, y)), Z0)), name="wifi_module", color=black)
            elif f.startswith("SW_SPST"): A.add(box(3.9, 3.0, 2.0).translate((0, 0, -2)).rotate((0, 0, 0), (0, 0, 1), a).translate((*P((x, y)), Z0)), name="button_underneath", color=black)
            continue
        if f.startswith("SidePost"): put(cq.Workplane("XY").circle(2.175).extrude(6).union(cq.Workplane("XY").circle(1.4).extrude(-1.4)), x, y, a, "contact_post_" + r, cq.Color(.7, .72, .75))
        elif f.startswith("SidePlug"):                    # body 21 x 4.35 x 3.7, fingers 4.4 long as one block each, corners cut 0.5 mm. Outward is -y here; see mech/models.py
            q = box(21, 4.35, 3.5).translate((0, -2.15, .2))
            CH = lambda w, l: cq.Workplane("XZ").polyline([(-w / 2 + l, 0), (w / 2 - .5, 0), (w / 2, .5), (w / 2, 3), (w / 2 - .5, 3.5), (-w / 2 + l, 3.5), (-w / 2, 3.5 - l), (-w / 2, l)]).close().extrude(5, both=True)      # 45 degree corners, the lead-in when a park is lowered
            for x0, x1 in ((-10.5, -9.05), (-5.95, -3.05), (.05, 2.95), (6.05, 8.95)): q = q.union(box(x1 - x0, 4.4, 3.5).edges("|X and <Y").fillet(1.7).intersect(CH(x1 - x0, .001 if x0 < -10 else .5)).translate(((x0 + x1) / 2, -4.325 - 2.2, .2)))
            put(q, x, y, a, "side_plug_" + r, cq.Color(.86, .82, .7))
        elif f.startswith("SideSpring"):                  # housing 9.0 x 3.5 x 5.4, springs drawn free: 1.92 out of the front, nose 3.8 up. Outward is -y here
            put(box(9, 3.5, 5.4).translate((0, 1.75 - 2.3, 0)), x, y, a, "spring_housing_" + r, black)
            for i in (-3, 0, 3): put(box(.7, 1.92, .9).translate((i, -.96 - 2.3, 3.35)), x, y, a, f"spring_{r}_{i}", gold)
        elif f.startswith("ESP-12"): put(box(16, 24, .8).union(box(12.2, 15, 3.5).translate((0, -3.5, 0))), x, y, a, "wifi_module", black)
        elif f.startswith("USB_C"): put(box(8.94, 7.3, 3.2).cut(box(8.3, 6.2, 2.5).translate((0, -.55, .35))).union(box(6.7, 4.5, .7).translate((0, -.4, 1.25))), x, y, a, "usb_c_mouth_open", cq.Color(.7, .7, .7))     # mouth on the footprint's +y side, pads behind
        elif f.startswith("SW_SPDT"): put(box(6.7, 2.8, 1.4).union(box(1.3, 1.45, 1.0).translate((-.8, -2.125, .2))).union(box(1.3, 1.45, 1.0).translate((.8, -2.125, .2))), x, y, a, "slide_switch_lever_in_both_positions", black)     # lever on the footprint's +y side, opposite the signal pads
        else:
            k = [k for k in SIZE if f == k or f.startswith(k + "_") or f.startswith(k) and k[-1].isdigit() and not f[len(k):len(k) + 1] == "-"]
            if k: put(box(*SIZE[max(k, key=len)]), x, y, a, r, white if r[0] == "D" and "WS2812" in f else black)
    p = f"{out}/{name}.step"; A.export(p); zipfile.ZipFile(p[:-5] + "-step.zip", "w", zipfile.ZIP_DEFLATED).write(p, name + ".step"); bb = A.toCompound().BoundingBox(); print(name, [round(v, 2) for v in (bb.xmin, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax)], os.path.getsize(p) // 1024, "kB")
    os.remove(p); return A
a = make("rgbtile", "park-board", 0)                       # rev Q and R: every park has its own USB-C socket. For the old power board: make("rgbpower", "power-board", 21)
if len(sys.argv) > 2:                                      # a quick look from above and from the side
    for d, n in (((.4, -1, .7), "park"), ((.6, 1, .6), "park-usb")): cq.exporters.export(cq.Workplane(obj=a.toCompound()), f"{sys.argv[2]}/{n}.svg", opt=dict(width=900, height=700, projectionDir=d, showHidden=False))
