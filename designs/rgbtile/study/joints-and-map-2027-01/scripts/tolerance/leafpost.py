"""leafpost.py: phone-battery spring connector (Hanbo BAT-03P30H54W, free 1.92 +/-0.15, working position 0.65) against 6 mm solder posts. Uses mc.py. One joint."""
from mc import *
poor=dict(face=.35,bump=.35,post=.35,zpost=.25,rock=.5)
mach=dict(pin_t=.1,blk_t=.1,pin_n=.1,blk_n=.1,pin_len=.15,blk_len=.05,pin_yaw=.5,pin_pitch=.5,blk_yaw=0)   # machine placed, G
good_align=dict(p=.08,post=.05,play=.07,bow=.15)
def res(kw,bias,trav=1.27,R=2.15,fin=.35):
    r,L,_=run(M=1,R=150000,single=True,**{**mach,**kw,"bias":bias,"gap":kw.get("gap",.4)})
    x,z,c=r[:3]; c=c-(R-np.sqrt(np.maximum(R*R-np.minimum(abs(x),R)**2,0)))        # round post: off to the side it sits further back
    zt=3.8+z; openc=(c<.15)|(abs(x)>R-.2)|(zt>5.9)|(zt<.3); bot=c>trav+.35         # .35: metal stop past the working position, G (nose flush with housing would be .65)
    q=lambda m:100*m[...,:3].mean(); j=lambda m:100*m.any((-1,-2)).mean(); return q(openc),j(openc),q(c>trav),q(bot),pc(x,99.7),pc(z,99.7)
for n,kw in {"good print, tile as now":{},"good print, better alignment":{**good_align,"rock":.10},"rough print, tile as now":poor,"rough print, better alignment":{**poor,**good_align,"rock":.15}}.items():
    for b in (.95,1.05): print(f"{n:32s} set depth {b}: open %.3g %% of contacts, %.3g %% of joints | past working %.3g %% | hard stop %.3g %% | x %.2f z %.2f"%res(kw,b))
