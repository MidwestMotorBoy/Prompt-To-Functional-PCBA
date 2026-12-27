"""zcalc.py <board.kicad_pcb> [--diff 90] [--se 50] [--layers F.Cu,B.Cu] [--gap 0.15] [--refs In1.Cu,In2.Cu]
          [--etch 0] [--no-mask] [--check W[/S]] [--write-pro [--class USB] [--nets USB_DP,USB_DM]]

Track width (and gap) for an impedance target on each signal layer of the board, from the 2-D field solver
(xsec.py) over the board's own stack-up block (or the default stack when it has none: the output says which).

  --diff Z     differential target (ohm): for each layer the width at the gap (--gap, default the smallest gap the
               rules allow), then a few wider gaps beside it
  --se Z       single-ended target (ohm)
  --layers     layers to solve (default: every copper layer that is not a reference plane)
  --check W/S  only solve the given width (and gap) on each layer and print Z (no synthesis)
  --write-pro  write the result for the FIRST layer of --layers into the .kicad_pro next to the board: net class
               --class (default USB) gets diff_pair_width, diff_pair_gap (with --diff) and track_width (the pair width
               with --diff, else the --se width). A class that does not exist is made from Default; --nets adds
               netclass patterns for it. KiCad's DRC and the kit's router read these.

Manufacturable minimum: width >= the board's min_track_width (.kicad_pro, else 0.15 mm), gap >= the larger of
min_clearance and the class's clearance. When the width for the target at the smallest gap is under the minimum, the
gap is widened until the width is legal."""
import json, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lines as _lines

MIN_TRACK, MIN_SPACE = 0.15, 0.15


def board_mins(pro, cls_name):
    mt, ms = MIN_TRACK, MIN_SPACE; src = "kit default"
    if pro and os.path.exists(pro):
        P = json.load(open(pro)); ru = P.get("board", {}).get("design_settings", {}).get("rules", {})
        cls = {c.get("name"): c for c in P.get("net_settings", {}).get("classes", [])}
        mt = ru.get("min_track_width", mt); ms = max(ru.get("min_clearance", ms), (cls.get(cls_name) or cls.get("Default") or {}).get("clearance", 0))
        src = os.path.basename(pro)
    return round(mt, 4), round(ms, 4), src


def synth_diff(m, layer, z, gap, mt, ms):
    """(w, s, result) at gap `gap` (or the smallest legal gap), widening the gap while w < the minimum track"""
    s = max(gap if gap is not None else ms, ms)
    for _ in range(40):
        w = m.width_for(layer, zdiff=z, gap=s)
        if w is not None and w >= mt - 1e-9: return w, round(s, 4), m.z_pair(layer, w, s)
        if w is None and gap is not None: return None, s, None
        s = round(s + 0.01, 4)
    return None, s, None


def write_pro(pro, cls_name, w, s, se_w, nets):
    txt = open(pro).read(); P = json.loads(txt)
    ns = P.setdefault("net_settings", {}); classes = ns.setdefault("classes", [])
    c = next((x for x in classes if x.get("name") == cls_name), None)
    if c is None:
        base = next((x for x in classes if x.get("name") == "Default"), {})
        c = dict(base); c["name"] = cls_name; classes.append(c); print("ZPRO new net class %s (from Default)" % cls_name)
    old = {k: c.get(k) for k in ("track_width", "diff_pair_width", "diff_pair_gap")}
    if w is not None:
        c["diff_pair_width"] = w; c["diff_pair_gap"] = s; c["track_width"] = w
    elif se_w is not None:
        c["track_width"] = se_w
    if nets:
        pats = ns.setdefault("netclass_patterns", [])
        have = {(p.get("netclass"), p.get("pattern")) for p in pats}
        for n in nets:
            if (cls_name, n) not in have: pats.append({"netclass": cls_name, "pattern": n})
    out = json.dumps(P, indent=2) + ("\n" if txt.endswith("\n") else "")
    open(pro, "w").write(out)
    print("ZPRO %s class %s: %s -> %s" % (pro, cls_name, old, {k: c.get(k) for k in old}))


