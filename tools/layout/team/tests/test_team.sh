#!/bin/bash
# tests/test_team.sh [work dir]: the whole team flow with a stand-in agent (fake_agent.py) on the usbdev pack: init, run
# (placers, judge1 in jails, rank, two leads, judge2, winner), a short batch handed again, the leak scan. One KiCad dump,
# about 3-5 min.
set -e -o pipefail
HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd); L=$HERE/../../layout.sh; W=${1:-$(mktemp -d)}/team; export TEAM_JAIL_ROOT=$(dirname "$W")/jail
export LAYOUT_BOARD=usbdev NUMBA_NUM_THREADS=1 OMP_NUM_THREADS=1 FAKE_PLACEMENTS=$HERE/../../judge/tests/usbdev FAKE_SHORT=1
"$L" team init "$W" --placers=3 --leads=2 --judges=2
"$L" team run "$W" --backend="cmd:python3 $HERE/fake_agent.py {prompt_file} {cwd}" | tee "$W.out"
grep -q '^TEAM done: winner' "$W.out"; grep -q 'came back short' "$W.out" || echo "note: no batch came back short this time"
python3 - "$W" "$TEAM_JAIL_ROOT" <<'Q'
import sys, json, glob, os
W, J = sys.argv[1:]; T = json.load(open(W + "/team.json"))
assert T["phase"] == "done" and os.path.exists(W + "/winner_moves.txt")
names = list(T["runs"])
for j in glob.glob(J + "/*"):                      # no jail names a run, the team folder or holds a key
    assert not os.path.exists(j + "/key.json")
    for f in glob.glob(j + "/**/*.txt", recursive=True) + glob.glob(j + "/**/*.md", recursive=True):
        s = open(f).read(); assert W not in s, f; assert not any(n in s for n in names), f
for ph in ("judge1", "judge2"):                    # every verdict collected, both orders
    k = json.load(open(f"{W}/{ph}/key.json")); v = glob.glob(f"{W}/{ph}/verdicts/*.json"); assert len(v) == 2 * len(k), (ph, len(v))
assert all(open(f"{T['runs'][n]['dir']}/runs/caps.txt").read().startswith("place=") for n in names)
print("team test ok:", T["winner"], T["runs"][T["winner"]]["kind"])
Q
