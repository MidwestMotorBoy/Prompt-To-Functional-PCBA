"""Run the coupling solver (groundup/compare/coup.py, unchanged) on a test geometry in a fresh process.
fd(conds, agg, H=0.05, margin=1.5, eps=None) -> dict(C={net: F}, C_self=F, unknowns, t)
eps=None keeps the solver's own stack (air / mask / FR4); a number makes the whole box that permittivity, for
comparison with closed-form answers."""
import os, sys, json, subprocess, tempfile
from geom import pcb
HERE = os.path.dirname(os.path.abspath(__file__))
COMPARE = os.path.join(HERE, '../../tools/battery-bank/groundup/compare')
SNIP = r'''
import sys, json, os
sys.path.insert(0, os.environ['COMPARE']); os.chdir(os.environ['WORK'])
import coup
if os.environ.get('EPS'):
    e = float(os.environ['EPS']); coup.eps_between = lambda a, b: e
r = coup.run('t', json.loads(os.environ['AGG']), 1.0)
print('JSON' + json.dumps(dict(C=r['C'], C_self=r['C_self_pF'] * 1e-12, unknowns=r['unknowns'], iters=r['iters'], t=r['t'], box=r['box'])))
'''


def fd(conds, agg, H=0.05, margin=1.5, eps=None):
    work = tempfile.mkdtemp(prefix='coup_')
    open(f'{work}/t.kicad_pcb', 'w').write(pcb(conds))
    env = dict(os.environ, PCB=f'{work}/t.kicad_pcb', TAG='cal', H=str(H), MARGIN=str(margin), COMPARE=COMPARE, WORK=work,
               AGG=json.dumps(list(agg) if not isinstance(agg, str) else [agg]), EPS='' if eps is None else str(eps))
    p = subprocess.run([sys.executable, '-c', SNIP], env=env, capture_output=True, text=True)
    for line in p.stdout.splitlines():
        if line.startswith('JSON'): return json.loads(line[4:])
    raise RuntimeError(p.stderr[-2000:])
