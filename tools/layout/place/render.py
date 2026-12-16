"""render.py <base dump.json> [placement.json] <out.png> [--check=placecheck.json] [--window=x0,y0,x1,y1] [--title=T]
Placement picture, top and bottom side next to each other (the bottom seen from the top, not mirrored): pads and
courtyards of every part; power-path parts (rules power_parts, hot-loop capacitors, the stages' parts in the
constraints) in colour (chips and connectors orange, inductors / FETs / shunts blue, hot-loop capacitors green);
everything else grey. Labels on chips, connectors and power parts. With --check (pcheck.py --json) the parts named
in FAIL lines get a red outline and each failed 'near' pair a red line; WARN parts a thin magenta outline.
--window zooms (one side only when the window holds parts of one side). Look at it: a power part away from its
block, a hot-loop capacitor not against its switch, or a Port 2 block that does not repeat Port 1 is a reject even
when every number passes.
--room=room.json (room.py --json) draws the room the copper needs: fan-out bands in front of busy chip edges (amber,
red when parts cover more than 25 %), the 2.5 mm mouths where 1 A+ pours reach a chip pin (violet), and each
passive end that stitches to a plane (black dot GND, blue dot 3V3; a red ring when it has no via spot)."""
import sys, os, json, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plib
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    opt = dict((x[2:].split("=", 1) + [""])[:2] for x in sys.argv[1:] if x.startswith("--"))
    B = plib.Board(a[0], constraints=os.environ.get("BOARD_CONSTRAINTS"), netlist=os.environ.get("BOARD_NETLIST"))
    if len(a) > 2: B.set(json.load(open(a[1]))); out = a[2]
    else: out = a[1]
    R = B.rules; con = B.con
    power = set(R.get("power_parts", []))
    hotcaps = {c for h in con.get("hot_loops", {}).values() for c in h["caps"]}
    for k, d in con.get("draw", {}).items():
        power.add(k)
        for f in ("inductor", "q_out", "rin", "rout"):
            if d.get(f): power.add(d[f])
    bad, soft, lines = set(), set(), []
    if opt.get("check") and os.path.exists(opt["check"]):
        ck = json.load(open(opt["check"]))
        for f in ck.get("fail", []): bad |= set(f.get("parts", []))
        for f in ck.get("warn", []): soft |= set(f.get("parts", []))
        lines = [(n["a"], n["b"]) for n in ck.get("near", []) if not n["ok"]]
    room = json.load(open(opt["room"]))["features"] if opt.get("room") and os.path.exists(opt["room"]) else {}
    win = [float(v) for v in opt["window"].split(",")] if opt.get("window") else None
    sides = ("F", "B")
    if win:
        has = {s: any(B.side(r) == s and plib.box_gap(B.court(r), win) == 0 and not B.fixed(r) for r in B.fp) for s in sides}
        sides = tuple(s for s in sides if has[s]) or ("F",)
    X0, Y0, X1, Y1 = (win if win else [B.box[0] - 1, B.box[1] - 1, B.box[2] + 1, B.box[3] + 1])
    span = max(X1 - X0, Y1 - Y0)
    fs = 5.5 * min(2.2, max(1.0, 45.0 / span))
    fig, axs = plt.subplots(1, len(sides), figsize=(10.0 * len(sides) * (X1 - X0) / (Y1 - Y0) + 0.4, 10.4), squeeze=False)
    for ax, side in zip(axs[0], sides):
        for ring in B.outline:
            xs = [p[0] for p in ring] + [ring[0][0]]; ys = [p[1] for p in ring] + [ring[0][1]]; ax.plot(xs, ys, "k-", lw=0.8)
        step = 5 if span > 25 else 1                      # a ruler: grid lines with their mm values at the edges
        gx = [v for v in range(int(X0) - int(X0) % step, int(X1) + step, step) if X0 <= v <= X1]
        gy = [v for v in range(int(Y0) - int(Y0) % step, int(Y1) + step, step) if Y0 <= v <= Y1]
        for v in gx: ax.plot([v, v], [Y0, Y1], "-", color="#dee2e6", lw=0.4, zorder=0)
        for v in gy: ax.plot([X0, X1], [v, v], "-", color="#dee2e6", lw=0.4, zorder=0)
        for k in B.keepouts:                              # no-footprint keep-outs of this side
            if side + ".Cu" not in k.get("layers", []): continue
            b = k["box"]; ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fc="#ffe3e3", ec="#fa5252", lw=0.5, hatch="///", alpha=0.6, zorder=0.5))
        for r in sorted(B.fp):
            if B.side(r) != side: continue
            c = B.court(r)
            if win and plib.box_gap(c, win) > 0: continue
            if not win and plib.box_gap(c, [X0, Y0, X1, Y1]) > 0: continue      # parked beside the board
            pw = r in power; hc = r in hotcaps
            col = "#d9480f" if pw and r[0] in "UJ" else "#1971c2" if pw else "#2f9e44" if hc else "#adb5bd"
            for p in B.pads(r):
                lay = side + ".Cu"
                if lay not in p["layers"] and not p["th"]: continue
                b = p["box"]; ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fc=col, ec="none", alpha=0.85 if (pw or hc) else 0.6))
            ec, lw = ("#e03131", 1.6) if r in bad else ("#ae3ec9", 0.8) if r in soft else ("#868e96", 0.3)
            ax.add_patch(Rectangle((c[0], c[1]), c[2] - c[0], c[3] - c[1], fill=False, ec=ec, lw=lw))
            if pw or hc or r[0] in "UJL" or win or r in bad or B.fixed(r):
                ax.text((c[0] + c[2]) / 2, (c[1] + c[3]) / 2, r, fontsize=fs if (pw or r[0] in "UJ") else fs * 0.8, ha="center", va="center",
                        color="k", weight="bold" if pw else "normal", clip_on=True)
        for f in room.get("fanout", []):
            if f.get("layer", "F") != side: continue
            b = f["band"]; hot = f["covered"] > 0.25
            ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fc="#fa5252" if hot else "#fcc419", ec="#e03131" if hot else "none",
                                   lw=0.6, alpha=0.30 if hot else 0.22, zorder=0.6))
        for m in room.get("mouths", []):
            if m.get("layer", "F") != side: continue
            b = m["box"]; ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fc="#9775fa", ec="none", alpha=0.22, zorder=0.6))
        nov = {(s_["ref"], s_["pad"]) for s_ in room.get("stitch", [])}
        for e in room.get("ends", []):
            if e.get("layer", "F") != side or e["kind"] == "sig": continue
            gnd = e["kind"].endswith("GND")
            ax.plot(e["x"], e["y"], "o", ms=1.6, color="k" if gnd else "#1c7ed6", zorder=3)
            if (e["ref"], e["pad"]) in nov: ax.plot(e["x"], e["y"], "o", ms=5, mfc="none", mec="#e03131", mew=0.9, zorder=3)
        for x, y in lines:
            if B.side(x) == side or B.side(y) == side:
                (ax1, ay1), (bx, by) = B.centre(x), B.centre(y); ax.plot([ax1, bx], [ay1, by], "-", color="#e03131", lw=1.2)
        ax.set_xlim(X0, X1); ax.set_ylim(Y1, Y0); ax.set_aspect("equal"); ax.set_xticks(gx); ax.set_yticks(gy); ax.tick_params(labelsize=6, length=2)
        ax.set_title("%s: %s side (power path in colour%s)" % (opt.get("title", os.path.basename(out)), side, ", red = FAIL" if bad else "") + (", hatched = no parts" if any(side + ".Cu" in k.get("layers", []) for k in B.keepouts) else "") + (", %d parts not placed yet" % len(B.unplaced()) if side == sides[0] and B.unplaced() else ""), fontsize=9)
    if room:
        fig.text(0.5, 0.003, "room: amber = fan-out band at a busy chip edge (red when parts cover > 25 %), violet = mouth where a 1 A+ pour reaches a pin, "
                 "dot = passive end stitched to a plane (black GND, blue 3V3), red ring = that end has no via spot", ha="center", va="bottom", fontsize=7)
    fig.tight_layout(rect=(0, 0.015 if room else 0, 1, 1)); fig.savefig(out, dpi=int(opt.get("dpi", 140))); plt.close(fig)
    print("picture:", os.path.abspath(out), "(look at it)")

if __name__ == "__main__":
    main()
