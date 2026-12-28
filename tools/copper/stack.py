"""stack.py - the board's copper stack and rule values, read from the board files (no pcbnew needed).

  layers(pcb_text)        -> [(name, kicad type)] copper layers in stack order (F.Cu, In1.Cu, ..., B.Cu)
  stackup(pcb_text)       -> {layer: dict(t=thickness mm, ztop=top of the copper from the top of F.Cu, z=centre)},
                             plus '_total' (copper top of F.Cu to copper bottom of B.Cu, mm)
  dielectric_stack(pcb_text) -> (items, source): the whole stack top to bottom for impedance: mask, copper and
                             dielectric items with thickness (mm) and er, from the board's (setup (stackup ...)) block;
                             without one (or with copper layers missing from it), the default stack for the layer
                             count (DEFAULT_STACKS: JLC04161H-7628 for 4 layers, UNVERIFIED numbers). source says which.
  planes(layers, types)   -> names of the plane layers: $PLANE_LAYERS (comma list) when set, else the inner layers
                             KiCad marks "power" in the board's layer table, else none
  rules(pro, dru)         -> rule values the router and checks use (mm): clr, hc_clr, edge, via_d, via_drill,
                             hole_to_hole, zclr. From the .kicad_pro (board minimums, the Default net class) and the
                             .kicad_dru (edge_clearance, the clearance rule that names HighCurrent); $ROUTE_RULES
                             ("clr=0.15,hc_clr=0.25,edge=0.25,via_d=0.45,via_drill=0.3,zclr=0.2") overrides each.

A board pack sets its stack in its template board (Board Setup > Physical Stackup and the layer table: mark plane
layers "power"), its rules in board.kicad_pro and board.kicad_dru. Nothing here knows a board."""
import json, os, re

DEFAULT_RULES = dict(clr=0.15, hc_clr=0.25, edge=0.25, via_d=0.45, via_drill=0.3, hole_to_hole=0.2, zclr=0.2)


def _block(txt, head):
    k = txt.find(head)
    if k < 0: return ""
    d = 0
    for i in range(k, len(txt)):
        c = txt[i]
        if c == "(": d += 1
        elif c == ")":
            d -= 1
            if d == 0: return txt[k:i + 1]
    return txt[k:]


def layers(txt):
    """copper layers in stack order with their KiCad type (signal, power, mixed, jumper)"""
    b = _block(txt, "(layers")
    out = re.findall(r'\(\s*\d+\s+"([^"]+\.Cu)"\s+(\w+)', b)
    def key(nt):
        n = nt[0]
        if n == "F.Cu": return -1
        if n == "B.Cu": return 10 ** 6
        m = re.match(r"In(\d+)\.Cu", n)
        return int(m.group(1)) if m else 10 ** 5
    return sorted(out, key=key)


def stackup(txt):
    """copper thickness and height of each copper layer (mm, 0 = top of F.Cu, positive down). Layers missing from the
    (stackup) block get 0.035 mm copper and 0.2 mm dielectric between them."""
    b = _block(txt, "(stackup")
    names = [n for n, _ in layers(txt)]
    st = {}; z = None
    for m in re.finditer(r'\(layer "([^"]+)"\s*\(type "([^"]+)"\)(.*?)\n\s*\)', b, re.S):
        nm, ty, body = m.group(1), m.group(2), m.group(3)
        th = re.search(r"\(thickness ([0-9.]+)", body); t = float(th.group(1)) if th else 0.0
        if ty == "copper":
            if z is None: z = 0.0
            st[nm] = dict(t=t, ztop=round(z, 6), z=round(z + t / 2, 6)); z += t
        elif z is not None and (ty in ("core", "prepreg") or nm.startswith("dielectric")):
            z += t
    if not st or set(names) - set(st):      # no stack-up block: a plain guess, said so in the result
        st = {}; z = 0.0
        for i, n in enumerate(names):
            t = 0.035; st[n] = dict(t=t, ztop=round(z, 6), z=round(z + t / 2, 6), guessed=True); z += t + (1.6 - 0.035 * len(names)) / max(1, len(names) - 1)
    last = names[-1] if names else "B.Cu"
    st["_total"] = round(st[last]["ztop"] + st[last]["t"], 6) if last in st else 1.6
    return st


