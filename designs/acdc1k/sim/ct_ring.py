"""ct_ring.py: ringing between the current transformer path (L) and the capacitors behind it. Bridge step 10 A in 110 ns, 150 kHz. L = 40 to 80 nH is a guess until the layout is drawn."""
# bus-side ringing seen by the current transformer: L (CT path + board) feeding local caps, load = trapezoid bridge current (sim numbers)
import numpy as np
def run(L,Cd,Cs,Rs,Rl=0.02,I=10,tr=110e-9,T=3.33e-6,D=.8):
    dt=2e-10;n=int(3*T/dt);il=vc=vs=0.;out=[];P=[];ld=[]
    for k in range(n):
        t=(k*dt)%T
        i=-I/2+ (1.5*I)*min(t/tr,1) if t<D*T else I if t<D*T+0 else 0.6*I*(1-(t-D*T)/(T-D*T))*0   # after the active part the bridge freewheels: bus current 0
        if t<tr: i=-0.6*I+1.6*I*t/tr
        ic=(vc-vs)/Rs if Cs else 0
        il+=dt*(-vc-Rl*il)/L; vc+=dt*(il-i-ic)/Cd
        if Cs: vs+=dt*ic/Cs
        P.append(ic*ic*Rs if Cs else 0);out.append(il);ld.append(i)
    m=int(2*T/dt);o=np.array(out[m:]);l=np.array(ld[m:]);t=np.arange(len(o))*dt
    # CS filter 68 ns on both
    def f(x):
        y=np.zeros_like(x);a=dt/68e-9
        for k in range(1,len(x)):y[k]=y[k-1]+a*(x[k]-y[k-1])
        return y
    fo=f(o);fl=f(l);act=(t>5e-7)&(t<D*T)
    print('   damper W %.2f'%np.mean(P[m:]));return max(abs(o)),max(fo),max(abs(fo-fl)[act])


for name, a in {"400 nF, no damping (before the review)": (400e-9, 0, 1), "20 nF + 200 nF through 2.35 ohm (used)": (20e-9, 200e-9, 2.35)}.items():
    for L in (40e-9, 80e-9): print(name, "%.0f nH: sensed peak %.1f A, after the 68 ns filter %.1f A, largest error after 0.5 us %.1f A" % ((L * 1e9,) + run(L, *a)))
