"""Switching-transient stress benches: switch-node / diode peaks at turn-off, input hot-plug inrush.

Each sim.json entry names one bench ("bench": "switch_node" | "hotplug") and is run over the product of its corners.
Short transient windows only (a few switching cycles started from the averaged operating point; a few hundred us of
hot-plug), so every deck runs in seconds. Startup overshoot belongs to the averaged model (kind "startup").

Values in an entry: a number, anything Design.resolve() reads ('R207', 'C208+C209+C210', 'LT3757.INTVCC'),
{"ref": <that>, "scale": k} (e.g. a limits fact in pF: scale 1e-12), or "limits:<part>/<key>/<key>..." (a path into a
limits file, e.g. "limits:TVS diodes/standoff/SMBJ16A/clamp_v"). A rating is "PART:PIN" (the abs_max row of limits/PART
that lists PIN), a capacitor reference (its value string's voltage, '10u 50V' -> 50) or a number.
A corner list holds plain values or {"v": value, "label": "why"}.

switch_node entry (see designs/hvboost/sim.json for a full one):
  "parts": {"L", "rs", "rgate", "cout", "cin"}          netlist references
  "fet":   {"rating", "rds_on", "vth", "vplat", "iplat", "cgs", "cgdmax", "cgdmin", "cgd_a", "rg_int",
            "coss" (corner list, F) or "coss_curve" [[V, F], ...], "status"}
  "diode": {"rating", "vf", "if", "n", "rs", "cj0", "vj", "m", "tt", "status"}
  "drive": {"vdrv", "rdrv", "tedge"}
  "op":    {"fs", "iout", "esr_out", "dcr", "cpar_l", "ncyc"}
  "corners": {"vin": [...], "vout": [...], "lloop": [...], "coss": [...], "ipk": [...]}
           ipk values: a number (A), {"current_limit": "<VSENSE fact>"} (V / rs) or {"load": A, "eff": 0.8}
  "limits": {"vds_derate": 0.8, "vr_derate": 0.8, "overshoot_aim_v": 35}
hotplug entry:
  "node", "source": {"rsrc", "tedge"}, "cable": {"R"}, "fuse": {"ref", "r", "i2t_a2s" (optional limit)},
  "caps": [{"ref", "esr", "esl", "derate"}]   (esr "corner" takes corners["esr_<ref>"]),
  "tvs": {"ref", "vc", "ipp", "status"} with corners["tvs_bv"], "precharge": {"L", "dcr", "cout", "diode": {...}},
  "ratings": [{"what", "rating"}]  (+ every capacitor on the node with a voltage in its value, automatically),
  "corners": {"vin", "lcable", "esr_<ref>", "tvs_bv"}, "window_s", "tmax_s", "limits": {"derate": 1.0}
"""
import itertools, json, math, os, re
from simlib import runner
from models import sw_node, hotplug


# ---------------------------------------------------------------- values, ratings, corners
def val(d, x):
    if x is None:
        return None
    if isinstance(x, dict) and "ref" in x:
        return val(d, x["ref"]) * float(x.get("scale", 1.0))
    if isinstance(x, str) and x.startswith("limits:"):
        path = x[len("limits:"):].split("/")
        node = d.limits[path[0]]
        for k in path[1:]:
            node = node[k]
        return float(node["value"] if isinstance(node, dict) else node)
    return d.resolve(x)


def cap_voltage(d, ref):
    v = d.netlist["comps"][ref]["value"]
    m = re.search(r"(\d+(?:\.\d+)?)\s*V\b", v)
    return float(m.group(1)) if m else None


def rating(d, x):
    """-> (volts, source text)."""
    if isinstance(x, (int, float)):
        return float(x), "given"
    s = str(x)
    if ":" in s and not s.startswith("limits:"):
        part, pin = s.split(":", 1)
        lim = d.limits.get(part)
        if lim is None:
            raise runner.SimError("no limits file for part %s" % part)
        for row in lim.get("abs_max", []):
            if pin in row.get("pins", []):
                return float(row["max_v"]), "limits/%s %s abs max%s" % (
                    part, pin, " (UNVERIFIED)" if "UNVERIFIED" in row.get("quote", "") else "")
        raise runner.SimError("limits/%s has no abs_max row for pin %s" % (part, pin))
    if s in d.netlist["comps"]:
        v = cap_voltage(d, s)
        if v is None:
            raise runner.SimError("%s value %r has no voltage rating" % (s, d.netlist["comps"][s]["value"]))
        return v, "%s value '%s'" % (s, d.netlist["comps"][s]["value"])
    return val(d, x), "given"


