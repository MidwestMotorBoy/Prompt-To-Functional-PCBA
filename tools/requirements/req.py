#!/usr/bin/env python3
"""req.py: the requirements stage's code gate and compiler.

  req.py coverage <requirements.yaml>            slot map (Clear / Partial / Missing) and the ranked open slots
  req.py gate     <requirements.yaml> [--draft]  every check; exit 1 on any failure
  req.py emit     <requirements.yaml> <design dir> [--write]
                                                 budgets.json / mech.json keys the requirements own; without
                                                 --write prints the diff against the files already there
  req.py summary  <requirements.yaml> [--out=summary.md]
                                                 the one-page sign-off summary for the owner

`--draft` runs the consistency and budget checks but not the sign-off checks (open, assumed, missing slots
become warnings). Use it while the dialogue is still going; the stage gate is the run without it.

Format of requirements.yaml: tools/requirements/README.md. Slot list: tools/requirements/slots.yaml.
Only PyYAML is needed (no KiCad).
"""
import json, math, os, re, sys, datetime

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))

UNITS = {"V", "A", "W", "mA", "uA", "mV", "kV", "Hz", "kHz", "MHz", "C", "K", "mm", "mm2", "oz", "%", "ohm",
         "mohm", "kohm", "uF", "nF", "pF", "uH", "nH", "s", "ms", "us", "ns", "USD", "pcs", "bit", "SPS", "nVrms",
         "uVrms", "mVpp", "dB", "layers", "m", "g", "Vrms", "J", "mJ", "W/K", "K/W", "ppm", "LSB", "count"}
SOURCES = {"stated", "default-accepted", "derived", "assumed"}
STATUSES = {"open", "agreed", "waived"}
METHODS = {"analysis", "simulation", "solver", "bench", "inspection", "gate"}
VAGUE = ["small", "low noise", "low-noise", "fast", "quickly", "about", "approximately", "approx", "roughly",
         "adequate", "sufficient", "robust", "reasonable", "as needed", "as required", "etc", "user-friendly",
         "minimal", "high quality", "tbd", "tbc", "and/or", "if possible", "as appropriate", "some", "several"]
EARS = re.compile(r"^(when|while|if|where|the)\b", re.I)
ID_RE = re.compile(r"^[A-Z]{2,6}-\d{3}$")

# Natural convection plus radiation from both faces of a bare FR-4 board in still air, W/(m2 K). 10-15 is the
# usual range for a horizontal board; 12 is the middle. A board-average rise only: hot spots come later from
# the thermal model on real copper (tools/layout thermal), which is why the per-part check is separate.
H_STILL_AIR = 12.0
H_FAN = 30.0

class Report:
    def __init__(self):
        self.lines = []; self.fails = 0; self.warns = 0; self.open_ids = []
    def ok(self, what, msg): self.lines.append(("PASS", what, msg))
    def fail(self, what, msg): self.lines.append(("FAIL", what, msg)); self.fails += 1
    def warn(self, what, msg): self.lines.append(("WARN", what, msg)); self.warns += 1
    def info(self, what, msg): self.lines.append(("INFO", what, msg))
    def dump(self):
        for tag, what, msg in self.lines:
            print("%-4s %-22s %s" % (tag, what, msg))
        print("gate: %s (%d failures, %d warnings)" % ("PASS" if not self.fails else "FAIL", self.fails, self.warns))

def load(path):
    try:
        doc = yaml.safe_load(open(path))
    except yaml.YAMLError as e:
        raise SystemExit("%s: YAML does not parse: %s\nA text with ': ' in it must be quoted, or written as a "
                         "block (text: >)." % (path, str(e).splitlines()[0] + " " + " ".join(str(e).splitlines()[1:3])))
    if not isinstance(doc, dict):
        raise SystemExit("%s: not a mapping" % path)
    doc.setdefault("requirements", [])
    return doc

def load_slots():
    return yaml.safe_load(open(os.path.join(HERE, "slots.yaml")))["slots"]

def mandatory(slot, tags):
    st = slot.get("tags", ["all"])
    return "all" in st or any(t in tags for t in st)

def reqs_by_id(doc):
    return {r.get("id"): r for r in doc["requirements"]}

def slot_state(doc, slots):
    """Clear: an agreed or waived requirement covers the slot. Partial: covered only by open or assumed ones.
    Missing: nothing names the slot. A requirement's slot may be a sub-slot (load.hv covers load)."""
    state = {}
    for name in slots:
        rs = [r for r in doc["requirements"] if str(r.get("slot", "")) == name or str(r.get("slot", "")).startswith(name + ".")]
        if not rs:
            state[name] = ("Missing", [])
        elif all(r.get("status") in ("agreed", "waived") and r.get("source") != "assumed"
                 for r in rs if r.get("priority", "must") == "must"):
            state[name] = ("Clear", rs)
        else:
            state[name] = ("Partial", rs)
    return state

