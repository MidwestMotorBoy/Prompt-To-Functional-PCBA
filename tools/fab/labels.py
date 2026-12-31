#!/usr/bin/env python3
"""labels.py <in.kicad_pcb> <labels.json> <out.kicad_pcb>
Silkscreen a person can work from: function names at connectors, pin names beside header pins, references beside their own part.
Run it last, on the cleaned board: it adds and moves text only, no copper. Generalised from the KVM board's silk.py.

labels.json (kept in designs/<board>/):
  {"text": [{"t": "24V IN 10A", "by": "J101", "side": "top|bottom|left|right", "size": 1.2},     beside a part (first free spot, given side first)
            {"t": "DANGER 171 V", "at": [150, 120], "size": 2}],                                  at a point (nearest free spot)
   "pins": {"J401": {"names": {"1": "3V3", "2": "SWDIO"}, "side": "left", "size": 0.8, "layer": "F|B"}},
   "refs": true}                                                                                    move every reference beside its part (default true)
"layer": "B" prints on the underside, mirrored: for header pins with no room on top. Every text keeps clear of pads, holes, part bodies
and other text. Prints NO ROOM for each text it could not place and exits 1: then give another side, a smaller size (0.8 mm is the least
that prints well) or room on the board. References with no free spot are hidden (they stay on the Fab layer) and listed.
Runs itself in kicad/kicad:10.0 when this python has no pcbnew."""
import sys, os, json

def in_docker():
    import subprocess, tempfile, shutil
    W = tempfile.mkdtemp(prefix="labels_")
    try:
        shutil.copy(sys.argv[1], f"{W}/i.kicad_pcb"); shutil.copy(sys.argv[2], f"{W}/l.json"); shutil.copy(__file__, f"{W}/labels.py")
        pro = sys.argv[1][:-3] + "pro"
        if os.path.exists(pro): shutil.copy(pro, f"{W}/i.kicad_pro")
        r = subprocess.run(["docker", "run", "--rm", "-u", "0", "-v", f"{W}:/w", "-w", "/w", os.environ.get("KICAD_PY_IMAGE", "kicad/kicad:10.0"), "sh", "-c",
                            "python3 labels.py i.kicad_pcb l.json o.kicad_pcb; e=$?; chmod -R a+rwX /w; exit $e"], capture_output=True, text=True)
        print("\n".join(l for l in r.stdout.split("\n") if "swig" not in l.lower()), end="")
        if not os.path.exists(f"{W}/o.kicad_pcb"): print("labels DID NOT RUN:", r.stderr[-600:]); return 2
        shutil.copy(f"{W}/o.kicad_pcb", sys.argv[3]); return r.returncode
    finally: shutil.rmtree(W, ignore_errors=True)

