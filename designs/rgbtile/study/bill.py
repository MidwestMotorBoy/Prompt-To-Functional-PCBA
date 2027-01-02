"""What a set of parks costs: boards before shipping and everything at the door, in both JLCPCB assembly classes. An estimate, no quote; asks no shop.
  python3 -I bill.py                      the tables of the review of 2027-01-02
  python3 -I bill.py one 10 E led,4v      one bill: 10 parks, E = Economic or S = Standard, options by comma
  python3 -I bill.py try 10 E led --drop U5,C9 --add C2128:1:2    any change: code:pieces a park:joints each[:price:type], type b p e
Options: led (C26167850 in place of C22461793), 4v (finding 3-1), 4vme (the same with the regulator ME6211), 4vx (the same with ME6217C33M5G, C427602: the cheapest), 21s (the 4.02 V rail with the exact parts of sceptic 21, laid out in a copy: the plan), 21 (finding 2-1, the 3.4 V rail; its LED's assembly class has not been read), 51 (5-1), 52 (5-1 with 5-2, RY8411), 52ti (the same, LMR54406),
  dio (no U5: one more 1N4148WS in the supply of the first LED, LEDs stay at 5 V), top (button C720477 on top, by the factory), side (button C393942 at the edge), ait (Ai-Thinker module), espf1, merge (6-1's two values), bright (2-2)
Marks: w = published page or shop page read for this review, c = offline catalogue 2026-12-31 or live price 2027-01-01/02, m = memory, g = guess, k = counted in the files."""
import json, sqlite3, collections, math, sys
import pathlib; HERE = str(pathlib.Path(__file__).parent) + '/'; REPO = HERE + '../'
db = sqlite3.connect(f'file:{pathlib.Path.home()}/.cache/pcb-sourcing/parts.db?mode=ro', uri=True)
# ---------------------------------------------------------------- prices (c: JLCPCB live 2027-01-01/02; w: LCSC page today, first step = JLCPCB's catalogue price + 1 %)
BREAKS = {'C19949064': [(1, 2.1489), (10, 1.8145), (30, 1.6031)], 'C22461793': [(1, .033), (200, .0251), (600, .0217)], 'C26167850': [(1, .0225), (200, .0197), (1000, .0182)], 'C42459160': [(1, .4426), (10, .3475), (30, .3066)],
 'C28646269': [(1, .0499), (100, .0399)], 'C2071056': [(1, .4311), (10, .3344), (30, .2869)], 'C52711237': [(1, .0371), (200, .0292)], 'C167208': [(1, .1228), (50, .1)], 'C7484': [(1, .1412), (50, .1133)],
 'C191884': [(1, .1745), (50, .1338), (150, .114)], 'C602032': [(1, .0649), (100, .0507), (300, .0428)], 'C51118': [(1, .1552), (50, .1207), (150, .1038)], 'C82942': [(1, .0546), (100, .0427), (300, .0365)],
 'C427602': [(1, .0988), (50, .0818), (150, .073)], 'C151063': [(1, .0924), (50, .0744), (150, .0654)], 'C2935411': [(1, .1892), (50, .1589), (150, .1438)], 'C5219316': [(1, .2873), (50, .2223), (150, .1944)], 'C6364790': [(1, .0408), (200, .032)],
 'C393942': [(1, .0245), (200, .0188)], 'C82891': [(1, 2.9184), (10, 2.5629), (30, 2.3116), (100, 1.8866)], 'C19949063': [(1, 1.5777), (10, 1.4436), (30, 1.361)], 'C6186': [(1, .2022), (50, .1566), (150, .1343)],
 'C720477': [(1, .051), (100, .0408)], 'C41376408': [(1, .0403), (200, .0324)], 'C2843785': [(1, .0556), (100, .0456), (300, .0411)]}
