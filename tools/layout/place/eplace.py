"""eplace.py <base dump.json> <moves.txt> <placement.json>
Hand placement as a list of moves on the template (hand) board. One move per line, applied in order; '#' starts a
comment. REFS is one ref or a comma list; globs work (C4*, R40?).
    REF x y [rN] [B|F]        put the part's origin at x, y; rN = N degrees (90, 180, 270) from the template
                              orientation; B / F puts it on the bottom / top side (a flip: local x mirrored, then turned)
    REF +dx -dy [rN] [B|F]    shift from where the TEMPLATE has it (a sign on both numbers)
    REFS +dx +dy              shift a group from the template spots
    REF @OTHER +dx +dy [rN]   put it at OTHER's current origin plus an offset
    nudge REFS dx dy          shift from where the part is NOW (after the lines above)
    twin REFS [dx dy]         copy each part's spot, turn and side to its twin in the other port (rules "twin": the
                              hundreds digit from -> to, e.g. R424 -> R524), plus the offset (default: the rules'
                              port offset, Port 2 = Port 1 + (-23.026, +0.006)). 'mirror' is the same word.
    beside REF TARGET SIDE [gap] [rN] [pad=N] [shift=S]
                              REF on side N/E/S/W of TARGET, courtyards gap mm apart (default 0.15). TARGET 'U401.38'
                              lines REF's pad on that pin's net up with the pin; TARGET 'R441' centres REF on that part.
                              Without rN the turn whose connecting pad lands nearest the target is taken.
    row REF1,REF2,... START SIDE [gap] [rN]
                              parts one after another going SIDE from part START, each centred on the one before
Writes the placement file (only the parts that differ from the template; [x, y, turn] or [x, y, turn, side] when
the side changed: apply such a file with place/apply.py, which flips) and prints every courtyard box overlap among
parts on the same side where at least one part moved (over 0.06 mm: the boxes include the 0.05 mm courtyard line),
plus moved parts whose courtyard leaves the board outline or sits in a no-footprint keep-out of its side.
Last line: '<n> parts moved, <m> problems'. Exit 1 only on a syntax error or an unknown part."""
import sys, os, json, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plib

NUM = re.compile(r"^[+-]?\d+(\.\d*)?$|^[+-]?\.\d+$")

def twin_of(B, r):
    t = B.rules.get("twin", {"from": "4", "to": "5"})
    m = re.match(r"([A-Z]+)(\d)(\d*)$", r)
    if not m or m.group(2) != str(t["from"]): raise SystemExit("%s has no twin (rules twin: %s -> %s)" % (r, t["from"], t["to"]))
    tw = m.group(1) + str(t["to"]) + m.group(3)
    if tw not in B.fp: raise SystemExit("twin %s of %s is not on the board" % (tw, r))
    return tw

def run(B, lines, log=print):
    for ln, raw in enumerate(lines, 1):
        tok = raw.split("#")[0].split()
        if not tok: continue
        try:
            opts = dict(t.split("=", 1) for t in tok if "=" in t); tok = [t for t in tok if "=" not in t]
            rot = side = None
            while tok and (re.fullmatch(r"r-?\d+", tok[-1]) or tok[-1] in ("B", "F")):
                t = tok.pop()
                if t in ("B", "F"): side = t
                else: rot = int(t[1:]) % 360
            cmd = tok[0]
            if cmd == "beside":
                r, target, sd = tok[1], tok[2], tok[3]; gap = float(tok[4]) if len(tok) > 4 else 0.15
                if side: B.P[r][3] = side
                B.beside(r, target, sd, gap=gap, rot=rot, pad=opts.get("pad"), shift=float(opts.get("shift", 0)))
                continue
            if cmd == "row":
                refs = B.refs(tok[1]); gap = float(tok[4]) if len(tok) > 4 else 0.1
                if side:
                    for r in refs: B.P[r][3] = side
                B.row(refs, tok[2], tok[3], gap=gap, rot=rot); continue
            if cmd in ("twin", "mirror"):
                refs = B.refs(tok[1]); parked = set(B.unplaced())
                off = (float(tok[2]), float(tok[3])) if len(tok) > 3 else tuple(B.rules.get("twin", {}).get("offset", (0.0, 0.0)))
                skip = [r for r in refs if B.fixed(r) or r in parked]
                if skip: log("twin: left out %d fixed or not yet placed: %s" % (len(skip), " ".join(skip[:12]) + (" ..." if len(skip) > 12 else "")))
                for r in refs:
                    if r in skip: continue
                    tw = twin_of(B, r); x, y, a, s = B.P[r]
                    if B.fixed(tw): log("twin: %s is fixed, left where it is" % tw); continue
                    B.P[tw] = [round(x + off[0], 6), round(y + off[1], 6), a, s]; B.moved.add(tw)
                continue
            if cmd == "nudge":
                for r in B.refs(tok[1]):
                    B.P[r][0] = round(B.P[r][0] + float(tok[2]), 6); B.P[r][1] = round(B.P[r][1] + float(tok[3]), 6)
                    if rot is not None: B.P[r][2] = rot
                    if side: B.P[r][3] = side
                    B.moved.add(r)
                continue
            refs = B.refs(tok[0]); rest = tok[1:]; at = None
            if rest and rest[0].startswith("@"): at = rest[0][1:]; rest = rest[1:]
            if rest and (len(rest) != 2 or not all(NUM.match(v) for v in rest)): raise ValueError("expected two numbers, got %s" % rest)
            for r in refs:
                f = B.fp[r]
                if at:
                    dx, dy = (float(rest[0]), float(rest[1])) if rest else (0.0, 0.0)
                    B.P[r][0], B.P[r][1] = round(B.P[at][0] + dx, 6), round(B.P[at][1] + dy, 6)
                elif rest:
                    if rest[0][0] in "+-" and rest[1][0] in "+-":
                        B.P[r][0] = round(f["x0"] + float(rest[0]), 6); B.P[r][1] = round(f["y0"] + float(rest[1]), 6)
                    else:
                        B.P[r][0], B.P[r][1] = float(rest[0]), float(rest[1])
                if rot is not None: B.P[r][2] = rot
                if side: B.P[r][3] = side
                B.moved.add(r)
        except SystemExit as e:
            raise SystemExit("line %d: %s  (%s)" % (ln, e, raw.strip()))
        except (ValueError, IndexError, KeyError) as e:
            raise SystemExit("line %d: cannot read '%s' (%s)" % (ln, raw.strip(), e))
    return B

def problems(B, log=print):
    bad = 0
    for r in sorted(B.moved):
        if B.off_board(r): log("OFF BOARD", r, [round(v, 2) for v in B.court(r)]); bad += 1
        for k in B.keepout_hits(r): log("KEEP-OUT", r, "in", k); bad += 1
    for a, b, ox, oy in B.overlaps(only_moved=True):
        log("OVERLAP %s %s by %.2f x %.2f mm" % (a, b, ox, oy)); bad += 1
    return bad

if __name__ == "__main__":
    if len(sys.argv) < 4: sys.exit(__doc__)
    B = plib.Board(sys.argv[1], constraints=os.environ.get("BOARD_CONSTRAINTS"))
    run(B, open(sys.argv[2]).read().splitlines())
    P = B.changed(); B.moved = set(P)
    json.dump(P, open(sys.argv[3], "w"), indent=0)
    bad = problems(B)
    nf = sum(1 for v in P.values() if len(v) > 3)
    print("%d parts moved, %d problems%s" % (len(P), bad, (", %d flipped (apply with place/apply.py)" % nf) if nf else ""))
