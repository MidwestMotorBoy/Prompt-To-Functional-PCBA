"""align.py: what better tile alignment buys. Uses mc.py, rev N contact (card pad 3.2 wide, 4.4 mm bare gold). One joint, 99.7 %, good / poor print."""
from mc import *
poor=dict(face=.35,bump=.35,post=.35,zpost=.25,rock=.5)
card=dict(blkw=3.2,blkh=4.4,pinz=2.2,blk_t=.15,blk_n=.10,blk_yaw=.7)
cone=dict(p=.08); conez=dict(p=.08)                      # cone-shaped bumps and pockets: almost no play left
key=dict(post=.05,play=.07); ribs=dict(bow=.15); jig=dict(pin_t=.05,pin_n=.05,pin_yaw=.7,pin_pitch=.7)
V={"now":{},"cone bumps, sideways":cone,"cone bumps, also hold height":dict(cone,_z=1),"board pegs":key,"ribs at tab":ribs,"pin jig":jig,"cone+pegs+ribs":{**cone,**key,**ribs,"_z":1},"all":{**cone,**key,**ribs,**jig,"_z":1}}
for n,kw in V.items():
    o=f"{n:30s}"
    for pr in ({},poor):
        k={**card,**pr,**kw}; z=k.pop("_z",0)
        if z: k["rock"]=.10 if not pr else .15          # G: neighbours hold each other level
        r,L,_=run(M=1,R=100000,single=True,**k); a=judge(r,L,1.6)
        o+=f" x {pc(r[0],99.7):.2f} z {pc(r[1],99.7):.2f} d {pc(r[2]-np.median(r[2]),99.7):.2f} lost {100*a['lost'][0]:.3g}% bot1.6 {100*a['bottoms'][0]:.3g}% |"
    print(o)
for n,p in (("now .30",.30),(".15",.15),(".08",.08)):
  for m,pr in(("good",{}),("poor",poor)):
    r,L,bad=run(M=30,R=40,**{**card,**pr,"p":p}); print("grid",n,m,spread(r).split("| yaw")[0],"extra gap",f"{pc(r[5],95):.2f}","no fit",bad,"of",30+bad)