PLUG = [(1, 1.26), (10, 1.074), (25, 1.0064), (50, .9582), (100, .9124), (250, .85524)]           # w Digi-Key, cut tape
BARE = {2: 4., 5: 4., 10: 5., 15: 17.8, 20: 22.3, 25: 26.8, 30: 31.2}                             # w public price log 2026-12 (reviewer 6); green, finish not stated
LEADFREE = {2: 1.5, 5: 1.5, 10: 1.5, 15: 3., 20: 4., 25: 5., 30: 6.}                              # g lead-free finish, no page read
DUTY = .35                                                                                        # w table of 2026-03-17; the one from 2026-12-31 is a picture nobody could read: so a guess
FEE = {'E': dict(setup=8.18, stencil=1.53, ext=3.07, basic=0., joint=.0016, pack=0., area=0.), 'S': dict(setup=25.56, stencil=8.21, ext=1.53, basic=1.53, joint=.0016, pack=.5, area=.00003)}   # w page of 2026-10-22
AREA = 96.8 * 97.5
SLOW = {2: 12.5, 5: 12.5, 10: 14, 15: 17, 20: 19}; FAST = {2: 25.5, 5: 25.5, 10: 25.5, 15: 28, 20: 30.4}   # w for ten bare boards, other weights g
JOINTS = {5: 5, 10: 13, 15: 22, 20: 31}; SPARE = {5: 4, 10: 4, 15: 5, 20: 6}                      # 2x3 less one, 2x5, 3x5, 4x5
CHARGER = {5: 22, 10: 22, 15: 27, 20: 27}; ONCE = 23; FILAMENT = lambda n: (.26 * n + .021) * 18  # m, m, g
# ---------------------------------------------------------------- circuit (k)
comps = json.load(open(REPO + 'out/netlist.json'))['comps']; pads = json.load(open(HERE + 'joints.json'))
BOM = collections.Counter(); REF = {}
for r, x in comps.items():
    l = x['fields'].get('LCSC', '')
    if l and not x['value'].startswith('DNP'):
        REF[r] = l
        if r != 'SW1': BOM[l] += 1
JPARK = sum(p[2] for p in pads.values())                                                          # pasted pads a park
OWN = {}
def info(l):
    if l in OWN: return OWN[l]
    r = db.execute('select price,type from parts where lcsc=?', (l,)).fetchone()
    if not r: sys.exit(f'{l}: not in the catalogue, give price and type')
    return r
def change(bom, j, drop=(), add=()):
    b = bom.copy()
    for r in drop: b[REF[r]] -= 1; j -= pads[r][2] if r in pads else 2
    for l, m, k in add: b[l] += m; j += m * k
    return collections.Counter({k: v for k, v in b.items() if v > 0}), j
