import io,contextlib,os
os.chdir('/home/user/prompt-to-functional-pcba'); src=open('/tmp/c6.py').read().split("fet={")[0]
with contextlib.redirect_stdout(io.StringIO()): exec(src)
H=[('C20526',3),('C23162',2),('C2128',2)]*4+[('C20526',3),('C57112',2),('C21190',2),('C22935',2)]
W=[('C23162',2),('C57112',2),('C1588',2),('C23179',2)]*4+[('C23179',2),('C25803',2),('C20526',3),('C2128',2)]
Ho=[('C4184',2),('C23234',2)]*4+[('C20526',3),('C7420335',3),('C7420335',3),('C57112',2),('C23162',2),('C25804',2)]
b=cnt(); print([(l,ty(l),pr(l,1)) for l in('C21190','C22935')])
for n in(10,19): print(n,{k:round(total(cnt(*v),n)-total(b,n),2) for k,v in dict(hybrid=((),H),listen_only=((),[('C20526',3),('C23162',2)]*4),W=((),W),H=({f'R4{k}5' for k in range(1,5)},Ho)).items()})
print(c.execute("select mpn from parts where lcsc='C21190'").fetchone())
