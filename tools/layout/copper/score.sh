#!/bin/bash
# score.sh <dir> <name> [--render]     DRC and DC loss of <dir>/<name>.kicad_pcb with its OWN copper (no re-plan):
#   <name>.drc.json (KiCad DRC, rules from the .kicad_pro/.kicad_dru beside it, else the template's),
#   <name>.json (cu_dump), <name>.dc.json (dc_score: loss per power net, open power paths), <name>.score.json.
#   --render: <name>.F.png and <name>.B.png (render.py). Prints one SCORE line.
set -o pipefail
HERE=$(cd "$(dirname "$0")" && pwd); . "$HERE/../env.sh"
O=$(cd "$1" && pwd) || exit 1; N=$2; cd "$O"; T=$REPO/tools
[ -f $N.kicad_pcb ] || { echo "no $O/$N.kicad_pcb"; exit 1; }
for e in kicad_pro kicad_dru; do [ -f $N.$e ] || cp $BOARD_TEMPLATE_DIR/board.$e $N.$e; done
cp $T/copper/cu_dump.py .
kicad_steps "$O" "kicad-cli pcb drc --severity-all --format json -o $N.drc.json $N.kicad_pcb >/dev/null 2>&1" "python3 cu_dump.py $N.kicad_pcb $N.json 2>&1 | grep -v swig" > /dev/null
python3 $T/copper/dc_score.py $N.kicad_pcb $N.json $BOARD_CONSTRAINTS $N.dc.json --lossmap=$N.loss.npz --jmap=$N.jmap.npz > $N.dc.log 2>&1
if [ "$3" = --render ]; then for L in F.Cu B.Cu; do python3 $T/copper/render.py $N.kicad_pcb $N.json $N.${L%%.*}.png $L - 24 > /dev/null 2>&1; done; fi
python3 - $N <<'P'
import json, sys, collections
n = sys.argv[1]; s = {}
dc = json.load(open(n + '.dc.json')); nets = dc.get('nets', dc)
s['loss_W'] = round(sum(v.get('loss_W', 0) for v in nets.values() if isinstance(v, dict)), 3)
s['power_open'] = {k: v.get('open') for k, v in nets.items() if isinstance(v, dict) and v.get('open')}
d = json.load(open(n + '.drc.json'))
err = [v for v in d['violations'] if v['severity'] == 'error']
s['drc_errors'] = len(err); s['drc_error_types'] = dict(collections.Counter(v['type'] for v in err))
s['drc_warnings'] = sum(1 for v in d['violations'] if v['severity'] == 'warning')
s['unconnected'] = len(d.get('unconnected_items', []))
json.dump(s, open(n + '.score.json', 'w'), indent=1)
print('SCORE %s %s' % (n, json.dumps(s)))
P
