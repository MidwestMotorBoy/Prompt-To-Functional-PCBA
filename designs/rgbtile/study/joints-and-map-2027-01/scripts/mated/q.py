import sqlite3,sys,os
c=sqlite3.connect(os.path.expanduser('~/.cache/pcb-sourcing/parts.db'))
for w in sys.argv[1:]:
  print('##',w)
  for r in c.execute("select lcsc,mpn,maker,pkg,type,substr(desc,1,110),stock,price from parts where "+w+" order by stock desc limit 25"): print(r)