def unverified(d, part):
    lim = d.limits.get(part)
    return lim is not None and "UNVERIFIED" in json.dumps(lim)


def corner_items(spec):
    keys, lists = [], []
    for k, v in spec.items():
        keys.append(k)
        lists.append([x if isinstance(x, dict) and "v" in x else {"v": x} for x in v])
    for combo in itertools.product(*lists):
        yield dict(zip(keys, combo))


def label(cn):
    out = []
    for k, x in cn.items():
        v = x["v"]
        if isinstance(v, (int, float)):
            vs = "%.3g" % v
        elif isinstance(v, dict):
            vs = ",".join("%s=%s" % kv for kv in v.items())
        else:
            vs = str(v)
        out.append("%s=%s" % (k, x.get("label") or vs))
    return " ".join(out)


def row(base, metric, value, limit, limit_text, ok, hard, margin, note=""):
    r = dict(base, metric=metric, value=value, limit=limit, limit_text=limit_text, hard=hard, margin=margin)
    r["pass"] = ok
    if note:
        r["note"] = note
    return r


# ---------------------------------------------------------------- switch node
def _ipk(d, spec, p, iout):
    if not isinstance(spec, dict):
        return val(d, spec), "given"
    if "current_limit" in spec:
        vs = val(d, spec["current_limit"])
        return vs / p["rs"], "current limit %.3g V / %.3g ohm" % (vs, p["rs"])
    if "load" in spec:
        eff = spec.get("eff", 0.8)
        pin = p["vout"] * spec["load"] / eff
        # DCM boost: input energy per cycle 0.5 L Ipk^2 Vout/(Vout-Vin)
        ipk = math.sqrt(2 * pin * (p["vout"] - p["vin"]) / (p["L"] * p["fs"] * p["vout"]))
        return ipk, "load %.3g A at eff %.2f" % (spec["load"], eff)
    raise runner.SimError("ipk corner %r not understood" % (spec,))


