#!/bin/bash
# drawn.sh [film mm] [part] (GAP = mm between the boards, 0.5): turns, shorted turns, inductance, leakage and resistance of the three stacked boards from the finished copper of one, with the tools of PR 45 (TOOLS = its tools/planar).
# The three boards are the same copper, all the same way up, GAP apart. The pins join them. Both cores are two E halves.
set -e; cd "$(dirname "$0")"; T=$(mktemp -d); chmod 777 $T; cp ${TOOLS:?}/*.py ${TOOLS}/cores.json $T/; cp out/xfmr.kicad_pcb $T/b.kicad_pcb
docker run --rm -u 0 -v $T:/w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c 'python3 /w/copper_items.py /w/b.kicad_pcb /w/items.json 2>&1 | grep -vi swig; chmod a+rw /w/*' || true
python3 - $T ${1:-.40} ${GAP:-.5} <<'P'
import json, sys
t = sys.argv[1]; c = json.load(open(t + "/cores.json")); b = dict(source="dimensions of the Ferroxcube E64/10/50 and E32/6/20 data sheets, nominal")
c["E64/E64"] = dict(b, leg=10.2, inner=53.8, outer=64.0, depth=50.8, window_h=10.2, back=5.1, plate=5.1, cutout=dict(centre=[10.8, 51.6], inner_max=52.9, outer_min=65.0, clamp_min=[65.0, 2.0]))
c["E32/E32"] = dict(b, leg=6.35, inner=25.4, outer=31.75, depth=20.3, window_h=6.36, back=3.18, plate=3.18, cutout=dict(centre=[6.9, 21.1], inner_max=25.0, outer_min=32.1, clamp_min=[32.1, 2.0]))
json.dump(c, open(t + "/cores.json", "w")); d = json.load(open(t + "/items.json")); L = ["F.Cu"] + ["In%d.Cu" % i for i in range(1, 11)] + ["B.Cu"]; K = {n: i for i, n in enumerate(["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"])}
d["items"] += [[l, k, n, "T1.90", p] for l, k, n, r, p in d["items"] if r == "L1.1"]
d["items"] = [[L[4 * q + K[l]], k, n, r, p] for q in range(3) for l, k, n, r, p in d["items"]]
pin = lambda y: y < 30 or y > 190                                            # y down, board middle at 60, 100: the two pin rows
d["holes"] = [[x, y, r, 0, 11] for x, y, r in d["holes"] if pin(y)] + [[x, y, r, 4 * q, 4 * q + 3] for q in range(3) for x, y, r in d["holes"] if not pin(y)]
d["at"]["L1"][2] = 90.0; json.dump(d, open(t + "/items.json", "w")); D = [.505, .4, .505]; j = dict(cu=[.035, .03, .03, .035] * 3, dielectric=D + [float(sys.argv[3])] + D + [float(sys.argv[3])] + D)
json.dump(dict(j, part="T1", core="E64/E64", spacer=0.0, lift=4.6, ports=dict(P=["90", "9"], SA=["17", "23"], SB=["29", "35"]), expect=dict(P=dict(turns=8), SA=dict(turns=5), SB=dict(turns=5))), open(t + "/job0.json", "w"))
json.dump(dict(j, part="L1", core="E32/E32", spacer=float(sys.argv[2]), lift=.7, ports=dict(L=["1", "2"]), expect=dict(L=dict(turns=4, L_uH=4.0))), open(t + "/job1.json", "w"))
s = open(t + "/drawn.py").read()                                             # holes that join only some layers
for a, b in (("+ (q[2],) for q in", "+ tuple(q[2:]) for q in"), ("for x, y, dr in holes:", "for x, y, dr, ka, kb in holes:"), ("            for k in range(nl - 1): vr.append", "            for k in range(ka, kb): vr.append")): assert s.count(a) == 1, a; s = s.replace(a, b)
open(t + "/drawn.py", "w").write(s)
P
set +e; O=$PWD/out; cd $T; export OMP_NUM_THREADS=2; [ "$2" = L1 ] || (timeout 900 python3 drawn.py items.json job0.json --h=${H0:-0.3} --hc=0.9 --f=150e3 --json=$O/drawn_T1.json > a.txt 2>&1; tail -20 a.txt) & [ "$2" = T1 ] || (timeout 900 python3 drawn.py items.json job1.json --h=0.15 --hc=0.5 --f=150e3 --json=$O/drawn_L1.json > b.txt 2>&1; tail -12 b.txt) & wait