OPT = {
 'led': (['D%d0%d' % (a, b) for a in range(1, 5) for b in range(1, 5)], [('C26167850', 16, 4)]),
 'bright': (['D%d0%d' % (a, b) for a in range(1, 5) for b in range(1, 5)], [('C2843785', 16, 4)]),
 '4v': (['U1', 'L1', 'U3', 'U5', 'C9'], [('C191884', 1, 6), ('C602032', 1, 2), ('C51118', 1, 5), ('C64898', 1, 2), ('C22967', 1, 2), ('C23162', 1, 2)]),
 '4vme': (['U1', 'L1', 'U3', 'U5', 'C9'], [('C191884', 1, 6), ('C602032', 1, 2), ('C82942', 1, 5), ('C64898', 1, 2), ('C22967', 1, 2), ('C23162', 1, 2)]),
 '4vx': (['U1', 'L1', 'U3', 'U5', 'C9'], [('C191884', 1, 6), ('C602032', 1, 2), ('C427602', 1, 5), ('C64898', 1, 2), ('C22967', 1, 2), ('C23162', 1, 2)]),
 '21s': (['U1', 'L1', 'U3', 'U5', 'C9', 'R9'], [('C191884', 1, 6), ('C177242', 1, 2), ('C151063', 1, 4), ('C22967', 1, 2), ('C23162', 1, 2), ('C1603', 1, 2), ('C25804', 1, 2), ('C21189', 1, 2), ('C64898', 2, 2)]),
 '21': (['U1', 'L1', 'U3', 'C11', 'U5', 'C9', 'R9'] + ['D%d0%d' % (a, b) for a in range(1, 5) for b in range(1, 5)], [('C2071868', 1, 6), ('C177241', 1, 2), ('C25808', 1, 2), ('C23153', 1, 2), ('C14858', 1, 2), ('C55109521', 16, 4)]),
 '51': (['U3', 'U5', 'C9'], [('C151063', 1, 4), ('C64898', 1, 2), ('C4190', 1, 2), ('C4216', 1, 2)]),
 '52': (['U1', 'L1', 'U3', 'U5', 'C9'], [('C2935411', 1, 6), ('C6364790', 1, 2), ('C82942', 1, 5), ('C64898', 1, 2), ('C22967', 1, 2), ('C23162', 1, 2)]),
 '52ti': (['U1', 'L1', 'U3', 'U5', 'C9'], [('C5219316', 1, 6), ('C6364790', 1, 2), ('C82942', 1, 5), ('C64898', 1, 2), ('C22967', 1, 2), ('C23162', 1, 2)]),
 'dio': (['U5', 'C9'], [('C2128', 1, 2)]),
 'top': ([], [('C720477', 1, 2)]), 'side': ([], [('C393942', 1, 4)]),
 'ait': (['U4'], [('C82891', 1, 16)]), 'espf1': (['U4'], [('C19949063', 1, 18)]),
 'merge': (['R6', 'R7', 'R18', 'R19'], [('C21190', 2, 2), ('C22967', 1, 2), ('C23162', 1, 2)])}
def build(opts):
    b, j = BOM.copy(), JPARK
    for o in opts:
        d, a = OPT[o]
        if o in ('merge',): a = list(a)
        b, j = change(b, j, d, a)
    return b, j
def pieces(l, m, n):
    t = info(l)[1]
    if l in ('C19949064', 'C82891', 'C19949063'): return m * n + 1                                 # g one spare module, as in cost.py
    if t == 'e': return m * n + max(2, math.ceil(.05 * m * n))                                     # g the shop's count for extended parts is in no list we have
    q = db.execute('select moq,attrition from basic where lcsc=?', (l,)).fetchone()
    return max(q[0], m * n + q[1]) if q else m * n + 10                                            # c
def price(l, q): return [p for k, p in BREAKS[l] if q >= k][-1] if l in BREAKS else info(l)[0]
def factory(n, cls='E', opts=(), bom=None, j=None, bare=None, rails=False, old=False):
    """JLCPCB's part of the bill before duty. n parks; 2 = five bare boards with two assembled"""
    if bom is None: bom, j = build(opts)
    F = FEE[cls]; G = collections.OrderedDict(); cost = {l: pieces(l, m, n) * price(l, pieces(l, m, n)) for l, m in bom.items()}
    mod = [l for l in bom if l in ('C19949064', 'C82891', 'C19949063')]
    G['Wi-Fi modules'] = sum(cost[l] for l in mod); G['LEDs'] = sum(v for l, v in cost.items() if l in ('C22461793', 'C26167850', 'C2843785', 'C55109521'))
    G['other parts'] = sum(cost.values()) - G['Wi-Fi modules'] - G['LEDs']
    G['bare boards'] = (bare or BARE)[n] + LEADFREE[n] + (5.5 if rails else 0)
    G['setup, stencil'] = F['setup'] + F['stencil']
    e = sum(info(l)[1] == 'e' for l in bom); G['part type fees'] = F['ext'] * e + F['basic'] * (len(bom) - e)
    G['joints, packing'] = F['joint'] * j * n + F['pack'] + F['area'] * AREA * n
    return G, e, len(bom), j
