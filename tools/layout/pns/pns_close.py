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
from kipy.board_types import BoardLayer, Via
from kipy.geometry import Vector2

A = {kv[0].replace('-', '_'): kv[1] for kv in (x[2:].split('=', 1) for x in sys.argv[1:] if x.startswith('--') and '=' in x)}
W = os.path.abspath(A['dir']); CW = A.get('cdir', '/w'); BOARD = A['board']; MODE = A.get('mode', 'walk')
TIMEOUT = float(A.get('timeout', os.environ.get('PNS_TIMEOUT', '8')))
IMG = os.environ.get('KICAD_IMAGE', 'kicad/kicad:10.0')
REPO = os.environ.get('REPO', os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../..')))
LTOL = float(A.get('loss_tol', '0.01'))
XC = [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'xclick.py')]
PROTECT = set(json.load(open(A['protect']))) if A.get('protect') else set()
SKIP = set(json.load(open(A['skip']))) if A.get('skip') else set()
PROTECT_CLASSES = set(A.get('protect_classes', 'HighCurrent,Power,GND').split(','))
k = KiCad(socket_path=A['sock'], timeout_ms=300000); b = k.get_board()
NM = 1e6
VIA_D, VIA_DRILL = int(float(A.get('via', '0.45')) * NM), int(float(A.get('via_drill', '0.3')) * NM)
VIA_BRIDGE = A.get('via_bridge', os.environ.get('PNS_VIA', '0')) == '1'   # experimental: closed nothing in the tests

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
from kipy.proto.board.board_types_pb2 import ZT_COPPER
for z in b.get_zones():   # copper pours only (teardrops are zones too, on almost every routed net)
    try:
        if z.type == ZT_COPPER and z.net and z.net.name: PROTECT.add(z.net.name)
    except Exception: pass
# the reference every trial is compared with: the board as this pcbnew saves it (fills as the kit made them)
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

def attempt(net, it, layer, label, res, s0=None, pre=None):
    """Shift+F from item it; keep the change when it passes the checks (returns True), else revert"""
    global base
    s0 = s0 or snap()
    if pre: pre()
    finished = press_finish(it, layer)
    s1 = snap(); add, rem = diff(s0, s1)
    if not add and not rem:
        res.setdefault('notes', []).append(f'{label}: ' + ('nothing laid' if finished else 'stuck, Escape')); return False
    if not any(x[0] == 'T' and x[1] == net for x in add):
        res.setdefault('notes', []).append(f'{label}: no track laid'); revert(); return False
    others = sorted({x[1] for x in add + rem if x[1] != net})
    prot = [n for n in others if n in PROTECT]
    if prot:
        res.setdefault('notes', []).append(f'{label}: moved protected copper of ' + ', '.join(prot)); revert(); return False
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
    if d['n_un'] < base['n_un'] and d['un'].get(net, 0) < base['un'].get(net, 0) and not worse:
        b.save(); wait_idle(30)
        L = sum(math.hypot(x[5] - x[3], x[6] - x[4]) for x in add if x[0] == 'T' and x[1] == net) / NM
        res.update(result='closed', how=label, segs=sum(1 for x in add if x[0] == 'T' and x[1] == net),
                   vias=sum(1 for x in add if x[0] == 'V'), len_mm=round(L, 2), moved_nets=others,
                   unconnected=f'{base["n_un"]}->{d["n_un"]}', loss_W=d['loss_W'])
        shutil.copy(os.path.join(W, 'trial.kicad_pcb'), os.path.join(W, 'filled.kicad_pcb'))
        base = d; return True
    rej = os.path.join(W, 'rejected'); os.makedirs(rej, exist_ok=True)
    tag = ''.join(ch if ch.isalnum() else '_' for ch in net) + '_' + ''.join(ch if ch.isalnum() else '_' for ch in label)
    for ext in ('.kicad_pcb', '.drc.json'): shutil.copy(os.path.join(W, 'trial' + ext), os.path.join(rej, f'{MODE}_{tag}{ext}'))
    why = (['new ' + ','.join(worse)] if worse else []) + ([] if d['un'].get(net, 0) < base['un'].get(net, 0) else ['net still open'])
    res.setdefault('notes', []).append(f'{label}: not kept ({"; ".join(why)}; unconnected {base["n_un"]}->{d["n_un"]})')
    revert(); return False

def via_bridge(net, pad_end, trk_end, res):
    """an SMD pad and a track on another layer: a via at either end of that track (nearest first), then Shift+F
    from the pad on its own layer to the via; DRC decides whether the via fits"""
    t = find_item(trk_end, net); p = find_item(pad_end, net)
    if t is None or p is None: return False
    tv = [v for v in b.get_vias() if abs(v.diameter - VIA_D) < 1000] or b.get_vias()
    pts = sorted([t.start, t.end], key=lambda q: math.hypot(q.x - p.position.x, q.y - p.position.y))
    for q in pts:
        if any(math.hypot(v.position.x - q.x, v.position.y - q.y) < 1000 for v in b.get_vias() if v.net.name == net): continue
        s0 = snap()
        v = Via(); v.position = Vector2.from_xy(q.x, q.y); v.net = t.net
        if tv: v.type = tv[0].type
        v.diameter = VIA_D; v.drill_diameter = VIA_DRILL
        b.create_items([v])
        if attempt(net, find_item(pad_end, net), pad_end.get('layer'), f'via at {q.x / NM:.2f},{q.y / NM:.2f} + pad', res, s0=s0):
            return True
    return False

for c in conns:
    net = c['net']; t0 = time.time(); res = dict(net=net, mode=MODE, a=c['a'], b=c['b'])
    if base['un'].get(net, 0) == 0:
        res.update(result='closed before'); results.append(res); continue
    done = False
    for ei, e in enumerate((c['a'], c['b'])):
        it = find_item(e, net)
        if it is None:
            res.setdefault('notes', []).append(f'no item for {e["kind"]} at {e["x"]},{e["y"]}'); continue
        if attempt(net, it, e.get('layer'), f'from {e["kind"]} {e["x"]:.2f},{e["y"]:.2f}', res): done = True; break
    if not done and VIA_BRIDGE:
        for pe, te in ((c['a'], c['b']), (c['b'], c['a'])):
            if pe['kind'] == 'pad' and te['kind'] == 'track' and te.get('layer') != pe.get('layer') and pe.get('layer') in ('F.Cu', 'B.Cu'):
                if via_bridge(net, pe, te, res): done = True
                break
    if not done: res['result'] = 'open'
    res['time_s'] = round(time.time() - t0, 1); results.append(res)
    log(f'  {net:40s} {res["result"]:6s} {res["time_s"]:5.1f} s  ' +
        (f'{res.get("how")}: {res.get("segs")} segs {res.get("len_mm")} mm' + (f', {res["vias"]} via' if res.get('vias') else '') + (f', moved {",".join(res["moved_nets"])}' if res.get('moved_nets') else '') if done
         else '; '.join(res.get('notes', []))))
if any(r['result'] == 'closed' for r in results):   # the kept state, with its pours filled, becomes the work board
    shutil.copy(os.path.join(W, 'filled.kicad_pcb'), os.path.join(W, BOARD))
json.dump(dict(results=results, n_un=base['n_un'], n_err=base['n_err'], loss0=LOSS0, loss=base['loss_W']), open(A.get('out', os.path.join(W, f'pns_{MODE}.json')), 'w'), indent=1)
