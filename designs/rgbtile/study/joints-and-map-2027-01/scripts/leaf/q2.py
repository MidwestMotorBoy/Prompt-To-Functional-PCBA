import sqlite3,os,collections
c=sqlite3.connect("file:"+os.path.expanduser("~/.cache/pcb-sourcing/parts.db")+"?mode=ro",uri=True)
import json
rows=c.execute("select lcsc,mpn,maker,pkg,attrs,stock,price from parts where stock>60 and subcat like '%Shrapnel%' order by stock desc").fetchall()
print(len(rows), collections.Counter(r[2] for r in rows).most_common(40))
for r in rows:
    a={k:v for k,v in json.loads(r[4] or '[]')} 
    print(r[0],r[1],r[2][:14],r[3][:30],a.get('Pitch'),a.get('Current Rating'),a.get('Connector Type') or a.get('Gender'),a.get('Number of Pins') or a.get('Number of Positions'),r[5],r[6],sep='|')
