"""chain_start.py: N parks in one line behind the power board: a cold start with all joined, or hot = k: k lit parks get the rest, dark, joined at 0.6 s.
lim: the lowest limit of the switch (0.81 A with JP1 open, 1.66 A closed). P: watts a park at 80 mA of LEDs, 1.19 with every radio at its peak all the time, 1.0 on average. F1: resistance of each park's fuse, 1 to 6 ohm.
The switch latches off after 129 ms in the limit, so limit_ms_longest has to stay far below that. Generic transistor models, needs ngspice, about a minute."""
import subprocess,tempfile,sys
from concurrent.futures import ThreadPoolExecutor
def deck(N,V,IL,RQ,P=1.19,Rj=.05,hot=None,vtp=-.9,ramp=None):
    ramp=ramp or 20.8e3*V*47e-9
    sw=lambda p,bus:f"""Vm{p} {bus} s{p} 0
Mq{p} e{p} g{p} s{p} PM
Rg{p} {bus} g{p} 33k
Dg{p} g{p} d{p} DS
Rd{p} d{p} c{p} 10k
Rp{p} {bus} d{p} 100k
Qf{p} {bus} d{p} g{p} QN
Ry{p} {bus} x{p} {RQ}
Rz{p} x{p} c{p} 62k
Ql{p} g{p} x{p} {bus} QP
Cs{p} {bus} g{p} 6u
Cd{p} g{p} e{p} 100n
Rb{p} e{p} 0 470k
"""
    d=f"""chain
V1 r 0 PWL(0 0 10m 0 {.01+ramp} {V})
Bs r b0 I={IL}*tanh((v(r)-v(b0))/({IL}*.035))
C0 b0 0 100u
"""
    for k in range(1,N+1):
        d+=sw(f"o{k}",f"b{k-1}")+sw(f"i{k}",f"b{k}")
        h=hot is not None and k==hot+1
        c="ctl" if h else "on"
        d+=f"Sp{k} eo{k} ei{k} {c} 0 SM\nSa{k} co{k} da{k} {c} 0 SM\nSb{k} ci{k} db{k} {c} 0 SM\nRa{k} da{k} 0 27k\nRc{k} db{k} 0 27k\nC{k} b{k} 0 7u\nRl{k} b{k} 0 113k\n"
        d+=f"Bl{k} b{k} 0 I={P}/max(v(b{k}),8)*(0.5+0.5*tanh((v(b{k})-10)*5))\n"
    f=(hot or 0)+1
    return d+f"""Vo on 0 5
Vc ctl 0 PWL(0 0 .6 0 .60001 5)
.model SM SW(Ron={Rj} Roff=1e8 Vt=2.5 Vh=.1)
.model QN NPN(Bf=100 Is=7e-15 Br=4 Cje=5p Cjc=4p Tf=.3n)
.model DS D(Is=2.5n N=1.75 Rs=.6 Cjo=4p)
.model QP PNP(Bf=100 Is=7e-15 Br=4 Cje=10p Cjc=5p Tf=.5n)
.model PM VDMOS(pchan Vto={vtp} Kp=12 Rd=35m Rs=8m Cgdmax=250p Cgdmin=55p Cgs=600p Is=1e-10 Rb=5m)
.options reltol=2e-3 method=gear
.tran 200u 2.5 0 200u uic
.control
run
meas tran ton when v(b{N})=10 rise=1
meas tran vend find v(b{N}) at=2.49
meas tran iend find i(Vmo1) at=2.49
meas tran ipk max i(Vmo1)
let p=(v(b{f-1})-v(eo{f}))*i(Vmo{f})
meas tran ppk max p from=.02
meas tran eq integ p from=.02 to=1.2
let lim=i(Vmo1) gt {.97*IL}
meas tran tlim integ lim from=0 to=2.4
meas tran vmin min v(b0) from=.55
.endc
.end
"""
def mk(N,V,IL,P=1.19,Rj=.05,hot=None,vtp=-1.6,Rf=.15):
    d=deck(N,V,IL,"3.9k",P,Rj,hot,vtp)
    d=d.replace(".model PM VDMOS(pchan Vto=%s Kp=12 Rd=35m Rs=8m Cgdmax=250p Cgdmin=55p Cgs=600p"%vtp,".model PM VDMOS(pchan Vto=%s Kp=60 Rd=6m Rs=2m Cgdmax=1.2n Cgdmin=.37n Cgs=3.2n"%vtp)
    assert "Kp=60" in d
    for k in range(1,N+1):   # tile load and its 6 uF behind F1
        d=d.replace(f"C{k} b{k} 0 7u\nRl{k} b{k} 0 113k",f"Rf{k} b{k} t{k} {Rf}\nC{k} t{k} 0 7u\nRl{k} t{k} 0 113k").replace(f"Bl{k} b{k} 0 I={P}/max(v(b{k}),8)*(0.5+0.5*tanh((v(b{k})-10)*5))",f"Bl{k} t{k} 0 I={P}/max(v(t{k}),8)*(0.5+0.5*tanh((v(t{k})-10)*5))")
    d=d.replace("meas tran vmin min v(b0) from=.55","meas tran vmin min v(b0) from=.55\nwrdata OUT i(Vmo1) v(r)-v(b0)")
    d=d.replace(f"I={IL}*tanh((v(r)-v(b0))/({IL}*.035))",f"I=min(max(v(r)-v(b0),-1)/.035,{IL})")
    assert "min(max" in d
    return d
def run(a):
    n,k=a; IL=k["IL"]
    with tempfile.TemporaryDirectory() as t:
        open(t+"/a.cir","w").write(mk(**k).replace("OUT",t+"/o")); 
        try:o=subprocess.run(["ngspice","-b",t+"/a.cir"],capture_output=True,text=True,timeout=280)
        except subprocess.TimeoutExpired:return n,"timeout"
        try: rows=[l.split() for l in open(t+"/o.data" if __import__('os').path.exists(t+"/o.data") else t+"/o")]
        except Exception as e:return n,o.stdout[-300:]+o.stderr[-200:]
    # longest unbroken time with the switch dropping more than .7 x its 35 mohm x IL -> limiting: drop>.1 V after ramp
    best=s=0;pt=0;st=None;tot=0
    for r in rows:
        T,i,dv=float(r[0]),float(r[1]),float(r[3])
        if dv>.1+.035*IL and T>.005:
            st=T if st is None else st; best=max(best,T-st); tot+=T-pt
        else: st=None
        pt=T
    m={}
    for l in o.stdout.splitlines():
        q=l.replace("="," ").split()
        if len(q)>1 and q[0] in("ton","vend","iend","ipk","ppk","vmin"):
            try:m[q[0]]=round(float(q[1]),3)
            except:m[q[0]]=None
    return n,dict(m,limit_ms_longest=round(best*1e3),limit_ms_total=round(tot*1e3))
J=[]
C=[(10,4,.81,1.19,19,-1,6),(24,4,1.66,1.19,19,-1,3),(24,4,1.66,1.19,19,-1,6),(24,4,1.66,1.0,19,-1,6),(24,4,1.8,1.19,20,-1,6),(22,4,1.66,1.19,19,-1,6)]
for N,hot,IL,P,V,vt,Rf in C:
    J.append((f"N{N} hot{hot} lim{IL} P{P} V{V} vt{vt} F1 {Rf}",dict(N=N,V=V,IL=IL,P=P,hot=hot,vtp=vt,Rf=Rf)))
with ThreadPoolExecutor(4) as ex:
    for r in ex.map(run,J):print(*r,flush=True)
