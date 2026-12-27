"""pns_close.py: close open connections with KiCad's push-and-shove router (PNS) in a live pcbnew (IPC API).

  pns_close.py --sock=ipc://<dir>/sock/api.sock --dir=<work dir> --board=<work board file> --conns=<conns.json>
               --base-drc=<drc.json of the work board> --pro=<.kicad_pro for DRC> [--mode=walk|shove]
               [--constraints=<BOARD_CONSTRAINTS> --loss-ref=W --loss-tol=0.01] [--protect=<nets.json>] [--skip=<nets.json>] [--protect-classes=A,B] [--timeout=S] [--out=<result.json>]

For each open connection in conns.json ({"net", "a": {kind, x, y, layer}, "b": {...}}) the script selects one end
over the API (a pad, a track or a via: the two items KiCad's DRC names for the open connection), zooms the view to
it and presses Shift+F through XTEST ("Attempt Finish Selected (Autoroute)": run_action of that action routes nothing
in KiCad 10.0.9). If that end gives nothing, the other end is tried. A router that does not finish within TIMEOUT s
is stopped with Escape (a stuck router answers every API call with AS_BUSY).

A change is checked at once and taken net by net:
  - every track and via the router added, removed or moved is listed; a change to a protected net (power, plane and
    high-current nets: --protect) or to any zone is undone without a DRC;
  - the board is saved as a copy (trial.kicad_pcb) and kicad-cli DRC runs on it: the change is kept only when the
    open connections drop, the net's own open connections drop, and no DRC error or warning type grows. Kept: the
    work board is saved. Not kept: the work board is reverted from disk. PNS does not route round copper pours
    (KiCad expects a refill after routing), so the saved copy is refilled the way the kit fills (pcbnew python), and with --constraints its DC loss
    (the kit's dc_score.py) may not exceed --loss-ref by more than --loss-tol (1 %).
Needs DISPLAY (the X server pcbnew draws on), kicad-python and python-xlib, xclick.py beside this file, docker with
KICAD_IMAGE for kicad-cli. Writes --out: per connection {net, result, time_s, ...} and the last DRC summary.
"""
import sys, os, json, time, subprocess, shutil, math, collections
from kipy import KiCad
from kipy.errors import ApiError
from kipy.board_types import BoardLayer, Via, Track
from kipy.geometry import Vector2

A = {kv[0].replace('-', '_'): kv[1] for kv in (x[2:].split('=', 1) for x in sys.argv[1:] if x.startswith('--') and '=' in x)}
W = os.path.abspath(A['dir']); CW = A.get('cdir', '/w'); BOARD = A['board']; MODE = A.get('mode', 'walk')
TIMEOUT = float(A.get('timeout', os.environ.get('PNS_TIMEOUT', '8')))
# kicad-cli DRC and the pcbnew-python refill/dump run in one container: the pcbnew image (KiCad 11 has no pcbnew module)
IMG = os.environ.get('PNS_IMAGE') or os.environ.get('KICAD_PY_IMAGE') or os.environ.get('KICAD_IMAGE', 'kicad/kicad:10.0')
REPO = os.environ.get('REPO', os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../..')))
LTOL = float(A.get('loss_tol', '0.01'))
XC = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'xclick.py')]
PROTECT = set(json.load(open(A['protect']))) if A.get('protect') else set()
SKIP = set(json.load(open(A['skip']))) if A.get('skip') else set()
PROTECT_CLASSES = set(A.get('protect_classes', 'HighCurrent,Power,GND').split(','))
k = KiCad(socket_path=A['sock'], timeout_ms=300000); b = k.get_board()
NM = 1e6
VIA_D, VIA_DRILL = int(float(A.get('via', '0.45')) * NM), int(float(A.get('via_drill', '0.3')) * NM)
VIA_TRIES = int(A.get('via_tries', os.environ.get('PNS_VIA_TRIES', '4')))      # via plans tried per connection
VIA_KIT = A.get('via_kit', os.environ.get('PNS_VIA_KIT', '1')) == '1'          # when PNS lays nothing from the via: the router's own path

def log(*a):
    print(*a, flush=True)

def drc_summary(path):
    d = json.load(open(path))
    err = collections.Counter(v['type'] for v in d['violations'] if v['severity'] == 'error')
    warn = collections.Counter(v['type'] for v in d['violations'] if v['severity'] == 'warning')
    un = collections.Counter()
    for u in d.get('unconnected_items', []):
        for it in u['items'][:1]:
            s = it['description']; un[s[s.find('[') + 1:s.find(']')] if '[' in s else '?'] += 1
    return dict(err=err, warn=warn, un=un, n_un=sum(un.values()), n_err=sum(err.values()))

FILL_PY = '''import pcbnew, sys
b = pcbnew.LoadBoard(sys.argv[1]); b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(sys.argv[1])
'''

