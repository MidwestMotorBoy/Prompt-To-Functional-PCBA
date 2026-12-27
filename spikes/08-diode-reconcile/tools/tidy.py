"""Simulate a careful human tidy-up of a KiCad sheet by text edit: drag symbols (KiCad 'G' drag) and move labels.

usage: tidy.py IN.kicad_sch OUT.kicad_sch MOVE [MOVE ...]
  MOVE = REF=dx,dy             move part REF by (dx, dy) mm with its fields and whatever sits on its pins. A wire
                               island that only this part touches (a stub to a power symbol or label) moves with
                               it rigidly; a wire shared with other parts stretches (KiCad drag). Connectivity is
                               unchanged.
  MOVE = label:TEXT#n=dx,dy    move the n-th (0-based, file order) local/global label named TEXT, with the wire end
                               it sits on
Edits coordinates in the text only; everything else in the file is kept byte for byte.
"""
import re, sys, os, uuid
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sx import parse, find, first, get, val

def r2(v): return round(float(v), 2)

def top_spans(text):
    """(start, end, head) of each top-level child of (kicad_sch ...)."""
    out, depth, i, start, inq = [], 0, 0, None, False
    while i < len(text):
        c = text[i]
        if inq:
            if c == "\\": i += 1
            elif c == '"': inq = False
        elif c == '"': inq = True
        elif c == "(":
            depth += 1
            if depth == 2: start = i
        elif c == ")":
            if depth == 2:
                m = re.match(r"\((\w+)", text[start:start + 40]); out.append((start, i + 1, m.group(1)))
            depth -= 1
        i += 1
    return out

def lib_pins(t):
    libs = {}
    for s in find(first(t, "lib_symbols"), "symbol"):
        pins = []
        for u in [s] + find(s, "symbol"):
            for p in find(u, "pin"):
                at = first(p, "at"); pins.append((float(at[1]), float(at[2])))
        libs[val(s[1])] = pins
    return libs

def screen(at, mirror, px, py):
    x, y, a = float(at[1]), float(at[2]), int(float(at[3])) % 360 if len(at) > 3 else 0
    if mirror == "y": px = -px
    if mirror == "x": py = -py
    if a == 0: xr, yr = px, py
    elif a == 90: xr, yr = -py, px
    elif a == 180: xr, yr = -px, -py
    else: xr, yr = py, -px
    return r2(x + xr), r2(y - yr)

def shift_at(chunk, dx, dy, only_first=False):
    """Shift every (at x y ...) and (xy x y) in a chunk."""
    def f(m):
        return f"({m.group(1)} {r2(float(m.group(2)) + dx)} {r2(float(m.group(3)) + dy)}"
    return re.sub(r"\((at|xy) (-?[\d.]+) (-?[\d.]+)", f, chunk, count=1 if only_first else 0)

