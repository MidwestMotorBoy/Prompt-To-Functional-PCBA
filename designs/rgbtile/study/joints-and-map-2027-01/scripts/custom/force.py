"""Pull between two facing disc magnet sets, surface-charge model (axially magnetized). Br in T, mm."""
import numpy as np
mu0=4e-7*np.pi
def disc(d,n=14):
    r=d/2; pts=[];w=[]
    for i in range(n):
        ri=(i+.5)*r/n; m=max(6,int(round(2*np.pi*(i+.5)))); 
        for k in range(m):
            a=2*np.pi*(k+.5*(i%2))/m; pts.append((ri*np.cos(a),ri*np.sin(a))); w.append(np.pi*((i+1)**2-i**2)*(r/n)**2/m)
    return np.array(pts),np.array(w)
def F(d,t,g,Br,dx=0,sgn=1):
    """force on magnet B (above, offset dx) from A; +z pull magnitude, x restoring"""
    p,w=disc(d); s=Br/mu0 # A/m
    tot=np.zeros(3)
    for za,qa in((0,1),(-t,-1)):
        for zb,qb in((g,-1*sgn),(g+t,1*sgn)):
            D=p[None,:,:]+np.array([dx,0])-p[:,None,:]; z=zb-za
            R=np.sqrt((D**2).sum(2)+z*z)
            k=(w[:,None]*w[None,:])/R**3*qa*qb
            tot+= mu0/(4*np.pi)*(Br/mu0)**2*1e-6*np.array([(k*D[:,:,0]).sum(),(k*D[:,:,1]).sum(),(k*z).sum()])
    return -tot[2],tot[0]
if __name__=="__main__":
    Br=1.2
    print("check 8x3 @0.4:",F(8,3,.4,Br))
    for d,t in((3,3),(4,2),(4,3),(4,4),(5,3),(6,3)):
        print(d,t,"pull N at gap",{g:round(F(d,t,g,Br)[0],2) for g in(.2,.4,.6,1,1.5,2,2.5)})
    for dx in(0,.5,1,1.5,2): print("4x3 gap .3 shift",dx,[round(float(x),2) for x in F(4,3,.3,Br,dx)])
    for p in(5,6,6.5,7): 
        # side by side anti-parallel magnets, same plane, radial pull
        q,w=disc(4)
        z=F(4,3,-3+0.0,Br,p)  # overlap in z: g=-t => same plane
        print("pitch",p,"side force (same-plane) N",round(float(z[1]),2))
    # three-magnet array, alternating, shifted by s, gap .3
    for P in(5,6.5):
      for s in(0,.5,1,1.5,2,P/2,P):
        fz=fx=0
        for i in range(3):
            for j in range(3):
                a=F(4,3,.3,Br,(j-i)*P+s,sgn=(-1)**(i+j)); fz+=a[0];fx+=a[1]
        print("array pitch",P,"shift",s,"pull %.1f N, along side %.1f N"%(fz,fx))
    print("middle contact of three, pitch 6.5, air gap g, shift s")
    for g in(.3,.5,1,1.7,2.3):
        print(g,{s:round(float(sum(F(4,3,g,Br,(j-1)*6.5+s,sgn=(-1)**(1+j))[0] for j in range(3))),2) for s in(0,1,1.3,1.6)})
