#!/bin/bash
# build.sh [outdir]: code -> netlist.json + constraints.json -> intent gate -> KiCad sheets -> sheets' netlist must equal the code's -> ERC + PDF
# needs SYMBOL_DIRS (KiCad symbols folder; this design's own symbols/ is added here) and Docker with kicad/kicad:10.0
set -e
cd "$(dirname "$0")"; OUT=${1:-out}; S=../../spikes
export SYMBOL_DIRS=${SYMBOL_DIRS:?set SYMBOL_DIRS to the KiCad symbol folder}:$PWD/symbols
export PYTHONPATH=$PWD/$S/01-blocks-as-code/design
python3 top.py $OUT
python3 $S/02-seeded-faults/intent_check.py check $OUT limits limitsmap.json $S/01-blocks-as-code/design
# DRAW_KEEP=1 keeps edits made to out/sheets in KiCad (spikes/09-drawer-reconcile)
[ -n "$DRAW_KEEP" ] || rm -rf $OUT/sheets; HERE=$PWD; (cd $S/01-blocks-as-code/design && python3 draw.py $HERE/$OUT $HERE/$OUT/sheets planarbuck)
bash $S/01-blocks-as-code/tools/check.sh $OUT/sheets planarbuck $OUT/netlist.json
# ERC. The sheet drawer places no power flags, so KiCad reports "power pin not driven" for every net that is fed
# through a passive part (here V12 through the fuse, and GND). That one rule is set to a warning in the sheets' project
# file; the warnings are printed below on every build so they stay in sight. Every other ERC error stops the build.
cat > $OUT/sheets/planarbuck.kicad_pro <<'PRO'
{"erc": {"rule_severities": {"power_pin_not_driven": "warning"}}, "meta": {"filename": "planarbuck.kicad_pro", "version": 3}}
PRO
docker run --rm -u 0 -v "$PWD/$OUT/sheets":/w -w /w ${KICAD_IMAGE:-kicad/kicad:10.0} sh -c "kicad-cli sch erc --severity-all --format json -o erc.json planarbuck.kicad_sch | tail -1; kicad-cli sch export pdf -o planarbuck.pdf planarbuck.kicad_sch | tail -1; rm -f planarbuck.kicad_prl; chmod a+rw *"
python3 - $OUT/sheets/erc.json <<'PY'
import json, sys
v = [x for s in json.load(open(sys.argv[1])).get("sheets", []) for x in s.get("violations", [])]
err = [x for x in v if x["severity"] == "error"]
for x in v:
    if x["severity"] == "error" or x["type"] == "power_pin_not_driven": print("ERC %s %s: %s" % (x["severity"], x["type"], "; ".join(i["description"] for i in x["items"])))
print("ERC: %d errors, %d warnings (%d of them power_pin_not_driven, demoted: no power flags are drawn)" % (len(err), len(v) - len(err), sum(x["type"] == "power_pin_not_driven" for x in v)))
sys.exit(1 if err else 0)
PY
