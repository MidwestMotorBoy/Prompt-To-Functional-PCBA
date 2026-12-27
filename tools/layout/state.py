"""state.py: the run-state file layout.sh writes and the agent only reads (<run>/state.json), the folder-wide cap
counters (<runs folder>/caps_used.json) and the terse output filter. Called by layout.sh; nothing here runs a tool.

  state.py update <run dir> <sub> <exit code> <seconds> [log]   after a subcommand: counts, stage, facts -> state.json;
                                                                 a sub that exits 0 adds one to caps_used.json
  state.py cap <run dir> <sub>          exit 3 with 'ERROR CAP ...' when the folder has used up the sub's cap
  state.py frozen <run dir> <sub>       exit 4 with 'ERROR FROZEN ...' when the run is frozen and sub rewrites boards
  state.py freeze <run dir> [on|off]    set or clear the frozen flag
  state.py show <run dir>               state.json in at most 10 lines
  state.py terse <log> <sub> <run dir> <seconds> <exit code>   the short report of a finished subcommand
  state.py tail <log> <sub> <exit code>                        the closing ERROR line of a failed one

Caps: LAYOUT_CAPS="place=4,block=2,route=6" and/or the file caps.txt in the folder that holds the run (the runs
folder, $RUNS for a named run), same syntax, commas or new lines, '#' comments; LAYOUT_CAPS wins per key. A cap
counts the runs of that subcommand that exited 0, summed over every run in the folder.
Facts come from the files the tools write: placecheck.json (pcheck.py), the newest <board>.score.json (copper/score.sh),
the newest grade_*/gate.json (grade/score.py), the newest look_*/look.json (grade/look.py)."""
import sys, os, json, time, glob, re, fcntl

STAGE = {"moves": "placed", "place": "planned", "route": "routed", "pns": "routed", "clean": "cleaned", "grade": "graded"}
WRITES_BOARDS = {"init", "moves", "place", "route", "clean", "pns", "apply-place"}
SUMMARY = re.compile(r"^(PLACECHECK|SITES|ROOM|FLOW|SCORE|LOSS|RULES|LOOK|HOT|CLOSE|RTRY|GATE|Gate |routed|picture|\[[a-z-]+\] \d+ min)")
BAD = re.compile(r"^\s*(ERROR|FAIL|REFUSED|WARN|Traceback)")


def load(p, default):
    try:
        with open(p) as f: return json.load(f)
    except (OSError, ValueError): return default


def save(p, obj):
    tmp = "%s.tmp%d" % (p, os.getpid())
    with open(tmp, "w") as f: json.dump(obj, f, indent=1)
    os.replace(tmp, p)


class Lock:   # flock on the folder that holds the file: no lock files left beside it
    def __init__(self, p): self.p = os.path.dirname(os.path.abspath(p))
    def __enter__(self):
        self.fd = os.open(self.p, os.O_RDONLY); fcntl.flock(self.fd, fcntl.LOCK_EX); return self
    def __exit__(self, *a): fcntl.flock(self.fd, fcntl.LOCK_UN); os.close(self.fd)


def caps_conf(folder):
    c = {}
    def parse(text):
        for item in re.split(r"[,\n]", text):
            item = item.split("#")[0].strip()
            if "=" in item:
                k, v = item.split("=", 1)
                try: c[k.strip()] = int(v)
                except ValueError: print("WARN caps: not a number: %s" % item, file=sys.stderr)
    p = os.path.join(folder, "caps.txt")
    if os.path.exists(p): parse(open(p).read())
    parse(os.environ.get("LAYOUT_CAPS", ""))
    return c


def caps_view(folder):
    used = load(os.path.join(folder, "caps_used.json"), {}); conf = caps_conf(folder)
    return {k: dict(used=used.get(k, 0), cap=v) for k, v in sorted(conf.items())}


def newest(paths):
    paths = [p for p in paths if os.path.exists(p)]
    return max(paths, key=os.path.getmtime) if paths else None


def facts(R):
    F = {}
    pc = load(os.path.join(R, "placecheck.json"), None)
    if pc is not None:
        F["placecheck"] = dict(fail=len(pc.get("fail", [])), warn=len(pc.get("warn", [])),
                               kinds=sorted({x["kind"] for x in pc.get("fail", [])}))
    s = newest(glob.glob(os.path.join(R, "*.score.json")))
    if s:
        d = load(s, {})
        F["score"] = dict(board=os.path.basename(s)[:-len(".score.json")], opens=d.get("unconnected"), drc=d.get("drc_errors"),
                          loss_W=d.get("loss_W"), power_open=len(d.get("power_open") or {}))
    g = newest(glob.glob(os.path.join(R, "grade_*", "gate.json")))
    if g:
        d = load(g, {})
        F["gate"] = dict(board=os.path.basename(os.path.dirname(g))[len("grade_"):], result=d.get("gate"),
                         failed=d.get("failed", []), not_run=d.get("not_run", []))
    lk = newest(glob.glob(os.path.join(R, "look_*", "look.json")))
    if lk:
        d = load(lk, {})
        F["look"] = dict(dir=os.path.basename(os.path.dirname(lk)), verdict=d.get("verdict"), open=d.get("open", {}))
    return F


