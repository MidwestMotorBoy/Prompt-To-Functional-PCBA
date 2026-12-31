#!/bin/bash
# drawn.sh: turns, inductance, leakage and resistance from the finished copper, with the tools of PR 45 (TOOLS = its tools/planar). Two cores that the shared table lacks are added in a private copy.
set -e; cd "$(dirname "$0")"; T=$(mktemp -d); chmod 777 $T; cp ${TOOLS:?}/*.py ${TOOLS}/cores.json $T/; cp out/xfmr.kicad_pcb $T/b.kicad_pcb
docker run --rm -u 0 -v $T:/w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c 'python3 /w/copper_items.py /w/b.kicad_pcb /w/items.json 2>&1 | grep -vi swig; chmod a+rw /w/*' || true
python3 - $T <<'P'
import json, sys
t = sys.argv[1]; c = json.load(open(t + "/cores.json")); b = dict(source="dimensions of the Ferroxcube E64/10/50 and E32/6/20 data sheets, nominal")
c["E64/PLT64"] = dict(b, leg=10.2, inner=53.8, outer=64.0, depth=50.8, window_h=5.1, back=5.1, plate=5.1, cutout=dict(centre=[10.8, 51.6], inner_max=52.9, outer_min=65.0, clamp_min=[65.0, 2.0]))
c["E32/PLT32"] = dict(b, leg=6.35, inner=25.4, outer=31.75, depth=20.3, window_h=3.18, back=3.18, plate=3.18, cutout=dict(centre=[6.9, 21.1], inner_max=25.0, outer_min=32.1, clamp_min=[32.1, 2.0]))
json.dump(c, open(t + "/cores.json", "w")); d = json.load(open(t + "/items.json")); d["items"] += [[l, k, n, "T1.41", p] for l, k, n, r, p in d["items"] if r == "L1.1"]; d["at"]["L1"][2] = 90.0; json.dump(d, open(t + "/items.json", "w"))
j = json.load(open("drawn_job.json")); [json.dump(j[i], open(t + "/job%d.json" % i, "w")) for i in (0, 1)]
P
set +e; O=$PWD/out; cd $T; (timeout 900 python3 drawn.py items.json job0.json --h=${H0:-0.3} --hc=0.9 --f=150e3 --json=$O/drawn_T1.json > a.txt 2>&1; tail -20 a.txt) & (timeout 900 python3 drawn.py items.json job1.json --h=0.15 --hc=0.5 --f=150e3 --json=$O/drawn_L1.json > b.txt 2>&1; tail -12 b.txt) & wait