def ranked_open(doc, slots):
    tags = doc.get("tags", [])
    st = slot_state(doc, slots); out = []
    # Goal and constraint questions lose value fast when asked late, so they get a weight, but impact still
    # leads: a goal slot of impact 2 does not jump a constraint slot of impact 5.
    phase_w = {"goal": 1.3, "constraint": 1.15, "detail": 1.0}
    for name, (s, rs) in st.items():
        if s == "Clear" or not mandatory(slots[name], tags):
            continue
        unc = 1.0 if s == "Missing" else 0.5
        score = slots[name].get("impact", 1) * unc * phase_w.get(slots[name].get("phase"), 1.0)
        out.append((0, score, name, s, rs))
    out.sort(key=lambda t: (-t[1], t[2]))
    return out

# ---------------------------------------------------------------- checks on single requirements

def check_value(r, rep):
    v = r.get("value")
    if v is None:
        return
    if not isinstance(v, dict):
        rep.fail(r["id"], "value must be a mapping {min, typ, max, unit}"); return
    unit = v.get("unit")
    if unit not in UNITS:
        rep.fail(r["id"], "unit %r not known (add it to UNITS in req.py if it is real)" % unit)
    nums = {k: v[k] for k in ("min", "typ", "max") if k in v}
    if not nums and "eq" not in v:
        rep.fail(r["id"], "value has no min / typ / max / eq")
    dims = None
    for k, x in nums.items():
        if isinstance(x, list) and x and all(isinstance(y, (int, float)) for y in x):
            dims = len(x) if dims is None else dims
            if len(x) != dims:
                rep.fail(r["id"], "value lists have different lengths"); return
        elif not isinstance(x, (int, float)):
            rep.fail(r["id"], "value.%s = %r is not a number (or a list of numbers, one per dimension)" % (k, x))
            return
    for d in range(dims or 1):
        seq = [(nums[k][d] if isinstance(nums[k], list) else nums[k]) for k in ("min", "typ", "max") if k in nums]
        if seq != sorted(seq):
            rep.fail(r["id"], "value out of order: min <= typ <= max fails (%s)" % nums)

def lint_text(r, rep):
    t = str(r.get("text", "")).strip()
    rid = r["id"]
    if not t:
        rep.fail(rid, "no text"); return
    low = " " + t.lower() + " "
    hits = [w for w in VAGUE if re.search(r"(?<![a-z])" + re.escape(w) + r"(?![a-z])", low)]
    if hits:
        rep.warn(rid, "vague words in text: %s (say the number)" % ", ".join(hits))
    if " shall " not in low:
        rep.warn(rid, "no 'shall': write it as an EARS sentence ('When X, the board shall Y')")
    elif low.count(" shall ") > 1:
        rep.warn(rid, "more than one 'shall': split into singular requirements")
    if not EARS.match(t):
        rep.warn(rid, "does not start with an EARS keyword (When / While / If / Where / The)")

def check_req(r, rep, slots, tags, draft):
    rid = r.get("id")
    if not rid or not ID_RE.match(str(rid)):
        rep.fail(str(rid), "id must look like PWR-001"); return
    sl = str(r.get("slot", ""))
    base = [s for s in slots if sl == s or sl.startswith(s + ".")]
    if not base:
        rep.fail(rid, "slot %r is not in slots.yaml" % sl)
    if r.get("source") not in SOURCES:
        rep.fail(rid, "source must be one of %s" % sorted(SOURCES))
    if r.get("status") not in STATUSES:
        rep.fail(rid, "status must be one of %s" % sorted(STATUSES))
    if r.get("priority", "must") not in ("must", "should"):
        rep.fail(rid, "priority must be must or should")
    ver = r.get("verification") or {}
    if ver.get("method") not in METHODS:
        rep.fail(rid, "verification.method must be one of %s" % sorted(METHODS))
    if not ver.get("check"):
        rep.fail(rid, "verification.check must name the check, test or file that proves it")
    if not r.get("consumers"):
        rep.fail(rid, "no consumers: name the file or stage that reads this requirement")
    if not r.get("rationale"):
        rep.warn(rid, "no rationale")
    check_value(r, rep)
    lint_text(r, rep)
    if r.get("status") == "waived":
        w = r.get("waiver") or {}
        if not (w.get("date") and w.get("reason") and w.get("by")):
            rep.fail(rid, "a waiver needs date, by and reason")
    if r.get("status") == "agreed" and r.get("source") == "assumed":
        rep.fail(rid, "status agreed but source assumed: once the owner accepts it, the source is default-accepted")
    if r.get("status") == "open" and r.get("priority", "must") == "must":
        rep.open_ids.append(rid)

# ---------------------------------------------------------------- budget checks

