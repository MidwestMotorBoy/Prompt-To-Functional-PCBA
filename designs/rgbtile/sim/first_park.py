"""first_park.py [folder]: temperatures of the first park (the one with the charger) in its closed tile, from the finished copper of layout/rgbtile.kicad_pcb.
One real operating point at a time: I amperes in at one side or at the USB-C socket (a = 'USB'), out at one or more others, plus the park's own draw. Each net is solved once with all its currents together (copper loss map), then the print
model of closed_tile.py and the board solver tools/copper/thermal.py. 'four closed' = no heat crosses the sides (equally warm neighbors). Hollow PLA park on a PETG collar, cover on, no airflow, all heat counted.
Nothing measured; guessed plastics: a third of the rise either way. Needs KiCad's python for the copper dump (docker kicad/kicad:10.0). folder keeps the dump for the next run."""
import sys, json, os, math, subprocess, shutil, tempfile
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, "../../.."); sys.path[:0] = [R + "/tools/copper", H]
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sla
import dc_score as dc, thermal, rim
from roles import Design
FULL = 160          # mA of LEDs that the heat list in out/constraints.json stands for (rev U and before: 240)
CONS = H + "/../out/constraints.json"; W = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(); os.makedirs(W, exist_ok=True)
if not os.path.exists(W + "/cu.json"):
    os.chmod(W, 0o777); shutil.copy(H + "/../layout/rgbtile.kicad_pcb", W + "/b.kicad_pcb"); shutil.copy(R + "/tools/copper/cu_dump.py", W)
    subprocess.run(["docker", "run", "--rm", "-u", "0", "-v", W + ":/w", "-w", "/w", "kicad/kicad:10.0", "sh", "-c", "python3 cu_dump.py b.kicad_pcb cu.json >/dev/null 2>&1; chmod a+rw *"], check=True)