def update(R, sub, rc, secs):
    rc = int(rc); sp = os.path.join(R, "state.json"); folder = os.path.dirname(R)
    with Lock(sp):
        st = load(sp, {})
        st.setdefault("stage", None); st.setdefault("counts", {}); st.setdefault("failed", {}); st.setdefault("frozen", False)
        if rc == 0:
            st["counts"][sub] = st["counts"].get(sub, 0) + 1
            if sub in STAGE: st["stage"] = STAGE[sub]
        else:
            st["failed"][sub] = st["failed"].get(sub, 0) + 1
        st["last"] = dict(sub=sub, exit=rc, seconds=int(float(secs)), at=time.strftime("%Y-%m-%dT%H:%M:%S"))
        if rc == 0:
            cp = os.path.join(folder, "caps_used.json")
            with Lock(cp):
                u = load(cp, {}); u[sub] = u.get(sub, 0) + 1; save(cp, u)
        st["caps"] = caps_view(folder)
        st["facts"] = facts(R)
        save(sp, st)


def cap(R, sub):
    folder = os.path.dirname(R); conf = caps_conf(folder)
    if sub not in conf: return 0
    used = load(os.path.join(folder, "caps_used.json"), {}).get(sub, 0)
    if used >= conf[sub]:
        print("ERROR CAP %s %d/%d used: %s/caps_used.json counts every %s that exited 0 in this folder (LAYOUT_CAPS / %s/caps.txt): "
              "stop and report where the board stands" % (sub, used, conf[sub], folder, sub, folder))
        return 3
    return 0


def frozen(R, sub):
    if sub in WRITES_BOARDS and load(os.path.join(R, "state.json"), {}).get("frozen"):
        print("ERROR FROZEN %s: %s would rewrite its boards; layout.sh fork %s <new run> to go on (layout.sh freeze %s off to unfreeze)"
              % (R, sub, os.path.basename(R), os.path.basename(R)))
        return 4
    return 0


def freeze(R, on="on"):
    sp = os.path.join(R, "state.json")
    with Lock(sp):
        st = load(sp, {}); st["frozen"] = on != "off"; save(sp, st)
    print("%s %s" % ("FROZEN" if st["frozen"] else "UNFROZEN", R))


def show(R):
    st = load(os.path.join(R, "state.json"), None)
    if st is None: print("no state.json in %s (it is written after the first subcommand on the run)" % R); return
    c = lambda d: " ".join("%s=%s" % kv for kv in sorted(d.items())) or "-"
    L = ["STATE %s stage=%s frozen=%s" % (os.path.basename(R), st.get("stage"), st.get("frozen"))]
    la = st.get("last")
    if la: L.append("last: %s exit %s %ss at %s" % (la["sub"], la["exit"], la["seconds"], la["at"]))
    L.append("counts: " + c(st.get("counts", {})) + ("  failed: " + c(st["failed"]) if st.get("failed") else ""))
    caps = st.get("caps") or caps_view(os.path.dirname(R))
    L.append("caps (folder): " + (" ".join("%s %d/%d" % (k, v["used"], v["cap"]) for k, v in caps.items()) or "none set"))
    F = st.get("facts", {})
    if "placecheck" in F: p = F["placecheck"]; L.append("placecheck: fail %d warn %d %s" % (p["fail"], p["warn"], " ".join(p["kinds"])))
    if "score" in F: s = F["score"]; L.append("score %s: opens %s drc %s loss %s W power_open %s" % (s["board"], s["opens"], s["drc"], s["loss_W"], s["power_open"]))
    if "gate" in F: g = F["gate"]; L.append("gate %s: %s failed %s not_run %s" % (g["board"], g["result"], ",".join(g["failed"]) or "-", ",".join(g["not_run"]) or "-"))
    if "look" in F: k = F["look"]; L.append("look %s: %s %s" % (k["dir"], k["verdict"], c(k["open"])))
    print("\n".join(L[:10]))


def lastline(log):
    try: lines = [l.rstrip() for l in open(log, errors="replace") if l.strip()]
    except OSError: lines = []
    return lines[-1] if lines else "(no output)"


def terse(log, sub, R, secs, rc):
    rc = int(rc); bad = []; keep = []
    for l in open(log, errors="replace"):
        l = l.rstrip()
        if BAD.match(l): bad.append(l.strip())
        elif SUMMARY.match(l.strip()): keep.append(l.strip())
    for l in bad[:12]: print(l)
    if len(bad) > 12: print("... %d more in %s" % (len(bad) - 12, log))
    for l in keep[-12:]: print(l)
    if rc == 0: print("OK %s %s %ss log=%s" % (sub, os.path.basename(R), secs, log))
    else: tail(log, sub, rc)


def tail(log, sub, rc):
    print("ERROR %s exit %s: %s log=%s" % (sub, rc, lastline(log), log))


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    cmd, R = a[0], os.path.abspath(a[1]) if len(a) > 1 and a[0] not in ("terse", "tail") else None
    if cmd == "update": update(R, *a[2:5])
    elif cmd == "cap": sys.exit(cap(R, a[2]))
    elif cmd == "frozen": sys.exit(frozen(R, a[2]))
    elif cmd == "freeze": freeze(R, *a[2:3])
    elif cmd == "show": show(R)
    elif cmd == "terse": terse(a[1], a[2], os.path.abspath(a[3]), a[4], a[5])
    elif cmd == "tail": tail(a[1], a[2], a[3])
    else: sys.exit(__doc__)
