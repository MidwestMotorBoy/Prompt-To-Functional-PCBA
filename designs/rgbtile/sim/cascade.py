"""cascade.py: a live contact touches four dark parks that are already joined to each other. Prints peak watts (pk), joules (en), peak amps (ic) and the time each park reaches 10 V (t, touch at 0.2 s) for the switch in front of each park.
Same generic AO3401A model as seam_lean.py. Needs ngspice."""
import subprocess,os
from concurrent.futures import ThreadPoolExecutor
def deck(N,vtp,rg=10e3,cgs=6e-6,vb=15,il=.33,ihop=0):
    d=f"casc\nV1 b0 0 PWL(0 0 .015 {vb})\nVc ctl 0 PWL(0 0 .2 0 .20001 5)\n"
    # stage k: bus k-1 -> FET -> edge -> contact -> next park's FET body diode/channel -> bus k. joint 1 opens/closes; others always joined
    for k in range(1,N+1):
        det = f"Sd{k} det{k} 0 ctl 0 SD\nSp{k} ea{k} eb{k} ctl 0 SM\nSe{k} detr{k} 0 ctl 0 SD\n" if k==1 else f"Rd{k} det{k} 0 .1\nRp{k} ea{k} eb{k} .045\nRe{k} detr{k} 0 .1\n"
        for t,bus,edge,dt in (("a",f"b{k-1}",f"ea{k}",f"det{k}"),("b",f"b{k}",f"eb{k}",f"detr{k}")):
            n=f"{t}{k}"; d+=f"Vm{n} {bus} s{n} 0\nMq{n} {edge} g{n} s{n} PM\nRg{n} {bus} g{n} {rg}\nRx{n} g{n} {dt} 20k\nCs{n} {bus} g{n} {cgs}\nCd{n} g{n} {edge} 100n\nRb{n} {edge} 0 10k\n"
        d+=det+f"CL{k} b{k} 0 32u\nBL{k} b{k} 0 I={il}*{vb}/max(v(b{k}),9)*(0.5+0.5*tanh((v(b{k})-10)*5))\n"
    d+=f".model SM SW(Ron=.045 Roff=1e8 Vt=2.5 Vh=.1)\n.model SD SW(Ron=.1 Roff=1e8 Vt=2.5 Vh=.1)\n.model PM VDMOS(pchan Vto={vtp} Kp=12 Rd=35m Rs=8m Cgdmax=250p Cgdmin=55p Cgs=600p Is=1e-10 Rb=20m)\n.options reltol=1e-3 method=gear\n.tran 100u .6 0 50u uic\n.control\nrun\n"
    for k in range(1,N+1):
        d+=f"let p{k}=(v(b{k-1})-v(ea{k}))*i(Vma{k})\nmeas tran pk{k} max p{k} from=.19 to=.6\nmeas tran en{k} integ p{k} from=.19 to=.5\nmeas tran t{k} when v(b{k})=10 rise=1\nmeas tran ic{k} max i(Vma{k}) from=.19 to=.6\n"
    return d+f"meas tran vend find v(b{N}) at=.59\n.endc\n.end\n"
import tempfile
def W(t):
    f=tempfile.NamedTemporaryFile("w",suffix=".cir",delete=False); f.write(t); f.close(); return f.name
def run(a):
    p=W(deck(**a)); o=subprocess.run(["ngspice","-b",p],capture_output=True,text=True).stdout; os.unlink(p)
    return a,{l.split()[0]:round(float(l.replace('=',' ').split()[1]),4) for l in o.splitlines() if l[:2] in('pk','en','ic','t1','t2','t3','t4','ve') and '=' in l and 'fail' not in l}
with ThreadPoolExecutor(4) as e:
    for a,m in e.map(run,[dict(N=4,vtp=-.9),dict(N=4,vtp=-.5),dict(N=4,vtp=-1.3),dict(N=4,vtp=-.5,cgs=4e-6,vb=17.4)]): print(a,m)
