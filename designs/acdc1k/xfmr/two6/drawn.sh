#!/bin/bash
# drawn.sh: turns, shorted turns, inductance, leakage and resistance of the two stacked boards from the finished copper of one, with the tools of PR 45 (TOOLS = its tools/planar).
# The inductor core is two E32 halves: the window of E32 plus plate, 3.2 mm, is too low for two boards.
# The second board is the same copper turned over, 0.2 mm below. Only the LINK pins join the two.
set -e; cd "$(dirname "$0")"; T=$(mktemp -d); chmod 777 $T; cp ${TOOLS:?}/*.py ${TOOLS}/cores.json $T/; cp out/xfmr.kicad_pcb $T/b.kicad_pcb
docker run --rm -u 0 -v $T:/w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c 'python3 /w/copper_items.py /w/b.kicad_pcb /w/items.json 2>&1 | grep -vi swig; chmod a+rw /w/*' || true
python3 - $T <<'P'
import json, sys
t = sys.argv[1]; c = json.load(open(t + "/cores.json")); b = dict(source="dimensions of the Ferroxcube E64/10/50 and E32/6/20 data sheets, nominal")
c["E64/PLT64"] = dict(b, leg=10.2, inner=53.8, outer=64.0, depth=50.8, window_h=5.1, back=5.1, plate=5.1, cutout=dict(centre=[10.8, 51.6], inner_max=52.9, outer_min=65.0, clamp_min=[65.0, 2.0]))
c["E32/E32"] = dict(b, leg=6.35, inner=25.4, outer=31.75, depth=20.3, window_h=6.36, back=3.18, plate=3.18, cutout=dict(centre=[6.9, 21.1], inner_max=25.0, outer_min=32.1, clamp_min=[32.1, 2.0]))
json.dump(c, open(t + "/cores.json", "w")); d = json.load(open(t + "/items.json")); L = ["F.Cu"] + ["In%d.Cu" % i for i in range(1, 11)] + ["B.Cu"]; K = {n: i for i, n in enumerate(["F.Cu", "In1.Cu", "In2.Cu", "In3.Cu", "In4.Cu", "B.Cu"])}
d["items"] += [[l, k, n, "T1.90", p] for l, k, n, r, p in d["items"] if r == "L1.1"]; mx = lambda p: [[[[120 - x, y] for x, y in q] for q in w] for w in p]
num = lambda r: r.split(".")[0] + "." + str(int(r.split(".")[1]) + 100) if "." in r and r.split(".")[1] else r
up = [[L[K[l]], k, n, r, p] for l, k, n, r, p in d["items"]]; lo = [[L[11 - K[l]], k, n, num(r), mx(p)] for l, k, n, r, p in d["items"]]; d["items"] = up + lo
link = lambda x, y: abs(x - 60) < 5 and 150 < y < 160                       # y down, board middle at 60, 100
d["holes"] = [[x, y, r, 0, 11 if link(x, y) else 5] for x, y, r in d["holes"]] + [[120 - x, y, r, 6, 11] for x, y, r in d["holes"] if not link(x, y)]
d["at"]["L1"][2] = 90.0; json.dump(d, open(t + "/items.json", "w")); D = [.1375, .35, .231, .35, .1375]; cu = [.07, .061, .061, .061, .061, .07] * 2
pin = {}                                                                     # the first pad of each pin group, by its place
for l, k, n, r, p in up:
    if k == "pad" and r.startswith("T1.") and l == "F.Cu" and r != "T1.90": x = sum(q[0] for q in p[0][0]) / len(p[0][0]); pin.setdefault((round((x - 60) / 9.5) if p[0][0][0][1] < 60 else 9), []).append(int(r[3:]))
s1, s4 = str(min(pin[3])), str(min(pin[-1])); j = dict(cu=cu, dielectric=D + [.2] + D)
json.dump(dict(j, part="T1", core="E64/PLT64", spacer=0.0, lift=.6, ports=dict(P=["90", "190"], SA=[s1, s4], SB=[str(int(s4) + 100), str(int(s1) + 100)]), expect=dict(P=dict(turns=8), SA=dict(turns=5), SB=dict(turns=5))), open(t + "/job0.json", "w"))
json.dump(dict(j, part="L1", core="E32/E32", spacer=float(sys.argv[2]) if len(sys.argv) > 2 else .46, lift=1.7, ports=dict(U=["1", "2"], D=["101", "102"]), expect=dict(U=dict(turns=2), D=dict(turns=2))), open(t + "/job1.json", "w"))
s = open(t + "/drawn.py").read()                                             # holes that join only some layers
for a, b in (("+ (q[2],) for q in", "+ tuple(q[2:]) for q in"), ("for x, y, dr in holes:", "for x, y, dr, ka, kb in holes:"), ("            for k in range(nl - 1): vr.append", "            for k in range(ka, kb): vr.append")): assert s.count(a) == 1, a; s = s.replace(a, b)
open(t + "/drawn.py", "w").write(s)
P
set +e; O=$PWD/out; cd $T; (timeout 900 python3 drawn.py items.json job0.json --h=${H0:-0.3} --hc=0.9 --f=150e3 --json=$O/drawn_T1.json > a.txt 2>&1; tail -20 a.txt) & (timeout 900 python3 drawn.py items.json job1.json --h=0.15 --hc=0.5 --f=150e3 --json=$O/drawn_L1.json > b.txt 2>&1; tail -12 b.txt) & wait
