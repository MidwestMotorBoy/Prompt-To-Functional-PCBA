"""score.py <outdir> [--placement-points P] [--cost-usd USD] [--reuse-points R] [--ref-usd 77] [--allow-open NET:REF,...]
Gate and rubric points for one graded board, from <outdir>/metrics.json. Writes gate.json, score.json, score.md.
Port of tools/grade/score.py: every automatic line uses the same formula. Placement, Cost and Reusability are inputs
(the grader judges placement from the render; cost is session spend at list prices against the reference run).
Lines whose inputs are missing are null; 'total' is then null and 'auto_total' sums what is known.
--look FILE: the picture review of this board (look.json from `layout.sh look --check`). It adds the gate line
picture_review: fails while a reject finding is open, "not run" when the review was made on another version of the
board. --need-look adds the line as "not run" when there is no review at all (use it for the final grade).
With the design's budgets.json (board pack BOARD_BUDGETS, tools/layout/docs/budgets.md) Ringing, Losses and Noise are
points against the design's own limits, soft layout rules give the line Rules /10, hard ones the gate line
design_rules (from <outdir>/rules.json, written by rules_check.py), and score.json gets `margins` (measured / budget).
Without a budgets file every number is as before. A board whose constraints declare no hot loop passes the gate
line as "no loops declared" and has no Ringing line."""
import json, os, sys, argparse
ap = argparse.ArgumentParser()
ap.add_argument('outdir')
ap.add_argument('--placement-points', type=float)
ap.add_argument('--cost-usd', type=float)
ap.add_argument('--reuse-points', type=float)
ap.add_argument('--ref-usd', type=float, default=77.0, help='reference spend (one-agent run that set the cost bar)')
ap.add_argument('--look', help='look.json of the picture review of this board')
ap.add_argument('--need-look', action='store_true', help='the gate is incomplete without a picture review')
ap.add_argument('--allow-open', default=os.environ.get('GRADE_ALLOW_OPEN', ''), help='power opens that do not fail the gate, NET:REF[+REF],... (default: the board pack\'s GRADE_ALLOW_OPEN)')
a = ap.parse_args()
D = a.outdir
s = json.load(open(os.path.join(D, 'metrics.json')))
# the victim categories the Noise line counts: written by coup_post.py from the board pack (victims.py SCORED)
CATS = tuple(s.get('coup_sum', {}).get('scored') or ('I2C / SMBus', 'Charger analog', 'Regulator feedback', 'Gauge analog', 'Current sense'))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'copper'))
import boardpack
def _nloops():
    if os.environ.get('HOT_LOOPS_N'): return int(os.environ['HOT_LOOPS_N'])
    if os.environ.get('HOT_LOOPS'): return len([x for x in os.environ['HOT_LOOPS'].split(';') if x.strip()])
    return len(boardpack.constraints().get('hot_loops', {})) or None
NLOOPS = _nloops()
RB = boardpack.rubric()
BG, BGP = boardpack.budgets()          # the design's own budgets (None: the pack's rubric scales, as before)
_C = boardpack.constraints()
NOLOOPS = bool(_C) and not _C.get('hot_loops') and not os.environ.get('HOT_LOOPS_N') and not os.environ.get('HOT_LOOPS')
def JD(f):
    p = os.path.join(D, f)
    try: return json.load(open(p)) if os.path.exists(p) else None
    except ValueError: return None
def clip(x, lo, hi): return max(lo, min(hi, x))
allow = {}
for it in filter(None, a.allow_open.split(',')):
    n, _, refs = it.partition(':'); allow[n] = set(filter(None, refs.split('+')))

# ---------------- gate: hard limits, each with its reason
checks = []
def chk(name, ok, detail):
    checks.append(dict(check=name, ok=ok, detail=detail))
unc = s.get('unconnected'); unc_r = s.get('unconnected_refill'); drc = s.get('drc_errors'); drc_r = s.get('drc_errors_refill')
chk('kicad_unconnected', None if unc is None else unc == 0 and (unc_r or 0) == 0,
    f'{unc} with saved fills, {unc_r} refilled' + ('; first: ' + '; '.join(s.get('unconnected_items', [])[:3]) if unc else ''))
