import contextlib,io
with contextlib.redirect_stdout(io.StringIO()): exec(open('/tmp/con/links/side.py').read())
contacts={r for r,x in comps.items() if x['fields'].get('LCSC') in('C2826552','C53311270')}
print(len(contacts),'contacts')
J={10:13,19:29}; T={10:9,19:18}   # joints: all seams of 2x5 / 4x5 less a corner; tree = n-1
p=lambda l:pr(l,100)
xh=2*.052+8*p('C140573')+.10; dc=2*p('C49056240')+.05   # wire guessed; XHP-4-R price
def hand(n,per,cable,k): return 1.35*(4*n*1.1*per+k[n]*1.1*cable)
for nm,drop,per,cab in(('XH-4, detect kept',contacts,p('C157925'),xh),('DC jack, no detect',contacts|allsw|s('R4k5'),p('C381119'),dc)):
  a=cnt(drop)
  for n in(10,19):
    base=total(cnt(),n); c0=total(a,n)
    print(nm,n,'now %.1f'%base,'contacts/side removed saves %.1f'%(base-c0),*('%s adds %.1f net %.1f = %.2f a park'%(t,hand(n,per,cab,k),c0+hand(n,per,cab,k)-base,hand(n,per,cab,k)/n) for t,k in(('all seams',J),('tree',T))))
nd=total(V['no detect at all'],10)-total(cnt(),10),total(V['no detect at all'],19)-total(cnt(),19); print('no detect',nd,V['no detect at all'][1]-cnt()[1])
print('jumper unit XH %.2f DC %.2f with duty'%(xh*1.35,dc*1.35))
import math
print('length',2*15,math.hypot(30,60)+40)
r=.0842*.12; print('per pole XH AWG24 120 mm: %.0f mOhm max; joint W at 1.5 A %.2f'%((2*.02+r)*1e3,2*(2*.02+r)*2.25))
r=.053*.12; print('per pole DC AWG22: %.0f mOhm'%((2*.03+r)*1e3))
for L in(.2e-6,1e-6):
  for C in(5e-6,10e-6): print('hot plug Z %.2f ohm'%math.sqrt(L/C), 'energy mJ',.5*C*400*1e3)
print('dock force g a tile, 3 pins/side x4 sides',3*4*100,'(4 pins)',4*4*100)
