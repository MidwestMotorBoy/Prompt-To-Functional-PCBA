"""refcheck.py <in.kicad_pcb> <labels.json> <out.kicad_pcb>   (KiCad's python; after tools/fab/labels.py)
Two checks on the printed text that labels.py does not make:
  - a reference is hidden when another part's pads are nearer to its text than its own (it would name the wrong part), and so is a test pad's: its function text names it;
  - a function text of labels.json that was moved more than 0.6 mm from the spot asked for ("at"), or that stands nearer to another
    test pad than to its own ("by": "TPn"), is an error (exit 1).
"of" in a labels.json text names the part it belongs to: the text must stand nearer to it than to any other part, and that part's own
reference is hidden, since the function names it. KiCad's save writes a default .kicad_pro: copy the project and .kicad_dru back afterwards."""
import sys, json, math, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); L = json.load(open(sys.argv[2])); mm = pcbnew.ToMM; bad = 0
def bx(i): r = i.GetBoundingBox(); return mm(r.GetLeft()), mm(r.GetTop()), mm(r.GetRight()), mm(r.GetBottom())
def gap(a, c): return math.hypot(max(a[0] - c[2], c[0] - a[2], 0), max(a[1] - c[3], c[1] - a[3], 0))
P = {f.GetReference(): [bx(p) for p in f.Pads()] for f in b.GetFootprints() if len(f.Pads())}
for r in P:                                                          # a test pad counts with its printed ring
    if r.startswith("TP"): P[r] = [(a - .26, c - .26, d + .26, e + .26) for a, c, d, e in P[r]]
near = lambda box, refs: min((min(gap(box, q) for q in P[r]), r) for r in refs)
hid = []; OF = {T["of"] for T in L["text"] if "of" in T}
for f in b.GetFootprints():
    r = f.Reference(); me = f.GetReference()
    if me not in P or not r.IsVisible() or r.GetLayer() != pcbnew.F_SilkS: continue
    t = bx(r); d, o = near(t, [q for q in P if q != me and not q.startswith("H")])
    if d <= near(t, [me])[0] or me.startswith("TP") or me in OF: r.SetVisible(False); hid.append(me)
txt = [(d.GetText(), d) for d in b.GetDrawings() if isinstance(d, pcbnew.PCB_TEXT)]
tps = [r for r in P if r.startswith("TP")]
for T in L["text"]:
    ly = pcbnew.B_SilkS if T.get("layer") == "B" else pcbnew.F_SilkS
    c = [d for s, d in txt if s == T["t"] and d.GetLayer() == ly]
    if "at" in T: ok = any(math.hypot(mm(d.GetPosition().x) - T["at"][0], mm(d.GetPosition().y) - T["at"][1]) <= 0.6 for d in c)
    elif T["by"] in tps: ok = any(near(bx(d), tps)[1] == T["by"] for d in c)
    else: ok = bool(c)
    if "of" in T: ok = ok and any(near(bx(d), [q for q in P if not q.startswith("H")])[1] == T["of"] for d in c)
    if not ok: bad = 1; print("MOVED OR MISSING:", T["t"], T.get("at") or T["by"])
vis = sorted(f.GetReference() for f in b.GetFootprints() if f.Reference().IsVisible())
b.Save(sys.argv[3]); print("refcheck:", len(hid), "references hidden (nearer to another part):", *hid); print("references on the board:", len(vis), *vis); sys.exit(bad)