chk('drc_errors_saved_fills', None if drc is None else drc == 0, f"{drc} errors {s.get('drc_error_types', {})}")
chk('drc_errors_refilled', None if drc_r is None else drc_r == 0, f"{drc_r} errors {s.get('drc_error_types_refill', {})}")
po = s.get('power_open')
if po is None: chk('power_opens', None, 'dc.json missing')
else:
    def ok_open(n, refs):
        al = allow.get(n.split('/')[-1])
        return al is not None and ('*' in al or set(refs) <= al)
    bad = {n: refs for n, refs in po.items() if not ok_open(n, refs)}
    chk('power_opens', not bad, f"open {po or 'none'}; allowed {a.allow_open}" + (f'; NOT allowed {bad}' if bad else ''))
hot = s.get('hot')
if NOLOOPS: chk('hot_loops_tier1', True, 'no loops declared'); hot = None
elif 'hot' not in s: chk('hot_loops_tier1', None, 'not run (grade with --hot)')
elif not hot: chk('hot_loops_tier1', False, 'hot_gate.log has no summary line (solver failed?)')
else:
    fails = [r['loop'] for r in s.get('hot_rows', []) if r['tier1'] != 'pass']
    chk('hot_loops_tier1', hot[0] == hot[1] and (NLOOPS is None or hot[1] == NLOOPS),   # every loop of the board pack's HOT_LOOPS solved and passing
        f'{hot[0]} of {hot[1]} pass tier 1, sum {hot[2]} nH' + (f'; failing {fails}' if fails else ''))
if 'bottom_parts' in s:
    bp = s['bottom_parts']
    chk('top_side_only', not bp, f"{len(bp)} movable parts on the bottom side" + (': ' + ' '.join(bp[:30]) + (' ...' if len(bp) > 30 else '') if bp else ''))
RJ = JD('rules.json') if BG is not None and BG.get('rules') else None     # layout rules of the budgets file (rules_check.py)
if BG is not None and BG.get('rules'):
    hard = [x for x in (RJ or {}).get('rules', []) if x.get('hard')]
    if RJ is None: chk('design_rules', None, 'not run (rules_check.py wrote no rules.json: see rules.log)')
    elif hard:
        bad = [x for x in hard if x.get('ok') is not True]
        chk('design_rules', not bad, f'{len(hard) - len(bad)} of {len(hard)} hard rules met' + ('; failing: ' + '; '.join(f"{x['id']} ({x.get('short', '')})" for x in bad) if bad else ''))
look = None
if a.look and os.path.exists(a.look):
    import hashlib
    look = json.load(open(a.look)); pcb = os.path.join(D, 'cu.kicad_pcb')
    same = os.path.exists(pcb) and hashlib.sha1(open(pcb, 'rb').read()).hexdigest() == look.get('sha1')
    o = look.get('open', {}); det = f"{look.get('verdict')}: {o.get('reject', 0)} reject, {o.get('fix', 0)} fix open (reviewer {look.get('reviewer')})"
    if look.get('stage') != 'board': chk('picture_review', None, 'the review is of the placement only; review the routed board')
    elif not same: chk('picture_review', None, 'the review is of another version of this board: run look again (' + det + ')')
    elif look.get('verdict') == 'invalid': chk('picture_review', None, 'findings.json has errors: ' + '; '.join(look.get('errors', [])[:3]))
    else: chk('picture_review', not o.get('reject'), det + ('; open rejects ' + ' '.join(look.get('open_reject', [])) if o.get('reject') else ''))
elif a.need_look: chk('picture_review', None, 'not run (layout.sh look, a reviewer, then look --check)')
st = 'pass' if all(c['ok'] is True for c in checks) else 'FAIL' if any(c['ok'] is False for c in checks) else 'incomplete'
gate = dict(gate=st, checks=checks, failed=[c['check'] for c in checks if c['ok'] is False], not_run=[c['check'] for c in checks if c['ok'] is None])
json.dump(gate, open(os.path.join(D, 'gate.json'), 'w'), indent=1)