_s = open(H + "/closed_tile.py").read().split("D, C, M =")[0].replace("F = sys.argv[1]; ", ""); ns = {"__file__": H + "/closed_tile.py", "__name__": "ct"}; exec(_s, ns); tile, AB = ns["tile"], ns["AB"]
class Sol:
    def __init__(s,d,tcu=45.,oz=1.,res=.1,resg=.2):
        s.d=d; s.D=Design(d+'/cu.json',CONS); s.Z,s.S,s.V=dc.load_copper(d+'/b.kicad_pcb')
        s.rho=1+.0039*(tcu-20); s.L=s.D.D['layers']; st={x['layer']:x for x in s.D.D['stackup']}
        s.rs={l:dc.RHO*s.rho/(st[l]['t_mm']*1e-3*oz) for l in s.L}; s.z={l:st[l]['z_mm'] for l in s.L}; s.res=res; s.resg=resg; s.c={}
        o=s.D.D['outline'][0]['ring']; xs=[p[0] for p in o]; ys=[p[1] for p in o]; s.x0,s.y0=min(xs),min(ys); s.shape=(int((max(ys)-min(ys))/.5)+1,int((max(xs)-min(xs))/.5)+1)
    def grid(s,net):
        if net in s.c: return s.c[net]
        r=s.resg if net=='GND' else s.res
        B=dc.Grid(s.D,s.Z,s.S,s.V,net,r,s.L,s.rs,s.z)
        from scipy.sparse.csgraph import connected_components
        s.c[net]=(B,connected_components(B.G,directed=False)[1],{}); return s.c[net]
    def solve(s,net,inj,acc=None):
        """inj {pad key 'Q1.2' or ref: A into the net}. uniform current over a pad; returns loss by layer+via and mean pad voltages"""
        B,cc,cache=s.grid(net); nodes={}
        for k in inj:
            ps=[p for p in s.D.pads if p['net']==net and (p['key']==k or p['ref']==k)]
            n=B.nodes(ps); assert n,(net,k); nodes[k]=np.array(n)
        big=np.bincount(cc).argmax(); main=cc[nodes[next(iter(inj))]][0]
        b=np.zeros(B.n)
        for k,i in inj.items():
            n=nodes[k][cc[nodes[k]]==main]; assert len(n),(net,k,'not joined'); b[n]+=i/len(n)
        assert abs(b.sum())<1e-9
        if 'lu' not in cache or cache['m']!=main:
            idx=np.nonzero(cc==main)[0]; G=B.G[idx][:,idx]+sp.coo_matrix(([1e3],([0],[0])),shape=(len(idx),)*2).tocsr()
            cache['lu']=sla.splu(G.tocsc(),permc_spec='MMD_AT_PLUS_A'); cache['m']=main; cache['i']=idx
        v=np.zeros(B.n); v[cache['i']]=cache['lu'].solve(b[cache['i']])
        P={}; jm=(0,None)
        for l in s.L:
            ids=B.idx[l]; m=ids>=0; VV=np.full(ids.shape,np.nan); VV[m]=v[ids[m]]; t=0
            for ax in (1,0):
                dv=np.nan_to_num(np.diff(VV,axis=ax)); p=dv**2/B.rs[l]; t+=p.sum(); J=np.abs(dv)/B.rs[l]/B.res; f=J.argmax()
                if J.ravel()[f]>jm[0]: jm=(J.ravel()[f],(round(B.x0+(f%J.shape[1])*B.res-150,1),round(B.y0+(f//J.shape[1])*B.res-100,1),l))
                if acc is not None:
                    ii,jj=np.nonzero(p); bi=((B.y0+ii*B.res-s.y0)/.5).astype(int).clip(0,s.shape[0]-1); bj=((B.x0+jj*B.res-s.x0)/.5).astype(int).clip(0,s.shape[1]-1); np.add.at(acc,(bi,bj),p[ii,jj])
            P[l]=t
        pv=0; iv=0; wh=None
        for (x,y,La,Lb,a,c,g,w) in B.vias:
            i=(v[a]-v[c])*g; q=i*i/g; pv+=q
            if abs(i)>iv: iv,wh=abs(i),(round(x-150,1),round(y-100,1))
            if acc is not None: acc[min(max(int((y-s.y0)/.5),0),s.shape[0]-1),min(max(int((x-s.x0)/.5),0),s.shape[1]-1)]+=q
        P['via']=pv
        return P,dict(J=jm,via=(round(iv,3),wh),V={k:float(v[n].mean()) for k,n in nodes.items()})
    def point(s,a,out,own=.065,split=(.5,.5),acc=None,q=('2','3')):
        """a: in side 1-4, or 'USB' (rev Q: J1, VBUS, Q6); out {side: A}. split: share on the plug's two 20 V contacts, and on its two ground contacts. Returns copper loss per group"""
        It=sum(out.values()); I=It+own; r={}; info={}
        S_,D_=q
        usb=a=='USB'; src='Q6' if usb else f'Q{a}'
        key=lambda net,k: k
        def srcpads(k,net): return f'Q{k}'
        r['20V'],info['20V']=s.solve('20V',{src:I,'C1':-own,**{f'Q{k}':-i for k,i in out.items()}},acc)
        if usb: r['VBUS'],info['VBUS']=s.solve('VBUS',{'J1':I,'Q6':-I},acc)
        for k,i in (out if usb else {a:I,**out}).items():
            sg=1 if k==a else -1
            r[f'EDGE{k}'],info[f'EDGE{k}']=s.solve(f'EDGE{k}',{f'Q{k}':-sg*i,f'J{k}1.1':sg*i*split[0],f'J{k}1.6':sg*i*split[1]},acc)
        leds=[x for x in s.D.fp if x[0]=='D' and len(x)==4]
        g={'J1':-I} if usb else {f'J{a}1.2':-I*split[0],f'J{a}1.5':-I*split[1]}
        for k,i in out.items(): g[f'J{k}1.2']=i*split[0]; g[f'J{k}1.5']=i*split[1]
        for l in leds: g[l]=own*.45/len(leds)
        g['U4']=own*.35; g['U1']=own*.2
        r['GND'],info['GND']=s.solve('GND',g,acc); return r,info
C0=json.load(open(CONS)); WORST='typical' not in sys.argv
class T:
    def __init__(s,d,oz=1.,rq=.060,rc=.050,u6=(22.,-16.),ma=80):
        s.sol=Sol(d,oz=oz); s.pcb=thermal.load_copper(d+'/b.kicad_pcb'); s.rq,s.rc,s.u6,s.ma,s.oz=rq,rc,u6,ma,oz
        s.D=json.load(open(d+'/cu.json'))
        for x in s.D['stackup']: x['t_mm']*=oz
        s.BB=None
    def case(s,a,out,ta=25,free=0,split=(.5,.5),hollow=True,ma=None):
        s.ma=ma or s.ma
        acc=np.zeros(s.sol.shape); ma=s.ma; H={}
        H0={k:v['w'] for k,v in C0['heat'].items()}
        for r in H0:
            if r[0]=='Q' or r=='U6': continue
            H[r]=dict(w=ma/FULL*H0[r] if r[0]=='D' and len(r)==4 else H0[r]*{'U1':.3+.7*ma/FULL,'L1':.5+.5*ma/FULL}.get(r,1))
            if 'pads' in C0['heat'][r]: H[r]['pads']=C0['heat'][r]['pads']
        own=sum(v['w'] for v in H.values())/20; r,i=s.sol.point(a,out,own=own,split=split,acc=acc); cu=sum(sum(v.values()) for v in r.values())
        I=own+sum(out.values()); qf=con=0
        if a=='USB': H['Q6']=dict(w=.165*I if WORST else I*max(.09,.065*I)); H['U6']=dict(w=.24 if WORST else .07); I_=out; qf+=H['Q6']['w']+H['U6']['w']      # Q6's drop from usb_in.py, at most and typical; CH224A 12 mA (data sheet's maximum) or about 3 (its minimum is 1.8)
        else: I_={a:I,**out}
        for k,c in I_.items():
            H[f'Q{k}']=dict(w=c*c*s.rq); qf+=c*c*s.rq
            w=s.rc*c*c*(split[0]**2+split[1]**2); H[f'J{k}1']=dict(w=max(w,1e-9)); con+=w          # four contacts a joint, half of their heat in each park; 50 milliohm each is a guess on the high side
        C=dict(heat=H)
        if s.BB is None: s.BB=thermal.Board(s.pcb,s.D,C,acc,s.sol.x0,s.sol.y0,.5)
        B=s.BB; B.loss=acc; B.heat=thermal.heat_masks(s.D,C,B.x0,B.y0,B.st,*B.shape)
        P=sum(v['w'] for v in H.values())+cu; x,qu,qd=tile(P,ta,True,3,5 if hollow else 20,.6,0,.020 if hollow else .005,.17 if hollow else .07,free)
        T3,_=B.solve(h_top=qu/(x[0]-ta)/AB,h_bottom=qd/(x[0]-ta)/AB,c_conv=1.,eps=0.,ta=ta)
        yy,xx=np.mgrid[:B.shape[0],:B.shape[1]]; X=B.x0+(xx+.5)*.5-150; Y=B.y0+(yy+.5)*.5-100; ins=B.inside>.5
        at=lambda q:float(T3[0][int((q[1]+100-B.y0)/.5),int((q[0]+150-B.x0)/.5)])+ta
        tab={1:(Y<-44),2:(X>44),3:(Y>44),4:(X<-44)}; tabs={k:float(T3[:,m&ins].mean())+ta for k,m in tab.items()}
        lid=max(x[3],x[1]); col=lambda tb: rim.section(tb,(x[0]+lid)/2,ta,True)
        mx=T3.max(0); f=mx.argmax(); p=(round(float(X.ravel()[f]),1),round(float(Y.ravel()[f]),1))
        return dict(T=at,P=P,own=own,cu=cu,fet=qf,con=con,board=x[0],U6=at(s.u6),hot=float(mx.max())+ta,at=p,Qin=max(float(T3[0][B.heat['Q6' if a=='USB' else f'Q{a}'][1]>0].max())+ta,0),tabhot=max(tabs.values()),collar0=col(x[0])[0],collar=col(max(tabs.values()))[0],rim=col(max(tabs.values()))[1],r=r,info=i)

if __name__ == "__main__":
    # rev Q: the charger plugs into the first park itself. Before, in at a side: sides 1 and 2 gave the warmest U6 of all six pairs, checked 2027-01-01. The other spots are up to 2 C warmer with another pair; README.md has the highest of all six
    t = T(W); PAIRS = [('USB', 2), ('USB', 3), ('USB', 4)];  K = ("board", "U6", "hot", "tabhot", "collar", "rim", "P", "cu")
    print(f"{'passing on A':>13}{'sides open':>11}{'room':>6}{'LED mA':>8}" + "".join(f"{k:>8}" for k in K) + "   worst pair of sides; W = copper, tabhot = warmest contact tab")
    def line(I, free, ta, ma, pairs=PAIRS, nm=""):
        v = [(t.case(a, o if isinstance(o, dict) else {o: I}, ta=ta, free=free, ma=ma), (a, o)) for a, o in pairs]; w = max(v, key=lambda q: q[0]["U6"])[1]
        print(f"{I:>13}{free:>11}{ta:>6}{ma:>8}" + "".join(f"{max(q[k] for q, _ in v):8.2f}" if k in "Pcu" else f"{max(q[k] for q, _ in v):8.1f}" for k in K) + f"   {w} {nm}", flush=True)
    line(.001, 4, 25, 80, nm="a park alone"); line(.001, 4, 30, 80, nm="a park alone")
    for ta in (25, 30):
        for free in (0, 1):
            for I in (.5, 1.0, 1.25): line(I, free, ta, 80)
    line(1.0, 0, 30, 60); 
    for o in ({2: .5, 3: .5}, {2: 1.25}, {3: 1.25}):
        c = t.case("USB", o, ta=25, free=1); print("USB", o, "hottest spot, mm from the middle, y down:", c["at"], round(c["hot"], 1), "Q6", round(c["Qin"], 1), "thermistor", round(c["T"]((22., -16.5)), 1), {k: (round(v["J"][0]/1000, 1), v["J"][1]) for k, v in c["info"].items()})
