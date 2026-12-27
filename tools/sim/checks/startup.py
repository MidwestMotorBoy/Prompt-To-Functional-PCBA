"""Start-up overshoot: large-signal averaged start from the input voltage with soft start, against output limits.

sim.json entry: the loop entry's fields ("model", "card", "parts", "fixed", "rload_fixed", "corners") plus
  "limits": {"vmax": "net_max:HV" | number, "vmax_soft": "ovlo_min" | number, "settle_frac": 0.01}
vmax is hard (a rating or the net's declared max_v); vmax_soft is a warning (e.g. the controller's over-voltage
lockout: reaching it stops switching for a moment, a nuisance, not a failure). "ovlo_min" = the lowest output at which
the card's over-voltage lockout can act. The soft-start capacitor is "css" in "parts". The end value must be within
settle_frac of the target (the start-up is long enough and the model settles).
"""
from simlib import runner
from simlib.design import card as load_card
from checks import loop as L
import importlib


def limit_value(x, d, c, p):
    if isinstance(x, (int, float)):
        return float(x), "%g" % x
    if x == "ovlo_min":
        v = c["ea"]["vref_v"]["min"] * (1 + c["ovlo_frac"]["min"]) * (1 + p["rtop"] / p["rbot"])
        return v, "%.4g (over-voltage lockout, lowest)" % v
    if str(x).startswith("net_max:"):
        n = x.split(":", 1)[1]
        v = d.constraints["nets"][n]["max_v"]
        return float(v), "%g (%s max_v)" % (v, n)
    return d.resolve(x), str(x)


def run(entry, d, deck_dir):
    c = load_card(entry["card"])
    m = importlib.import_module("models." + entry["model"])
    p0 = L.base_params(entry, d, c)
    lim = entry.get("limits", {})
    jobs, meta = [], {}
    for i, cn in enumerate(L.corners(entry, c)):
        p = L.corner_params(p0, cn, d, entry)
        name = "%s_%03d" % (entry.get("id", "startup"), i)
        jobs.append((name, m.deck(p, "startup")))
        meta[name] = (cn, p)
    res = runner.run_many(jobs, keep_dir=deck_dir, timeout=300)
    rows, label = [], entry.get("name", "startup")
    for name, (cn, p) in meta.items():
        r = res[name]
        if isinstance(r, Exception):
            raise runner.SimError("%s corner %s: %s" % (label, L.tag(cn), r))
        op, _ = r
        base = {"check": label, "corner": L.tag(cn), "deck": name + ".cir", "hard": True}
        vt = p["vout_target"]
        if "vmax" in lim:
            v, t = limit_value(lim["vmax"], d, c, p)
            rows.append(dict(base, metric="vout_peak_V", value=op["vmax"], limit=v, limit_text="< " + t,
                             margin=v - op["vmax"], **{"pass": op["vmax"] < v}))
        if "vmax_soft" in lim:
            v, t = limit_value(lim["vmax_soft"], d, c, p)
            rows.append(dict(base, metric="overshoot_vs_lockout", value=op["vmax"], limit=v, limit_text="< " + t,
                             margin=v - op["vmax"], hard=False, **{"pass": op["vmax"] < v}))
        sf = lim.get("settle_frac", 0.01)
        rows.append(dict(base, metric="settles", value=op["vend"], limit=vt, limit_text="%.4g +-%g%%" % (vt, 100 * sf),
                         margin=sf * vt - abs(op["vend"] - vt), **{"pass": abs(op["vend"] - vt) <= sf * vt},
                         note="soft start %.3g s; peak current %.3g A" % (op.get("tss", 0), op.get("ipkmax", 0))))
    return rows
