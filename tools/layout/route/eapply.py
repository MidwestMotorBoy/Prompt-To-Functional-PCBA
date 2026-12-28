"""eapply.py <base.kicad_pcb> <routes.json> <out.kicad_pcb>      (KiCad's python: needs pcbnew)
Adds routed copper to a board, refills every zone and saves. routes.json: {"routes": [{"net": name, "items":
[["T", layer index, ax, ay, bx, by, width] | ["V", -1, x, y, size, drill]]}]} (layer index into the copper stack)."""
import sys, os, json, pcbnew
# KiCad breaks ties between zones of equal priority by their ids, and ids are random: two builds of the same
# files then fill differently. Seed the id generator from what this call is asked to do.
import zlib; pcbnew.KIID.SeedGenerator(zlib.crc32(" ".join([os.path.basename(a) for a in sys.argv]).encode()) & 0x7fffffff)
b = pcbnew.LoadBoard(sys.argv[1]); J = json.load(open(sys.argv[2])); FM = pcbnew.FromMM
cu = list(b.GetEnabledLayers().CuStack())
nt = nv = 0
seen = set()
nd = 0
for nm, x, y in J.get("drop_vias", []):    # planner vias the router took out for a pin escape (eroute.trim_for_escapes)
    for t in list(b.GetTracks()):
        if t.GetClass() == "PCB_VIA" and t.GetNetname() == nm and abs(pcbnew.ToMM(t.GetPosition().x) - x) < 0.01 and abs(pcbnew.ToMM(t.GetPosition().y) - y) < 0.01:
            b.Remove(t); nd += 1
cu0 = list(b.GetEnabledLayers().CuStack())
for nm, L, ax, ay, bx, by, w in J.get("drop_tracks", []):    # planner stubs that ended on nothing
    for t in list(b.GetTracks()):
        if t.GetClass() != "PCB_TRACK" or t.GetNetname() != nm or t.GetLayer() != cu0[L]: continue
        s_, e_ = t.GetStart(), t.GetEnd(); P = lambda v: (pcbnew.ToMM(v.x), pcbnew.ToMM(v.y))
        ends = sorted([P(s_), P(e_)]); want = sorted([(ax, ay), (bx, by)])
        if all(abs(p[0] - q[0]) < 0.01 and abs(p[1] - q[1]) < 0.01 for p, q in zip(ends, want)): b.Remove(t); nd += 1
for r in J["routes"]:
    code = b.GetNetcodeFromNetname(r["net"])
    if code < 0: raise SystemExit("no net " + r["net"])
    for it in r["items"]:
        if it[0] == "T":
            if abs(it[2] - it[4]) < 1e-6 and abs(it[3] - it[5]) < 1e-6: continue
            t = pcbnew.PCB_TRACK(b); t.SetStart(pcbnew.VECTOR2I(FM(it[2]), FM(it[3]))); t.SetEnd(pcbnew.VECTOR2I(FM(it[4]), FM(it[5])))
            t.SetWidth(FM(it[6])); t.SetLayer(cu[it[1]]); t.SetNetCode(code); b.Add(t); nt += 1
            if r.get("meta", {}).get("pair"): t.SetLocked(True)      # a coupled pair (pairs.py): the cleanup leaves it as drawn
        else:
            k = (round(it[2], 3), round(it[3], 3))
            if k in seen: continue
            seen.add(k)
            v = pcbnew.PCB_VIA(b); v.SetPosition(pcbnew.VECTOR2I(FM(it[2]), FM(it[3]))); v.SetDrill(FM(it[5])); v.SetNetCode(code)
            v.SetViaType(pcbnew.VIATYPE_THROUGH); v.SetLayerPair(pcbnew.F_Cu, pcbnew.B_Cu)
            try: v.SetWidth(pcbnew.F_Cu, FM(it[4]))
            except TypeError: v.SetWidth(FM(it[4]))
            b.Add(v); nv += 1
import math
for v in J.get("voids", []):            # rule areas: no pour within r of a Kelvin tap via, on every copper layer
    z = pcbnew.ZONE(b); z.SetIsRuleArea(True)
    for f in ("SetDoNotAllowZoneFills", "SetDoNotAllowCopperPour"):
        if hasattr(z, f): getattr(z, f)(True); break
    z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    for l in cu: ls.AddLayer(l)
    z.SetLayerSet(ls); z.SetZoneName("tap_void")
    o = z.Outline(); o.NewOutline()
    for k in range(16): o.Append(FM(v["x"] + v["r"] * math.cos(k * math.pi / 8)), FM(v["y"] + v["r"] * math.sin(k * math.pi / 8)))
    b.Add(z)
b.BuildConnectivity()
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pro = sys.argv[3][:-10] + ".kicad_pro"; keep = open(pro, "rb").read() if os.path.exists(pro) else None
b.Save(sys.argv[3])
if keep is not None: open(pro, "wb").write(keep)
print("%s: %d tracks, %d vias, %d tap voids added, zones refilled%s" % (sys.argv[3], nt, nv, len(J.get("voids", [])), ", %d planner vias / stubs taken out" % nd if nd else ""))
