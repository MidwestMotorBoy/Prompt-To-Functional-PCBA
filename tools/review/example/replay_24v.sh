#!/bin/bash
# replay_24v.sh : rebuild the 24 V adapter design the 2026-11-11 review looked at and run today's intent gate on it,
# to show which review findings the gate now catches by itself. Needs SYMBOL_DIRS as for design/build.sh.
# The TPD4S201 symbol is made from the TPD6S300 one (same RUK0020B pinout; pins 16, 17, 19, 20 become NC).
set -e
H=$(cd "$(dirname "$0")" && pwd); R=$(cd "$H/../../.." && pwd); T=$(mktemp -d)
cp -r "$R/spikes/01-blocks-as-code/design" "$T/design"; cp "$H/usb_port_24v.py" "$T/design/blocks/usb_port.py"
mkdir -p "$T/lib"
for d in ${SYMBOL_DIRS//:/ }; do [ -f "$d/MonolithDev.kicad_sym" ] && SRC="$d/MonolithDev.kicad_sym"; done
python3 - "$SRC" "$T/lib/MonolithDev.kicad_sym" <<'P'
import sys, re
t = open(sys.argv[1]).read(); i = t.index('(symbol "TPD6S300"'); d = 0
for j in range(i, len(t)):
    d += {"(": 1, ")": -1}.get(t[j], 0)
    if d == 0: break
s = t[i:j + 1].replace("TPD6S300", "TPD4S201")
for num in ("16", "17", "19", "20"):
    s = re.sub(r'\(name "[^"]*"( \(effects \(font \(size 1\.27 1\.27\)\)\)\) \(number "%s")' % num, r'(name "NC"\1', s)
open(sys.argv[2], "w").write(t[:j + 1] + "\n" + s + t[j + 1:])
P
cd "$T/design"; export SYMBOL_DIRS="$T/lib:$SYMBOL_DIRS"
python3 top.py "$T/out" | tail -1
python3 "$R/spikes/02-seeded-faults/intent_check.py" check "$T/out" "$R/spikes/02-seeded-faults/limits" "$R/spikes/02-seeded-faults/limitsmap.json" . | grep -v '^waive' || true
rm -rf "$T"