def planes(names, types=None):
    """plane layer names: $PLANE_LAYERS, else inner layers typed 'power' in the board's layer table"""
    env = os.environ.get("PLANE_LAYERS")
    if env is not None:
        want = [x.strip() for x in env.split(",") if x.strip()]
        want = [w if w.endswith(".Cu") else w + ".Cu" for w in want]
        return [n for n in names if n in want]
    if types:
        return [n for n, t in zip(names, types) if t == "power" and n not in ("F.Cu", "B.Cu")]
    return []


def _num(s):
    m = re.match(r"\s*([0-9.]+)\s*(mm|mil)?", s)
    if not m: return None
    v = float(m.group(1)); return v * 0.0254 if m.group(2) == "mil" else v


def rules(pro=None, dru=None):
    r = dict(DEFAULT_RULES); src = {}
    if pro and os.path.exists(pro):
        P = json.load(open(pro)); ds = P.get("board", {}).get("design_settings", {}); ru = ds.get("rules", {})
        cls = {c.get("name"): c for c in P.get("net_settings", {}).get("classes", [])}
        dflt = cls.get("Default", {})
        if "min_clearance" in ru or "clearance" in dflt:
            r["clr"] = max(ru.get("min_clearance", 0), dflt.get("clearance", 0)); src["clr"] = "pro"
        if "via_diameter" in dflt: r["via_d"] = max(dflt["via_diameter"], ru.get("min_via_diameter", 0)); src["via_d"] = "pro"
        if "via_drill" in dflt: r["via_drill"] = max(dflt["via_drill"], ru.get("min_through_hole_diameter", 0)); src["via_drill"] = "pro"
        if "min_copper_edge_clearance" in ru: r["edge"] = ru["min_copper_edge_clearance"]; src["edge"] = "pro"
        if "min_hole_to_hole" in ru: r["hole_to_hole"] = ru["min_hole_to_hole"]; src["hole_to_hole"] = "pro"
    if dru and os.path.exists(dru):
        txt = open(dru).read()
        txt = "\n".join(l for l in txt.splitlines() if not l.strip().startswith("#"))
        for m in re.finditer(r"\(rule\s", txt):
            body = _block(txt[m.start():], "(rule"); cond = re.search(r'\(condition\s+"(.*?)"\)', body, re.S); cond = cond.group(1) if cond else ""
            for c in re.finditer(r"\(constraint\s+(\w+)\s+\(min\s+([0-9.]+\s*(?:mm|mil)?)\)", body):
                kind, v = c.group(1), _num(c.group(2))
                if v is None: continue
                # an edge rule that picks nets (a high-voltage class) is that net's own: tools/copper/clearance.py holds it
                if kind == "edge_clearance" and not re.search(r"\b(?:hasNetclass|hasExactNetclass|NetClass|Net_Class|NetName|Net)\b", cond):
                    r["edge"] = max(r["edge"], v); src["edge"] = "dru"
                if kind == "clearance" and "HighCurrent" in cond: r["hc_clr"] = max(v, r["clr"]); src["hc_clr"] = "dru"
    if "hc_clr" not in src: r["hc_clr"] = r["clr"]     # no wider rule for high-current copper: the board clearance
    env = os.environ.get("ROUTE_RULES", "")
    for it in filter(None, (x.strip() for x in env.split(","))):
        k, _, v = it.partition("=")
        if k in r: r[k] = float(v); src[k] = "ROUTE_RULES"
    r["_src"] = src
    return r


def board_stack(pcb_path):
    """everything above for one board file, with its .kicad_pro / .kicad_dru beside it"""
    txt = open(pcb_path, encoding="utf-8").read(); base = pcb_path[:-len(".kicad_pcb")] if pcb_path.endswith(".kicad_pcb") else pcb_path
    lt = layers(txt); names = [n for n, _ in lt]; types = [t for _, t in lt]
    return dict(layers=names, layer_types=types, planes=planes(names, types), stackup=stackup(txt),
                rules=rules(base + ".kicad_pro", base + ".kicad_dru"))