def plugs(q): return min([q * [p for k, p in PLUG if q >= k][-1]] + [k * p for k, p in PLUG if k > q])
def boards(n, cls='E', opts=(), **k): return (1 + DUTY) * sum(factory(n, cls, opts, **k)[0].values())
def door(n, cls='E', opts=(), everywhere=False, fast=False, **k):
    G = factory(n, cls, opts, **k)[0]; G['duty 35 %'] = DUTY * sum(G.values()); G['parcel from the factory'] = (FAST if fast else SLOW)[n]
    q = 4 * n + 4 if everywhere else 2 * JOINTS[n] + SPARE[n]
    G['side plugs, %s' % ('4 a park' if everywhere else 'only at joints')] = plugs(q); G['4 plugs for practice and testers'] = 4 * 1.26
    G['two Digi-Key parcels'] = 2 * (8.49 if fast else 4.99)
    if not ({'top', 'side'} & set(opts)): G['button bought apart'] = 5.
    G['charger, cable'] = CHARGER[n]; G['filament'] = FILAMENT(n); G['adapter, clip, tape (once)'] = ONCE
    return G
MARK = {'Wi-Fi modules': 'c', 'LEDs': 'c', 'other parts': 'c', 'bare boards': 'w, finish g', 'setup, stencil': 'w', 'part type fees': 'w', 'joints, packing': 'w k', 'duty 35 %': 'g', 'parcel from the factory': 'w for 10, rest g', 'side plugs, 4 a park': 'w', 'side plugs, only at joints': 'w',
        '4 plugs for practice and testers': 'w', 'two Digi-Key parcels': 'w', 'button bought apart': 'g', 'charger, cable': 'm', 'filament': 'g', 'adapter, clip, tape (once)': 'm'}
def table(title, N, f):
    print('\n' + title); R = {n: f(n) for n in N}
    for k in R[N[0]]: print(f'  {k:34}' + ''.join(f'{R[n].get(k, 0):9.2f}' for n in N) + '   ' + MARK.get(k, ''))
    print('  ' + 'TOTAL'.ljust(34) + ''.join(f'{sum(R[n].values()):9.0f}' for n in N) + '    a park ' + ' '.join(f'{sum(R[n].values()) / n:.1f}' for n in N)); return {n: sum(R[n].values()) for n in N}
