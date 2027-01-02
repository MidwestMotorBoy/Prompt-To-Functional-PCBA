import io,contextlib,os
os.chdir('/home/user/prompt-to-functional-pcba')
src=open('/tmp/c6.py').read().split("fet={")[0]
with contextlib.redirect_stdout(io.StringIO()): exec(src)
tapadd=[('C4184',2),('C23234',2)]*4; drop={f'R4{k}5' for k in range(1,5)}
V={'ping':(drop,tapadd+[('C20526',3),('C7420335',3),('C7420335',3),('C57112',2),('C23162',2),('C25804',2)]),
'IR top':((),[('C73929',2),('C142317',2)]*4+[('C22775',2)]*2+[('C20526',3),('C25804',2)]+[('C25803',2)]*4),
'coded R+mux':((),[('C21379',16)]+[('C25803',2)]*10+[('C14663',2)]),
'hall 1/side':((),[('C22466024',3),('C14663',2)]*4),
'AT21CS01/side':((),[('C616192',3)]*4+[('C25804',2)]*4),
'RC522+4 NT3H':((),[('C41361613',33)]+[('C710403',8)]*4+[('C14663',2)]*20)}
b=cnt()
for n in(10,19):
  print(n,'base %.1f'%total(b,n),{k:round(total(cnt(*v),n)-total(b,n),2) for k,v in V.items()})
