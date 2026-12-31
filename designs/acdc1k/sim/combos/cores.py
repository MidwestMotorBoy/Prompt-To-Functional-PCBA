import json,sys,planar_xfmr as x, planar_xfmr_2x6 as q
S=q.S1080
def go(name,core,np_,ns,lay,depth,po,so,ae,w200,ve_note=""):
    a=core["leg"]/2; b=core["inner"]/2
    x.CORE=dict(core,gap=0.); x.PX=(a+.7,b-1.1); x.SX=(a+2.4,b-2.8); x.PG=x.SG=.4
    x.P_IN=x.S_IN=2*depth; x.P_OUT,x.S_OUT=po,so
    n=ns/np_
    src=q.solve
    import window as w,numpy as np
    L,P,Sx,h=q.stack([(S,lay),(S,lay)],.2)
    m,r=w.mesh(x.CORE,L,0,0,.08); Z=w.windings(w.admittance(m,r,150e3),[P,Sx]); u=Z@np.array([1,-1/n])
    rp,rs=u[0].real,(-u[1]/n).real*n*n; rho=1/w.SIG
    dc=[sum(rho/(L[t[0]][3]-L[t[0]][2])/L[t[0]][1]*1e6 for t in g) for g in (P,Sx)]
    F=(rp+rs/n**2)/(dc[0]+dc[1]/n**2); Rp=F*dc[0]*(2*depth+po)/1e3; Rs=F*dc[1]*(2*depth+so)/1e3
    out=[]
    for vo,io in((200,5),(400,2.5)):
        d=(vo+2*(.85+.09*io)+io*.045)/(390*n)+.01*1; ip=1.005*n*io
        B=390*d/(4*150e3*np_*ae*1e-6); pc=w200*(B/.2)**2.6*1.5**1.4
        out.append((round(d,2),round(B*1e3),"cu %.1f"%(Rp*ip**2+Rs*io**2),"core %.1f"%pc))
    print(name,np_,ns,"F %.2f Rp %.1f Rs %.1f mohm"%(F,Rp*1e3,Rs*1e3),out,flush=True)
E64=dict(leg=10.2,inner=53.8,outer=64.,window_h=5.1,back=5.1,plate=5.1)
E58=dict(leg=8.1,inner=50.,outer=58.4,window_h=6.5,back=4.,plate=4.1)
E43=dict(leg=8.1,inner=34.7,outer=43.2,window_h=5.4,back=4.1,plate=4.1)
E38=dict(leg=7.6,inner=30.2,outer=38.1,window_h=4.45,back=3.8,plate=3.8)
Y=lambda a,b,c,d:[("P",a),("-",0),("S",b),("S",c),("-",0),("P",d)]
k=10/20.8  # W/cm3 at 100 kHz 200 mT 100 C, maker's max (3C92/3C95 E58+PLT)
go("E64 N87 (today)",E64,8,10,Y(2,3,2,2),50.8,75,130,519,23)
go("E64+PLT 3C9x",E64,8,10,Y(2,3,2,2),50.8,75,130,519,k*35.5)
E64b=dict(E64,window_h=10.2)
go("E64x2 3C92",E64b,8,10,Y(2,3,2,2),50.8,75,130,519,k*40.7)
go("E64+PLT 6:8",E64,6,8,Y(2,2,2,1),50.8,75,130,519,k*35.5)
go("E58+PLT",E58,12,16,Y(3,4,4,3),38.1,70,122,310,k*20.8)
go("E58+PLT",E58,10,12,Y(3,3,3,2),38.1,70,122,310,k*20.8)
go("E58+PLT",E58,8,10,Y(2,3,2,2),38.1,70,122,310,k*20.8)
go("2x(E43+PLT)",E43,8,10,Y(2,3,2,2),56.5,58,105,2*229,k*2*13.9)
go("2x(E38+PLT)",E38,10,12,Y(3,3,3,2),51.5,52,98,2*194,k*2*8.46)