# ---------------- rubric (formulas identical to tools/grade/score.py)
r = {'gate': st}; why = {}
w = s.get('warn_types', {})
if unc is not None and drc is not None:
    r['completion'] = clip(15 - 0.2 * unc - 0.5 * drc - 0.01 * w.get('connection_width', 0) * 1.5 - 0.02 * (w.get('track_dangling', 0) + w.get('via_dangling', 0)) - 0.5 * w.get('isolated_copper', 0), 0, 15)
    r['manuf'] = clip(5 - 0.01 * w.get('connection_width', 0) - 0.02 * (w.get('track_dangling', 0) + w.get('via_dangling', 0)) - 0.3 * w.get('isolated_copper', 0) - 0.5 * drc, 0, 5)
else: r['completion'] = r['manuf'] = None
# point scales per board (boardpack.rubric: the pack's rubric.json, else derived from the loop count and declared heat)
rg, lo, no = RB['ringing'], RB['losses'], RB['noise']
margins = {}; src = {}
def mg(measured, budget, unit, lower_is_better=True, **kw):
    """one margin: ratio = how much of the budget is used (measured / budget; budget / measured for a minimum), 1 or less meets it"""
    q = None
    if measured is not None and budget:
        q = measured / budget if lower_is_better else (budget / measured if measured > 0 else float('inf'))
    return dict(measured=measured, budget=budget, ratio=None if q is None or q == float('inf') else round(q, 4), unit=unit, **kw)
def bname(d, name):
    """entry of a budgets dict for a constraints name: the full name, else its last part ('Port 1/HL_5V' -> 'HL_5V')"""
    return d.get(name, d.get(name.split('/')[-1], d.get(name.lstrip('/'))))
HG = JD('hot_gate.json') if BG is not None else None
if BG is not None and not NOLOOPS and HG is not None and 'hot' in s:
    # Ringing against each loop's own limit: 20 x mean over loops of clip((limit - L) / (0.5 x limit), 0, 1). The
    # limit is budgets loops[name].nH_max, else the tier-1 limit the hot-loop gate computed (hot_gate.json)
    ml = margins['loops'] = {}; fr = []
    for row in HG:
        b = bname(BG.get('loops', {}), row['loop']) or {}
        lim = b.get('nH_max') or row.get('limit_total_nH'); L = row.get('loop_total_nH')
        fr.append(clip((lim - L) / (0.5 * lim), 0, 1) if lim and L is not None else 0.0)
        ml[row['loop']] = mg(L, lim, 'nH', budget_from='budgets.json' if b.get('nH_max') else 'tier-1 limit of the hot-loop gate', points_share=round(fr[-1], 4))
    n = max(NLOOPS or 0, len(HG))          # a declared loop with no result counts as 0
    r['ringing'] = 20 * sum(fr) / n if n else None; src['ringing'] = 'budgets'
elif NOLOOPS: r['ringing'] = None
elif hot and hot[1]:
    x = hot[2] if rg.get('on') == 'sum' else hot[2] / hot[1]
    r['ringing'] = clip(20 - (x - rg['ref_nH']) * rg['slope'], 0, 20)
else: r['ringing'] = None
bw = (BG or {}).get('loss', {}).get('copper_w_max')
if bw:
    # Losses against the design's copper-loss budget: 15 x clip((1.5 x budget - W) / budget, 0, 1), full marks at half
    # the budget, none at 1.5 times; less 15 x clip((rise - limit) / (0.5 x limit), 0, 1) for a rise over rise_k_max
    rk = BG.get('rise_k_max'); src['losses'] = 'budgets'
    if 'loss_W' in s and (not rk or s.get('max_rise_K') is not None):
        r['losses'] = clip(15 * clip((1.5 * bw - s['loss_W']) / bw, 0, 1) - (15 * clip((s['max_rise_K'] - rk) / (0.5 * rk), 0, 1) if rk else 0), 0, 15)
    else: r['losses'] = None
    margins['loss'] = mg(s.get('loss_W'), bw, 'W', why=BG['loss'].get('why'), **({'modes': s['loss_modes']} if s.get('loss_modes') else {}))
    if rk: margins['rise'] = mg(s.get('max_rise_K'), rk, 'K', board_mean_K=s.get('mean_rise_K'))
