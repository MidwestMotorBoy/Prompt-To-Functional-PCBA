"""rectifier_options.py: losses of the isolated stage with the split rectifier and range switch (B, used) and with one plain bridge of 1200 V diodes (A)."""
import sizing as s
for vo,io in ((50,10),(100,10),(150,6.667),(200,5),(400,2.5)):
    s.VSPLIT=180.; B=s.dcdc(vo,io)
    s.VSPLIT=0.; A=s.dcdc(vo,io); A2=dict(A["loss"]); A2["rect"]=2*io*(0.95+0.055*io)   # one bridge of 10 A 1200 V diodes hot, ASSUMED like the 650 V ones but higher
    print(vo,io,"\n B",B["loss"],B["total"],"\n A",{k:round(v,1) for k,v in A2.items()},round(sum(A2.values()),1))