# Default stacks for impedance when a board has no stack-up block. JLC04161H-7628 numbers are from JLCPCB's table as
# the PD Tap design used them; UNVERIFIED (jlcpcb.com not reachable when this was written). The 2-layer one is a plain
# 1.6 mm FR-4 guess. Mask: ~15 um, er 3.8 (assumed). Dielectric er without a value in the board: 4.5 (KiCad's FR4).
MASK_T, MASK_ER, DIEL_ER = 0.015, 3.8, 4.5
DEFAULT_STACKS = {
    4: ("JLC04161H-7628 (default, UNVERIFIED)", [
        ("mask", "F.Mask", MASK_T, MASK_ER), ("copper", "F.Cu", 0.035, None), ("prepreg", "dielectric 1", 0.2104, 4.4),
        ("copper", "In1.Cu", 0.0152, None), ("core", "dielectric 2", 1.065, 4.6), ("copper", "In2.Cu", 0.0152, None),
        ("prepreg", "dielectric 3", 0.2104, 4.4), ("copper", "B.Cu", 0.035, None), ("mask", "B.Mask", MASK_T, MASK_ER)]),
    2: ("2-layer 1.6 mm FR-4 (default guess)", [
        ("mask", "F.Mask", MASK_T, MASK_ER), ("copper", "F.Cu", 0.035, None), ("core", "dielectric 1", 1.51, 4.5),
        ("copper", "B.Cu", 0.035, None), ("mask", "B.Mask", MASK_T, MASK_ER)]),
}


def dielectric_stack(txt):
    """[(kind, name, thickness mm, er, er_from_board)] top to bottom; kind is mask, copper, core or prepreg (a
    dielectric with sub-layers gives one item per sub-layer; er_from_board False: er is the assumed default). Returns (items, source) with source 'board' or the default's name."""
    names = [n for n, _ in layers(txt)]
    b = _block(txt, "(stackup")
    items = []
    k = 0
    while b:
        m = re.search(r'\(layer "([^"]+)"', b[k:])
        if not m: break
        body = _block(b[k + m.start():], "(layer"); k += m.start() + len(body)
        nm = m.group(1); ty = re.search(r'\(type "([^"]+)"\)', body); ty = ty.group(1) if ty else ""
        if ty == "copper":
            th = re.search(r"\(thickness ([0-9.eE+-]+)", body); items.append(("copper", nm, float(th.group(1)) if th else 0.035, None, False))
        elif nm.endswith(".Mask"):
            th = re.search(r"\(thickness ([0-9.eE+-]+)", body); er = re.search(r"\(epsilon_r ([0-9.eE+-]+)", body)
            items.append(("mask", nm, float(th.group(1)) if th else MASK_T, float(er.group(1)) if er else MASK_ER, bool(er)))
        elif ty in ("core", "prepreg") or nm.startswith("dielectric"):
            parts = re.split(r"(?=\(thickness )", body)[1:]          # one part per sub-layer
            for q in parts:
                th = re.search(r"\(thickness ([0-9.eE+-]+)", q); er = re.search(r"\(epsilon_r ([0-9.eE+-]+)", q)
                items.append((ty or "core", nm, float(th.group(1)) if th else 0.0, float(er.group(1)) if er else DIEL_ER, bool(er)))
    cu = [x[1] for x in items if x[0] == "copper"]
    if items and names and cu == names:
        return items, "board"
    n = len(names) or 2
    if n in DEFAULT_STACKS:
        return [x + (False,) for x in DEFAULT_STACKS[n][1]], DEFAULT_STACKS[n][0]
    # other layer counts: equal dielectrics of er 4.5 between 35 um copper layers, 1.6 mm in all (a plain guess)
    d = (1.6 - 0.035 * n) / max(1, n - 1); out = [("mask", "F.Mask", MASK_T, MASK_ER, False)]
    for i, nm in enumerate(names):
        out.append(("copper", nm, 0.035, None, False))
        if i < n - 1: out.append(("core", "dielectric %d" % (i + 1), d, DIEL_ER, False))
    out.append(("mask", "B.Mask", MASK_T, MASK_ER, False))
    return out, "%d-layer equal-dielectric guess" % n


if __name__ == "__main__":
    import sys
    print(json.dumps(board_stack(sys.argv[1]), indent=1))