else: r['losses'] = clip(15 - (s['loss_W'] - lo['ref_W']) * lo['slope'] - max(0, s['max_rise_K'] - lo['rise_K']) * lo['rise_slope'], 0, 15) if 'loss_W' in s and s.get('max_rise_K') is not None else None
r['placement'] = a.placement_points
an = []
if 'coup_sum' in s and 'expo' in s:
    v = s['coup_sum']['victims']; e = s['expo']
    an = [x for x in v.values() if x['cat'] in CATS]
    i2c_max = max([x['worst_mV'] for x in an if x['cat'] == 'I2C / SMBus'] or [0])
    an_sum = sum(x['worst_mV'] for x in an)
    n10 = sum(1 for x in an if x['worst_mV'] > no['n10_mV'])
    an_mV = no.get('an_mV') or no['an_mV_per_victim'] * max(1, len(an))
    r['noise'] = clip(10 - an_sum / an_mV - i2c_max / no['i2c_mV'] - no['n10_points'] * n10 - no['cross_points'] * e['cross_mm'], 0, 10)
    if BG is not None:
        # Noise against a pickup limit per victim: 10 x mean over victims of clip(2 x (1 - mV / limit), 0, 1): full
        # marks at half the limit. Victims: the scored ones of the coupling solve and every net budgets.noise names
        nb = BG.get('noise', {}); dflt = nb.get('default_mV', 10.0); named = {k: (x['mV'] if isinstance(x, dict) else x) for k, x in nb.get('victims', {}).items()}; mv = margins['victims'] = {}; fr = []
        for net, x in v.items():
            lim = bname(named, net) or named.get(x.get('label'))
            if lim is None and x['cat'] not in CATS: continue
            lim = lim or dflt; fr.append(clip(2 * (1 - x['worst_mV'] / lim), 0, 1))
            mv[net] = mg(round(x['worst_mV'], 2), lim, 'mV', cat=x['cat'], budget_from='budgets.json' if bname(named, net) or named.get(x.get('label')) else 'default_mV', points_share=round(fr[-1], 4))
        for nm in named:
            if not any(nm in (k, k.split('/')[-1], k.lstrip('/'), x.get('label')) for k, x in v.items()): mv[nm] = dict(measured=None, budget=named[nm], ratio=None, unit='mV', note='not a victim of the coupling solve (no such net, or it is an aggressor or the return net)')
        r['noise'] = 10 * sum(fr) / len(fr) if fr else 10.0; src['noise'] = 'budgets'
else: r['noise'] = None; i2c_max = an_sum = n10 = None
if 'clean' in s and 'tidy' in s:
    c = s['clean']; td = s['tidy']; m = c['track_mm'] / 1000
    ang = clip(3 - c['offangle_signal_n'] / m / 40, 0, 3)
    stp = clip(2.5 - c['stair_runs_per_m'] / 40, 0, 2.5)
    sq = clip(2 - (td['detour'] - 1.05) * 2 - (td['bends_per_mm'] - 0.35) * 1.5, 0, 2)
    wd = clip(2.5 * c['class_main_share'] - c['wsteps_mid'] / 40, 0, 2.5)
    ex = clip(2 * c['exits_bad_share'] / 0.3, 0, 2) if 'exits_bad_share' in c else 0      # bad pad exits cost up to 2 points: all of them at 30 % of the exits
    r['clean'] = max(ang + stp + sq + wd - ex, 0); r['clean_parts'] = dict(angles=round(ang, 2), stairs=round(stp, 2), squiggle=round(sq, 2), widths=round(wd, 2), pad_exits=round(-ex, 2))
else: r['clean'] = None
if a.cost_usd is not None:
    q = a.cost_usd / a.ref_usd
    r['cost'] = 5 if q <= 1 else (5 - 2.5 * (q - 1) if q <= 2 else max(0, 2.5 - 1.25 * (q - 2)))
