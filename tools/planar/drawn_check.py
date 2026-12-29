"""drawn_check.py <items.json> <job.json>: tests drawn.py's field solve against a second method, a Neumann sum over the same currents in air (no core)."""
import json, os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, drawn
from scipy.signal import fftconvolve
it=json.load(open(sys.argv[1])); j = json.load(open(sys.argv[2])); j = j[0] if isinstance(j, list) else j      # the part must be a transformer with three ports
c=drawn.core(j['core']); cop,pads,holes=drawn.load(it,j['part']); h=.1
pat,R,n,grid,_=drawn.sheets(cop,pads,holes,c,j,80.,h)
cu,d=j['cu'],j['dielectric']; zl=[]; z=0
for k in range(6): zl.append(z-cu[k]/2); z-=cu[k]+(d[k] if k<5 else 0)
q=2; H=h*q; J=[]
for Ix,Iy in pat:
    jx=(Ix[:,1:]+Ix[:,:-1])/2; jy=(Iy[:,:,1:]+Iy[:,:,:-1])/2
    f=lambda a:a.reshape(6,a.shape[1]//q,q,a.shape[2]//q,q).sum((2,4))/q
    J.append((f(jx),f(jy)))           # current through the cell, A
nx,ny=J[0][0].shape[1:]; X,Y=np.meshgrid(np.arange(-nx+1,nx)*H,np.arange(-ny+1,ny)*H,indexing='ij')
L=np.zeros((n,n))
# cell-averaged kernel by 4x4 subsampling of one cell near the origin
def ker(dz):
    r=np.sqrt(X**2+Y**2+dz**2+1e-30); K=1/r; s=(np.arange(6)+.5)/6*H-H/2; a,b=np.meshgrid(s,s)
    a,b=a.ravel(),b.ravel(); dx=a[:,None]-a[None]; dy=b[:,None]-b[None]
    for i in range(-4,5):
        for m in range(-4,5):
            t=max(dz,.0157); K[nx-1+i,ny-1+m]=np.mean(1/np.sqrt((dx+i*H)**2+(dy+m*H)**2+t**2)) if (i or m or dz) else 2.9732/H*.9
    return K
for a in range(6):
    for b in range(6):
        K=ker(abs(zl[a]-zl[b]))
        for i in range(n):
            for t in(0,1):
                P=fftconvolve(J[i][t][b],K,mode='same') if 0 else fftconvolve(J[i][t][b],K,mode='full')[nx-1:2*nx-1,ny-1:2*ny-1]
                for m in range(n): L[m,i]+=np.sum(J[m][t][a]*P)*H*H*1e-7*1e-3   # J in A per cell width H: I*H length element
names='P S1 S2'.split(); pr=lambda L,t:print(t,'self nH',np.round(np.diag(L)*1e9,1),'leak P/S1 %.1f P/S2 %.1f S1/S2 %.1f'%tuple(1e9*(L[a,a]-L[a,b]**2/L[b,b]) for a,b in((0,1),(0,2),(1,2))),flush=True)
pr(L,'Neumann, no core ')
for kw in (dict(mur=1.),dict(mur=1.,hc=.25),dict()):
    L2,t,cells=drawn.field(pat,grid,c,j,h,**kw); pr(L2,'field %s %d'%(kw,cells))