def run_drc(pcb, fill=False):
    """kicad-cli DRC on <W>/<pcb> with the original project rules beside it, and its DC loss (cu_dump.py in KiCad's
    python, then the kit's dc_score.py with --constraints) when --constraints is given; returns the DRC summary + loss_W"""
    stem = pcb[:-len('.kicad_pcb')]
    shutil.copy(A['pro'], os.path.join(W, stem + '.kicad_pro'))
    dru = A['pro'][:-len('.kicad_pro')] + '.kicad_dru'
    if os.path.exists(dru): shutil.copy(dru, os.path.join(W, stem + '.kicad_dru'))
    out = stem + '.drc.json'; dc = A.get('constraints')
    cmd = f'kicad-cli pcb drc --severity-all --format json -o {out} {pcb} >/dev/null 2>&1'
    if fill:
        open(os.path.join(W, 'pns_fill.py'), 'w').write(FILL_PY)
        cmd = f'python3 pns_fill.py {pcb} >/dev/null 2>&1; ' + cmd
    if dc:
        shutil.copy(os.path.join(REPO, 'tools/copper/cu_dump.py'), W)
        cmd += f'; python3 cu_dump.py {pcb} {stem}.json >/dev/null 2>&1'
    subprocess.run(['docker', 'run', '--rm', '-u', '0', '--cpus', os.environ.get('PNS_CPUS', '2'), '-v', W + ':/w', '-w', '/w', IMG,
                    'sh', '-c', cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    s = drc_summary(os.path.join(W, out)); s['loss_W'] = None
    if dc:
        j = os.path.join(W, stem)
        subprocess.run([os.environ.get('PNS_DC_PY', 'python3'),
                        os.path.join(REPO, 'tools/copper/dc_score.py'), j + '.kicad_pcb', j + '.json', dc, j + '.dc.json'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            d = json.load(open(j + '.dc.json')); nets = d.get('nets', d)
            s['loss_W'] = round(sum(v.get('loss_W', 0) for v in nets.values() if isinstance(v, dict)), 4)
        except Exception: pass
    return s

def idle():
    try: b.get_vias(); return True
    except ApiError: return False

def wait_idle(t):
    t0 = time.time()
    while time.time() - t0 < t:
        if idle(): return True
        time.sleep(0.2)
    return idle()

def snap():
    """id -> (kind, net, geometry) of every track and via, and the zone count"""
    s = {}
    for t in b.get_tracks():
        s[t.id.value] = ('T', t.net.name, t.layer, t.start.x, t.start.y, t.end.x, t.end.y, t.width)
    for v in b.get_vias():
        s[v.id.value] = ('V', v.net.name, v.position.x, v.position.y)
    return s

def diff(s0, s1):
    added = [s1[i] for i in s1 if i not in s0 or s0[i] != s1[i]]
    removed = [s0[i] for i in s0 if i not in s1 or s0[i] != s1[i]]
    return added, removed

LAYERS = {'F.Cu': BoardLayer.BL_F_Cu, 'In1.Cu': BoardLayer.BL_In1_Cu, 'In2.Cu': BoardLayer.BL_In2_Cu,
          'In3.Cu': BoardLayer.BL_In3_Cu, 'In4.Cu': BoardLayer.BL_In4_Cu, 'B.Cu': BoardLayer.BL_B_Cu}

def find_item(end, net):
    """the API item DRC named: pad (at its position), track (an end or the nearest point at the position), via"""
    x, y = end['x'] * NM, end['y'] * NM; kind = end['kind']
    if kind == 'pad':
        c = [p for p in b.get_pads() if p.net.name == net]
        key = lambda p: math.hypot(p.position.x - x, p.position.y - y)
    elif kind == 'via':
        c = [v for v in b.get_vias() if v.net.name == net]
        key = lambda v: math.hypot(v.position.x - x, v.position.y - y)
    elif kind == 'teardrop':   # DRC names a pad's teardrop as the end once the board is refilled: take the pad or via under it
        c = [p for p in b.get_pads() if p.net.name == net] + [v for v in b.get_vias() if v.net.name == net]
        key = lambda p: math.hypot(p.position.x - x, p.position.y - y)
        best = min(c, key=key) if c else None
        return best if best is not None and key(best) < 1.5 * NM else None
    elif kind == 'track':
        L = LAYERS.get(end.get('layer'))
        c = [t for t in b.get_tracks() if t.net.name == net and (L is None or t.layer == L)]
        def key(t):
            ax, ay, bx, by = t.start.x, t.start.y, t.end.x, t.end.y
            dx, dy = bx - ax, by - ay; q = dx * dx + dy * dy
            u = 0 if q == 0 else max(0, min(1, ((x - ax) * dx + (y - ay) * dy) / q))
            return math.hypot(ax + u * dx - x, ay + u * dy - y)
    else:
        return None
    if not c: return None
    best = min(c, key=key)
    return best if key(best) < 0.05 * NM else None

def press_finish(item, layer):
    b.clear_selection(); b.add_to_selection([item])
    if layer in LAYERS:
        try: b.set_active_layer(LAYERS[layer])
        except ApiError: pass
    k.run_action('common.Control.zoomFitSelection'); time.sleep(0.2)
    subprocess.run(XC + ['m:670,400', 'key:shift+F'], check=True); time.sleep(0.3)
    ok = wait_idle(TIMEOUT)
    if os.environ.get('PNS_SHOTS') == '1':
        try:
            from PIL import ImageGrab
            global SHOT; SHOT = globals().get('SHOT', 0) + 1
            ImageGrab.grab(xdisplay=os.environ.get('DISPLAY')).save(os.path.join(W, f'shot_{MODE}_{SHOT:02d}.png'))
        except Exception as ex: log(f'  (screenshot failed: {ex})')
    if not ok:
        subprocess.run(XC + ['key:Escape', 'sleep:0.4', 'key:Escape'], check=True)
        if not wait_idle(10):
            subprocess.run(XC + ['key:Escape', 'sleep:0.4', 'key:Escape', 'sleep:0.4', 'key:Escape'], check=True)
            wait_idle(20)
    b.clear_selection()
    return ok

def revert():
    b.revert(); wait_idle(60)

def parse_end(it):
    s = it['description']; kind = s.split(' ', 1)[0].lower()
    on = s.split(' on ', 1)[1] if ' on ' in s else ''
    return dict(kind=kind, x=it['pos']['x'], y=it['pos']['y'], layer=on.split(' ')[0].rstrip(','), desc=s)

def open_conns(drc_path):
    out = []
    for u in json.load(open(drc_path)).get('unconnected_items', []):
        if len(u['items']) != 2: continue
        a, c = (parse_end(i) for i in u['items'])
        s = u['items'][0]['description']; out.append(dict(net=s[s.find('[') + 1:s.find(']')], a=a, b=c))
    return out

# nets PNS may not touch and does not route: protected classes, nets with a zone (planner copper), --protect list
nets = b.get_nets(); ncls = b.get_netclass_for_nets(nets)
for n in nets:
    cl = ncls.get(n.name)
    names = set((cl.name if cl else 'Default').split(',')) if cl else {'Default'}
    if names & PROTECT_CLASSES: PROTECT.add(n.name)
from kipy.proto.board.board_types_pb2 import ZT_COPPER, ZT_TEARDROP
for z in b.get_zones():   # copper pours only (teardrops are zones too, on almost every routed net)
    try:
        if z.type == ZT_COPPER and z.net and z.net.name: PROTECT.add(z.net.name)
    except Exception: pass
# the reference every trial is compared with: the board as this pcbnew saves it (fills as the kit made them)
for f in ('filled.kicad_pcb', 'filled.drc.json', 'vsites.json'):   # left by an earlier session
    if os.path.exists(os.path.join(W, f)): os.remove(os.path.join(W, f))
b.save_as(CW + '/start.kicad_pcb', overwrite=True, include_project=False); base = run_drc('start.kicad_pcb')
A['base_drc'] = os.path.join(W, 'start.drc.json'); LOSS0 = base['loss_W']
LOSS_REF = float(A['loss_ref']) if A.get('loss_ref') else LOSS0   # the routed board's loss: the tolerance holds for all sessions together
conns = []
for c in open_conns(A['base_drc']):
    if c['net'] in PROTECT or not c['net']: log(f'  {c["net"]:40s} skipped (power / plane / zone net)'); continue
    if c['net'] in SKIP: log(f'  {c["net"]:40s} skipped (--skip)'); continue
    if c['a']['kind'] == 'zone' or c['b']['kind'] == 'zone': log(f'  {c["net"]:40s} skipped (zone end)'); continue
    conns.append(c)
results = []
log(f'pns {MODE}: {len(conns)} open connections, start: {base["n_un"]} unconnected, {base["n_err"]} DRC errors, loss {LOSS0} W')

HOT_REF = A.get('hot_ref') if A.get('hot_ref') and os.path.exists(A.get('hot_ref')) else None
HOT_TOL = float(os.environ.get('PNS_HOT_TOL', '0.005'))

def hot_up():
    """the hot loops of the filled trial board (grade/hot.sh, about 1 min) against --hot-ref: ['hot <loop> +x nH', ...]"""
    subprocess.run(['bash', os.path.join(REPO, 'tools/layout/grade/hot.sh'), W, 'trial'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        g0 = {x['loop']: x['loop_total_nH'] for x in json.load(open(HOT_REF))}
        g1 = {x['loop']: x['loop_total_nH'] for x in json.load(open(os.path.join(W, 'hot_trial', 'hot_gate.json')))}
    except Exception as ex: return [f'hot solve failed ({ex})']
    return [f'hot {l} {g1[l] - g0[l]:+.3f} nH' for l in g1 if l in g0 and isinstance(g1[l], (int, float)) and isinstance(g0[l], (int, float)) and g1[l] - g0[l] > HOT_TOL + 1e-6]

def attempt(net, it, layer, label, res, s0=None, pre=None, premade=(), press=True, group=()):
    """Shift+F from item it (press=False: no router, the change is what is already on the board since s0); keep the
    change when it passes the checks (returns True), else revert. premade: snap entries laid before (stub and via)
    that do not count as the router's work."""
    global base
    s0 = s0 or snap()
    if pre: pre()
    finished = press_finish(it, layer) if press else True
    s1 = snap(); add, rem = diff(s0, s1)
    if not add and not rem:
        res.setdefault('notes', []).append(f'{label}: ' + ('nothing laid' if finished else 'stuck, Escape')); return False
    if press and not any(x[0] == 'T' and x[1] == net and x not in premade for x in add):
        res.setdefault('notes', []).append(f'{label}: ' + ('nothing laid from it' if finished else 'stuck, Escape')); revert(); return False
    others = sorted({x[1] for x in add + rem if x[1] != net})
    prot = [n for n in others if n in PROTECT]
    if prot:
        res.setdefault('notes', []).append(f'{label}: moved protected copper of ' + ', '.join(prot)); revert(); return False
    if group and set(others) - set(group):   # fence: only the pulled nets may change
        res.setdefault('notes', []).append(f'{label}: moved copper of nets outside the group: ' + ', '.join(sorted(set(others) - set(group)))); revert(); return False
    # PNS does not route round copper pours (KiCad refills them after routing): the saved copy is refilled the way
    # the kit fills (pcbnew python ZONE_FILLER, as eapply.py), then checked. pcbnew's own refill over the API gave
    # other fills than the kit's on an untouched board (a hot loop 0.07 nH up), so the live board is not refilled.
    for f in ('trial.kicad_pcb', 'trial.kicad_prl'):   # the fill (root in docker) leaves a file pcbnew may not overwrite
        if os.path.exists(os.path.join(W, f)): os.remove(os.path.join(W, f))
    b.save_as(CW + '/trial.kicad_pcb', overwrite=True, include_project=False)
    d = run_drc('trial.kicad_pcb', fill=True)
    worse = sorted(t for t in set(d['err']) | set(d['warn']) if d['err'][t] > base['err'][t] or d['warn'][t] > base['warn'][t])
    if LOSS_REF is not None and d['loss_W'] is not None and d['loss_W'] > LOSS_REF * (1 + LTOL):
        worse.append(f'loss {LOSS_REF:.3f}->{d["loss_W"]:.3f} W')
    gworse = [f'{m.split("/")[-1]} {base["un"].get(m, 0)}->{d["un"].get(m, 0)} open' for m in group if d['un'].get(m, 0) > base['un'].get(m, 0)]
    if gworse: worse.append('pulled nets more open: ' + ', '.join(gworse))
    if d['n_un'] < base['n_un'] and d['un'].get(net, 0) < base['un'].get(net, 0) and not worse and MODE in ('via', 'fence') and HOT_REF:
        worse += hot_up()        # a via and an inner-layer track can cut the return copper under a hot loop
    if d['n_un'] < base['n_un'] and d['un'].get(net, 0) < base['un'].get(net, 0) and not worse:
        b.save(); wait_idle(30)
        L = sum(math.hypot(x[5] - x[3], x[6] - x[4]) for x in add if x[0] == 'T' and x[1] == net) / NM
        res.update(result='closed', how=label, segs=sum(1 for x in add if x[0] == 'T' and x[1] == net),
                   vias=sum(1 for x in add if x[0] == 'V'), len_mm=round(L, 2), moved_nets=others,
                   unconnected=f'{base["n_un"]}->{d["n_un"]}', loss_W=d['loss_W'])
        shutil.copy(os.path.join(W, 'trial.kicad_pcb'), os.path.join(W, 'filled.kicad_pcb'))
        shutil.copy(os.path.join(W, 'trial.drc.json'), os.path.join(W, 'filled.drc.json')); VS.clear(); FP.clear()   # via sites change with the board
        base = d; return True
    rej = os.path.join(W, 'rejected'); os.makedirs(rej, exist_ok=True)
    global NREJ; NREJ = globals().get('NREJ', 0) + 1
    tag = f'{NREJ:02d}_' + ''.join(ch if ch.isalnum() else '_' for ch in net) + '_' + ''.join(ch if ch.isalnum() else '_' for ch in label)[:100]
    for ext in ('.kicad_pcb', '.drc.json'): shutil.copy(os.path.join(W, 'trial' + ext), os.path.join(rej, f'{MODE}_{tag}{ext}'))
    why = (['new ' + ','.join(worse)] if worse else []) + ([] if d['un'].get(net, 0) < base['un'].get(net, 0) else ['net still open'])
    res.setdefault('notes', []).append(f'{label}: not kept ({"; ".join(why)}; unconnected {base["n_un"]}->{d["n_un"]}' + (f', loss {d["loss_W"]:.3f} W' if d.get('loss_W') else '') + ')')
    revert(); return False

VS = {}
# ---- via step (--mode=via): a stub and a via at a legal site next to a boxed pad, then PNS from the via on the layer
# the kit router's search says gets through; vsites.py (the router's rules and escape search) gives the sites

def vsites(pcb, drc, nets=None):
    """dump <W>/<pcb> (edump.py in KiCad's python) and run vsites.py on it with <W>/<drc>: {(net, a xy, b xy): record}"""
    stem = pcb[:-len('.kicad_pcb')]
    shutil.copy(os.path.join(REPO, 'tools/layout/route/edump.py'), W)
    subprocess.run(['docker', 'run', '--rm', '-u', '0', '--cpus', os.environ.get('PNS_CPUS', '2'), '-v', W + ':/w', '-w', '/w', IMG,
                    'sh', '-c', f'python3 edump.py {pcb} {stem}.e.json'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    cmd = ['python3', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vsites.py'), os.path.join(W, stem + '.e.json'), os.path.join(W, drc),
           '--json=' + os.path.join(W, 'vsites.json'), '--protect-classes=' + ','.join(sorted(PROTECT_CLASSES))]
    json.dump(sorted(PROTECT), open(os.path.join(W, 'vprotect.json'), 'w')); cmd.append('--protect=' + os.path.join(W, 'vprotect.json'))
    if nets: cmd.append('--nets=' + ','.join(nets))
    with open(os.path.join(W, 'vsites.txt'), 'a') as f:
        subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT)
    out = {}
    try:
        for r in json.load(open(os.path.join(W, 'vsites.json'))): out[ckey(r)] = r
    except Exception: pass
    return out

def ckey(c):
    return (c['net'],) + tuple(sorted(((round(c['a']['x'], 2), round(c['a']['y'], 2)), (round(c['b']['x'], 2), round(c['b']['y'], 2)))))

def via_plans(r):
    """(label, [sites], finish layer, router path items) best first: one via that gets through on one layer, then a
    via at both ends, then plans whose rest needs the router's own vias (only its path can lay those)"""
    plans = []
    for e in r['ends']:
        for s in e['sites']:
            q = s.get('reach')
            if q and q.get('items'): plans.append((f'via {e.get("ref")}.{e.get("pad")} {s["via"][0]:.2f},{s["via"][1]:.2f}', [s], q['layer'], q['items'],
                                                   sum(1 for it in q['items'] if it[0] == 'V'), s['dist'] + 0.2 * q['len']))
    q = r.get('both')
    if q and q.get('items'):
        sa, sb = r['ends'][0]['sites'][0], r['ends'][1]['sites'][0]
        plans.append((f'vias at both ends {sa["via"][0]:.2f},{sa["via"][1]:.2f} + {sb["via"][0]:.2f},{sb["via"][1]:.2f}', [sa, sb], q['layer'], q['items'],
                      sum(1 for it in q['items'] if it[0] == 'V'), sa['dist'] + sb['dist'] + 0.2 * q['len']))
    plans.sort(key=lambda p: (p[4], p[5]))
    return plans

def lay(items, net_obj):
    """create tracks ("T", L, ax, ay, bx, by, w) and vias ("V", -1, x, y, d, drill) of the kit's form on the board"""
    tv = [v for v in b.get_vias() if abs(v.diameter - VIA_D) < 1000] or b.get_vias()
    new = []
    for it in items:
        if it[0] == 'T':
            t = Track(); t.start = Vector2.from_xy(int(round(it[2] * NM)), int(round(it[3] * NM))); t.end = Vector2.from_xy(int(round(it[4] * NM)), int(round(it[5] * NM)))
            t.width = int(round(it[6] * NM)); t.layer = LAYERS[LNAMES[it[1]]]; t.net = net_obj
            if t.start.x == t.end.x and t.start.y == t.end.y: continue
            new.append(t)
        else:
            v = Via(); v.position = Vector2.from_xy(int(round(it[2] * NM)), int(round(it[3] * NM))); v.net = net_obj
            if tv: v.type = tv[0].type
            v.diameter = VIA_D; v.drill_diameter = VIA_DRILL; new.append(v)
    if new: b.create_items(new)
    wait_idle(10)

LNAMES = ['F.Cu', 'In1.Cu', 'In2.Cu', 'In3.Cu', 'In4.Cu', 'B.Cu']

def stub(s, via=True):
    its = [('T', s['L'], s['pts'][j][0], s['pts'][j][1], s['pts'][j + 1][0], s['pts'][j + 1][1], SIG_W) for j in range(len(s['pts']) - 1)]
    return its + ([('V', -1, s['via'][0], s['via'][1], VIA_D / NM, VIA_DRILL / NM)] if via else [])

VIA_GAP = [float(g) for g in A.get('via_gap', os.environ.get('PNS_VIA_GAP', '0.8,0.5')).split(',') if float(g) > 0]

def split_path(path, gap):
    """a one-layer path of the router (tracks in order) without its middle <gap> share: (head items, tail items)"""
    ts = [it for it in path if it[0] == 'T']
    if not ts or any(it[0] == 'V' for it in path) or len({it[1] for it in ts}) > 1: return [], []
    L = [math.hypot(t[4] - t[2], t[5] - t[3]) for t in ts]; tot = sum(L)
    if tot < 0.8: return [], []
    a, z = tot * (1 - gap) / 2, tot * (1 + gap) / 2
    head, tail, acc = [], [], 0.0
    for t, l in zip(ts, L):
        s0, s1 = acc, acc + l; acc = s1
        def pt(d):
            u = 0 if l == 0 else (d - s0) / l; return (round(t[2] + u * (t[4] - t[2]), 4), round(t[3] + u * (t[5] - t[3]), 4))
        if s0 < a: q = pt(min(s1, a)); head.append((t[0], t[1], t[2], t[3], q[0], q[1], t[6]))
        if s1 > z: q = pt(max(s0, z)); tail.append((t[0], t[1], q[0], q[1], t[4], t[5], t[6]))
    return [h for h in head if math.hypot(h[4] - h[2], h[5] - h[3]) > 1e-3], [h for h in tail if math.hypot(h[4] - h[2], h[5] - h[3]) > 1e-3]

SIG_W = float(A.get('w', os.environ.get('PNS_W', '0.15')))

def via_step(c, res):
    """the via plans of connection c, best first, PNS_VIA_TRIES of them: stub + via (+ the far end's), Shift+F from the
    via on the plan's layer; when PNS lays nothing, the router's own path for the rest (PNS_VIA_KIT=1)"""
    global VS
    net = c['net']; r = VS.get(ckey(c))
    if r is None:
        VS.update(vsites('start.kicad_pcb' if not os.path.exists(os.path.join(W, 'filled.kicad_pcb')) else 'filled.kicad_pcb',
                         'start.drc.json' if not os.path.exists(os.path.join(W, 'filled.drc.json')) else 'filled.drc.json', [net]))
        r = VS.get(ckey(c))
    if r is None: res.setdefault('notes', []).append('vsites: connection not found'); return False
    for e in r['ends']:
        for k in ('nosite', 'fenced'):
            if e.get(k): res.setdefault('findings', []).append(e[k])
    netobj = next((p.net for p in b.get_pads() if p.net.name == net), None)
    plans = via_plans(r)
    if not plans: res.setdefault('notes', []).append('via: no site gets through (vsites)'); return False
    for label, sites, layer, path, nv, _ in plans[:VIA_TRIES]:
        if nv == 0 and len(sites) == 1 and layer == sites[0]['layer'] and all(it[1] == sites[0]['L'] for it in path if it[0] == 'T'):
            # the router's way from the site stays on the pad's layer: the stub and that path without the via (an
            # escape PNS's walk-around did not find from the pad)
            s0 = snap(); lay(stub(sites[0], via=False) + path, netobj)
            if attempt(net, None, None, f'{label.replace("via", "escape", 1)} + router path on {layer}, no via', res, s0=s0, press=False): return True
            continue
        # 1. stub + via, Shift+F from the via on the plan's layer
        if nv == 0:
            s0 = snap()
            for s in sites: lay(stub(s), netobj)
            pre = snap(); premade = set(diff(s0, pre)[0])
            v = min((x for x in b.get_vias() if x.net.name == net), key=lambda x: math.hypot(x.position.x - sites[0]['via'][0] * NM, x.position.y - sites[0]['via'][1] * NM))
            if attempt(net, v, layer, f'{label}, PNS from the via on {layer}', res, s0=s0, premade=premade): return True
        # 2. Attempt Finish routes a ratsnest edge, and the edge between two pieces runs between their nearest
        #    anchors, rarely from the new via: lay the router's path but its middle (PNS_VIA_GAP, 50 %) so the two
        #    ends of the gap are the nearest anchors, then Shift+F from the first piece on that layer
        for gap in (VIA_GAP if nv == 0 else []):
            head, tail = split_path(path, gap)
            if head and tail:
                s0 = snap()
                for s in sites: lay(stub(s), netobj)
                lay(head + tail, netobj); pre = snap(); premade = set(diff(s0, pre)[0])
                e = head[-1]; t = min((x for x in b.get_tracks() if x.net.name == net and x.layer == LAYERS[layer]),
                                      key=lambda x: math.hypot(x.end.x - e[4] * NM, x.end.y - e[5] * NM) + math.hypot(x.start.x - e[2] * NM, x.start.y - e[3] * NM))
                if attempt(net, t, layer, f'{label}, router path with a {gap:.0%} gap, PNS on {layer}', res, s0=s0, premade=premade): return True
        if not VIA_KIT: continue
        # 3. the router's whole path
        s0 = snap()
        lay([it for s in sites for it in stub(s)] + list(path), netobj)
        if attempt(net, None, None, f'{label} + router path on {layer} ({len(path)} items)', res, s0=s0, press=False): return True
    return False


# ---- fence step (--mode=fence): a pin FENCED by other signal nets' routes. fence.py (the kit router's world and its
# negotiated rip-up) finds the groups of fence nets that, pulled, let the boxed connection close and come back whole;
# here: the group's pulled copper off, the boxed connection laid, the pulled nets laid again (PNS Attempt Finish from
# the cut ends, then the router for what PNS left open, rip-up among the pulled nets), one accept check for the group
FP = {}
def short(nm):
    p = nm.strip('/').split('/')
    return (p[-2].replace('USB ', '') + '/' + p[-1]) if len(p) > 1 and 'Port' in p[-2] else p[-1]
PNSLAID = [None]
FENCE_TRIES = int(os.environ.get('PNS_FENCE_TRIES', '2'))      # plans (groups) tried in pcbnew per connection
FENCE_PNS = os.environ.get('PNS_FENCE_PNS', '1') == '1'         # PNS first for the pulled nets (else the router's routes)

def dump(pcb):
    """edump.py on <W>/<pcb> with the run's project beside it (net classes: the HighCurrent clearance)"""
    stem = pcb[:-len('.kicad_pcb')]
    shutil.copy(A['pro'], os.path.join(W, stem + '.kicad_pro'))
    dru = A['pro'][:-len('.kicad_pro')] + '.kicad_dru'
    if os.path.exists(dru): shutil.copy(dru, os.path.join(W, stem + '.kicad_dru'))
    shutil.copy(os.path.join(REPO, 'tools/layout/route/edump.py'), W)
    subprocess.run(['docker', 'run', '--rm', '-u', '0', '--cpus', os.environ.get('PNS_CPUS', '2'), '-v', W + ':/w', '-w', '/w', IMG,
                    'sh', '-c', f'python3 edump.py {pcb} {stem}.e.json'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    return os.path.join(W, stem + '.e.json')

def fence_cmd(ej, extra):
    cmd = ['python3', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fence.py'), ej] + extra + \
          ['--protect-classes=' + ','.join(sorted(PROTECT_CLASSES)), '--protect=' + os.path.join(W, 'vprotect.json'), '--norip=' + os.path.join(W, 'norip.json')]
    json.dump(sorted(PROTECT), open(os.path.join(W, 'vprotect.json'), 'w'))
    if not os.path.exists(os.path.join(W, 'norip.json')): json.dump([], open(os.path.join(W, 'norip.json'), 'w'))
    with open(os.path.join(W, 'fence.txt'), 'a') as f:
        subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT)

def fence_plans(net):
    pcb = 'filled.kicad_pcb' if os.path.exists(os.path.join(W, 'filled.kicad_pcb')) else 'start.kicad_pcb'
    drc = 'filled.drc.json' if os.path.exists(os.path.join(W, 'filled.drc.json')) else 'start.drc.json'
    out = os.path.join(W, 'fplan.json')
    if os.path.exists(out): os.remove(out)
    n0 = sum(1 for _ in open(os.path.join(W, 'fence.txt'))) if os.path.exists(os.path.join(W, 'fence.txt')) else 0
    fence_cmd(dump(pcb), [os.path.join(W, drc), '--json=' + out, '--nets=' + net])
    for ln in open(os.path.join(W, 'fence.txt')).readlines()[n0:]:
        if ln.startswith(('FENCE ', '  pull ')): log('    ' + ln.rstrip())
    try: return {ckey(r): r for r in json.load(open(out))}
    except Exception: return {}

LIDX = {v: i for i, v in enumerate(LNAMES)}
LOFB = {LAYERS[k]: k for k in LAYERS}

def kit_items(entries):
    """snap entries -> the kit's item tuples"""
    out = []
    for x in entries:
        if x[0] == 'T': out.append(['T', LIDX[LOFB[x[2]]], x[3] / NM, x[4] / NM, x[5] / NM, x[6] / NM, x[7] / NM])
        else: out.append(['V', -1, x[2] / NM, x[3] / NM, VIA_D / NM, VIA_DRILL / NM])
    return out

def remove_entries(nets_items):
    """take tracks/vias off: kit-dump items {kind, uuid, net, a, b / x, y}; by uuid, else by geometry"""
    ts, vs = b.get_tracks(), b.get_vias(); byid = {t.id.value: t for t in ts}; byid.update({v.id.value: v for v in vs})
    rm = []
    for it in nets_items:
        o = byid.get(it.get('uuid'))
        if o is None:
            if it['kind'] == 'T':
                c = [t for t in ts if t.net.name == it['net'] and abs(t.start.x - it['a'][0] * NM) + abs(t.start.y - it['a'][1] * NM) + abs(t.end.x - it['b'][0] * NM) + abs(t.end.y - it['b'][1] * NM) < 4000]
            else:
                c = [v for v in vs if v.net.name == it['net'] and abs(v.position.x - it['x'] * NM) + abs(v.position.y - it['y'] * NM) < 4000]
            o = c[0] if c else None
        if o is not None: rm.append(o)
    if rm: b.remove_items(rm); wait_idle(10)
    return len(rm)

def drop_teardrops(nets, pts):
    """teardrops of the pulled nets at the cut points (KiCad adds them to a pad's track; the track is gone)"""
    try:
        zs = [z for z in b.get_zones() if z.type == ZT_TEARDROP and z.net and z.net.name in nets]
    except Exception: return 0
    rm = []
    for z in zs:
        try: bb = b.get_item_bounding_box(z)
        except Exception: continue
        if bb is None: continue
        x0, y0 = bb.pos.x, bb.pos.y; x1, y1 = x0 + bb.size.x, y0 + bb.size.y
        if any(x0 - 0.3 * NM <= p[0] * NM <= x1 + 0.3 * NM and y0 - 0.3 * NM <= p[1] * NM <= y1 + 0.3 * NM for p in pts): rm.append(z)
    if rm: b.remove_items(rm); wait_idle(10)
    return len(rm)

def fence_try(c, pl, res, pns):
    net = c['net']; g = pl['pulled']; tag = pl.get('tag') or '+'.join(short(x) for x in pl['group'])
    label = f'pull {tag} ({len(pl["rip"])} tracks/vias of {", ".join(short(x) for x in g)}), boxed: {pl["how"]}, pulled nets: ' + ('PNS then router' if pns else 'router')
    nobj = {p.net.name: p.net for p in b.get_pads() if p.net.name in set(g) | {net}}
    s0 = snap()
    nrm = remove_entries(pl['rip'])
    pts = [it['a'] for it in pl['rip'] if it['kind'] == 'T'] + [it['b'] for it in pl['rip'] if it['kind'] == 'T']
    ntd = drop_teardrops(set(g), pts)
    lay(pl['boxed'], nobj[net])
    if not pns:
        for m, its in pl['routes'].items():
            if its and m in nobj: lay(its, nobj[m])
    else:
        s1 = snap(); presses = 0
        for m in g:
            for e in pl['ends'].get(m, []):
                it = find_item(dict(kind=e[3], x=e[0], y=e[1], layer=e[2]), m)
                if it is None: continue
                press_finish(it, e[2]); presses += 1
        s2 = snap(); add, rem = diff(s1, s2)
        if rem or any(x[1] not in g for x in add):   # walk-around moves nothing; if it did, that is not ours to keep
            res.setdefault('notes', []).append(f'{label}: PNS moved other copper'); revert(); return False
        dyn = collections.defaultdict(list)
        for x in add: dyn[x[1]].append(x)
        # what is still open goes to the router (rip-up among the pulled nets' new copper; the boxed route a wall)
        for f in ('fwork.kicad_pcb', 'fwork.kicad_prl'):
            if os.path.exists(os.path.join(W, f)): os.remove(os.path.join(W, f))
        b.save_as(CW + '/fwork.kicad_pcb', overwrite=True, include_project=False)
        req = dict(dyn={m: kit_items(v) for m, v in dyn.items()}, route=g, target={m: pl['pieces0'][m] for m in g}, pin=[])
        json.dump(req, open(os.path.join(W, 'freq.json'), 'w'))
        out = os.path.join(W, 'freroute.json')
        if os.path.exists(out): os.remove(out)
        fence_cmd(dump('fwork.kicad_pcb'), ['--reroute=' + os.path.join(W, 'freq.json'), '--json=' + out])
        try: R = json.load(open(out))
        except Exception: R = dict(ok=False, routes={}, open=g)
        for m, its in R['routes'].items():
            old = [x for x in dyn.get(m, [])]
            if old:
                ids = {x for x in s2 if s2[x] in old}
                objs = [t for t in b.get_tracks() if t.id.value in ids] + [v for v in b.get_vias() if v.id.value in ids]
                if objs: b.remove_items(objs); wait_idle(10)
            if its: lay(its, nobj[m])
        PNSLAID[0] = sum(1 for x in add if x[0] == 'T')
        label += f' ({presses} PNS presses laid {sum(1 for x in add if x[0] == "T")} tracks; router {"closed the rest" if R["ok"] else "left " + ", ".join(short(x) for x in R["open"]) + " open"})'
    log(f'    try {label}: pulled {nrm} tracks/vias' + (f', {ntd} teardrops' if ntd else ''))
    return attempt(net, None, None, label, res, s0=s0, press=False, group=g)

FENCED = None
if MODE == 'fence' and os.path.exists(os.path.join(W, 'via.json')):   # the via session named the fenced pins already
    FENCED = {r['net'] for r in json.load(open(os.path.join(W, 'via.json')))['results'] if any(f.startswith('FENCED') for f in r.get('findings', []))}

def fence_step(c, res):
    net = c['net']
    if FENCED is not None and net not in FENCED:
        res.setdefault('notes', []).append('not fenced (the via session named no FENCED pin on this net)'); return False
    def find():
        r = FP.get(ckey(c))
        if r is not None: return r
        # the board changed since DRC named this connection: the same net's record with an end near one of its ends
        near = lambda e, f: math.hypot(e['x'] - f['x'], e['y'] - f['y']) < 1.0
        cand = [r for k, r in FP.items() if k[0] == net and any(near(e, f) for e in (c['a'], c['b']) for f in (r['a'], r['b']))]
        return cand[0] if cand else None
    r = find()
    if r is None:
        FP.update(fence_plans(net)); r = find()
    if r is None:
        res.setdefault('notes', []).append('not fenced (no fence net named, or a pin with sites)'); return False
    res['pin'] = r.get('pin'); res['fence'] = r.get('fence'); res['held'] = r.get('held')
    for t in r.get('tried', []):
        res.setdefault('notes', []).append('world: pull ' + (t.get('tag') or '+'.join(short(x) for x in t['group'])) + ': ' + t['why'])
    if not r.get('plans'):
        res.setdefault('findings', []).append(f'FENCE {r.get("pin")} ({short(net)}): no group of {", ".join(short(x) for x in r.get("fence", [])) or "fence nets"} lets the router close it and lay them again' +
                                              (f' (not pulled: {", ".join(short(x) for x in r["held"])})' if r.get('held') else ''))
        return False
    for pl in r['plans'][:FENCE_TRIES]:
        PNSLAID[0] = None
        if FENCE_PNS and fence_try(c, pl, res, True): return True
        if PNSLAID[0] == 0: continue      # PNS laid nothing: the router laid it all, as its own plan would
        if fence_try(c, pl, res, False): return True
    res.setdefault('findings', []).append(f'FENCE {r.get("pin")} ({short(net)}): the router closes it in its world, but every group was rejected on the board (see notes)')
    return False

if MODE == 'fence' and A.get('routes') and os.path.exists(A['routes']):   # nets with a tap, a join or a power join: never pulled
    J = json.load(open(A['routes']))
    json.dump(sorted({r['net'] for r in J.get('routes', []) if any(r.get('meta', {}).get(k) for k in ('tap', 'join', 'jl', 'power'))}), open(os.path.join(W, 'norip.json'), 'w'))
for c in conns:
    net = c['net']; t0 = time.time(); res = dict(net=net, mode=MODE, a=c['a'], b=c['b'])
    if base['un'].get(net, 0) == 0:
        res.update(result='closed before'); results.append(res); continue
    done = False
    for ei, e in enumerate((c['a'], c['b']) if MODE not in ('via', 'fence') else ()):
        it = find_item(e, net)
        if it is None:
            res.setdefault('notes', []).append(f'no item for {e["kind"]} at {e["x"]},{e["y"]}'); continue
        if attempt(net, it, e.get('layer'), f'from {e["kind"]} {e["x"]:.2f},{e["y"]:.2f}', res): done = True; break
    if not done and MODE == 'via':
        done = via_step(c, res)
    if not done and MODE == 'fence':
        done = fence_step(c, res)
    if not done: res['result'] = 'open'
    res['time_s'] = round(time.time() - t0, 1); results.append(res)
    log(f'  {net:40s} {res["result"]:6s} {res["time_s"]:5.1f} s  ' +
        (f'{res.get("how")}: {res.get("segs")} segs {res.get("len_mm")} mm' + (f', {res["vias"]} via' if res.get('vias') else '') + (f', moved {",".join(res["moved_nets"])}' if res.get('moved_nets') else '') if done
         else '; '.join(res.get('notes', []))))
    for f in res.get('findings', []): log('    ' + f)
if any(r['result'] == 'closed' for r in results):   # the kept state, with its pours filled, becomes the work board
    shutil.copy(os.path.join(W, 'filled.kicad_pcb'), os.path.join(W, BOARD))
json.dump(dict(results=results, n_un=base['n_un'], n_err=base['n_err'], loss0=LOSS0, loss=base['loss_W']), open(A.get('out', os.path.join(W, f'pns_{MODE}.json')), 'w'), indent=1)
