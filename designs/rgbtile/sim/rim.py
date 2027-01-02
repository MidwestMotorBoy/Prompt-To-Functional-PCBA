"""Section through the tile wall at a contact tab, 0.4 mm grid. x from the outer face inward, z up from the table."""
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sl
def rim(Tb, Tin, ta, joined, lift=0, outer=9., d=.4, collar=3., kpla=.17, kpetg=.2, hin=7., shelf=0., both=False):
    nx, nz = int(12/d), int(66/d); K=np.zeros((nx,nz)); pla=np.zeros((nx,nz),bool)
    X=(np.arange(nx)+.5)*d; Z=(np.arange(nz)+.5)*d; r0=20+lift
    for i,x in enumerate(X):
        for j,z in enumerate(Z):
            if x<8 and z<r0: K[i,j]=kpetg
            elif x<5 and z>=r0: K[i,j]=kpla; pla[i,j]=1
            elif 5<=x<5+collar and r0<=z<34.6: K[i,j]=kpetg
            elif shelf and 5<=x<5+collar and 34.6<=z<34.6+shelf: K[i,j]=kpla; pla[i,j]=1
    brd=[(i,j) for i,x in enumerate(X) for j,z in enumerate(Z) if x>2 and 13<=z<14.6]; B=set(brd)
    ix=-np.ones((nx,nz),int); c=0
    for i in range(nx):
        for j in range(nz):
            if K[i,j]>0 and (i,j) not in B: ix[i,j]=c; c+=1
    A=sp.lil_matrix((c,c)); b=np.zeros(c); dm=d/1e3
    for i in range(nx):
        for j in range(nz):
            n=ix[i,j]
            if n<0: continue
            for di,dj in ((1,0),(-1,0),(0,1),(0,-1)):
                p,q=i+di,j+dj
                if (p,q) in B: g=2*K[i,j]; T=Tb
                elif 0<=p<nx and 0<=q<nz and ix[p,q]>=0: g=2*K[i,j]*K[p,q]/(K[i,j]+K[p,q]); A[n,n]+=g; A[n,ix[p,q]]-=g; continue
                elif p<0: # outer face: band faces a neighbor; park above it open to the room, or closed too
                    h=0 if joined and (Z[j]<r0 or outer==0) else outer or 9; g,T=h*dm,ta
                elif q<0 or q>=nz: continue
                else: g,T=hin*dm,(Tin if Z[j]>14 else (Tb+ta)/2)
                A[n,n]+=g; b[n]+=g*T
    T=sl.spsolve(A.tocsr(),b)
    if both: return max(T[ix[i,j]] for i in range(nx) for j in range(nz) if pla[i,j] and 5<=X[i] and 34.6<=Z[j]<36), max(T[ix[i,j]] for i in range(nx) for j in range(nz) if pla[i,j] and Z[j]<34)
    return max(T[ix[i,j]] for i in range(nx) for j in range(nz) if pla[i,j])
def section(Tb,Tin,ta,closed): return rim(Tb,Tin,ta,1 if closed else 0,.4,outer=0 if closed else 9.,shelf=3.,both=True)      # rim 0.4 mm above the base, PLA shelf on the collar
if __name__=="__main__":
    for ta,Tb,Tin in ((25,50,43),(30,54.5,47.5)):
        for lift in (0,3,6,10): print(ta,"lift",lift,"open side %.1f, closed side %.1f"%(rim(Tb,Tin,ta,1,lift),rim(Tb,Tin,ta,1,lift,outer=0)))