def main(src, dst, moves):
    text = open(src).read()
    t = parse(text)
    libs = lib_pins(t)
    spans = top_spans(text)
    nodes = {}
    for (s, e, head) in spans:
        nodes[(s, e)] = parse(text[s:e])
    edits = {}            # (s,e) -> new text
    pin_moves = {}        # point -> (dx,dy)
    label_count = {}
    for mv in moves:
        key, d = mv.rsplit("=", 1); dx, dy = (float(v) for v in d.split(","))
        if key.startswith("label:"):
            name, n = key[6:].rsplit("#", 1); n = int(n); k = 0
            for (s, e, head) in spans:
                if head in ("label", "global_label") and val(nodes[(s, e)][1]) == name:
                    if k == n:
                        at = first(nodes[(s, e)], "at"); p0 = (r2(at[1]), r2(at[2]))
                        # a label moved off a pin is joined back to it with a new wire, as a human would draw it
                        p1 = (r2(p0[0] + dx), r2(p0[1] + dy))
                        new_wire = (f' (wire (pts (xy {p0[0]} {p0[1]}) (xy {p1[0]} {p1[1]})) (stroke (width 0) (type default))'
                                    f' (uuid "{uuid.uuid5(uuid.NAMESPACE_URL, "tidy" + mv)}"))')
                        edits[(s, e)] = shift_at(text[s:e], dx, dy) + new_wire
                    k += 1
            continue
        found = False
        for (s, e, head) in spans:
            if head != "symbol": continue
            nd = nodes[(s, e)]
            refs = [val(p[2]) for p in find(nd, "property") if val(p[1]) == "Reference"]
            if key not in refs: continue
            found = True
            at = first(nd, "at"); mir = get(nd, "mirror", "")
            for px, py in libs[get(nd, "lib_id")]:
                pin_moves[screen(at, mir, px, py)] = (dx, dy)
            edits[(s, e)] = shift_at(text[s:e], dx, dy)
        if not found: sys.exit(f"no symbol {key}")
    # Islands owned by one moved part (wire stubs ending in a power symbol or label, touching no other part's pin)
    # move rigidly with it, as when a person selects the part with its stubs. Otherwise wire ends on a moved pin
    # stretch (KiCad drag).
    all_pins = {}
    for (s, e, head) in spans:
        if head != "symbol": continue
        nd = nodes[(s, e)]
        if any(val(p[2]).startswith("#") for p in find(nd, "property") if val(p[1]) == "Reference"): continue
        at = first(nd, "at"); mir = get(nd, "mirror", "")
        for px, py in libs[get(nd, "lib_id")]:
            all_pins.setdefault(screen(at, mir, px, py), set()).add((s, e))
    wires = []
    for (s, e, head) in spans:
        if head == "wire":
            pts = [(r2(x[1]), r2(x[2])) for x in find(first(nodes[(s, e)], "pts"), "xy")]
            wires.append(((s, e), pts[0], pts[1]))
    rigid = {}            # point -> (dx,dy) for every point of an owned island
    rigid_wires = {}
    for p0, d in list(pin_moves.items()):
        owners = all_pins.get(p0, set())
        island_pts, island_w, stack = {p0}, set(), [p0]
        while stack:
            q = stack.pop()
            for (span, a, b) in wires:
                if q in (a, b) and span not in island_w:
                    island_w.add(span)
                    for r in (a, b):
                        if r not in island_pts: island_pts.add(r); stack.append(r)
        def on_other_wire(q):
            for (span, a, b) in wires:
                if span in island_w: continue
                if min(a[0], b[0]) - 1e-6 <= q[0] <= max(a[0], b[0]) + 1e-6 and min(a[1], b[1]) - 1e-6 <= q[1] <= max(a[1], b[1]) + 1e-6 \
                        and abs((b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])) < 1e-6:
                    return True
            return False
        foreign = any(on_other_wire(q) for q in island_pts) or any(all_pins.get(q, set()) - owners for q in island_pts) or any(
            q in pin_moves and q != p0 and not (all_pins.get(q, set()) & owners) for q in island_pts)
        if island_w and not foreign:
            for q in island_pts: rigid[q] = d
            for w in island_w: rigid_wires[w] = d
    for (s, e, head) in spans:
        if (s, e) in edits: continue
        nd = nodes[(s, e)]
        if head == "wire":
            if (s, e) in rigid_wires:
                dx, dy = rigid_wires[(s, e)]; edits[(s, e)] = shift_at(text[s:e], dx, dy); continue
            chunk = text[s:e]
            def f(m):
                p = (r2(m.group(1)), r2(m.group(2)))
                if p in pin_moves:
                    dx, dy = pin_moves[p]; return f"(xy {r2(p[0] + dx)} {r2(p[1] + dy)}"
                return m.group(0)
            new = re.sub(r"\(xy (-?[\d.]+) (-?[\d.]+)", f, chunk)
            if new != chunk: edits[(s, e)] = new
        elif head in ("label", "global_label", "no_connect", "junction") or (head == "symbol" and
                any(val(p[2]).startswith("#") for p in find(nd, "property") if val(p[1]) == "Reference")):
            at = first(nd, "at"); p = (r2(at[1]), r2(at[2]))
            d = pin_moves.get(p) or rigid.get(p)
            if d:
                edits[(s, e)] = shift_at(text[s:e], d[0], d[1])
    out, last = [], 0
    for (s, e) in sorted(edits):
        out.append(text[last:s]); out.append(edits[(s, e)]); last = e
    out.append(text[last:])
    open(dst, "w").write("".join(out))
    print(f"tidy: {len(moves)} moves, {len(edits)} items edited")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
