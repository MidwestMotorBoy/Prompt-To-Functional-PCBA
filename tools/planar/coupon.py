"""coupon.py <spec.json> <out folder> [--size=70x60]: a small KiCad test board for one wind.py part, checked: the footprint, a pour straight out from every
terminal on both outer layers, stack-up, project, rules (edge 0.25 mm, the spec's insulation, inner joints), then KiCad's rule check, drawn.sh and look.py.
Exit 1 if any of them fails. Needs Docker with kicad/kicad:10.0. Order it to measure a winding alone, or copy its settings and rules into the real board."""
import json, os, shutil, subprocess, sys
KI = '''import pcbnew as p, json
J = json.load(open("coupon.json")); mm = p.FromMM; V = lambda x, y: p.VECTOR2I(mm(x), mm(y)); W, H = J["size"]; cx, cy = J["at"]; b = p.CreateEmptyBoard(); b.SetCopperLayerCount(J["n"]); nets = {}
r = p.PCB_SHAPE(b); r.SetShape(p.SHAPE_T_RECT); r.SetStart(V(0, 0)); r.SetEnd(V(W, H)); r.SetLayer(p.Edge_Cuts); r.SetWidth(mm(.05)); b.Add(r)
f = p.FootprintLoad("lib.pretty", J["name"]); f.SetReference("T1"); f.SetPosition(V(cx, cy)); b.Add(f); f.SetFPID(p.LIB_ID("lib", J["name"]))
for k, d in J["pads"].items(): nets[k] = x = p.NETINFO_ITEM(b, d["net"]); b.Add(x)
for d in f.Pads():
    if d.GetNumber() in nets: d.SetNet(nets[d.GetNumber()])
for k, d in J["pads"].items():
    x0, y0, x1, y1 = d["rect"]; far = (H - .6 - cy) if y1 > 0 else (.6 - cy)
    for l in (p.F_Cu, p.B_Cu):
        z = p.ZONE(b); z.SetLayer(l); z.SetNet(nets[k]); o = z.Outline(); o.NewOutline(); [o.Append(mm(cx + x), mm(cy + y)) for x, y in ((x0, y0 if y1 > 0 else y1), (x1, y0 if y1 > 0 else y1), (x1, far), (x0, far))]
        z.SetLocalClearance(mm(.2)); z.SetMinThickness(mm(.25)); z.SetPadConnection(p.ZONE_CONNECTION_FULL); b.Add(z)
    t = p.PCB_TEXT(b); t.SetText(k); t.SetPosition(V(cx + (x0 + x1) / 2, cy + far - (2 if y1 > 0 else -2))); t.SetTextSize(V(1, 1)); t.SetTextThickness(mm(.15)); t.SetLayer(p.F_SilkS); b.Add(t)
p.ZONE_FILLER(b).Fill(b.Zones()); p.SaveBoard(J["name"] + ".kicad_pcb", b)
'''


