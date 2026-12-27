#!/bin/bash
# kicad_check.sh <dir> <top.kicad_sch> <code_netlist.json> <png name>
# KiCad 10 (docker kicad/kicad:10.0.9): netlist of the sheet, ERC report, PDF -> PNG; then pin-group comparison with the code.
set -e
D=$(realpath "$1"); S=$2; CODE=$(realpath "$3"); PNG=$4; T=$(dirname "$(realpath "$0")")
B=${S%.kicad_sch}
sudo docker run --rm -u 0 -v "$D":/w -w /w kicad/kicad:10.0.9 bash -c "
  kicad-cli sch export netlist --format kicadsexpr -o /w/$B.net $S >/dev/null 2>&1 || echo netlist-failed
  kicad-cli sch erc --format json --severity-all -o /w/$B.erc.json $S >/dev/null 2>&1 || true
  kicad-cli sch export pdf -o /w/$B.pdf $S >/dev/null 2>&1 || echo pdf-failed
  chmod a+rw /w/$B.*"
python3 "$T/netlist_truth.py" "$D/$B.net" "$D/$B.kicad.json" >/dev/null
if [ -n "$REMAP" ]; then python3 "$T/path_remap.py" "$D/$B.kicad.json" "$D/$B.kicad.json"; fi
python3 "$T/pin_compare.py" "$CODE" "$D/$B.kicad.json" || true
python3 - "$D/$B.erc.json" <<'PY'
import json, sys, collections
d = json.load(open(sys.argv[1])); c = collections.Counter()
for s in d.get("sheets", []):
    for v in s.get("violations", []): c[(v["severity"], v["type"])] += 1
print("ERC:", sum(c.values()), "violations", dict(c))
PY
NP=$(pdfinfo "$D/$B.pdf" | awk "/^Pages:/{print \$2}")
pdftoppm -png -r 110 -f $NP -l $NP -singlefile "$D/$B.pdf" "${PNG%.png}"
