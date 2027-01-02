"""Can a camera tell a park's rotation through random ice? Light left half, then right half, etc.; compare glow centroids. Lambertian LEDs on 16.5 mm grid, ice at height h.
Guessed: ice covers 15-60 % in blobs, transmission lumps 0.3-1, sheet scatter blur s mm, room light shot/8-bit noise."""
import numpy as np
from scipy.ndimage import gaussian_filter as g
rng=np.random.default_rng(1);ax=np.linspace(-45,45,46);X,Y=np.meshgrid(ax,ax);p=(np.arange(4)-1.5)*16.5
def E(sel,h):
    return sum(h*h/((X-x)**2+(Y-y)**2+h*h)**2*h*h for y in p for x in p if sel(x,y))
for h in (22,31):
    f=E(lambda x,y:x<0,h);r=f[23];print('air gap',h,'left half lit, glow at x=-25 vs +25: ratio %.1f'%(r[10]/r[35]))
    q=E(lambda x,y:abs(x)>1 and x<-20 and y<-20,h)
for ambient in (1,10,30):     # room light on the ice divided by the park's own full glow
  for cover in (.15,.4):
    bad=0;N=300;mn=[]
    for t in range(N):
        h=rng.uniform(22,31);b=g(rng.normal(size=X.shape),6);m=(b>np.quantile(b,1-cover))*(.3+.7*(g(rng.normal(size=X.shape),2)*7>0))
        full=(E(lambda x,y:True,h)).max();F=[E(s,h) for s in(lambda x,y:y<0,lambda x,y:x>0,lambda x,y:y>0,lambda x,y:x<0)]
        im=[]
        for f in F:
            L=g(m*f/full,3)+ambient*.5; top=ambient*.5+1; im.append(np.round(255*(L/top))+rng.normal(0,1.5,X.shape))
        mean=sum(im)/4;W=g(m,3)+.02
        ew=((im[1]-im[3])*X).sum()-((im[1]-im[3])).sum()*((im[1]+im[3]-2*np.percentile(mean,5))*X).sum()/max(1e-9,(im[1]+im[3]-2*np.percentile(mean,5)).sum())
        ns=((im[2]-im[0])*Y).sum()-((im[2]-im[0])).sum()*((im[2]+im[0]-2*np.percentile(mean,5))*Y).sum()/max(1e-9,(im[2]+im[0]-2*np.percentile(mean,5)).sum())
        bad+= not(ew>0 and ns>0)
    print('room/own light',ambient,'ice share',cover,'wrong direction %d of %d'%(bad,N))