def ref_check(doc, ref, rep, where, unit=None, key=None, num=None):
    """A budget number names the requirement it comes from; if that requirement has a value in the same unit,
    the number must sit inside it."""
    if ref is None:
        rep.warn(where, "no req: id behind this number")
        return
    rs = reqs_by_id(doc)
    for one in ([ref] if isinstance(ref, str) else ref):
        if one not in rs:
            rep.fail(where, "req %s does not exist" % one); continue
        v = rs[one].get("value")
        if num is not None and isinstance(v, dict) and unit and v.get("unit") == unit:
            lo, hi = v.get("min", v.get("eq")), v.get("max", v.get("eq"))
            lo = min(lo) if isinstance(lo, list) else lo
            hi = max(hi) if isinstance(hi, list) else hi
            if (lo is not None and num < lo - 1e-9) or (hi is not None and num > hi + 1e-9):
                rep.fail(where, "%s = %g %s is outside %s's value %s" % (key or "number", num, unit, one, v))

def budget_power(doc, rep):
    p = (doc.get("budgets") or {}).get("power")
    if not p:
        return None
    outs = p.get("outputs", [])
    p_out = 0.0
    for o in outs:
        w = o.get("w", o.get("v", 0) * o.get("i", 0))
        ref_check(doc, o.get("req"), rep, "power.out." + o.get("name", "?"))
        p_out += w
    eff = p.get("efficiency_min")
    losses = p.get("losses", [])
    p_loss = sum(l.get("w", 0) for l in losses)
    res = {"p_out": p_out, "p_loss_est": p_loss}
    if not outs:
        rep.fail("power", "no outputs listed")
        return res
    if eff:
        ref_check(doc, p.get("req"), rep, "power.efficiency", "%", "efficiency_min", eff * 100)
        p_in = p_out / eff
        allow = p_in - p_out
        res.update(p_in=p_in, loss_allow=allow)
        if p_loss > allow * 1.0001:
            rep.fail("power.closure", "estimated losses %.2f W exceed what %.0f %% efficiency allows (%.2f W in, "
                     "%.2f W out, %.2f W loss allowed): the efficiency or the loss list is wrong"
                     % (p_loss, eff * 100, p_in, p_out, allow))
        else:
            rep.ok("power.closure", "%.2f W out / %.1f %% = %.2f W in; listed losses %.2f W of %.2f W allowed (%.0f %%)"
                   % (p_out, eff * 100, p_in, p_loss, allow, 100 * p_loss / allow if allow else 0))
        unl = allow - p_loss
        if losses and unl > 0.5 * allow and allow > 0.05:
            rep.warn("power.closure", "%.2f W of the allowed loss is not assigned to any part: the efficiency "
                     "target may be loose, or a loss is missing from the list" % unl)
    else:
        p_in = p_out + p_loss
        res.update(p_in=p_in)
        rep.warn("power.closure", "no efficiency_min: input power taken as output + listed losses (%.2f W)" % p_in)
    cu = p.get("copper_w_max")
    if cu is not None:
        base = res.get("loss_allow", p_loss) or p_out
        if res.get("loss_allow") is not None and p_loss + cu > res["loss_allow"] * 1.0001:
            rep.fail("power.copper", "copper budget %.3f W + part losses %.2f W exceed the %.2f W allowed"
                     % (cu, p_loss, res["loss_allow"]))
        else:
            rep.ok("power.copper", "copper loss budget %.3f W (%.1f %% of output)" % (cu, 100 * cu / p_out if p_out else 0))
    for i in p.get("inputs", []):
        vmin, imax = i.get("v_min"), i.get("i_max")
        ref_check(doc, i.get("req"), rep, "power.in." + i.get("name", "?"), "V", "v_min", vmin)
        if vmin and imax:
            # constant power (a switching converter): the most current at the lowest input. A load that draws
            # constant current (a motor at a set torque, a linear regulator chain): the current at v_op.
            if i.get("model", "power") == "current":
                vmin = i.get("v_op", i.get("v_nom", vmin))
            i_need = res["p_in"] / vmin
            if i_need > imax:
                rep.fail("power.input", "%s must deliver %.2f A at %.1f V; the source gives %.2f A"
                         % (i.get("name"), i_need, vmin, imax))
            else:
                rep.ok("power.input", "%s: %.2f A needed at %.1f V, %.2f A available (%.0f %%)"
                       % (i.get("name"), i_need, vmin, imax, 100 * i_need / imax))
    return res

def board_area_mm2(doc):
    m = doc.get("mech") or {}
    o = m.get("outline_mm")
    return (o[0] * o[1]) if o else None

