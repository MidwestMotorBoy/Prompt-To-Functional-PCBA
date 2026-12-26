"""make_coupon.py <specs.json> <out dir>        (KiCad's python: needs pcbnew; run inside kicad/kicad:10.0)
Builds vendor thermal test boards ("coupons") as real .kicad_pcb files, one per spec, zones filled, so that the kit's
own chain (cu_dump.py -> thermal.py) can be run on them unchanged.

A spec (one dict of the list; run_cal.py writes them from vendor_curves.json):
  name        file stem
  board       [w, h] mm, rectangle; the part's tab sits at the board centre unless "at" = [x, y] is given
  thick_mm    board thickness (written to the stack-up and general/thickness)
  layers      [{"name": "F.Cu", "t_mm": 0.07}, ...] copper layers top to bottom (2 or 4 layers; 1-layer boards are
              2-layer files with nothing on B.Cu, which thermal.py treats the same as no layer)
  footprint   [library, name] from KiCad's standard library, e.g. ["Package_TO_SOT_SMD", "TO-252-2"]
  pad         instead of footprint: [w, h] mm, one rectangular SMD pad on F.Cu as U1 (analytic cases)
  copper      [{"layer": "F.Cu", "w": mm, "h": mm}] rectangles of copper, centred on the tab, net TAB, solid pad
              connection; clipped to the board by the zone filler
  vias        optional {"pitch": mm, "n": [nx, ny], "drill": mm, "size": mm} array centred on the tab, net TAB
The footprint is split in two parts so that thermal.py puts the heat where the die sits: U1 holds only the tab /
exposed pad (largest copper pad and any pad with the same number), U1L holds the leads (no heat declared)."""
import sys, os, json, re, pcbnew

F = pcbnew.FromMM
LIB = "/usr/share/kicad/footprints"
LID = {"F.Cu": pcbnew.F_Cu, "B.Cu": pcbnew.B_Cu, "In1.Cu": pcbnew.In1_Cu, "In2.Cu": pcbnew.In2_Cu}

def pad_area(p):
    s = pcbnew.SHAPE_POLY_SET(); p.TransformShapeToPolygon(s, pcbnew.F_Cu, 0, F(0.005), pcbnew.ERROR_INSIDE)
    return s.Area() if p.IsOnLayer(pcbnew.F_Cu) else 0.0

def stackup_text(layers, thick):
    cu = sum(l["t_mm"] for l in layers); nd = len(layers) - 1; d = (thick - cu) / nd
    out = ["\t\t(stackup"]
    for i, l in enumerate(layers):
        out += [f'\t\t\t(layer "{l["name"]}"', '\t\t\t\t(type "copper")', f'\t\t\t\t(thickness {l["t_mm"]:.4f})', "\t\t\t)"]
        if i < nd:
            out += [f'\t\t\t(layer "dielectric {i + 1}"', f'\t\t\t\t(type "{"core" if i % 2 == 0 else "prepreg"}")',
                    f"\t\t\t\t(thickness {d:.4f})", '\t\t\t\t(material "FR4")', "\t\t\t\t(epsilon_r 4.5)",
                    "\t\t\t\t(loss_tangent 0.02)", "\t\t\t)"]
    out += ['\t\t\t(copper_finish "None")', "\t\t\t(dielectric_constraints no)", "\t\t)"]
    return "\n".join(out) + "\n"

