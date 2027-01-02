import subprocess,re,sys
from concurrent.futures import ThreadPoolExecutor
def deck(name,vb=15,vtn=1.2,vtp=-2.0,ct=4.7,cload=32,iload=.27,tau_slide=0,toff=3.8,first=0.1):
    # A = powered side, B = dark tile. DETECT closes both ways at `first`, bounces, opens at toff. Power contacts likewise.
    pw=f"0 0 {first} 0 {first+1e-5} 5 {first+.02} 5 {first+.02001} 0 {first+.03} 0 {first+.03001} 5 {toff} 5 {toff+1e-5} 0"
    def sw(p,bus,edge,det): return f"""
Mq1{p} {edge} g{p} {bus} PM
R1{p} {bus} {det} 100k
R9{p} {det} dg{p} 10k
Mq2{p} t{p} dg{p} 0 NS
Mq5{p} x{p} dg{p} 0 NS
R7{p} {bus} x{p} 100k
Mq4{p} g{p} x{p} {bus} PS
R2{p} {bus} t{p} 470k
C1{p} t{p} 0 {ct}u
R3{p} t{p} tg{p} 1meg
R4{p} tg{p} 0 220k
Mq3{p} d{p} tg{p} 0 NS
R5{p} g{p} d{p} 47k
R6{p} {bus} g{p} 100k
C2{p} g{p} {edge} 100n
R8{p} {edge} 0 10k
"""
    return f"""seam {name}
V1 src 0 PWL(0 0 15m {vb})
R0 src busa 0.05
C0 busa 0 100u
{sw('a','busa','ea','deta')}
{sw('b','busb','eb','detb')}
Vc ctl 0 PWL({pw})
Sa ea eb ctl 0 SM
S1 deta 0 ctl 0 SD
S2 detb 0 ctl 0 SD
CL busb 0 {cload}u
RLk busb 0 1meg
BL busb 0 I={iload}*{vb}/max(v(busb),9)*(0.5+0.5*tanh((v(busb)-10)*5))
.model SM SW(Ron=0.015 Roff=1e8 Vt=2.5 Vh=0.1)
.model SD SW(Ron=0.1 Roff=1e8 Vt=2.5 Vh=0.1)
.model PM VDMOS(pchan Vto={vtp} Kp=60 Rd=6m Rs=3m Cgdmax=600p Cgdmin=200p Cgs=2n Is=1e-10 Rb=5m)
.model NS VDMOS(nchan Vto={vtn} Kp=0.4 Rd=1 Rs=0.5 Cgdmax=15p Cgdmin=5p Cgs=30p)
.model PS VDMOS(pchan Vto=-1.5 Kp=0.2 Rd=3 Rs=1 Cgdmax=15p Cgdmin=5p Cgs=30p)
.options reltol=1e-3 method=gear
.tran 200u 4.1 0 100u uic
.control
run
meas tran tedge when v(ea)=2 rise=1 td=0.1
meas tran ton when v(ea)=12 rise=1 td=0.1
meas tran tb when v(busb)=10 rise=1
meas tran e0 max v(ea) from=0 to=0.099
meas tran ipk max i(V1)  from=0.05 to=4
meas tran ineg min i(V1) from=0.05 to=4
let vga=v(ga)-v(busa)
let pq=(v(busa)-v(ea))*(-i(V1))
let pb=(v(eb)-v(busb))*(-i(V1))
meas tran ppk max pq from=0.05 to={toff-.01}
meas tran eq integ pq from=0.05 to={toff-.01}
meas tran pbk max pb from=0.05 to={toff-.01}
meas tran vend find v(busb) at={toff-.05}
meas tran gon find vga at={toff-.05}
meas tran toffa when vga=-1 rise=1 td={toff}
meas tran e2 find v(ea) at={toff+.02}
quit
.endc
.end
"""
def go(k):
    n,a=k; open(n+'.cir','w').write(deck(n,**a)); o=subprocess.run(['ngspice','-b',n+'.cir'],capture_output=True,text=True,timeout=100); t=o.stdout+o.stderr
    v={m[0]:float(m[1]) for m in re.findall(r'^(\w+)\s+=\s+([-\d.e+]+)',t,re.M)}
    if 'vend' not in v: return n+' FAIL\n'+t[-700:]
    return f"{n:14s} wait after final contact {1e3*(v.get('tedge',9)-.13):6.0f} ms, edge ramp {1e3*(v.get('ton',9)-v.get('tedge',9)):5.1f} ms, peak source {-v['ineg']:.2f} A, A switch peak {v['ppk']:.1f} W {1e3*v['eq']:.0f} mJ, B diode peak {v['pbk']:.1f} W, B bus {v['vend']:.2f} V, Vgs {v.get('gon',9):.1f}, blip {v.get("e0",9):.2f} V, off in {1e3*(v.get('toffa',9)-3.8):.2f} ms, edge 20 ms later {v.get('e2',9):.2f} V"
C=[('nominal',{}),('fast',dict(vtn=.8,ct=3.3,vtp=-1.7,vb=17.2)),('slow',dict(vtn=1.5,ct=5.2,vtp=-2.6,vb=13.5)),('ten_dark',dict(cload=320,iload=2.7)),('ten_fast',dict(cload=320,iload=2.7,vtn=.8,ct=3.3,vtp=-1.7,vb=17.2))]
with ThreadPoolExecutor(5) as e:
    for r in e.map(go,C): print(r)