def budget_thermal(doc, rep, pw):
    t = (doc.get("budgets") or {}).get("thermal")
    if not t:
        return None
    amb, tmax = t.get("ambient_c"), t.get("board_max_c")
    ref_check(doc, t.get("req_ambient"), rep, "thermal.ambient", "C", "ambient_c", amb)
    ref_check(doc, t.get("req_limit"), rep, "thermal.limit", "C", "board_max_c", tmax)
    if amb is None or tmax is None:
        rep.fail("thermal", "ambient_c and board_max_c are both needed"); return None
    rise = tmax - amb
    res = {"rise_k_max": rise}
    area = board_area_mm2(doc)
    loss = t.get("board_loss_w")
    if loss is None and pw:
        loss = pw.get("p_loss_est", 0) + ((doc.get("budgets") or {}).get("power") or {}).get("copper_w_max", 0)
    h = H_FAN if t.get("airflow") == "fan" else H_STILL_AIR
    if t.get("enclosure") == "sealed":
        rep.warn("thermal", "sealed enclosure: the open-board estimate below is optimistic; model the enclosure")
    if area and loss is not None:
        est = loss / (h * 2 * area * 1e-6)
        res["board_rise_est_k"] = est
        if est > rise:
            rep.fail("thermal.board", "board-average rise %.1f K (%.2f W over %.0f mm2, both faces, h = %g) is over "
                     "the %.0f K allowed (%g C - %g C)" % (est, loss, area, h, rise, tmax, amb))
        else:
            rep.ok("thermal.board", "board-average rise %.1f K (%.2f W over %.0f mm2) of %.0f K allowed; hot spots are "
                   "for the layout thermal model" % (est, loss, area, rise))
    for part in t.get("parts", []):
        w, th, tj = part.get("w"), part.get("theta_ja_k_per_w"), part.get("tj_max_c")
        if w is None or th is None:
            rep.warn("thermal." + str(part.get("ref")), "needs w and theta_ja_k_per_w"); continue
        # theta_ja is from ambient. A part that sits on warm copper can give theta_jb_k_per_w instead: its
        # junction is then the board-average temperature plus w x theta_jb.
        if part.get("theta_jb_k_per_w") is not None and res.get("board_rise_est_k") is not None:
            th = part["theta_jb_k_per_w"]
            tjun = amb + res["board_rise_est_k"] + w * th
        else:
            tjun = amb + w * th
        lim = tj or tmax
        derate = part.get("margin_k", 0)
        if tjun > lim - derate:
            rep.fail("thermal." + str(part.get("ref")), "%.2f W x %g K/W + %g C = %.0f C, over %g C%s"
                     % (w, th, amb, tjun, lim, " minus %g K margin" % derate if derate else ""))
        else:
            rep.ok("thermal." + str(part.get("ref")), "%.0f C of %g C (%.2f W x %g K/W)" % (tjun, lim, w, th))
    return res

def load_area_table():
    p = os.path.join(HERE, "area_table.json")
    return json.load(open(p)) if os.path.exists(p) else {"class": {}, "footprint": {}}

# Square keep-out side per hole by screw size: pan head or standoff diameter + 0.4 mm (M2 4.4, M2.5 5.0,
# M3 6.0 mm heads). Give holes.keepout_mm for anything else (an enlarged HV land, for example).
HOLE_LAND = {"M2": 4.8, "M2.5": 5.4, "M3": 6.4, "M4": 8.4}

def hole_land_mm(fp):
    m = re.search(r"_(M\d(?:\.\d)?)\b", fp or "")
    return HOLE_LAND.get(m.group(1), 6.0) if m else 6.0

def budget_area(doc, rep):
    a = (doc.get("budgets") or {}).get("area")
    if not a:
        return None
    tab = load_area_table()
    total, unknown = 0.0, []
    for p in a.get("parts", []):
        n = p.get("n", 1)
        if "area_mm2" in p:
            each = p["area_mm2"]
        elif p.get("footprint") in tab["footprint"]:
            each = tab["footprint"][p["footprint"]]
        elif p.get("class") in tab["class"]:
            each = tab["class"][p["class"]]
        else:
            unknown.append(p.get("what", p.get("class"))); continue
        total += n * each
    if unknown:
        rep.fail("area", "no area for %s: give area_mm2, a footprint or a class from area_table.json" % ", ".join(map(str, unknown)))
    m = doc.get("mech") or {}
    o = m.get("outline_mm")
    if not o:
        rep.fail("area", "mech.outline_mm is needed for the area check"); return None
    board = o[0] * o[1]
    holes = m.get("holes") or {}
    n_holes = len(holes.get("at", [])) if isinstance(holes.get("at"), list) else (4 if holes.get("at") == "corners" else 0)
    land = holes.get("keepout_mm") or hole_land_mm(holes.get("fp", ""))
    keep = n_holes * land * land + a.get("keepout_mm2", 0)
    usable = board - keep
    factor = a.get("spacing_factor", 1.0)
    util = total * factor / usable if usable > 0 else 99
    lim = a.get("util_max", 0.60)
    res = {"courtyard_mm2": total, "usable_mm2": usable, "util": util, "util_max": lim}
    ref_check(doc, a.get("req"), rep, "area")
    inset = 2 * (holes.get("inset_mm", 3.0) + land / 2) if n_holes else 0
    for p in a.get("parts", []):
        if p.get("length_mm") and p["length_mm"] > max(o) - (inset if p.get("between_holes") else 0):
            rep.fail("area.length", "%s is %g mm long; the longest edge is %g mm%s" % (
                p.get("what"), p["length_mm"], max(o), " less %.1f mm for the corner holes" % inset if p.get("between_holes") else ""))
    msg = ("courtyards %.0f mm2%s in %.0f mm2 usable (%g x %g mm less %.0f mm2 of hole and keep-out land): "
           "%.0f %% of %.0f %% allowed" % (total, " x %.2f spacing" % factor if factor != 1 else "", usable, o[0], o[1], keep,
                                           100 * util, 100 * lim))
    if util > lim:
        need = total * factor / (lim - 0.03) + keep
        side = math.ceil((need * o[0] / o[1]) ** 0.5)
        rep.fail("area", msg + "; needs about %.0f mm2 of board (3 points under the limit), e.g. %d x %d mm at the "
                 "same aspect: ask the owner" % (need, side, math.ceil(need / side)))
    elif util > lim - 0.08:
        rep.warn("area", msg + " (tight)")
    else:
        rep.ok("area", msg)
    return res

