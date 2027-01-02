import sqlite3,os,sys
c=sqlite3.connect('file:'+os.path.expanduser('~/.cache/pcb-sourcing/parts.db')+'?mode=ro',uri=True)
for r in c.execute(sys.argv[1]): print('|'.join(str(x).replace('\n',' ')[:int(sys.argv[2]) if len(sys.argv)>2 else 230] for x in r))
