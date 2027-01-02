import sqlite3,os,json,re
c=sqlite3.connect('file:'+os.path.expanduser('~/.cache/pcb-sourcing/parts.db')+'?mode=ro',uri=True)
o=[]
for l,m,mk,p,d,a,s,pr in c.execute("select lcsc,mpn,maker,pkg,desc,attrs,stock,price from parts where cat=2008 and stock>100"):
    A=dict(json.loads(a)) if a else {}
    sp=A.get('Specifications','')
    n=[float(x) for x in re.findall(r'\d+\.?\d*',sp)][:3]
    if len(n)==3 and sorted(n)[0]>=2.3: o.append((pr,l,m,mk,sp,A.get('SurfaceTreatment'),s))
    elif 'L' in sp.upper()[:1] or len(n)!=3: 
        if pr<.12: print('?',l,m,mk,sp[:60],d[:60],s,pr)
for x in sorted(o): print(*x)