def budget_voltage(doc, rep):
    """budgets.voltage.clamps: every part on a clamped net must be rated above the clamp's highest level
    (with derate_pct headroom); budgets.voltage.headroom: a regulator's input at its lowest, less every
    series drop, must stay above its output plus dropout."""
    v = (doc.get("budgets") or {}).get("voltage")
    if not v:
        return None
    for c in v.get("clamps", []):
        clamp = c.get("clamp_v"); der = c.get("derate_pct", 0) / 100.0
        ref_check(doc, c.get("req"), rep, "voltage.clamp." + str(c.get("net")))
        for p in c.get("parts", []):
            need = clamp * (1 + der)
            if p.get("rating_v") is None:
                rep.warn("voltage.clamp." + str(c.get("net")), "%s has no rating_v" % p.get("what")); continue
            if p["rating_v"] < need:
                rep.fail("voltage.clamp." + str(c.get("net")), "%s is rated %g V; the clamp lets %s reach %g V%s"
                         % (p.get("what"), p["rating_v"], c.get("net"), clamp, " (+%g %% = %.1f V)" % (der * 100, need) if der else ""))
            else:
                rep.ok("voltage.clamp." + str(c.get("net")), "%s %g V over %.1f V" % (p.get("what"), p["rating_v"], need))
    for h in v.get("headroom", []):
        vin = h.get("v_in_min"); drops = sum(d.get("v", 0) for d in h.get("drops", []))
        need = h.get("v_out", 0) + h.get("dropout_v", 0)
        ref_check(doc, h.get("req"), rep, "voltage.headroom." + str(h.get("what")))
        got = vin - drops
        if got < need:
            rep.fail("voltage.headroom." + str(h.get("what")), "%.2f V in at the lowest less %.2f V of series drops = %.2f V, "
                     "below %.2f V out + %.2f V dropout" % (vin, drops, got, h.get("v_out", 0), h.get("dropout_v", 0)))
        else:
            rep.ok("voltage.headroom." + str(h.get("what")), "%.2f V available, %.2f V needed" % (got, need))
    return True

def budget_cost(doc, rep):
    c = (doc.get("budgets") or {}).get("cost")
    if not c:
        return None
    qty = c.get("qty", 1)
    bom = sum(b.get("n", 1) * b.get("usd_each", 0) for b in c.get("bom", []))
    fixed = c.get("pcb_usd_total", 0) + c.get("assembly_usd_total", 0)
    unit = bom + fixed / qty
    lim = c.get("unit_max_usd")
    ref_check(doc, c.get("req"), rep, "cost", "USD", "unit_max_usd", lim)
    res = {"unit_usd": unit, "bom_usd": bom}
    if lim is None:
        rep.warn("cost", "no unit_max_usd; estimate %.2f USD per board" % unit)
    elif unit > lim:
        rep.fail("cost", "%.2f USD per board (parts %.2f + %.2f fab and assembly / %d) over the %.2f USD target"
                 % (unit, bom, fixed, qty, lim))
    else:
        rep.ok("cost", "%.2f USD per board of %.2f (parts %.2f, fab and assembly %.2f per board at %d)"
               % (unit, lim, bom, fixed / qty, qty))
    return res

def check_mech(doc, rep):
    m = doc.get("mech")
    if not m:
        rep.fail("mech", "no mech section"); return
    o = m.get("outline_mm")
    if not (isinstance(o, list) and len(o) == 2 and all(isinstance(x, (int, float)) and x > 0 for x in o)):
        rep.fail("mech", "outline_mm must be [width, height] in mm")
    ref_check(doc, m.get("req"), rep, "mech.outline", "mm")
    rs = reqs_by_id(doc)
    for k in ("req",):
        r = rs.get(m.get(k)) if isinstance(m.get(k), str) else None
        if r and isinstance(r.get("value"), dict) and o:
            v = r["value"]
            if v.get("unit") == "mm" and "max" in v:
                mx = v["max"]
                big = (o[0] > mx[0] or o[1] > mx[1]) if isinstance(mx, list) else max(o) > mx
                if big:
                    rep.fail("mech.outline", "board %g x %g mm is larger than %s allows (%s mm)" % (o[0], o[1], m[k], mx))
    if m.get("sides", "top") not in ("top", "both"):
        rep.fail("mech", "sides must be top or both")
    for c in m.get("connectors", []):
        if c.get("edge") not in ("left", "right", "top", "bottom", "inside"):
            rep.fail("mech.conn." + str(c.get("ref")), "edge must be left / right / top / bottom / inside")
        at = c.get("at")
        if at is not None and not (0 <= at <= 1):
            rep.fail("mech.conn." + str(c.get("ref")), "at is a fraction along the edge, 0..1")
        ref_check(doc, c.get("req"), rep, "mech.conn." + str(c.get("ref")))

