"""Bring-up plan gate: does the stored plan cover the board and stay inside the part ratings?

Errors (exit 1):
  stale      the plan was made from another netlist, constraints or hints than the design has now
  ceiling    a source's nominal voltage or OVP is above its safe ceiling, or a stage supply sets more than the ceiling
  coverage   a rail has no unpowered resistance check or no voltage check in any powered stage
  hv         a hazardous-voltage net (above 60 V DC) is measured in a check not marked hazardous, or there is no HV rule
  analysis   the analysis itself reported an error finding
Warnings (printed, exit 0):
  feeds      a check names no design decision it feeds
  floating   an enable or gate floats with blank firmware (its rail's state is a guess)
  unverified a source ceiling rests on a limit marked UNVERIFIED
  nohints    the design has no bringup/hints.json, so blank-firmware behaviour of every IC is taken from the netlist alone
"""
import json, os

from design import Design
from plan import SELV_V, sha, limits_sha


def gate(ddir):
    d = Design(ddir)
    p = json.load(open(os.path.join(d.dir, "bringup", "plan.json")))
    err, warn = [], []
    for k, path in (("netlist", "out/netlist.json"), ("constraints", "out/constraints.json"), ("hints", "bringup/hints.json")):
        if p["inputs"].get(k) != sha(os.path.join(d.dir, path)):
            err.append(f"stale: {k} changed since the plan was made; regenerate it")
    if p["inputs"].get("limits") != limits_sha(d.dir):
        err.append("stale: limits changed since the plan was made; regenerate it")
    for s in p["sources"]:
        if s.get("role"):
            continue
        c = s.get("ceiling_v")
        if c is None:
            err.append(f"ceiling: source {s['id']} has no ceiling (no part rating on the nets it reaches)")
        if c is not None:
            if s["v"] > c:
                err.append(f"ceiling: source {s['id']} nominal {s['v']} V is above its ceiling {c} V")
            if s.get("ovp_v") and s["ovp_v"] > c + 1e-9:
                err.append(f"ceiling: source {s['id']} OVP {s['ovp_v']} V is above its ceiling {c} V")
        if s.get("unverified_limits"):
            warn.append(f"unverified: source {s['id']} ceiling uses {', '.join(s['unverified_limits'])}")
    srcs = {s["net"]: s for s in p["sources"] if not s.get("role")}
    for c in p["checks"]:
        sup = c.get("supply")
        if sup and sup["net"] in srcs and srcs[sup["net"]].get("ceiling_v") is not None and sup["v"] > srcs[sup["net"]]["ceiling_v"]:
            err.append(f"ceiling: {c['id']} sets {sup['net']} to {sup['v']} V, above the ceiling {srcs[sup['net']]['ceiling_v']} V")
        if not c.get("feeds"):
            warn.append(f"feeds: {c['id']} ({c['what']}) feeds no decision")
    have_r = {c["id"].split(".R.", 1)[1] for c in p["checks"] if ".R." in c["id"] and c["kind"] == "r"}
    have_v = {c["id"].split(".V.", 1)[1].split(".")[0] for c in p["checks"] if ".V." in c["id"]} | set(srcs)
    for n in d.rails:
        if n not in have_r:
            err.append(f"coverage: rail {n} has no unpowered resistance check")
        if n not in have_v:
            err.append(f"coverage: rail {n} has no voltage check in any powered stage")
    hv = {n for n, v in d.netcons.items() if (v.get("max_v") or 0) > SELV_V}
    if hv:
        if not any("hazardous voltage" in h["rule"] for h in p["hazards"]):
            err.append("hv: the board has nets above 60 V and no hazardous-voltage rule")
        for c in p["checks"]:
            nets = {c.get("net")} & hv
            if nets and not c.get("hazardous"):
                err.append(f"hv: {c['id']} measures {', '.join(sorted(nets))} and is not marked hazardous")
    for f in p["findings"]:
        if f["level"] == "error":
            err.append("analysis: " + f["text"])
        elif f["level"] == "warn":
            warn.append(("floating: " if "floats" in f["text"] else "analysis: ") + f["text"])
    if not d.hints:
        warn.append("nohints: no bringup/hints.json; blank-firmware behaviour is from the netlist alone")
    if d.hints.get("skip_checks"):
        warn.append(f"skipped: {len(d.hints['skip_checks'])} generated checks are left out by hints.json skip_checks")
    seen = set()
    warn = [w for w in warn if not (w in seen or seen.add(w))]
    return err, warn
