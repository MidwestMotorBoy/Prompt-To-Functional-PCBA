"""How many HERE values can a neighbour's ADC tell apart? DETECT node solved with lock-out and diode, divider into ESP 10-bit ADC"""
import math,random
def det(R,vb,k,rl,vd):  # k: 6 resistor factors; branch solve by bisection
    Rg,Rp,Rd,Ra,Rb=33e3*k[0],100e3*k[1],10e3*k[2],3.9e3*k[3],62e3*k[4]
    def f(v):
        # node n: from bus via Rp, and via Rg + diode
        n=(vb/Rp+(vb-vd)/Rg+v/Rd)/(1/Rp+1/Rg+1/Rd); i1=(n-v)/Rd; i2=(vb-v)/(Ra+Rb)
        return i1+i2-v/R-v/rl
    lo,hi=0,vb
    for _ in range(40):
        m=(lo+hi)/2
        if f(m)>0: lo=m
        else: hi=m
    return lo
for R in(12e3,15e3,27e3,47e3,68e3,100e3,150e3): print(int(R), 'DETECT %.2f V of 20'%det(R,20,[1]*5,1e7,.6), 'lock Vbe %.2f'%((20-det(R,20,[1]*5,1e7,.6))*3.9/65.9))
def sample(R,adcerr,ratio,tol,rc):
    vb=random.uniform(19,21); k=[1+random.uniform(-tol,tol) for _ in range(5)]
    rl=2.0e6
    v=det(R*(1+random.uniform(-tol,tol))+rc*random.random(),vb*(1+random.uniform(-.002,.002)),k,rl,random.uniform(.45,.7))
    x=v/(vb if ratio else 20)*(1+random.uniform(-tol,tol)*1.4)   # divider
    return x+random.gauss(0,adcerr)
import statistics
def count(adcerr,ratio,tol,cal=1,rc=500,lo=12e3,hi=150e3):
    random.seed(1); R=lo;n=0;last=None;vals=[]
    while R<=hi:
        s=[sample(R,adcerr*.9,ratio,tol,rc) for _ in range(200)]; a,b=min(s),max(s)
        if last is None or a>last: n+=1; last=b+.001; vals.append(R)
        R*=1.01
    return n,[round(v/1e3) for v in vals]
# adc error as fraction of full scale (1023): noise/gain/offset. 20 V = 0.9 V at ADC
for name,a in(('3 LSB rms noise',3/1023),('8 LSB rms',8/1023)):
  for ratio in(0,1):
    for tol in(.01,.001): print(name,'bus measured' if ratio else 'bus not measured','%.1f%%'%(tol*100),count(a,ratio,tol))
print('hysteresis fingertip n/a')
