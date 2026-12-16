"""boardpack.py - what the grade needs to know about a board, from the board pack and the circuit's constraints.

Nothing here names a board. Each function first takes an explicit pack file when the pack names one, else derives the
answer from BOARD_CONSTRAINTS (the circuit code's constraints.json) and the pack's net regexes (QUIET_AGG, QUIET_NETS).

  switch_groups(FP)   coupling aggressor groups [(name, [board nets], swing V)]
                      $COUP_GROUPS (json: [[name, [nets], volts], ...]) else one group per switching net of the
                      constraints (nets kind "switching", swing_v or max_v), each with the QUIET_AGG nets tied to it
                      through a small part (boot capacitor, gate resistor, the switch FET's gate): never an inductor,
                      never an IC, never another switching net.
  victim_rules(FP)    victim categories for the coupling and exposure lines
                      $COUP_VICTIMS (json: {"categories": [[cat, regex on the last part of the name], ...],
                      "scored": [cat, ...], "labels": {"U403": "P1 "}}) else derived: Current sense (Kelvin nets),
                      Regulator feedback (the converters' fb / sense pins), I2C / SMBus (SCL, SDA, SMBC, SMBD by name),
                      Analog (the other QUIET_NETS matches and nets kind "sensitive"). All derived categories are scored.
  rubric()            point scales of the rubric lines that depend on the board: $RUBRIC (json) or <pack>/rubric.json,
                      else defaults derived from the loop count and the declared heat (see RUBRIC_DEFAULT_DOC).
  budgets()           the design's own budgets (tools/layout/docs/budgets.md): $BOARD_BUDGETS (json), else budgets.json in
                      the design folder designs/<x> that holds out/constraints.json; None when there is no file (the
                      grade then uses rubric()). BOARD_BUDGETS set to nothing turns the default off.
"""
import os, re, json

I2C = 'I2C / SMBus'


def constraints():
    p = os.environ.get('BOARD_CONSTRAINTS')
    return json.load(open(p)) if p and os.path.exists(p) else {}


def budgets_path():
    p = os.environ.get('BOARD_BUDGETS')
    if p is None:
        c = os.environ.get('BOARD_CONSTRAINTS')
        if c and os.path.basename(os.path.dirname(os.path.abspath(c))) == 'out':
            p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(c))), 'budgets.json')
    return p if p and os.path.isfile(p) else None


def budgets():
    """-> (dict, path) of the design's budgets.json, or (None, None)"""
    p = budgets_path()
    return (json.load(open(p)), p) if p else (None, None)


def _boardname(n, nets):
    """constraints net name ('USB Port 1/SW1', 'SW') -> board net name ('/USB Port 1/SW1', 'SW' or '/SW')"""
    for c in (n, '/' + n.lstrip('/')):
        if c in nets: return c
    m = [x for x in nets if x.endswith('/' + n)]
    return m[0] if len(m) == 1 else None


def _net_parts(FP):
    """net -> list of (ref, set of nets on that part)"""
    parts = {}
    for fp in FP:
        ns = {p['net'] for p in fp['pads'] if p['net']}
        for n in ns: parts.setdefault(n, []).append((fp['ref'] or '', ns))
    return parts


def _short(n):
    return n.split('/')[-1]


def switch_groups(FP, C=None):
    f = os.environ.get('COUP_GROUPS')
    if f and os.path.exists(f):
        return [(g[0], list(g[1]), float(g[2])) for g in json.load(open(f))]
    C = constraints() if C is None else C
    nets = {p['net'] for fp in FP for p in fp['pads'] if p['net']}
    sw = []
    for n, v in sorted(C.get('nets', {}).items()):
        if v.get('kind') == 'switching':
            b = _boardname(n, nets)
            if b: sw.append((b, float(v.get('swing_v') or v.get('max_v') or 0)))
    if not sw:      # no switching nets declared: the switch pin of every converter the constraints draw
        for ref, d in sorted(C.get('draw', {}).items()):
            fp = next((f for f in FP if f['ref'] == ref), None)
            if fp is None or not d.get('sw'): continue
            for p in fp['pads']:
                if p['net'] and (p['pinfn'] or '').split('_')[0] == d['sw'] and p['net'] not in [s for s, _ in sw]:
                    sw.append((p['net'], float(C.get('nets', {}).get(_short(p['net']), {}).get('max_v') or 0)))
    agg = os.environ.get('QUIET_AGG')
    rx = re.compile(agg) if agg else None
    seeds = {s for s, _ in sw}; parts = _net_parts(FP); out = []
    for s, v in sw:
        grp = [s]; todo = [s]
        while todo and rx:
            n = todo.pop()
            for ref, ns in parts.get(n, []):
                if ref[:1] in ('U', 'L', 'J') or ref[:2] == 'FB': continue      # ICs, inductors, connectors join nothing
                for m in sorted(ns):
                    if m not in grp and m not in seeds and rx.search(m): grp.append(m); todo.append(m)
        out.append(('%s switch node' % s.lstrip('/'), grp, v))
    return out