def main():
    import pcbnew
    MM, mm = pcbnew.FromMM, pcbnew.ToMM; F, B = pcbnew.F_SilkS, pcbnew.B_SilkS
    b = pcbnew.LoadBoard(sys.argv[1]); L = json.load(open(sys.argv[2])); eb = b.GetBoardEdgesBoundingBox()
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    def rect(r, g=0.0): return (mm(r.GetLeft()) - g, mm(r.GetTop()) - g, mm(r.GetRight()) + g, mm(r.GetBottom()) + g)
    def box(i, g=0.0): return rect(i.GetBoundingBox(), g)
    def hit(a, c): return a[0] < c[2] and c[0] < a[2] and a[1] < c[3] and c[1] < a[3]
    taken = {F: [], B: []}
    ours = {t["t"] for t in L.get("text", [])} | {n for p in L.get("pins", {}).values() for n in p["names"].values()}
    for d in list(b.GetDrawings()):                    # a second run replaces the first one's text
        if isinstance(d, pcbnew.PCB_TEXT) and d.GetLayer() in (F, B):
            if d.GetText() in ours: b.Delete(d)
            else: taken[d.GetLayer()].append(box(d, 0.05))
        elif d.GetLayer() in (F, B): taken[d.GetLayer()].append(box(d, 0.05))
    for f in fps.values():
        for p in f.Pads():
            for ly, cu in ((F, pcbnew.F_Cu), (B, pcbnew.B_Cu)):
                if p.IsOnLayer(cu) or p.GetDrillSize().x: taken[ly].append(box(p, 0.1))
        for g in f.GraphicalItems():
            if g.GetLayer() == F and not isinstance(g, pcbnew.PCB_TEXT):
                r = box(g, 0.05)
                if min(r[2] - r[0], r[3] - r[1]) < 1.5: taken[F].append(r)
                else: taken[F] += [(r[0], r[1], r[2], r[1] + 0.2), (r[0], r[3] - 0.2, r[2], r[3]), (r[0], r[1], r[0] + 0.2, r[3]), (r[2] - 0.2, r[1], r[2], r[3])]
        if f.GetCourtyard(pcbnew.F_CrtYd).OutlineCount() and not f.GetReference().startswith(("H", "TP")):   # hidden once the part is on
            r = rect(f.GetCourtyard(pcbnew.F_CrtYd).BBox(), -0.3)
            if (r[2] - r[0]) * (r[3] - r[1]) > 4: taken[F].append(r)
    for t in b.GetTracks():
        if t.GetClass() == "PCB_VIA" and t.GetDrillValue() > MM(0.35): taken[F].append(box(t, 0.05)); taken[B].append(box(t, 0.05))
    ins = rect(eb, -0.4)
    def free(r, ly): return r[0] > ins[0] and r[1] > ins[1] and r[2] < ins[2] and r[3] < ins[3] and not any(hit(r, q) for q in taken[ly])
    def text(s, ly, size, ang=0):
        t = pcbnew.PCB_TEXT(b); t.SetText(s); t.SetLayer(ly); t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); t.SetTextThickness(MM(size * 0.15))
        t.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER); t.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER)
        if ly == B: t.SetMirrored(True)
        t.SetTextAngleDegrees(ang); return t
    def put(t, x, y, ly):
        t.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
        if not free(box(t, 0.05), ly): return False
        b.Add(t); taken[ly].append(box(t, 0.1)); return True
    def body(f):
        bs = [box(p) for p in f.Pads()]
        if f.GetCourtyard(pcbnew.F_CrtYd).OutlineCount(): bs.append(rect(f.GetCourtyard(pcbnew.F_CrtYd).BBox(), -0.25))
        return min(q[0] for q in bs), min(q[1] for q in bs), max(q[2] for q in bs), max(q[3] for q in bs)
    bad = 0; dirs = {"top": (0, -1), "bottom": (0, 1), "left": (-1, 0), "right": (1, 0)}
    for ref, P in L.get("pins", {}).items():           # pin names first: they have the least choice
        ly = B if P.get("layer") == "B" else F; size = P.get("size", 0.8); d = dirs[P.get("side", "left")]
        for num, name in P["names"].items():
            pad = next((p for p in fps[ref].Pads() if p.GetNumber() == str(num)), None)
            if pad is None: print("NO PAD", ref, num); bad = 1; continue
            q = box(pad); cx, cy = (q[0] + q[2]) / 2, (q[1] + q[3]) / 2; done = False
            for ang in (P["angle"],) if "angle" in P else ((0, 90) if d[0] else (90, 0)):
                t = text(name, ly, size, ang); t.SetPosition(pcbnew.VECTOR2I(0, 0)); w = box(t); hw, hh = (w[2] - w[0]) / 2, (w[3] - w[1]) / 2
                for g in [0.2 + 0.1 * k for k in range(40)]:
                    x = cx if not d[0] else (q[0] - g - hw if d[0] < 0 else q[2] + g + hw); y = cy if not d[1] else (q[1] - g - hh if d[1] < 0 else q[3] + g + hh)
                    if put(t, x, y, ly): done = True; break
                if done: break
            if not done: print("NO ROOM pin", ref, num, name); bad = 1
    for T in sorted(L.get("text", []), key=lambda T: -T.get("size", 1.0)):
        ly = B if T.get("layer") == "B" else F; done = False
        for ang in (T["angle"],) if "angle" in T else (0, 90):
            t = text(T["t"], ly, T.get("size", 1.0), ang)
            if "at" in T:
                x, y = T["at"]; spots = [(x, y)] + [(x + dx * k * .5, y + dy * k * .5) for k in range(1, 13) for dx, dy in ((0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (-1, 1), (1, -1), (-1, -1))]
            else:
                q = body(fps[T["by"]]); t.SetPosition(pcbnew.VECTOR2I(0, 0)); w = box(t); hw, hh = (w[2] - w[0]) / 2, (w[3] - w[1]) / 2; cx, cy = (q[0] + q[2]) / 2, (q[1] + q[3]) / 2
                order = [T["side"]] if "side" in T else []; order += [s for s in dirs if s not in order]; spots = []
                for s in order:
                    for g in (0.3, 0.6, 1.0, 1.5, 2.2, 3.0):
                        for k in (0, 1, -1, 2, -2, 3, -3, 4, -4):
                            d = dirs[s]; spots.append((cx + k * .7, q[1] - g - hh if d[1] < 0 else q[3] + g + hh) if d[1] else (q[0] - g - hw if d[0] < 0 else q[2] + g + hw, cy + k * .7))
            if any(put(t, x, y, ly) for x, y in spots): done = True; break
        if not done: print("NO ROOM", T["t"], T.get("by") or T.get("at")); bad = 1
    moved = 0; hidden = []
    if L.get("refs", True):
        H = 0.8
        for f in fps.values(): f.Reference().SetVisible(False)
        for f in sorted(fps.values(), key=lambda f: -len(f.Pads())):
            r = f.Reference(); ref = f.GetReference()
            if ref.startswith("H") or not len(f.Pads()): continue
            r.SetLayer(F); r.SetVisible(True); r.SetTextSize(pcbnew.VECTOR2I(MM(H), MM(H))); r.SetTextThickness(MM(0.12)); r.SetKeepUpright(True)
            c = body(f); cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2; done = False
            for g in (0.05, 0.15, 0.3, 0.5, 0.8, 1.1):
                for ang in (0, 90):
                    r.SetTextAngleDegrees(ang); w = len(ref) * H * 0.86; a, d = (w / 2, H / 2) if not ang else (H / 2, w / 2); sl = [k * 0.25 for k in (0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5)]
                    for x, y in [(cx + s, c[1] - g - d) for s in sl] + [(cx + s, c[3] + g + d) for s in sl] + [(c[0] - g - a, cy + s) for s in sl] + [(c[2] + g + a, cy + s) for s in sl]:
                        r.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
                        if free(box(r, -0.03), F): done = True; break
                    if done: break
                if done: break
            if done: taken[F].append(box(r, 0.05)); moved += 1
            else: r.SetVisible(False); hidden.append(ref)
    b.Save(sys.argv[3]); print(f"labels: {'some did not fit' if bad else 'all placed'}; references placed {moved}, hidden {len(hidden)}: {' '.join(hidden)}")
    return bad

if __name__ == "__main__":
    if len(sys.argv) < 4: sys.exit(__doc__)
    try: import pcbnew
    except ImportError: sys.exit(in_docker())
    sys.exit(main())
