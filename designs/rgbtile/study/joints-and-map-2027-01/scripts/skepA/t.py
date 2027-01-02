import sys; sys.path.insert(0,'/tmp/con/tolerance')
from mc import *
poor=dict(face=.35,bump=.35,post=.35,zpost=.25,rock=.5)
V={'now, 2mm block':dict(),'5x3x3 block, pin axis .8':dict(blkh=3.),'5x3x3, axis 1.25':dict(blkh=3.,pinz=1.25),'5x3x3, axis 1.5':dict(blkh=3.,pinz=1.5),
 '5x3x3, 1.25, bias1.45':dict(blkh=3.,pinz=1.25,bias=1.45),'5x3x3,.8, bias 1.0':dict(blkh=3.,bias=1.0),
 'shrink .3':dict(shrink=.3),'shrink .6':dict(shrink=.6)}
for n,k in V.items():
  for m,p in (('good',{}),('poor',poor)):
    r,L,_=run(M=1,R=200000,single=True,**{**p,**k})
    b=[100*judge(r,L,t)['bottoms'][0] for t in (1.4,1.6,1.7,1.9,2.9)]; a=judge(r,L,2.)
    print(f"{n:26s} {m}: lost {100*a['lost'][0]:.3g} joint {100*a['lost'][2]:.3g} hang {100*a['hangs'][0]:.3g} bottom@1.4/1.6/1.7/1.9/2.9 "+' '.join(f'{x:.3g}' for x in b), 'depth med %.2f p0.15 %.2f p99.85 %.2f'%(np.median(r[2]),np.percentile(r[2],.15),np.percentile(r[2],99.85)))
