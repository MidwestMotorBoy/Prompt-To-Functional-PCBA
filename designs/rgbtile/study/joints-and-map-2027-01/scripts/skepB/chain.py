"""bus steps: charger 20 V (.1 ohm + cable .15 ohm, 1 uH, 100 uF + 10 uF), 19 parks in a row, .1 ohm a joint, 5 uF behind 6 ohm F1 each + 1 uF; current steps of 50 us edge at the 20 V side"""
import subprocess
def go(step,n=19,edge=50e-6,who='all'):
    s=f"x\nV1 a 0 20\nR1 a b .1\nC1 b 0 100u\nR2 b c .15\nL1 c b0 1u\nC2 b0 0 6u\n"
    for k in range(1,n+1):
        s+=f"Rj{k} b{k-1} b{k} .1\nCa{k} b{k} 0 .3u\nRf{k} b{k} v{k} 3\nCv{k} v{k} 0 5u\nI{k} v{k} 0 PULSE(.03 {.03+(step if who=='all' or k==n else 0)} 5m {edge} {edge} 2m 4m)\n"
    s+=f".tran 2u 9m\n.control\nrun\nlet d=v(b{n})\nmeas tran hi find d at=4.99m\nmeas tran v50 find d at=5.05m\nmeas tran v100 find d at=5.1m\nmeas tran lo min d from=5m to=6.9m\n.endc\n.end\n"
    open('/tmp/con/skepB/_c.cir','w').write(s); o=subprocess.run(['ngspice','-b','/tmp/con/skepB/_c.cir'],capture_output=True,text=True).stdout
    print(step,who,edge,[l.split()[:3] for l in o.splitlines() if l.split()[:1] in(['hi'],['v50'],['v100'],['lo'])])
for st,w in((.025,'all'),(.045,'all'),(.1,'last'),(.1,'all')):
    for e in(10e-6,50e-6): go(st,edge=e,who=w)
