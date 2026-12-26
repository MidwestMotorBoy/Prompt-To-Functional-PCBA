"""Loop stability of a regulator over its corners: phase margin, gain margin and crossover from an averaged model.

sim.json entry:
 {"kind": "loop", "name": "boost loop", "model": "boost_pcm_dcm", "card": "LT3757",
  "parts": {"L": "L201", "rs": "R207", "rc": "R204", "cc": "C206", "cout": "C208+C209+C210",
            "rtop": "R209+R210+R211", "rbot": "R212"},
  "fixed": {"fs": 100e3, "esr": 0.005},
  "corners": {"vin": [9, 12, 16], "iload": [0.025, 0], "cout_derate": [1.0, 0.33], "gm": "card", "ro": "card",
              "A": "card", "sramp": "card"},
  "rload_fixed": "R213+R214||...",        # on-board loads that are always there, in ohm
  "limits": {"pm_deg": 45, "gm_db": 10, "fc_max_frac_fs": 0.1}}
Corners are the full product of the lists. "card" takes the controller card's spread (min/typ/max or spread_policy).
Any other model parameter (css, ss_mode, ilim, vramp, type III parts r2 c1 c2 r3 c3 ...) goes in "parts" (a part
reference) or "fixed" (a number); a voltage-mode card puts its ramp and amplifier figures under "model_params".
A model whose validity() reports qp (peak current mode in CCM) also gets a qp_fs2 row (limit "qp_max", default 2).
"""
import itertools, json, math
from simlib import runner, loop as loopfig
from simlib.design import card as load_card
import importlib


def card_values(c, key):
    """The corner values the card gives for one parameter (typ first)."""
    ea, cs, sp = c.get("ea", {}), c.get("current_sense", {}), c.get("spread_policy", {})
    if key == "gm":
        t = ea["gm_s"]["typ"]; m = sp.get("gm_s", [1, 1]); return [t, t * m[0], t * m[1]]
    if key == "ro":
        t = ea["ro_ohm"]["typ"]; m = sp.get("ro_ohm", [1, 1]); return [t, t * m[0], t * m[1]]
    if key == "A":
        t = cs["vc_gain"]["typ"]; m = sp.get("vc_gain", [1, 1]); return [t, t * m[0], t * m[1]]
    if key == "sramp":
        r = cs.get("slope_ramp_v_per_period", {}); rng = r.get("assumed_range") or [r.get("typ", 0) or 0] * 2
        return sorted(set(rng))                      # V per period; converted to V/s with fs below
    if key == "vref":
        v = ea["vref_v"]; return [v["typ"], v["min"], v["max"]]
    raise KeyError(key)


def base_params(entry, d, c):
    p = {}
    for k, ref in entry.get("parts", {}).items():
        p[k] = d.resolve(ref)
    p.update(entry.get("fixed", {}))
    ea, cs = c["ea"], c.get("current_sense")
    if ea.get("gm_s"): p.setdefault("gm", ea["gm_s"]["typ"])
    if ea.get("ro_ohm"): p.setdefault("ro", ea["ro_ohm"]["typ"])
    p.setdefault("vref", ea["vref_v"]["typ"])
    if cs:                                           # peak current mode only; a voltage-mode card has none
        p.setdefault("A", cs["vc_gain"]["typ"]); p.setdefault("vc0", cs.get("vc_offset_v", {}).get("assumed", 0.7))
        p.setdefault("vlim", cs["vlimit_v"]["typ"])
    for k, v in c.get("model_params", {}).items():   # e.g. vramp, vvalley, aol, gbw for a voltage-mode card
        p.setdefault(k, v["typ"] if isinstance(v, dict) else v)
    p.setdefault("isrc", ea.get("source_a", {}).get("typ", 1))
    p.setdefault("isnk", ea.get("sink_a", {}).get("typ", 1)); p.setdefault("cp", 0.0)
    p.setdefault("esr", 0.005); p.setdefault("sramp", 0.0)
    ov = c.get("ovlo_frac", {}); p.setdefault("ovlo", ov.get("typ", 1.0))
    ss = c.get("soft_start", {})
    p.setdefault("iss", ss.get("i_a", {}).get("typ", 10e-6)); p.setdefault("vss_full", ss.get("v_full", {}).get("typ", 1.25))
    p.setdefault("vclamp_off", ss.get("vc_clamp_offset_v", {}).get("assumed", 0.0))
    return p



def corners(entry, c):
    spec = entry.get("corners", {})
    keys, lists = [], []
    for k, v in spec.items():
        vals = card_values(c, k) if v == "card" else list(v)
        # typ is listed first by card_values; keep min and max only (typ lies between) unless it is the only value
        if v == "card" and len(vals) == 3:
            vals = [vals[1], vals[2]]
        keys.append(k); lists.append(vals)
    for combo in itertools.product(*lists):
        yield dict(zip(keys, combo))