def check_trace(doc, rep):
    """Every id cited anywhere (budgets, mech, clarifications) exists; every must requirement is read by something."""
    ids = set(reqs_by_id(doc))
    dup = [r.get("id") for r in doc["requirements"]]
    for x in set(dup):
        if dup.count(x) > 1:
            rep.fail("trace", "duplicate id %s" % x)
    for sess in doc.get("clarifications", []) or []:
        for qa in sess.get("qa", []):
            for a in qa.get("applied_to", []):
                if a not in ids:
                    rep.fail("trace", "clarification %r applied to unknown id %s" % (qa.get("q", "")[:40], a))

def gate(doc, draft=False, rep=None):
    rep = rep or Report()
    slots = load_slots()
    tags = doc.get("tags", [])
    if not doc.get("design"):
        rep.fail("doc", "no design name")
    if not doc.get("prompt"):
        rep.warn("doc", "no prompt recorded")
    for r in doc["requirements"]:
        check_req(r, rep, slots, tags, draft)
    st = slot_state(doc, slots)
    sign = rep.warn if draft else rep.fail
    if rep.open_ids:
        sign("open", "%d must-requirements still open: %s" % (len(rep.open_ids), ", ".join(rep.open_ids)))
    for name, (s_, rs) in st.items():
        if slots[name].get("numeric") and rs and not any(r.get("value") for r in rs) and \
                not all(r.get("status") == "waived" for r in rs):
            rep.warn("slot." + name, "numeric slot, but none of its requirements (%s) carries a value"
                     % " ".join(r["id"] for r in rs))
    for kind in ("Missing", "Partial"):
        names = [n for n, (s, rs) in st.items() if mandatory(slots[n], tags) and s == kind]
        if names:
            sign("slots." + kind.lower(), "%d mandatory slots %s: %s" % (len(names), kind.lower(), ", ".join(names)))
    check_mech(doc, rep)
    pw = budget_power(doc, rep)
    th = budget_thermal(doc, rep, pw)
    ar = budget_area(doc, rep)
    co = budget_cost(doc, rep)
    budget_voltage(doc, rep)
    for k, v in (("power", pw), ("thermal", th), ("area", ar), ("cost", co)):
        if v is None:
            (rep.warn if k == "cost" or draft else rep.fail)("budget." + k, "no %s budget" % k)
    check_trace(doc, rep)
    assumed = [r["id"] for r in doc["requirements"] if r.get("source") == "assumed"]
    if assumed:
        sign("sign-off", "%d assumed answers the owner has not seen: %s" % (len(assumed), ", ".join(assumed)))
    return rep, {"power": pw, "thermal": th, "area": ar, "cost": co}

# ---------------------------------------------------------------- emit

def why_of(doc, ids):
    rs = reqs_by_id(doc)
    ids = [ids] if isinstance(ids, str) else (ids or [])
    return "; ".join("%s: %s" % (i, rs[i].get("text", "").strip()) for i in ids if i in rs)

def emit(doc, nums):
    """The keys of budgets.json and mech.json that the requirements stage owns. Everything else in those files
    (hot loops, noise victims, layout rules, fixed connector coordinates) is written later by the schematic
    stage and is kept as it is."""
    b, m = {}, {}
    p = (doc.get("budgets") or {}).get("power") or {}
    t = (doc.get("budgets") or {}).get("thermal") or {}
    if p.get("operating_point"):
        b["operating_point"] = p["operating_point"]
    if p.get("copper_w_max") is not None:
        b["loss"] = {"copper_w_max": p["copper_w_max"],
                     "why": (p.get("copper_why") or "") + (" [req %s]" % p.get("copper_req") if p.get("copper_req") else "")}
    if nums.get("thermal"):
        b["rise_k_max"] = nums["thermal"]["rise_k_max"]
        b["rise_why"] = "%g C ambient (%s) to %g C board limit (%s)%s" % (
            t["ambient_c"], t.get("req_ambient", "?"), t["board_max_c"], t.get("req_limit", "?"),
            (". " + t["why"]) if t.get("why") else "")
    b["_req"] = {"source": "requirements.yaml", "keys": sorted(k for k in b if not k.startswith("_"))}
    mm = doc.get("mech") or {}
    ox, oy = mm.get("origin_mm", [100, 100])
    w, h = mm.get("outline_mm", [0, 0])
    m["outline"] = [ox, oy, round(ox + w, 3), round(oy + h, 3)]
    holes = mm.get("holes") or {}
    if holes.get("fp"):
        m["hole_fp"] = holes["fp"]
    if holes.get("at") == "corners":
        i = holes.get("inset_mm", 3.0)
        m["holes"] = {"H1": [ox + i, oy + i], "H2": [round(ox + w - i, 3), oy + i],
                      "H3": [ox + i, round(oy + h - i, 3)], "H4": [round(ox + w - i, 3), round(oy + h - i, 3)]}
    elif isinstance(holes.get("at"), list):
        m["holes"] = {"H%d" % (k + 1): [ox + xy[0], oy + xy[1]] for k, xy in enumerate(holes["at"])}
    if mm.get("connectors"):
        m["edges"] = {c["ref"]: {"edge": c["edge"], **({"at": c["at"]} if "at" in c else {}),
                                 "what": c.get("what", ""), "req": c.get("req")} for c in mm["connectors"]}
    m["_req"] = {"source": "requirements.yaml", "keys": sorted(k for k in m if not k.startswith("_"))}
    return b, m

