# Loss for each maximum output current with one plain secondary bridge (1200 V diodes, 0.95 V + 55 mohm hot, ASSUMED). Run in sim/.
import sizing as s
s.VSPLIT=0.
def one(vo,io,rds,vf0,rd,rlo):
    s.RDS=rds; s.RLO=rlo; r=s.dcdc(vo,io); l=dict(r["loss"]); l["rect"]=2*io*(vf0+rd*io); return sum(l.values()),r
for im in (2.5,4,5,6.67,8,10):
    vk=1000/im; out=[]
    for vo in sorted({24.,50.,100.,vk,200.,300.,400.}):
        io=min(im,1000/vo); t,r=one(vo,io,.06,.95,.055,.044); q=s.pfc(vo*io+t+6,120); tl=t+6+q["total"]; out.append("%g V %.1f A: %.0f W iso %.0f, %.1f %%"%(vo,io,tl,t,100*vo*io/(vo*io+tl)))
    print(im,"knee %.0f V |"%vk," | ".join(out))