def switch_node(entry, d, deck_dir):
    pr, fet, dio, drv, op = (entry.get(k, {}) for k in ("parts", "fet", "diode", "drive", "op"))
    lim = entry.get("limits", {})
    base_p = {
        "L": val(d, pr["L"]), "rs": val(d, pr["rs"]), "rgate": val(d, pr["rgate"]), "cout": val(d, pr["cout"]),
        "cin": val(d, pr.get("cin", 10e-6)), "fs": val(d, op["fs"]), "esr_out": op.get("esr_out", 0.005),
        "dcr": op.get("dcr", 0.0), "cpar_l": op.get("cpar_l", 0.0), "ncyc": op.get("ncyc", 2),
        "rds_on": val(d, fet["rds_on"]), "vth": val(d, fet["vth"]), "vplat": val(d, fet["vplat"]),
        "iplat": val(d, fet["iplat"]), "cgs": val(d, fet["cgs"]), "cgdmax": val(d, fet["cgdmax"]),
        "cgdmin": val(d, fet["cgdmin"]), "cgd_a": fet.get("cgd_a", 1.0), "rg_int": val(d, fet.get("rg_int", 0)),
        "coss_curve": fet.get("coss_curve"),
        "d_vf": val(d, dio["vf"]), "d_if": val(d, dio.get("if", 1.0)), "d_n": dio.get("n", 2.0),
        "d_rs": dio.get("rs", 0.1), "d_cj0": val(d, dio.get("cj0", 0)), "d_vj": dio.get("vj", 0.7),
        "d_m": dio.get("m", 0.5), "d_tt": val(d, dio.get("tt", 0)), "d_bv": dio.get("bv", 1e4),
        "vdrv": val(d, drv["vdrv"]), "rdrv": val(d, drv.get("rdrv", 1.0)), "tedge": val(d, drv.get("tedge", 2e-9)),
    }
    if "coss" in fet and not isinstance(fet["coss"], list):
        base_p["coss"] = val(d, fet["coss"])
    vds_max, vds_src = rating(d, fet["rating"])
    vr_max, vr_src = rating(d, dio["rating"])
    kv, kr = lim.get("vds_derate", 0.8), lim.get("vr_derate", 0.8)
    aim = lim.get("overshoot_aim_v")
    fnote = fet.get("status", "") + (" FET limits file has UNVERIFIED entries." if fet.get("part") and unverified(d, fet["part"]) else "")
    dnote = dio.get("status", "") + (" Diode limits file has UNVERIFIED entries." if dio.get("part") and unverified(d, dio["part"]) else "")
    iout = op.get("iout")
    corners = dict(entry.get("corners", {}))
    if "coss" not in corners and isinstance(fet.get("coss"), list):
        corners["coss"] = fet["coss"]
    jobs, meta = [], {}
    for i, cn in enumerate(corner_items(corners)):
        p = dict(base_p)
        for k, x in cn.items():
            if k != "ipk":
                p[k] = val(d, x["v"])
        if "coss" not in p and not p.get("coss_curve"):
            raise runner.SimError("switch_node: no coss (fet.coss or corners.coss)")
        p["rload"] = p["vout"] / iout if iout else 1e9
        ipk_spec = cn.get("ipk", {"v": entry.get("ipk", {"load": iout or 0.0})})["v"]
        p["ipk"], ipk_src = _ipk(d, ipk_spec, p, iout)
        name = "%s_%03d" % (entry.get("id", "sw"), i)
        jobs.append((name, sw_node.deck(p)))
        meta[name] = (cn, p, ipk_src)
    res = runner.run_many(jobs, keep_dir=deck_dir, files=["vds.txt"])
    rows, lab = [], entry.get("name", "switch node")
    for name, (cn, p, ipk_src) in meta.items():
        r = res[name]
        if isinstance(r, Exception):
            raise runner.SimError("%s corner %s: %s" % (lab, label(cn), r))
        o, _ = r
        T = 1 / p["fs"]
        t_off = (p["ncyc"] - 1) * T + o["ton"]
        f_ring, _, _ = sw_node.ring_frequency(o["_files"]["vds.txt"], t_off - 2 * p["tedge"], p["vout"])
        base = {"check": lab, "corner": label(cn), "deck": name + ".cir"}
        common = "Lloop %.3g nH, Coss %s, Ipk %.3g A (%s); the hot loop is lumped between the FET die and the output cap." % (
            p["lloop"] * 1e9, ("%.3g pF" % (p["coss"] * 1e12)) if p.get("coss") else "curve fit", o["ipk"], ipk_src)
        vl = kv * vds_max
        rows.append(row(base, "vds_peak_V", o["vds_pk"], vl, "< %.3g (%.2f x %.0f V, %s)" % (vl, kv, vds_max, vds_src),
                        o["vds_pk"] < vl, True, vl - o["vds_pk"], (common + " " + fnote).strip()))
        ov = o["vds_pk"] - p["vout"]
        if aim is not None:
            rows.append(row(base, "overshoot_V", ov, aim, "<= %.3g (ring aim; vds peak - vout, includes Vf)" % aim,
                            ov <= aim, False, aim - ov, (common + " " + fnote).strip()))
        vl2 = kr * vr_max
        rows.append(row(base, "diode_vr_peak_V", o["vr_pk"], vl2,
                        "< %.3g (%.2f x %.0f V, %s)" % (vl2, kr, vr_max, vr_src), o["vr_pk"] < vl2, True,
                        vl2 - o["vr_pk"], dnote.strip()))
        rows.append(row(base, "ring_freq_Hz", f_ring, None, "information", None, False, None,
                        "hand 1/(2 pi sqrt(Lloop Coss)) = %.3g Hz" % sw_node.ring_estimate(p) if p.get("coss") else ""))
        capped = (not p.get("ton")) and sw_node.ton_for_ipk(p)[1]
        rows.append(row(base, "ipk_A", o["ipk"], p["ipk"], "information (target %.3g A)" % p["ipk"], None, False, None,
                        "on-time %.3g us%s" % (o["ton"] * 1e6, " (capped: the target is not reachable in one "
                                               "discontinuous cycle at this input; the bench turns off lower)" if capped else "")))
    return rows