def edge_check(mech, rep, tol=4.0):
    """Cross-check: every fixed connector in an existing mech.json sits on the edge the requirements name."""
    if "fixed" not in mech or "edges" not in mech:
        return
    x0, y0, x1, y1 = mech["outline"]
    for ref, e in mech["edges"].items():
        if ref not in mech["fixed"] or e["edge"] == "inside":
            continue
        x, y = mech["fixed"][ref][:2]
        d = {"left": x - x0, "right": x1 - x, "top": y - y0, "bottom": y1 - y}[e["edge"]]
        near = min(("left", x - x0), ("right", x1 - x), ("top", y - y0), ("bottom", y1 - y), key=lambda t: t[1])
        if d > tol + 6:
            rep.fail("edge." + ref, "fixed at (%g, %g), %.1f mm from the %s edge; nearest edge is %s (%.1f mm)"
                     % (x, y, d, e["edge"], near[0], near[1]))
        else:
            rep.ok("edge." + ref, "on the %s edge (%.1f mm in)" % (e["edge"], d))
        if "at" in e:
            frac = (y - y0) / (y1 - y0) if e["edge"] in ("left", "right") else (x - x0) / (x1 - x0)
            if abs(frac - e["at"]) > 0.25:
                rep.warn("edge." + ref, "sits at %.2f along the edge, requirement says %.2f" % (frac, e["at"]))

def diff(old, new, path=""):
    out = []
    if isinstance(new, dict) and isinstance(old, dict):
        for k in new:
            if k.startswith("_"):
                continue
            if k not in old:
                out.append("+ %s%s = %s" % (path, k, json.dumps(new[k])[:120]))
            else:
                out += diff(old[k], new[k], path + k + ".")
    elif isinstance(new, (int, float)) and isinstance(old, (int, float)):
        if abs(new - old) > 1e-6 * max(1, abs(old)):
            out.append("~ %s = %s (was %s)" % (path[:-1], new, old))
    elif isinstance(new, list) and isinstance(old, list) and len(new) == len(old):
        for i, (a, b) in enumerate(zip(old, new)):
            out += diff(a, b, path[:-1] + "[%d]." % i)
    elif new != old and not path.endswith("why."):
        out.append("~ %s = %s (was %s)" % (path[:-1], json.dumps(new)[:100], json.dumps(old)[:100]))
    return out

# ---------------------------------------------------------------- summary