def main(argv):
    pos = []; opt = {}; it = iter(argv)
    flags = ("write-pro", "no-mask")
    for a in it:
        if a.startswith("--"):
            k, _, v = a[2:].partition("=")
            opt[k] = v if _ else ("1" if k in flags else next(it, ""))
        else: pos.append(a)
    if not pos or not (opt.get("diff") or opt.get("se") or opt.get("check")): print(__doc__); return 2
    pcb = pos[0]; pro = pcb[:-len(".kicad_pcb")] + ".kicad_pro" if pcb.endswith(".kicad_pcb") else None
    refs = [x for x in opt.get("refs", "").split(",") if x] or None
    m = _lines.Lines.from_board(pcb, refs=refs, etch=float(opt.get("etch", 0) or 0), mask="no-mask" not in opt)
    cls_name = opt.get("class", "USB")
    mt, ms, msrc = board_mins(pro, cls_name)
    layers = [x if x.endswith(".Cu") else x + ".Cu" for x in opt["layers"].split(",")] if opt.get("layers") else [l for l in m.cu if l not in m.refs]
    print("ZSTACK %s (%s); references: %s (%s); minimum track %.3g mm, space %.3g mm (%s)" % (
        "board stack-up block" if m.source == "board" else m.source, os.path.basename(pcb), ", ".join(m.refs), m.refs_from, mt, ms, msrc))
    assumed = sorted({"%s er %.3g" % (x[1], x[3]) for x in m.items if x[0] != "copper" and not x[4]})
    if assumed: print("ZSTACK assumed (not in the board): " + "; ".join(assumed))
    t0 = time.time(); first = None
    for L in layers:
        try: print("ZLAYER " + m.describe(L))
        except ValueError as e: print("ZLAYER %s: %s" % (L, e)); continue
        if L in m.refs: print("ZLAYER %s is a reference plane of the stack; its numbers assume the other planes only" % L)
        row = dict(layer=L)
        if opt.get("check"):
            w, _, s = opt["check"].partition("/"); w = float(w)
            r = m.z_single(L, w); print("ZCHECK %s w %.4g: Z0 %.2f ohm, eeff %.3f" % (L, w, r["Z0"], r["eeff"]))
            if s:
                s = float(s); r = m.z_pair(L, w, s)
                print("ZCHECK %s w %.4g s %.4g: Zdiff %.2f, Zodd %.2f, Zeven %.2f, Zcomm %.2f ohm, eeff odd %.3f even %.3f" % (
                    L, w, s, r["Zdiff"], r["Zodd"], r["Zeven"], r["Zcomm"], r["eeff_odd"], r["eeff_even"]))
            continue
        if opt.get("diff"):
            z = float(opt["diff"]); gap = float(opt["gap"]) if opt.get("gap") else None
            w, s, r = synth_diff(m, L, z, gap, mt, ms)
            if w is None: print("ZDIFF %s %g ohm: no legal width (gap %.3g mm)" % (L, z, s))
            else:
                z0 = m.z_single(L, w)["Z0"]
                print("ZDIFF %s %g ohm: width %.3f mm gap %.3f mm -> Zdiff %.2f (Zodd %.2f, Zeven %.2f, Zcomm %.2f, eeff odd %.3f); one track alone Z0 %.1f" % (
                    L, z, w, s, r["Zdiff"], r["Zodd"], r["Zeven"], r["Zcomm"], r["eeff_odd"], z0))
                alt = []
                for s2 in (s + 0.05, s + 0.1, 2 * s):
                    w2 = m.width_for(L, zdiff=z, gap=round(s2, 4))
                    if w2: alt.append("gap %.3f -> width %.3f" % (s2, w2))
                if alt: print("ZDIFF %s alternatives: %s" % (L, "; ".join(alt)))
                row.update(w=round(w, 3), s=s)
        if opt.get("se"):
            z = float(opt["se"]); w = m.width_for(L, z0=z)
            if w is None or w < mt - 1e-9: print("ZSE %s %g ohm: no legal width (%s)" % (L, z, "out of range" if w is None else "%.3f < %.3g" % (w, mt)))
            else:
                r = m.z_single(L, w); print("ZSE %s %g ohm: width %.3f mm -> Z0 %.2f, eeff %.3f" % (L, z, w, r["Z0"], r["eeff"])); row["se_w"] = round(w, 3)
        if first is None and ("w" in row or "se_w" in row): first = row
    print("ZTIME %.1f s" % (time.time() - t0))
    m.cache.save()
    if "write-pro" in opt:
        if not pro or not os.path.exists(pro): print("ZPRO no .kicad_pro next to the board"); return 2
        if first is None: print("ZPRO nothing to write"); return 1
        print("ZPRO values of layer %s" % first["layer"])
        write_pro(pro, cls_name, first.get("w"), first.get("s"), first.get("se_w"), [x for x in opt.get("nets", "").split(",") if x])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