def victim_rules(FP, C=None):
    """-> dict(category=function(net) -> category or None, scored=[categories], label=function(net) -> text)"""
    f = os.environ.get('COUP_VICTIMS')
    if f and os.path.exists(f):
        V = json.load(open(f)); rules = [(c, re.compile(r)) for c, r in V['categories']]; labels = V.get('labels', {}); ports = V.get('ports', {})
        def category(net):
            for c, r in rules:
                if r.match(_short(net)): return c
            return None
        def label(net):
            n = _short(net); p = ''
            for k, v in ports.items():
                if k in net: p = v
            m = re.match(r'Net-\((U\d+)-(.+)\)', n)
            if m: p = labels.get(m.group(1), m.group(1) + ' '); n = m.group(2)
            return p + n
        return dict(category=category, scored=list(V.get('scored', [c for c, _ in V['categories']])), label=label)
    C = constraints() if C is None else C
    nets = {p['net'] for fp in FP for p in fp['pads'] if p['net']}
    cat = {}
    for k in C.get('kelvin', {}).values():
        for side in ('pos', 'neg'):
            b = _boardname(k.get(side, ''), nets) if k.get(side) else None
            if b: cat.setdefault(b, 'Current sense')
    for ref, d in C.get('draw', {}).items():
        fp = next((x for x in FP if x['ref'] == ref), None)
        if fp is None: continue
        for key in ('fb', 'sense'):
            if not d.get(key): continue
            for p in fp['pads']:     # by pin name; a board made from the netlist has none: then by net name
                if p['net'] and ((p['pinfn'] or '').split('_')[0] == d[key] or (not p['pinfn'] and _short(p['net']) == d[key])):
                    cat.setdefault(p['net'], 'Regulator feedback')
    i2c = re.compile(r'(^|[_-])(SCL|SDA|SMBC|SMBD|SMBCLK|SMBDAT|I2C\w*)\)?$')
    for n in nets:
        if i2c.search(_short(n)): cat.setdefault(n, I2C)
    q = os.environ.get('QUIET_NETS'); qr = re.compile(q) if q else None
    sens = {_boardname(n, nets) for n, v in C.get('nets', {}).items() if v.get('kind') == 'sensitive'}
    for n in nets:
        if (qr and qr.search(n)) or n in sens: cat.setdefault(n, 'Analog')
    for g in switch_groups(FP, C):          # an aggressor is never a victim
        for n in g[1]: cat.pop(n, None)
    for n in [x for x in cat if x in ('GND', '/GND')]: cat.pop(n)
    def label(net):
        n = _short(net); m = re.match(r'Net-\((\w+)-(.+)\)', n)
        return (m.group(1) + ' ' + m.group(2)) if m else n
    return dict(category=lambda net: cat.get(net), scored=['Current sense', 'Regulator feedback', I2C, 'Analog'], label=label)


RUBRIC_DEFAULT_DOC = """ringing: points = 20 - (mean loop nH - ref_nH_per_loop) * slope_per_nH_mean; default ref 4.87 / 7 nH per loop and
slope 39.55 (Monolith's scale, 20 - (sum - 4.87) * 5.65 over seven loops on the 2026-12-15 solver, put per loop so it means the same on one loop). Loops
whose switch is several parts (switch_pins a path): ref x and slope / the mean number of parts on the loops' paths.
losses: points = 15 - (loss W - ref_W) * slope_per_W - max(0, rise K - rise_K) * rise_slope; default ref_W = 0.074 x the
declared heat (constraints heat, W; Monolith 1.1 W on 14.85 W) and slope_per_W = 16.5 / ref_W (Monolith 15 per W).
noise: points = 10 - an_sum / an_mV - i2c_max / i2c_mV - n10_points x (victims over n10_mV) - cross_points x cross_mm;
default an_mV = 8.8 x the number of scored victims (Monolith 150 mV on 17), i2c_mV 40, n10 0.2 per victim over 10 mV,
cross 0.5 per mm."""


def rubric(n_loops=None, C=None):
    f = os.environ.get('RUBRIC') or (os.path.join(os.environ['BOARD'], 'rubric.json') if os.environ.get('BOARD') else None)
    R = json.load(open(f)) if f and os.path.exists(f) else {}
    C = constraints() if C is None else C
    heat = sum(v.get('w', 0) for v in C.get('heat', {}).values()) or None
    ring = dict(on='mean', ref_nH=4.87 / 7, slope=39.55)
    if 'ringing' not in R:
        # a loop whose switch is several parts (a discrete half bridge: two FETs and a shunt) runs through each of them:
        # its reference is the one-package reference times the parts on the path, and the slope is divided by the same,
        # so a loop 50 % over its reference loses the same points either way (one-package boards: unchanged)
        hl = C.get('hot_loops', {}); sel = [x for x in os.environ.get('HOT_LOOPS', '').split(';') if x]
        def nparts(h):
            out = []
            for t in h.get('switch_pins', []):
                r_ = t.split('.')[0]
                if not out or out[-1] != r_: out.append(r_)
            return max(1, len(out))
        ks = [nparts(h) for n, h in hl.items() if not sel or n in sel or any(re.search(r"(?:^|[/ ])" + re.escape(x) + r"(?:$|/)", n) for x in sel)]
        k = sum(ks) / len(ks) if ks else 1.0
        if k > 1: ring.update(ref_nH=round(4.87 / 7 * k, 4), slope=round(39.55 / k, 3), parts_per_loop=round(k, 3))
    ring.update(R.get('ringing', {}))
    ref_w = round(0.074 * heat, 4) if heat else 1.1
    loss = dict(ref_W=ref_w, slope=round(16.5 / ref_w, 3) if heat else 15.0, rise_K=290.0, rise_slope=0.05); loss.update(R.get('losses', {}))
    noise = dict(an_mV=None, an_mV_per_victim=150.0 / 17, i2c_mV=40.0, n10_mV=10.0, n10_points=0.2, cross_points=0.5); noise.update(R.get('noise', {}))
    return dict(ringing=ring, losses=loss, noise=noise, source=f if R else 'derived (no rubric.json)', heat_W=heat)