def summary(doc, rep, nums):
    L = []
    L.append("# Requirements summary: %s" % doc.get("design"))
    L.append("")
    signoff = ("open", "slots.", "sign-off")
    bud = [l for l in rep.lines if l[0] == "FAIL" and not l[1].startswith(signoff)]
    pend = [l for l in rep.lines if l[0] == "FAIL" and l[1].startswith(signoff)]
    L.append("Checks: **%s**%s." % ("numbers close" if not bud else "%d failures" % len(bud),
                                    "; waiting for your sign-off" if pend else "; signed off, stage gate passes" if not bud else ""))
    L.append("")
    if bud:
        L.append("**Settle these first** (the numbers do not close):")
        L.append("")
        for _, what, msg in bud:
            L.append("- %s: %s" % (what, msg))
        L.append("")
    L.append("Reply \"yes\" to accept every assumed answer below, or name the ids to change.")
    L.append("")
    if doc.get("prompt"):
        L.append("> " + " ".join(str(doc["prompt"]).split()))
        L.append("")
    L.append("## Budgets")
    L.append("")
    pw, th, ar, co = nums.get("power"), nums.get("thermal"), nums.get("area"), nums.get("cost")
    if pw:
        L.append("- Power: %.2f W out, %.2f W in, part losses %.2f W%s." % (
            pw["p_out"], pw["p_in"], pw["p_loss_est"], ", %.2f W allowed" % pw["loss_allow"] if "loss_allow" in pw else ""))
    if th:
        L.append("- Heat: %g K rise allowed%s." % (th["rise_k_max"], ", board-average estimate %.1f K" % th["board_rise_est_k"]
                                                    if "board_rise_est_k" in th else ""))
    if ar:
        L.append("- Area: %.0f mm2 of courtyards in %.0f mm2 usable: %.0f %% (limit %.0f %%)." % (
            ar["courtyard_mm2"], ar["usable_mm2"], 100 * ar["util"], 100 * ar["util_max"]))
    if co:
        L.append("- Cost: %.2f USD per board." % co["unit_usd"])
    L.append("")
    for title, pick in (("Needs your answer (open)", lambda r: r.get("status") == "open" and r.get("source") != "assumed"),
                        ("Assumed: accept or change", lambda r: r.get("source") == "assumed"),
                        ("Defaults you accepted, and derived numbers", lambda r: r.get("source") in ("default-accepted", "derived") and r.get("status") == "agreed"),
                        ("You stated", lambda r: r.get("source") == "stated" and r.get("status") == "agreed"),
                        ("Waived", lambda r: r.get("status") == "waived")):
        rs = [r for r in doc["requirements"] if pick(r)]
        if not rs:
            continue
        L.append("## %s (%d)" % (title, len(rs)))
        L.append("")
        L.append("| id | requirement | value |")
        L.append("|---|---|---|")
        for r in rs:
            v = r.get("value") or {}
            vs = " / ".join(str(v[k]) for k in ("min", "typ", "max", "eq") if k in v)
            L.append("| %s | %s | %s |" % (r["id"], " ".join(str(r.get("text", "")).split()), (vs + " " + v.get("unit", "")).strip()))
        L.append("")
    fixed = doc.get("parts_fixed") or []
    if fixed:
        L.append("## Parts you named (%d)" % len(fixed))
        L.append("")
        for f in fixed:
            L.append("- %s%s%s" % (f.get("part"), " (%s)" % f["ref"] if f.get("ref") else "", ": " + f["why"] if f.get("why") else ""))
        L.append("")
    acts = doc.get("actions") or []
    if acts:
        L.append("## Actions before the next stage (%d)" % len(acts))
        L.append("")
        for a in acts:
            L.append("- %s%s" % (a.get("what"), " (owner: %s)" % a["who"] if a.get("who") else ""))
        L.append("")
    fails = pend
    if fails:
        L.append("## Sign-off state")
        L.append("")
        for _, what, msg in fails:
            L.append("- %s: %s" % (what, msg))
        L.append("")
    return "\n".join(L)

# ---------------------------------------------------------------- main

def main(argv):
    if len(argv) < 2:
        print(__doc__); return 2
    cmd, path = argv[0], argv[1]
    opts = {a.split("=", 1)[0]: (a.split("=", 1)[1] if "=" in a else True) for a in argv[2:] if a.startswith("--")}
    args = [a for a in argv[2:] if not a.startswith("--")]
    doc = load(path)
    if cmd == "coverage":
        slots = load_slots(); tags = doc.get("tags", [])
        st = slot_state(doc, slots)
        print("slot coverage for %s (tags %s)" % (doc.get("design"), ", ".join(tags)))
        for name, (s, rs) in st.items():
            mand = "mandatory" if mandatory(slots[name], tags) else "optional"
            print("  %-20s %-8s %-9s %s" % (name, s, mand, " ".join(r["id"] for r in rs)))
        ro = ranked_open(doc, slots)
        print("next questions, in order:")
        for k, (_, score, name, s, rs) in enumerate(ro[:10]):
            pend = [r["id"] for r in rs if r.get("status") == "open" or r.get("source") == "assumed"]
            print("  %d. [%s, %s, score %.1f%s] %s" % (k + 1, name, s, score,
                  ", settle " + " ".join(pend) if pend else "", slots[name]["ask"]))
        if not ro:
            print("  none: every mandatory slot is clear")
        return 0
    if cmd == "gate":
        rep, _ = gate(doc, draft=bool(opts.get("--draft")))
        rep.dump(); return 1 if rep.fails else 0
    if cmd == "emit":
        rep, nums = gate(doc, draft=True)
        if rep.fails:
            rep.dump(); print("emit: the draft gate fails; nothing written"); return 1
        outdir = args[0] if args else os.path.dirname(os.path.abspath(path))
        b, m = emit(doc, nums)
        rc = 0
        for name, new in (("budgets.json", b), ("mech.json", m)):
            f = os.path.join(outdir, name)
            old = json.load(open(f)) if os.path.exists(f) else {}
            d = diff(old, new)
            print("%s: %s" % (name, "no change to the keys the requirements own" if not d else "%d differences" % len(d)))
            for line in d:
                print("   " + line)
            merged = dict(old); merged.update(new)
            if name == "mech.json":
                r2 = Report(); edge_check(merged, r2)
                for tag, what, msg in r2.lines:
                    print("   %s %s %s" % (tag, what, msg))
                rc |= 1 if r2.fails else 0
            if opts.get("--write"):
                json.dump(merged, open(f, "w"), indent=1); open(f, "a").write("\n")
                print("   written", f)
        return rc
    if cmd == "summary":
        rep, nums = gate(doc, draft=False)
        text = summary(doc, rep, nums)
        if opts.get("--out"):
            open(opts["--out"], "w").write(text + "\n"); print("summary ->", opts["--out"])
        else:
            print(text)
        return 0
    print(__doc__); return 2

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
