"""Stacks of 4-layer boards in the E64 window. usage: fem.py case..."""
import sys, json, numpy as np, window as w, planar_xfmr as x
D16={'2':(.4355,.5,.4355),'1':(.505,.40,.505)}      # Special 7628; 1 oz inner ASSUMED from resin fill
D20={'2':(.5295,.70,.5295),'1':(.5475,.70,.5475)}     # 7628D
O={'1':.035,'2':.070}; I={'1':.0304,'2':.061}
SER=[("P",2),("S",3),("S",2),("P",2)]; PAR=[("P",4),("S",5),("S",5),("P",4)]
def run(D,oz,lay,nb,par,ee=False,z0=.3,f=150e3,gap=.2):
    T=[O[oz[0]],I[oz[1]],I[oz[1]],O[oz[0]]]; d=D[oz[1]]; L=[];G=[];z=z0; dcr=[]
    for b in range(nb):
        o=lay if (b%2==0) else lay[::-1]; P=[];S=[]
        for k,(kind,n) in enumerate(o):
            (a,e),g=(x.PX,.5) if kind=="P" else (x.SX,.5); t=(e-a-g*(n-1))/n
            for i in range(n): (P if kind=="P" else S).append([len(L)]); L.append((z,T[k],a+i*(t+g),a+i*(t+g)+t))
            z+=T[k]+(d[k] if k<3 else 0)
        G+=[P,S]; z+=gap
    h=z-gap-z0; hmax=(h-(nb-1)*gap)*1.1+(nb-1)*gap
    core=dict(x.CORE); 
    if ee: core["window_h"]=10.2
    m,r=w.mesh(core,L,0,0,.06); Z=w.windings(w.admittance(m,r,f),G); n=1.25
    rho=1/w.SIG; dc=lambda q:sum(rho/(L[t[0]][3]-L[t[0]][2])/L[t[0]][1]*1e6 for t in q)
    ip=np.arange(0,2*nb,2); is_=ip+1; Rp=[dc(G[i]) for i in ip]; Rs=[dc(G[i]) for i in is_]
    if par:                                      # boards in parallel: total Ip 1, Is -1/n; solve share, impedance of the ends added as DC resistance
        N=2*nb; ep=(x.P_IN+x.P_OUT)/x.P_IN-1; es=(x.S_IN+x.S_OUT)/x.S_IN-1; Zt=Z+np.diag([v for i in range(nb) for v in (Rp[i]*ep,Rs[i]*es)])
        M=np.zeros((N+2,N+2),complex); M[:N,:N]=Zt; M[ip,N]=-1; M[is_,N+1]=-1; M[N,ip]=1; M[N+1,is_]=1
        cur=np.linalg.solve(M,np.r_[np.zeros(N),1,-1/n])[:N]; rdcP,rdcS=Rp[0]/nb,Rs[0]/nb
    else: cur=np.array([1,-1/n]*nb,complex); rdcP,rdcS=sum(Rp),sum(Rs)
    loss=(cur.conj()@Z@cur).real; F=loss/(rdcP+rdcS/n**2)
    RP=F*rdcP*(x.P_IN+x.P_OUT)/1e3; RS=F*rdcS*(x.S_IN+x.S_OUT)/1e3
    LkAll=(cur.conj()@Z@cur).imag/(2*np.pi*f)*(x.P_IN+(x.P_OUT+x.S_OUT)/2)/1e3*1e6
    ls=[1.5*5.78e-3*2/int(oz[0]) if oz[0]==oz[1] else 1.5*5.78e-3*1.33][0]*2/nb   # series inductor, two layers per turn instead of three (scaled)
    cu=lambda i:(RP+ls)*i*i+RS*(i/n)**2
    sh=abs(cur[ip]) if par else None
    return dict(oz=oz,h=round(h,2),h10=round(hmax,2),win=core["window_h"],barrier10=round(.9*d[0],3),F=round(F,2),Rp_m=round(RP*1e3,1),Rs_m=round(RS*1e3,1),W200=round(cu(6.28),1),W400=round(cu(3.14),1),share=None if sh is None else [round(float(v),2) for v in sh], lk_mag=round(LkAll,2))
C={"A20_22":(D20,"22",SER,2,0),"B16_22":(D16,"22",SER,2,0),"C16_21":(D16,"21",SER,2,0),"D20_21":(D20,"21",SER,2,0),"E16_11":(D16,"11",SER,2,0),"F16_21par":(D16,"21",PAR,2,1),
"G16_11x3EE":(D16,"11",PAR,3,1,True),"H16_11x4EE":(D16,"11",PAR,4,1,True),"I20_22one":(D20,"22",PAR,1,1),"J16_21one":(D16,"21",PAR,1,1),"K16_11par":(D16,"11",PAR,2,1),"L16_21x3EE":(D16,"21",PAR,3,1,True)}
if __name__=="__main__":
    for c in sys.argv[1:] or C:
        r=run(*C[c]); print(c,r,flush=True)
