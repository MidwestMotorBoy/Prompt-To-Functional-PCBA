import sqlite3,sys,os
c=sqlite3.connect("file:"+os.path.expanduser("~/.cache/pcb-sourcing/parts.db")+"?mode=ro",uri=True)
lim=int(sys.argv[1])
for q in sys.argv[2:]:
    t=q.split("&")
    w=" and ".join("(ifnull(mpn,'')||' '||ifnull(desc,'')||' '||ifnull(attrs,'')||' '||ifnull(subcat,'')||' '||ifnull(pkg,'')||' '||ifnull(maker,'')) like ?" for _ in t)
    n=c.execute("select count(*) from parts where stock>0 and "+w,["%"+x+"%" for x in t]).fetchone()[0]
    print("==",q,n)
    for r in c.execute("select lcsc,mpn,maker,pkg,type,substr(desc,1,120),substr(attrs,1,170),subcat,stock,substr(price,1,60) from parts where stock>0 and "+w+" order by stock desc limit ?",["%"+x+"%" for x in t]+[lim]): print(" | ".join(map(str,r)))
