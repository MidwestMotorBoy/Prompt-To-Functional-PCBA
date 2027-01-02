src=open('/tmp/c6.py').read().split("fet={")[0]; exec(src)
def s(*names): return {n.replace('k',str(k)) for k in range(1,5) for n in names}
fast=s('Q4k','D4k','R4k4'); lock=s('Q5k','R4k6','R4k7'); Q=s('Qk'); allsw=Q|fast|lock|s('C4k1','C4k2','R4k1','R4k2','R4k3')
swapcap=[('C1623',2)]*4
def rep(l,k): return [(l,k)]*4
V={'now':cnt(), 'now, no-fee FET HL3407A':cnt(Q,rep('C28646269',3)),'now, AO3401A':cnt(Q,rep('C15127',3)),
'small cap, no fast-off, AONR':cnt(fast|s('C4k1'),rep('C1623',2)),
'small cap, no fast-off, HL3407A':cnt(Q|fast|s('C4k1'),rep('C28646269',3)+rep('C1623',2)),
'same, AO3401A':cnt(Q|fast|s('C4k1'),rep('C15127',3)+rep('C1623',2)),
'bare: also no lockout, HL3407A':cnt(Q|fast|lock|s('C4k1'),rep('C28646269',3)+rep('C1623',2)),
'ETA7014 chip + PNP+5R+2C':cnt(Q|fast|s('C4k1','C4k2'),rep('C7465500',6)+rep('C25803',2)+rep('C25803',2)+rep('C15849',2)),
'ETA7014 alone, FB 2R':cnt(allsw,rep('C7465500',6)+rep('C25803',2)*2),
'no detect at all':cnt(allsw|s('R4k5','Bk3'))}
print(c.execute("select lcsc,mpn,type,price,substr(desc,1,60) from parts where lcsc in('C1623','C15849')").fetchall())
for k,v in V.items(): print(f'{k:34s} parts {sum(v[0].values())} joints {v[1]}',{n:round(total(v,n),1) for n in bare})