else: q = None; r['cost'] = None
r['reuse'] = a.reuse_points
LINES = ('completion', 'ringing', 'losses', 'placement', 'noise', 'clean', 'manuf', 'cost', 'reuse')
MAX = dict(completion=15, ringing=20, losses=15, placement=15, noise=10, clean=10, manuf=5, cost=5, reuse=5)
if NOLOOPS: LINES = tuple(k for k in LINES if k != 'ringing'); del r['ringing']      # no hot loop declared: no Ringing line
if BG is not None and BG.get('rules'):
    # Rules /10: the share of soft rules met (a rule that could not be checked counts as not met); hard rules are the
    # gate line design_rules. No soft rule: no line
    soft = [x for x in (RJ or {}).get('rules', []) if not x.get('hard')]
    if RJ is None or soft:
        LINES += ('rules',); MAX['rules'] = 10
        r['rules'] = 10 * sum(1 for x in soft if x.get('ok') is True) / len(soft) if soft else None
    if RJ is not None:
        margins['rules'] = {x['id']: dict(kind=x['kind'], hard=bool(x.get('hard')), ok=x.get('ok'), measured=x.get('measured'), budget=x.get('limit'), ratio=x.get('ratio'), unit=x.get('unit'),
                                         where=x.get('where'), **({'checks': x['checks']} if x.get('checks') else {})) for x in RJ['rules']}
r['auto_total'] = sum(r[k] for k in LINES if r[k] is not None)
r['auto_max'] = sum(MAX[k] for k in LINES if r[k] is not None)
r['missing'] = [k for k in LINES if r[k] is None]
r['total'] = r['auto_total'] if not r['missing'] else None
c = s.get('clean', {}); td = s.get('tidy', {}); e = s.get('expo', {})
r['scales'] = dict(ringing=rg, losses=lo, noise=no, source=RB['source'], loops=NLOOPS)
if BG is not None:
    # which lines took their points from the budgets file; the rubric scales above still apply to the lines not named
    r['scales'].update(source='budgets', budgets=BGP, rubric_source=RB['source'], lines=src, operating_point=BG.get('operating_point'))
    r['margins'] = margins
if BG is not None or NOLOOPS:
    r['max_total'] = sum(MAX[k] for k in LINES)      # 100, less 20 without hot loops, plus 10 with soft rules
    r['auto_pct'] = round(100 * r['auto_total'] / r['auto_max'], 2) if r['auto_max'] else None
r['facts'] = dict(unconnected=unc, drc=drc, unconnected_refill=unc_r, drc_refill=drc_r, nH=hot[2] if hot else None, loss_W=s.get('loss_W'), rise_K=s.get('max_rise_K'),
                  an_sum_mV=None if an_sum is None else round(an_sum), i2c_max_mV=None if i2c_max is None else round(i2c_max), n10=n10,
                  cross_mm=e.get('cross_mm'), same_mm=e.get('same_mm'), usd=a.cost_usd, x_ref=None if q is None else round(q, 2),
                  offsig=c.get('offangle_signal_n'), detour=round(td['detour'], 2) if td else None, bends_per_mm=round(td['bends_per_mm'], 3) if td else None,
                  wsteps=c.get('wsteps_mid'), short=c.get('short_n'), stairs=c.get('stair_runs'), bad_exits=None if 'exits_n' not in c else f"{c['exits_corner']} corner, {c['exits_side']} side, {c['exits_slant']} slanted of {c['exits_n']}", stairs_per_m=c.get('stair_runs_per_m'),
                  cls=c.get('class_main_share'), vias=c.get('vias'), connection_width_warn=w.get('connection_width', 0),
                  dangling=w.get('track_dangling', 0) + w.get('via_dangling', 0), isolated=w.get('isolated_copper', 0))
