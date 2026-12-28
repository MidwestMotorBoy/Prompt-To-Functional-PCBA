#!/bin/bash
# verify.sh <task> <board.kicad_pcb> <outdir>   PrimePCB verifier, no network, 2 cpus / 4 GB as in task.toml
set -e; T=${PRIME:?PrimePCB clone}/tasks/$1; mkdir -p $3/app; O=$(realpath $3); cp "$2" $O/app/design.kicad_pcb
docker run --rm --network none --cpus 2 --memory 4g -v $T/tests:/tests:ro -v $O/app:/app -v $O:/logs/verifier primepcb:u bash /tests/test.sh > $O/run.log 2>&1 || true
python3 -I - $1 $O <<'P'
import json,sys,collections
try: r=json.load(open(sys.argv[2]+'/report.json'))
except Exception as e: print(sys.argv[1],'NO REPORT',e); sys.exit()
c=collections.Counter(x.get('status') for x in r['rules'].values()) if isinstance(r['rules'],dict) else collections.Counter(x.get('status') for x in r['rules'])
f=[x for x in (r['rules'].values() if isinstance(r['rules'],dict) else r['rules']) if x.get('status') in('FAIL','EVALUATOR_ERROR')]
print(sys.argv[1],r['status'],r.get('score'),dict(c),[ (x.get('rule_id'),str(x.get('reason'))[:140]) for x in f[:4]],str(r.get('error'))[:200])
P