# ---------------------------------------------------------------- hot-plug
def hotplug_bench(entry, d, deck_dir):
    src, cab, fuse, tvs, pre = (entry.get(k) or {} for k in ("source", "cable", "fuse", "tvs", "precharge"))
    lim = entry.get("limits", {})
    derate = lim.get("derate", 1.0)
    node = entry["node"]
    on_node = sorted({ref for ref, _ in d.netlist["nets"][node]})
    # ratings: explicit ones, then every capacitor on the node with a voltage in its value
    rat = []
    for x in entry.get("ratings", []):
        v, s = rating(d, x["rating"])
        rat.append((x.get("what", str(x["rating"])), v, s))
    covered = {x.get("ref") for x in entry.get("ratings", []) if x.get("ref")}
    for ref in on_node:
        if d.netlist["comps"][ref]["lib"].startswith("Device:C") and cap_voltage(d, ref):
            v, s = rating(d, ref)
            rat.append(("%s rating" % ref, v, s)); covered.add(ref)
    uncovered = [r for r in on_node if r not in covered]
    caps_cfg = entry["caps"]
    pre_p = None
    if pre:
        dd = pre.get("diode", {})
        pre_p = {"L": val(d, pre["L"]), "dcr": pre.get("dcr", 0.1), "cout": val(d, pre["cout"]),
                 "is": sw_node.diode_is(dd.get("vf", 1.0), dd.get("if", 1.0), 2.0, 0.15), "rload": pre.get("rload", 1e9)}
    jobs, meta = [], {}
    for i, cn in enumerate(corner_items(entry.get("corners", {}))):
        g = {k: val(d, x["v"]) for k, x in cn.items()}
        caps = []
        for c in caps_cfg:
            esr = c.get("esr", 0.0)
            esr = g["esr_" + c["ref"]] if esr == "corner" else val(d, esr)
            caps.append({"c": d.value(c["ref"]) * c.get("derate", 1.0), "esr": esr, "esl": c.get("esl", 0.0)})
        tv = None
        if tvs:
            bv = g.get("tvs_bv", val(d, tvs.get("bv", 0)))
            vc, ipp = val(d, tvs["vc"]), val(d, tvs["ipp"])
            ibv = tvs.get("ibv", 1e-3)
            # the diode model adds vt ln(I/ibv) above bv: take it out so that the model passes (ipp, vc)
            tv = {"bv": bv, "rs": max((vc - bv - 0.025865 * math.log(ipp / ibv)) / ipp, 1e-3), "ibv": ibv}
        p = {"vin": g["vin"], "tedge": src.get("tedge", 1e-7), "t0": 1e-6, "rsrc": src.get("rsrc", 0.01),
             "rcable": g.get("rcable", val(d, cab.get("R", 0.05))), "lcable": g.get("lcable", val(d, cab.get("L", 1e-6))),
             "rfuse": fuse.get("r", 0.0), "caps": caps, "tvs": tv, "pre": pre_p, "rload": entry.get("rload", 0),
             "tstop": entry.get("window_s", 300e-6), "tmax": entry.get("tmax_s", 20e-9)}
        name = "%s_%03d" % (entry.get("id", "hp"), i)
        jobs.append((name, hotplug.deck(p)))
        meta[name] = (cn, p)
    res = runner.run_many(jobs, keep_dir=deck_dir, files=["hp.txt"])
    rows, lab = [], entry.get("name", "hot-plug")
    tnote = tvs.get("status", "")
    for name, (cn, p) in meta.items():
        r = res[name]
        if isinstance(r, Exception):
            raise runner.SimError("%s corner %s: %s" % (lab, label(cn), r))
        o, _ = r
        base = {"check": lab, "corner": label(cn), "deck": name + ".cir"}
        vpk = o["vnode_pk"]
        for what, v, s in rat:
            vl = derate * v
            rows.append(row(dict(base, part=what), "%s_peak_V" % node, vpk, vl,
                            "< %.3g (%s: %s)" % (vl, what, s), vpk < vl, True, vl - vpk,
                            ("not covered by a rating row: %s. " % ", ".join(uncovered) if uncovered else "") + tnote))
        rows.append(row(base, "inrush_peak_A", o["icab_pk"], None, "information", None, False, None,
                        "cable %.3g uH %.3g ohm + fuse %.3g ohm" % (p["lcable"] * 1e6, p["rcable"], p["rfuse"])))
        fl = fuse.get("i2t_a2s")
        rows.append(row(base, "i2t_A2s", o["i2t"], fl, ("<= %.3g (fuse)" % fl) if fl else
                        "information (fuse %s not chosen)" % fuse.get("ref", ""), (o["i2t"] <= fl) if fl else None,
                        False, (fl - o["i2t"]) if fl else None, "over the %.0f us window" % (p["tstop"] * 1e6)))
        if tvs:
            ipp = val(d, tvs["ipp"])
            rows.append(row(base, "tvs_peak_A", o["itvs_pk"], ipp, "<= %.3g (Ipp at Vc)" % ipp, o["itvs_pk"] <= ipp,
                            False, ipp - o["itvs_pk"], tnote))
        if pre_p:
            rows.append(row(base, "precharge_out_peak_V", o["vout_pk"], None, "information", None, False, None,
                            "the stage's output caps charge through the inductor and diode at plug-in (converter off)"))
    return rows


BENCHES = {"switch_node": switch_node, "hotplug": hotplug_bench}


def run(entry, d, deck_dir):
    b = entry.get("bench")
    if b not in BENCHES:
        raise runner.SimError("stress entry %s: bench %r not one of %s" % (entry.get("name"), b, sorted(BENCHES)))
    return BENCHES[b](entry, d, deck_dir)