if look: r['facts']['look'] = dict(verdict=look.get('verdict'), open=look.get('open'), kinds=sorted({f['kind'] for f in look.get('findings', []) if f.get('status', 'open') == 'open' and f.get('severity') != 'note'}))
json.dump(r, open(os.path.join(D, 'score.json'), 'w'), indent=1)
K = [('gate', 'Gate'), ('completion', 'Completion /15'), ('ringing', 'Ringing /20'), ('losses', 'Losses /15'), ('placement', 'Placement /15'), ('noise', 'Noise /10'),
     ('clean', 'Clean /10'), ('manuf', 'Manuf. /5'), ('cost', 'Cost /5'), ('reuse', 'Reuse /5'), ('total', 'Total /100')]
if 'rules' in LINES: K.insert(-1, ('rules', 'Rules /10'))
if NOLOOPS: K = [k for k in K if k[0] != 'ringing']
if 'max_total' in r: K[-1] = ('total', 'Total /%d' % r['max_total'])
f = lambda x: '-' if x is None else x if isinstance(x, str) else f'{x:.1f}'
md = ['| Board | ' + ' | '.join(k[1] for k in K) + ' |', '|---' * (len(K) + 1) + '|', f"| {s['tag']} | " + ' | '.join(f(r[k]) for k, _ in K) + ' |', '',
      f"Automatic lines: {r['auto_total']:.1f} of {r['auto_max']}" + (f" (missing: {', '.join(r['missing'])})" if r['missing'] else ''), '',
      f"Gate {st}: " + '; '.join(f"{c_['check']} {'ok' if c_['ok'] else 'FAIL' if c_['ok'] is False else 'not run'} ({c_['detail']})" for c_ in checks)]
if BG is not None:
    q = lambda m: '-' if m.get('ratio') is None else ('%.3f' if 0.995 < m['ratio'] < 1.005 else '%.2f') % m['ratio']
    g = lambda x: '-' if x is None else '%g' % x
    md += ['', f"Budgets ({BGP}; {BG.get('operating_point', 'no operating point stated')}). Each entry: measured / budget = share of the budget used (1.00 or less meets it)."]
    if margins.get('loops'): md.append('- Loops: ' + '; '.join(f"{k} {g(m['measured'])} / {g(m['budget'])} nH = {q(m)}" + ('' if m['budget_from'] == 'budgets.json' else ' (tier-1 limit)') for k, m in margins['loops'].items()))
    if margins.get('loss'):
        m = margins['loss']; md.append(f"- Copper loss: {g(m['measured'])} / {g(m['budget'])} W = {q(m)}" + (' (modes: ' + ', '.join(f"{k} {v_:g} W" for k, v_ in m['modes'].get('loss_W', {}).items()) + f"; {m['modes'].get('combine')})" if m.get('modes') else ''))
    if margins.get('rise'): m = margins['rise']; md.append(f"- Hottest copper rise: {g(m['measured'])} / {g(m['budget'])} K = {q(m)} (board mean {g(m.get('board_mean_K'))} K)")
    if margins.get('victims'): md.append('- Noise victims: ' + '; '.join(f"{k.lstrip('/')} {g(m['measured'])} / {g(m['budget'])} mV = {q(m)}" for k, m in margins['victims'].items()))
    for k, m in margins.get('rules', {}).items():
        md.append(f"- Rule {k} ({'hard' if m['hard'] else 'soft'}): {'ok' if m['ok'] else 'FAIL' if m['ok'] is False else 'not checked'}, {g(m['measured'])} / {g(m['budget'])} {m.get('unit') or ''} = {q(m)}" + (f" at ({m['where'].get('x')}, {m['where'].get('y')}) {m['where'].get('layer') or ''}" if m.get('where') else ''))
vp = os.path.join(D, 'viapad.json')      # helpers/viapad.py: a report line, not a gate
if os.path.exists(vp):
    v_ = json.load(open(vp)); md.append(f"- Vias in small pads: {v_['vias']} in {v_['small_pads']} pads" + (' (they drain the solder: move them, or order filled and capped vias; layout.sh viapad)' if v_['small_pads'] else ''))
if not look and not a.need_look: md += ['', 'Picture review: not run (layout.sh look). The scores do not see scattered power parts, odd pours or untidy tracks.']
open(os.path.join(D, 'score.md'), 'w').write('\n'.join(md) + '\n')
print('\n'.join(md))