def main(spec, out, size):
    here = os.path.dirname(os.path.abspath(__file__)); from wind import Wind, DRU
    w = Wind(spec); bad, _ = w.check()
    if bad: raise SystemExit("WINDING CHECK: " + "\n".join(bad[:9]))
    n = w.spec.get("name", "T_X"); os.makedirs(out + "/lib.pretty", exist_ok=True); path = lambda x: os.path.join(out, x); b = w.outline(); W, H = max(size[0], b[2] - b[0] + 4), max(size[1], b[3] - b[1] + 8)
    open(path("lib.pretty/%s.kicad_mod" % n), "w").write(w.footprint(n)); own = {k: w.nodes[v["node"]]["w"] for k, v in w.pads.items()}; json.dump(w.spec, open(path("spec.json"), "w"), indent=1)
    json.dump(dict(name=n, n=len(w.cu), size=(W, H), at=(W / 2, H / 2 - (b[1] + b[3]) / 2), pads={k: dict(rect=v["rect"], net="%s_%s" % (own[k], k)) for k, v in w.pads.items()}), open(path("coupon.json"), "w")); open(path("make.py"), "w").write(KI); json.dump(w.job("T1"), open(path("job.json"), "w"), indent=1)
    rules = "".join('\n(rule "%s to %s" (constraint clearance (min %gmm)) (condition "A.NetName == \'%s_*\' && B.NetName == \'%s_*\'"))' % (*sorted(k), i["copper_mm"], *sorted(k)) for k, i in w.iso.items() if "copper_mm" in i); open(path(n + ".rules"), "w").write(DRU + rules + "\n")
    json.dump({"board": {"design_settings": {"rules": dict(min_copper_edge_clearance=.25, min_clearance=.2, min_hole_clearance=.2, min_hole_to_hole=.2, min_through_hole_diameter=.3, min_via_diameter=.5, min_track_width=.2)}}, "meta": {"filename": n + ".kicad_pro", "version": 3},
        "net_settings": {"classes": [dict(name="Default", clearance=.2, track_width=.3, via_diameter=.6, via_drill=.3)], "meta": {"version": 4}}}, open(path(n + ".pro"), "w"), indent=1)
    open(path("fp-lib-table"), "w").write('(fp_lib_table (version 7) (lib (name "lib")(type "KiCad")(uri "${KIPRJMOD}/lib.pretty")(options "")(descr "")))\n'); shutil.copy(here + "/copper_items.py", out)
    def stack(_):
        f = path(n + ".kicad_pcb"); t = open(f).read(); s = '\t\t(stackup\n\t\t\t(layer "F.Mask" (type "Top Solder Mask") (thickness 0.01))\n'
        for i, l in enumerate(w.LAYERS):
            s += '\t\t\t(layer "%s" (type "copper") (thickness %g))\n' % (l, w.cu[i])
            if i < len(w.cu) - 1: s += '\t\t\t(layer "dielectric %d" (type "%s") (thickness %g) (material "FR4") (epsilon_r 4.4) (loss_tangent 0.02))\n' % (i + 1, ("prepreg", "core")[i % 2], w.spec["dielectric"][i])
        s += '\t\t\t(layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01))\n\t\t\t(copper_finish "None")\n\t\t\t(dielectric_constraints no)\n\t\t)\n'
        if "(stackup" not in t: open(f, "w").write(t.replace("\t(setup\n", "\t(setup\n" + s, 1))
    ki = lambda c: subprocess.run(["docker", "run", "--rm", "-u", "0", "-v", os.path.abspath(out) + ":/w", "-w", "/w", os.environ.get("KICAD_IMAGE", "kicad/kicad:10.0"), "sh", "-c", "(%s) 2>&1 | grep -vi swig; chmod -R a+rwX /w" % c], check=True)
    subprocess.run(["chmod", "-R", "a+rwX", out], check=True); ki("python3 make.py"); stack(0); shutil.copy(path(n + ".pro"), path(n + ".kicad_pro")); shutil.copy(path(n + ".rules"), path(n + ".kicad_dru"))
    ki("kicad-cli pcb drc --severity-all --format json -o drc.json %s.kicad_pcb >/dev/null; python3 copper_items.py %s.kicad_pcb items.json" % (n, n)); d = json.load(open(path("drc.json"))); err = d["violations"] + d["unconnected_items"]
    for x in err[:12]: print("DRC:", x["severity"], x["description"], [i["description"] for i in x["items"]])
    print("KiCad rule check: %d findings" % len(err)); subprocess.run([sys.executable, here + "/look.py", path("items.json"), path("look.png")], check=True)
    r = subprocess.run([here + "/drawn.sh", path(n + ".kicad_pcb"), path("job.json"), "--temp=%g" % w.temp, "--json=" + path("drawn.json")]).returncode; [os.remove(path(x)) for x in ("make.py", "coupon.json", "copper_items.py", n + ".pro", n + ".rules")]
    print("coupon:", "FAIL" if r or any(x["severity"] == "error" for x in err) else "pass", "- now open", path("look.png")); return bool(r or any(x["severity"] == "error" for x in err))


if __name__ == "__main__":
    A = [a for a in sys.argv[1:] if a[:2] != "--"]; K = dict(a[2:].split("=") for a in sys.argv[1:] if a[:2] == "--")
    if len(A) < 2: raise SystemExit(__doc__)
    sys.exit(main(A[0], A[1], tuple(float(x) for x in K.get("size", "70x60").split("x"))))