if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] in ('one', 'try'):
        n, cls, opts = int(a[1]), a[2], tuple(x for x in a[3].split(',') if x and x != '-') if len(a) > 3 and not a[3].startswith('--') else ()
        bom, j = build(opts); rest = a[4:] if len(a) > 3 and not a[3].startswith('--') else a[3:]; base = boards(n, cls, opts)
        for k, v in zip(rest[::2], rest[1::2]):
            if k == '--drop': bom, j = change(bom, j, drop=v.split(','))
            else:
                for it in v.split(','):
                    f = it.split(':')
                    if len(f) > 3: OWN[f[0]] = (float(f[3]), f[4] if len(f) > 4 else 'e')
                    bom, j = change(bom, j, add=[(f[0], int(f[1]), int(f[2]))])
        G, e, lines, j = factory(n, cls, bom=bom, j=j); s = (1 + DUTY) * sum(G.values())
        for k, v in G.items(): print(f'  {k:18}{v:9.2f}')
        print(f'  {lines} part types, {e} with a fee in Economic, {j} joints a park; with duty, before shipping ${s:.2f}, ${s / n:.2f} a park' + (f'; change ${s - base:+.2f}, ${(s - base) / n:+.2f} a park' if rest else '')); sys.exit()
    N = (5, 10, 20); f = lambda v: ' | '.join(f'{x:.0f}' for x in v); d1 = lambda v: ' | '.join(f'{x:+.1f}' for x in v)
    print('Circuit today:', len(BOM), 'part types,', sum(BOM.values()), 'parts,', JPARK, 'pasted joints a park')
    NEW, BEST = ('led',), ('led', '21s', 'side')
    print('\n== 1. Boards with duty, before shipping and plugs, 5 | 10 | 20 parks')
    for t, c, o, kw in [('as the files stand: Standard, LED in use', 'S', (), {}), ('  the same with rails (bare board past 100 mm, +5.50 guess)', 'S', (), dict(rails=True)), ('other LED C26167850: Economic', 'E', NEW, {}), ('  the same if the form still says Standard', 'S', NEW, {}),
        ('+ 4 V rail of 3-1 with the exact parts of sceptic 21, Economic', 'E', ('led', '21s'), {}), ('  the same in Standard', 'S', ('led', '21s'), {}), ('+ button at the edge by the factory (16-3), Economic', 'E', BEST, {}), ('  the same in Standard', 'S', BEST, {}), ('  in Standard with 6-1\'s two merged values', 'S', BEST + ('merge',), {})]:
        print(f'  {t:62}', f([boards(n, c, o, **kw) for n in N]))
    print('\n== 2. What each idea changes, $ an order with duty, 5 | 10 | 20 parks (minus = saves); start = other LED')
    for t, o in [('3-1  4 V rail, TPS54202 + AP2112K', '4v'), ('3-1  with ME6211 in place of AP2112K', '4vme'), ('3-1  with ME6217 (800 mA, 66,000 in stock)', '4vx'), ('3-1  exact parts of sceptic 21 (ME6118)', '21s'), ('5-1  4 V from the present U1, ME6118', '51'), ('5-2  on top: RY8411 + 3 mm coil + ME6211', '52'), ('5-2  on top: LMR54406 + 3 mm coil + ME6211', '52ti'), ('22   no U5: a diode feeds the first LED', 'dio'), ('16-3 button at the edge C393942', 'side'), ('16-3 button C720477 on top', 'top'), ('17-3 Ai-Thinker module', 'ait'), ('5-4  ESP-F1', 'espf1'), ('6-1  two values merged', 'merge')]:
        print(f'  {t:44} Economic', d1([boards(n, 'E', NEW + (o,)) - boards(n, 'E', NEW) for n in N]).ljust(24), 'Standard', d1([boards(n, 'S', NEW + (o,)) - boards(n, 'S', NEW) for n in N]))
    print('  2-1  3.4 V rail with WS2812C-V6, against the new LED in Economic: if Economic', d1([boards(n, 'E', ('21',)) - boards(n, 'E', NEW) for n in N]), ' if Standard only', d1([boards(n, 'S', ('21',)) - boards(n, 'E', NEW) for n in N]))
    print('  2-2  brighter XL grade, Standard only, against the new LED in Economic', d1([boards(n, 'S', ('bright',)) - boards(n, 'E', NEW) for n in N]))
    print('\n== 3. The whole bill at the door, $ (w page, c catalogue, m memory, g guess, k counted)'); T = {}
    T['A'] = table('A  As the papers plan it, with the real fees: LED in use, Standard, fast parcels, 4 plugs a park', N, lambda n: door(n, 'S', (), everywhere=True, fast=True))
    T['B'] = table('B  Only what needs no new layout: other LED, Economic, slow parcels, plugs at joints', N, lambda n: door(n, 'E', NEW))
    T['C'] = table('C  Plan: B with the 4 V rail and the factory-fitted button', N, lambda n: door(n, 'E', BEST))
    T['D'] = table('D  The plan if the order form still asks for Standard, two values merged', N, lambda n: door(n, 'S', BEST + ('merge',)))
    for x, y in ('AB', 'BC', 'AC', 'CD'): print(f'  {x} to {y}:', d1([T[y][n] - T[x][n] for n in N]), ' a park', d1([(T[y][n] - T[x][n]) / n for n in N]))
    print('\n== 3b. From the papers to the plan, 10 parks, boards with duty and side plugs, before shipping')
    old = sum([pieces('C19949064', 1, 10) * 1.8145] + [(m * 10 + (max(2, math.ceil(.05 * m * 10)) if info(l)[1] == 'e' else 10)) * ([p for k, p in BREAKS[l] if m * 10 >= k][-1] if l in BREAKS and l not in ('C6186', 'C41376408') else info(l)[0]) for l, m in BOM.items() if l != 'C19949064'] + [11 * .0505, 12, 9.71, 8 * 3.07, .0017 * 371 * 10]) * 1.35
    step = [('the papers: Economic, LED in use, 44 plugs', old + plugs(44)), ("fewer spares (5-3), today's price steps, real joints, button not by JLCPCB", boards(10, 'E', (), bare={10: 12 - LEADFREE[10]}) + plugs(44)), ('published price of bare boards', boards(10, 'E', ()) + plugs(44)), ('that LED is Standard only', boards(10, 'S', ()) + plugs(44)), ('other LED, Economic again', boards(10, 'E', NEW) + plugs(44)), ('plugs only where parks meet', boards(10, 'E', NEW) + plugs(30)), ('4 V rail, exact parts of sceptic 21', boards(10, 'E', ('led', '21s')) + plugs(30)), ('button at the edge, by the factory', boards(10, 'E', BEST) + plugs(30))]; last = None
    for t, v in step: print(f'  {t:78}{v:6.0f}' + ('' if last is None else f'{v - last:+8.1f}')); last = v
    print('\n== 4. One order or steps (plan C boards, Economic, with duty and slow parcel)')
    for c, o in (('E', BEST), ('S', BEST + ('merge',))):
        C = {n: boards(n, c, o) + SLOW[n] for n in (2, 5, 10, 15, 20)}; F = FEE[c]; G, e, L, j = factory(10, c, o)
        print(f'  {c}: fixed part of an order ${1.35 * (F["setup"] + F["stencil"] + G["part type fees"]):.0f};', {('5 bare, 2 fitted' if n == 2 else n): round(v) for n, v in C.items()}, 'a park', {n: round(v / n, 1) for n, v in C.items() if n > 2})
        for first, rest, all_ in ((5, 5, 10), (5, 10, 15), (10, 10, 20), (5, 15, 20), (2, 10, 10), (2, 20, 20)):
            extra = C[first] + C[rest] - C[all_]; print(f'     {"2 fitted" if first == 2 else first} first, then {rest}: ${extra:.0f} dearer than {all_} at once; pays if the chance that the first boards are useless is above {100 * (extra / C[rest]):.0f} %')
    print('\n== 5. How sure: what moves the plan (10 parks, $)')
    b = sum(door(10, 'E', BEST).values()); g = sum(factory(10, 'E', BEST)[0].values())
    print(f'  duty 10 points more or less {g * .1:.0f}; form says Standard after all {T["D"][10] - T["C"][10]:+.0f}; rails or a fixture with it +7 to +22; filament half or double {FILAMENT(10) / 2:.0f} / {FILAMENT(10):.0f}; spare modules 2 in place of 1 {1.35 * price("C19949064", 12):+.1f}; 10 % tariff line at Digi-Key {(plugs(30) + 5) * .1:+.1f}; sales tax on plugs 8 % {plugs(30) * .08:+.1f}')
    D = door(10, 'E', BEST); by = collections.Counter()
    for k, v in D.items(): by[MARK[k][0] if k != 'parcel from the factory' else 'w'] += v
    print('  plan for 10 parks by kind of source: read on pages %.0f, catalogue %.0f, memory %.0f, guess %.0f (duty %.0f, filament %.0f)' % (by['w'], by['c'], by['m'], by['g'], D['duty 35 %'], D['filament']))
    print('  in no total: parts for the breadboard tests before the order (two ESP8266 boards, loose transistors and LEDs, one parcel) about 30 once, guess; sales tax; smart plug 13; magnets if the print uses them; the $9 assembly coupon, -12 if it holds')
