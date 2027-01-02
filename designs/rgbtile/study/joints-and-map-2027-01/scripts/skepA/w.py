import sqlite3,os,json,re
c=sqlite3.connect('file:'+os.path.expanduser('~/.cache/pcb-sourcing/parts.db')+'?mode=ro',uri=True)
def f(s):
    m=re.search(r'[\d.]+',s or ''); return float(m[0]) if m else None
out=[];ra=[]
for l,m,mk,pkg,d,a,s,p in c.execute("select lcsc,mpn,maker,pkg,desc,attrs,stock,price from parts where cat=103 or subcat=103 or desc like '%pogo%'"):
    try: A=dict(json.loads(a))
    except: A={}
    o,h=f(A.get('Overall Length/Height')),f(A.get('Operational Height'))
    st=o-h if o and h else None
    line=f"{l}|{m}|{mk}|{pkg}|L{o} W{h} st{st and round(st,2)}|{A.get('Number of Pins')}|{A.get('Current Rating')}|{A.get('Voltage Rating')}|s{s}|${p}"
    if st and st>=1.5 and s>0: out.append((st,line))
    if re.search(r'bend|right|horiz|side|90|lying|flat|laying',(d or '')+(a or '')+(pkg or '')+m,re.I) and s>0: ra.append(line)
for s,l in sorted(out,reverse=True): print(l)
print('---RA',len(ra)); print('\n'.join(ra[:90]))