def build(s, out):
    b = pcbnew.BOARD(); b.SetCopperLayerCount(len(s["layers"]) if len(s["layers"]) > 2 else 2)
    tab = pcbnew.NETINFO_ITEM(b, "TAB"); b.Add(tab)
    W, H = s["board"]; cx, cy = s.get("at", [W / 2, H / 2])
    e = pcbnew.PCB_SHAPE(b); e.SetShape(pcbnew.SHAPE_T_RECT); e.SetStart(pcbnew.VECTOR2I(0, 0)); e.SetEnd(pcbnew.VECTOR2I(F(W), F(H)))
    e.SetLayer(pcbnew.Edge_Cuts); e.SetWidth(F(0.05)); b.Add(e)
    if s.get("pad"):            # analytic cases: one rectangular SMD pad [w, h] mm on F.Cu, no leads
        fp = pcbnew.FOOTPRINT(b); fp.SetReference("U1"); b.Add(fp); fp.SetPosition(pcbnew.VECTOR2I(F(cx), F(cy)))
        p = pcbnew.PAD(fp); p.SetShape(pcbnew.PAD_SHAPE_RECT); p.SetAttribute(pcbnew.PAD_ATTRIB_SMD); p.SetLayerSet(p.SMDMask())
        p.SetSize(pcbnew.VECTOR2I(F(s["pad"][0]), F(s["pad"][1]))); p.SetPosition(pcbnew.VECTOR2I(F(cx), F(cy))); p.SetNumber("1"); p.SetNet(tab); fp.Add(p)
        u1 = None
    else:
        lib, name = s["footprint"]
        u1 = pcbnew.FootprintLoad(f"{LIB}/{lib}.pretty", name); u1l = pcbnew.FootprintLoad(f"{LIB}/{lib}.pretty", name)
    if u1 is not None:
        P1, P2 = list(u1.Pads()), list(u1l.Pads()); pads = P1; big = max(pads, key=pad_area); tabnum = big.GetNumber()
        # tab position in footprint coordinates, so the tab (not the footprint origin) lands on (cx, cy)
        off = big.GetPosition() - u1.GetPosition()
        for fp, ref, keep_tab, PL in ((u1, "U1", True, P1), (u1l, "U1L", False, P2)):
            fp.SetReference(ref); kept = []
            for p in PL:
                if (p.GetNumber() == tabnum) != keep_tab: fp.Remove(p)
                else: kept.append(p)
            b.Add(fp); fp.SetPosition(pcbnew.VECTOR2I(F(cx) - off.x, F(cy) - off.y))
            for p in kept:
                n = "TAB" if keep_tab else f"L{p.GetNumber()}"
                ni = b.FindNet(n)
                if ni is None: ni = pcbnew.NETINFO_ITEM(b, n); b.Add(ni)
                p.SetNet(ni)
    for c in s.get("copper", []):
        z = pcbnew.ZONE(b); z.SetLayer(LID[c["layer"]]); z.SetNet(tab); o = z.Outline(); o.NewOutline()
        x0, y0 = c.get("cx", cx) - c["w"] / 2, c.get("cy", cy) - c["h"] / 2
        for x, y in ((x0, y0), (x0 + c["w"], y0), (x0 + c["w"], y0 + c["h"]), (x0, y0 + c["h"])): o.Append(F(x), F(y))
        z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL); z.SetMinThickness(F(0.2)); z.SetLocalClearance(F(0.3)); b.Add(z)
    v = s.get("vias")
    if v:
        nx, ny = v["n"]
        for i in range(nx):
            for j in range(ny):
                via = pcbnew.PCB_VIA(b); via.SetPosition(pcbnew.VECTOR2I(F(cx + (i - (nx - 1) / 2) * v["pitch"]), F(cy + (j - (ny - 1) / 2) * v["pitch"])))
                via.SetDrill(F(v["drill"])); via.SetWidth(F(v["size"])); via.SetNet(tab); b.Add(via)
    tmp = out + ".tmp.kicad_pcb"; b.Save(tmp)
    t = open(tmp, encoding="utf-8").read()
    t = re.sub(r"\(thickness [0-9.]+\)", f"(thickness {s['thick_mm']})", t, count=1)
    t = t.replace("\t(setup\n", "\t(setup\n" + stackup_text(s["layers"], s["thick_mm"]), 1)
    open(tmp, "w", encoding="utf-8").write(t)
    b = pcbnew.LoadBoard(tmp); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(out); os.remove(tmp)
    for ext in (".kicad_pro", ".kicad_prl"):
        for f in (tmp[:-10] + ext,):
            if os.path.exists(f): os.remove(f)

if __name__ == "__main__":
    specs = json.load(open(sys.argv[1])); od = sys.argv[2]; os.makedirs(od, exist_ok=True)
    only = set(sys.argv[3:])
    for s in specs:
        if only and s["name"] not in only: continue
        build(s, os.path.join(od, s["name"] + ".kicad_pcb")); print("built", s["name"])
