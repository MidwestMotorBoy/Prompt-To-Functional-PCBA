"""heat_per_part.py <folder with b.kicad_pcb and cu.json, as first_park.py leaves it> <a|b>: watts of every heated part at 80 mA of LEDs, for the charger park of ten (a) and for an ordinary park (b), and the temperatures first_park.py's model gives with them."""
import os,sys
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H); W=sys.argv[1]
import first_park as F
C0=F.C0['heat']; FULL=F.FULL
def run(name,a,out,worst,**k):
    F.WORST=worst; t=T; r=t.case(a,out,ta=25,**k)
    B=t.BB; ma=80; d={}
    for n,v in C0.items():
        if n[0]=='Q' or n=='U6': continue
        w=v['w']*(ma/FULL if n[0]=='D' and len(n)==4 else {'U1':.3+.7*ma/FULL,'L1':.5+.5*ma/FULL}.get(n,1)); d['LEDs' if n[0]=='D' and len(n)==4 else n]=d.get('LEDs' if n[0]=='D' and len(n)==4 else n,0)+w
    print('\n',name,'worst' if worst else 'typical','free sides',k.get('free',0)); print({x:round(y,3) for x,y in d.items()}, 'own A',round(r['own'],4),'copper',round(r['cu'],3),'fets+U6',round(r['fet'],3),'contacts',round(r['con'],4),'TOTAL W',round(r['P'],3))
    print('copper split',{x:round(sum(v.values()),3) for x,v in r['r'].items()}); I=r['own']+sum(out.values())
    if a=='USB': print('Q6',round(.165*I if worst else I*max(.09,.065*I),3),'U6',.24 if worst else .07,'I in',round(I,3))
    print({x:round(c*c*.06,4) for x,c in out.items()},'out FETs; board mean',round(r['board'],1),'hot',round(r['hot'],1),r['at'],'thermistor',round(t and r['T']((22,-16.5)),1),'module',round(r['T']((-36.75,-27)),1),'tab',round(r['tabhot'],1))
T=F.T(W)
n=sys.argv[2]
if n=='a':
    for w in (0,1): run('charger park, 10 parks','USB',{2:.25,3:.25},w,free=1)
    run('charger park, 10 parks, all out one side','USB',{2:.5},1,free=1)
else:
    run('end park',4,{2:.0001},0,free=0); run('middle park passes 0.25 A on',4,{2:.25},0,free=0)
