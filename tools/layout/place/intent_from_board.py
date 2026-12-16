"""intent_from_board.py <base dump.json> <placement.json> <header intent.txt> <out intent.txt>
Writes the intent an agent could have written for a finished placement: the header file's block / twin / path / turn
lines, then for every core part (not a two-pad C/R the passive placer handles) one 'side' and one 'near' line to the
part it sits against (a fixed part or a core part; the one sharing a net with it is preferred, nearest courtyard
first). No coordinates. Used to test intent.py: does it rebuild a known good placement from relations alone?"""
import sys, os, json, re, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plib
from plib import box_gap

def main():
    base, pl, head, out = sys.argv[1:5]
    B = plib.Board(base, constraints=os.environ.get("BOARD_CONSTRAINTS"), netlist=os.environ.get("BOARD_NETLIST"))
    B.set(json.load(open(pl)))
    R = B.rules; con = B.con
    plane = set(R.get("plane_nets", [n for n in os.environ.get("LAYOUT_SOFTNETS", "GND").split(",") if n]))
    hot = {c for h in con.get("hot_loops", {}).values() for c in h["caps"]}
    draw = set()
    for d in con.get("draw", {}).values():
        for v in d.values():
            if isinstance(v, list): draw |= set(v)
            elif isinstance(v, str) and re.match(r"[A-Z]+\d", v): draw.add(v)
    power = set(R.get("power_parts", []))
    movable = [r for r in B.fp if not B.fixed(r)]
    small = {r for r in movable if re.match(r"[CR]\d", r) and len(B.fp[r]["pads"]) == 2 and r not in hot and r not in draw and r not in power}
    core = [r for r in movable if r not in small]
    tw = R.get("twin", {})
    def is_p2(r):
        m = re.match(r"([A-Z]+)(\d)(\d*)$", r); return bool(m and tw and m.group(2) == str(tw.get("to")))
    nets = {r: {p["net"] for p in B.pads(r) if p["net"] and p["net"] not in plane} for r in B.fp}
    first = {h["caps"][0]: h["switch_pins"][0].split(".")[0] for h in con.get("hot_loops", {}).values()}
    lines = [l.rstrip("\n") for l in open(head) if not re.match(r"\s*(near|side|region)\b", l)]
    lines.append("# ---- part relations derived from the placement (side + near to the part each sits against)")
    order = sorted(core, key=lambda r: (re.match(r"[A-Z]+", r).group() not in ("U", "Q", "L"), r))
    rank = {r: i for i, r in enumerate(order)}
    n = 0
    for r in order:
        c = B.court(r)
        cands = []
        for t in B.fp:
            if t == r or (t not in core and not B.fixed(t)) or B.side(t) != "F": continue
            if t in core and rank[t] >= rank[r]: continue          # only parts the tool places earlier, or fixed
            g = box_gap(c, B.court(t))
            share = bool(nets[r] & nets[t])
            cands.append((0 if (first.get(r) == t) else 1, 0 if share else 1, g, t))
        if not cands: continue
        _, _, g, t = min(cands)
        if g > 6.0: continue
        T = B.court(t); cx, cy = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2
        # which side: the axis along which the boxes are apart (or the larger centre offset)
        dx = max(T[0] - c[2], c[0] - T[2]); dy = max(T[1] - c[3], c[1] - T[3])
        if dx >= dy: sd = "W" if cx < (T[0] + T[2]) / 2 else "E"
        else: sd = "N" if cy < (T[1] + T[3]) / 2 else "S"
        lines.append("side %s %s %s" % (r, t, sd)); lines.append("near %s %s %.1f" % (r, t, g + 0.5)); n += 1
    open(out, "w").write("\n".join(lines) + "\n")
    print("intent_from_board: %d core parts, %d with a relation" % (len(core), n))

if __name__ == "__main__":
    main()
