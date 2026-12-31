"""Cross-section loss of thin-copper variants. lay: per layer (kind, turns, par) where par=layer index it is paralleled with or None."""
import json, numpy as np, window as w, planar_xfmr as x
RHO=1/w.SIG; IP,IS=6.28,5.02
def go(boards, tout, tin, PX=(5.8,25.8), PG=.4, SX=(7.5,24.1), SG=.4, gap=.2, allpar=False, f=150e3, h=.08):
    L=[];z=.3;P=[];S=[];groups=[]
    for bi,(D,lay) in enumerate(boards):
        T=[tout]+[tin]*(len(lay)-2)+[tout]; idx={}
        for k,(kind,n,par) in enumerate(lay):
            if n:
                (a,b),g=(PX,PG) if kind=='P' else (SX,SG); t=(b-a-g*(n-1))/n; ids=[]
                for i in range(n): ids.append(len(L)); L.append((z,T[k],a+i*(t+g),a+i*(t+g)+t))
                idx[k]=ids
            z+=T[k]+(D[k] if k<len(D) else 0)
        q={'P':[],'S':[]}
        for k,(kind,n,par) in enumerate(lay):
            if n and par is None:
                for i in range(n): q[kind].append([idx[k][i]]+[idx[j][i] for j,l in enumerate(lay) if l[1] and l[2]==k])
        groups.append(q); z+=gap
    z-=gap
    m,r=w.mesh(x.CORE,L,0,0,h); Y=w.admittance(m,r,f)
    ws=[g['P'] for g in groups]+[g['S'] for g in groups]; Z=w.windings(Y,ws); nb=len(boards); n=10/8
    I=np.r_[np.ones(nb)*(1/nb if allpar else 1),-np.ones(nb)/n*(1/nb if allpar else 1)]
    u=Z@I; tot=float(np.real(np.conj(I)@u))
    G=lambda t:sum((L[c][3]-L[c][2])*L[c][1] for c in t); dcP=sum(1/G(t) for g in groups for t in g['P'])*RHO*1e6; dcS=sum(1/G(t) for g in groups for t in g['S'])*RHO*1e6
    if allpar: dcP/=nb**2; dcS/=nb**2
    F=tot/(dcP+dcS/n**2); Rp=F*dcP*(x.P_IN+x.P_OUT)/1e3; Rs=F*dcS*(x.S_IN+x.S_OUT)/1e3
    H=z-.3; return dict(F=round(F,3),Rp=round(Rp*1e3,1),Rs=round(Rs*1e3,1),W200=round(Rp*IP**2+Rs*IS**2,2),H=round(H,2),H10=round((H-gap*(nb-1))*1.1+gap*(nb-1),2))
N=None; E=('-',0,N)
Y=[('P',2,N),E,('S',3,N),('S',2,N),E,('P',2,N)]
Yp=[('P',2,N),('P',2,0),('S',3,N),('S',2,N),('P',2,5),('P',2,N)]
Ys=[('P',1,N),('P',1,N),('S',3,N),('S',2,N),('P',1,N),('P',1,N)]
T3=[('P',4,N),E,('S',5,N),('S',5,N),E,('P',4,N)]
s=dict(s22=(.1375,.35,.231,.35,.1375),s12=(.1375,.35,.325,.35,.1375),s11=(.109,.5,.218,.5,.109),s11C=(.069,.6,.109,.6,.069),s21=(.092,.45,.218,.45,.092),s1h=(.1164,.5,.1528,.5,.1164),t11=(.109,.35,.109,.35,.109))
wide=dict(SX=(7.4,24.5),SG=.25,PX=(5.8,26.1),PG=.25)
if __name__=='__main__':
    R={}
    def t(name,*a,**k): R[name]=go(*a,**k); print(name,R[name],flush=True)
    d=lambda st,l,nb=2:[(s[st],l)]*nb


    t('2/1 filled par',d('s21',Yp),.07,.03); t('2/1 filled par wide',d('s21',Yp),.07,.03,**wide)
    t('1/1 Y',d('s11',Y),.035,.03); t('1/1 filled par',d('s11',Yp),.035,.03); t('1/1 filled series',d('s11',Ys),.035,.03)
    t('1/1 filled par wide',d('s11',Yp),.035,.03,**wide); t('1/1 filled par wide 1080C',d('s11C',Yp),.035,.03,**wide)
    t('1/0.5 filled par wide',d('s1h',Yp),.035,.0152,**wide)
    t('1/1 three 1.2 boards',d('t11',T3,3),.035,.03,allpar=True); t('1/1 three 1.2 wide',d('t11',T3,3),.035,.03,allpar=True,**wide)
    json.dump(R,open('fem.json','w'),indent=1)
