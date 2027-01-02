"""start.py: power board rev I (no cut-off chip, no fuse, no switch of its own) feeding park boards that keep their side switches. Plugged in, and dark parks joined to live ones, against the limit of a 45 W charger (2.25 A) and a 30 W one (1.5 A). Reuses rgbtile/sim/chain_start.py. Needs ngspice."""
import os
import sys; sys.argv=["x"]
src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'../../rgbtile/sim/chain_start.py')).read().split("J=[]")[0]
exec(src)
# charger: 5 V, then 20 V at 30 mV/us at 50 ms; its limit IL; fuse .25 ohm; 11 uF on the board, no 100u
def go(a):
    n,N,hot,IL,slew,V,P=a
    d=mk(N,V,IL,P=P,hot=hot,vtp=-1.0,Rf=3)
    import re
    d,c=re.subn(r"(?m)^Mqo1 .*$","Ro1 so1 eo1 1m",d); assert c==1          # the power board's contact is always live
    d=re.sub(r"V1 r 0 PWL\(.*\)",f"V1 r 0 PWL(0 0 10m 0 11m 5 50m 5 {.05+(V-5)/slew/1e6:.6f} {V})",d)
    d=d.replace("C0 b0 0 100u","C0 b00 0 9u\nRF b00 b0 .2").replace("Bs r b0","Bs r b00").replace("v(r)-v(b0)","v(r)-v(b00)")
    with tempfile.TemporaryDirectory() as t:
        open(t+"/a.cir","w").write(d.replace("OUT",t+"/o"))
        o=subprocess.run(["ngspice","-b",t+"/a.cir"],capture_output=True,text=True,timeout=280)
        import os
        f=t+"/o.data" if os.path.exists(t+"/o.data") else t+"/o"
        if not os.path.exists(f): return n,o.stdout[-500:]
        rows=[list(map(float,l.split())) for l in open(f)]
    best=0;st=None
    for r in rows:
        if r[1]>.95*IL: st=r[0] if st is None else st; best=max(best,r[0]-st)
        else: st=None
    after=[r[1] for r in rows if r[0]>.55]
    return n,dict(lim_ms=round(best*1e3,1),i_end=round(rows[-1][1],2),peak_start=round(max(r[1] for r in rows if r[0]<.55),2),peak_join=round(max(after),2),**{k:v for k,v in ((l.split()[0],l.split()[2]) for l in o.stdout.splitlines() if l.split()[:1] and l.split()[0] in("ton","vend","ppk","vmin") and len(l.split())>2)})
J=[("10 parks, plugged in, 45 W",10,None,2.25,.03,20,1.19),("10 parks, plugged in, 30 W",10,None,1.5,.03,20,1.19),("10 parks joined to the live power board at once",10,0,2.25,.03,20,1.19),("19 parks, plugged in, 45 W",19,None,2.25,.03,20,1.19)]
with ThreadPoolExecutor(4) as ex:
    for r in ex.map(go,J): print(*r,flush=True)
