import sqlite3,sys,os
c=sqlite3.connect('file:'+os.path.expanduser('~/.cache/pcb-sourcing/parts.db')+'?mode=ro',uri=True)
def q(t,w,n=14,o='stock desc'):
    print('##',t)
    for r in c.execute(f"select lcsc,mpn,maker,pkg,type,stock,price,substr(desc,1,130) from parts where {w} order by {o} limit {n}"): print(*r,sep=' | ')
q('dcjack',"(mpn like 'DC-0%' or desc like '%DC Power Jack%' or desc like '%DC power connector%' or desc like '%Power Receptacle%') and stock>300",45)
q('XH hdr',"mpn in('B2B-XH-A(LF)(SN)','B3B-XH-A(LF)(SN)','B4B-XH-A(LF)(SN)','S3B-XH-A(LF)(SN)','S4B-XH-A(LF)(SN)','S2B-XH-A(LF)(SN)','S2B-XH-A-1(LF)(SN)','S4B-XH-A-1(LF)(SN)','S4B-PH-K-S(LF)(SN)','S4B-PH-SM4-TB(LF)(SN)','XHP-4','XHP-2','SXH-001T-P0.6','S3B-XH-SM4-TB(LF)(SN)','S4B-XH-SM4-TB(LF)(SN)')")
q('wago',"maker like '%wago%' and (mpn like '206%' or mpn like '2059%')",30)
q('wagomp',"mpn like '2059-%' or mpn like '2060-%' or mpn like '2070-%'",30)
q('xt30',"mpn like 'XT30%'",20)
q('powerpole',"maker like '%anderson%'",20)
q('microfit RA',"mpn like '43045-04%' or mpn like '430450%' ",10)
q('avx9159',"mpn like '%9159%' or mpn like '%9176%'",20)