def corner_params(p0, cn, d, entry):
    p = dict(p0)
    for k, v in cn.items():
        if k == "cout_derate":
            p["cout"] = p0["cout"] * v
        elif k == "iload":
            pass
        elif k == "sramp":
            p["sramp"] = v * p0["fs"]
        else:
            p[k] = v
    vt = entry.get("vout_target") or p0["vref"] * (1 + p0["rtop"] / p0["rbot"])
    fixed = d.resolve(entry["rload_fixed"]) if entry.get("rload_fixed") else 1e15
    divider = p["rtop"] + p["rbot"]
    il = cn.get("iload", entry.get("iload", 0))
    loads = [fixed, divider] + ([vt / il] if il else [])
    p["rload"] = 1.0 / sum(1.0 / x for x in loads)
    p["rload"] = 1.0 / (1.0 / p["rload"] - 1.0 / divider)      # the deck has the divider itself
    p["vout_target"] = vt
    return p


def tag(cn):
    return " ".join("%s=%s" % (k, ("%.3g" % v) if isinstance(v, float) else v) for k, v in cn.items())


def run(entry, d, deck_dir):
    c = load_card(entry["card"])
    m = importlib.import_module("models." + entry["model"])
    p0 = base_params(entry, d, c)
    lim = entry.get("limits", {})
    pm_min, gm_min = lim.get("pm_deg", 45), lim.get("gm_db", 10)
    fc_frac = lim.get("fc_max_frac_fs", 0.1)
    jobs, meta = [], {}
    for i, cn in enumerate(corners(entry, c)):
        p = corner_params(p0, cn, d, entry)
        name = "%s_%03d" % (entry.get("id", entry["model"]), i)
        jobs.append((name, m.deck(p, "loop")))
        meta[name] = (cn, p)
    res = runner.run_many(jobs, keep_dir=deck_dir, files=["loop.txt"])
    rows = []
    label = entry.get("name", "loop")
    for name, (cn, p) in meta.items():
        r = res[name]
        if isinstance(r, Exception):
            raise runner.SimError("%s corner %s: %s" % (label, tag(cn), r))
        op, _ = r
        f = loopfig.figures(op["_files"]["loop.txt"])
        val = m.validity(p, op)
        ct = tag(cn)
        base = {"check": label, "corner": ct, "deck": name + ".cir"}
        vt = p["vout_target"]
        rows.append(dict(base, metric="vout_V", value=op["vout"], limit=vt, limit_text="%.4g +-1%%" % vt,
                         pass_=None))
        rows[-1]["pass"] = abs(op["vout"] - vt) <= 0.01 * vt
        rows[-1]["margin"] = 0.01 * vt - abs(op["vout"] - vt)
        if val.get("qp") is not None:
            qmax = lim.get("qp_max", 2.0)
            rows.append(dict(base, metric="qp_fs2", value=val["qp"], limit=qmax, limit_text="<= %g (fs/2 peaking)" % qmax,
                             margin=qmax - val["qp"], hard=True,
                             note="quality factor of the sampling double pole at fs/2: above about 2 the loop rings at half the switching frequency (subharmonic)"))
            rows[-1]["pass"] = val["qp"] <= qmax
        rows.append(dict(base, metric="model_valid", value=round(val.get("dcm_margin", val.get("ccm_margin", val.get("margin", 0))), 3),
                         limit=0, limit_text="valid", pass_=None, note=val.get("why")))
        rows[-1]["pass"] = bool(val["valid"]); rows[-1]["margin"] = rows[-1]["value"]
        pm = f["pm_deg"]
        rows.append(dict(base, metric="pm_deg", value=pm, limit=pm_min, limit_text=">= %g" % pm_min,
                         margin=(pm - pm_min) if pm is not None else -999, fc_hz=f["fc_hz"], n_cross=f["n_cross"]))
        rows[-1]["pass"] = pm is not None and pm >= pm_min and f.get("pm_min_deg", pm) >= pm_min
        g = f["gm_db"]
        rows.append(dict(base, metric="gm_db", value=g, limit=gm_min,
                         limit_text=">= %g (none = no -180 crossing below %.3g Hz)" % (gm_min, f["f_stop"]),
                         margin=(g - gm_min) if g is not None else 999))
        rows[-1]["pass"] = g is None or g >= gm_min
        fmax = fc_frac * p["fs"]
        rows.append(dict(base, metric="fc_Hz", value=f["fc_hz"], limit=fmax, limit_text="<= %.3g" % fmax,
                         margin=(fmax - f["fc_hz"]) if f["fc_hz"] else -999))
        rows[-1]["pass"] = f["fc_hz"] is not None and f["fc_hz"] <= fmax
        for r_ in rows[-6:]:
            r_.pop("pass_", None)
            r_.setdefault("hard", True)
    return rows
