import sys; sys.path.insert(0,'/tmp/con/tolerance')
from mc import *
poor=dict(face=.35,bump=.35,post=.35,zpost=.25,rock=.5)
card=dict(blkh=4.,pinz=2.,blkw=3.5,blk_n=.1,blk_len=.0,blk_yaw=.3)
H=dict(pin_yaw=.7,pin_pitch=.7)
V={'2mm block, axis 1.0':dict(pinz=1.0),'2mm block, axis 1.25':dict(pinz=1.25),'card 4 tall, axis centred':card,'card + bias 1.45':{**card,'bias':1.45},
 'HJ housed, 5x3x3, axis1.25, bias 1.75':{**H,**dict(blkh=3.,pinz=1.25,bias=1.75)},'same, shrink .6':{**H,**dict(blkh=3.,pinz=1.25,bias=1.75,shrink=.6)},'5025 shrink.3 bias .95 card':{**card,'bias':.95,'shrink':.3}}
for n,k in V.items():
  for m,p in (('good',{}),('poor',poor)):
    r,L,_=run(M=1,R=200000,single=True,**{**p,**k})
    b=[100*judge(r,L,t)['bottoms'][0] for t in (1.4,1.6,1.7,1.9,2.9)]; a=judge(r,L,2.)
    print(f"{n:26s} {m}: lost {100*a['lost'][0]:.3g} joint {100*a['lost'][2]:.3g} hang {100*a['hangs'][0]:.3g} bottom "+' '.join(f'{x:.3g}' for x in b), 'z%.2f'%np.percentile(abs(r[1]),99.7),'p0.15 %.2f p99.85 %.2f'%(np.percentile(r[2],.15),np.percentile(r[2],99.85)))
