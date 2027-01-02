# cross section through a pin meeting a card; mm, x to the right, z up from the table. left tile face at x=0
K=34; X=lambda x:360+x*K; Z=lambda z:90+(20.4-z)*K; o=[]
def r(x0,z0,x1,z1,c,s='none'): o.append(f'<rect x="{X(x0):.1f}" y="{Z(z1):.1f}" width="{(x1-x0)*K:.1f}" height="{(z1-z0)*K:.1f}" fill="{c}" stroke="{s}" stroke-width="1.5"/>')
def t(x,z,s,a='start',c='#22272b',w=400,f=17): o.append(f'<text x="{X(x):.1f}" y="{Z(z):.1f}" text-anchor="{a}" fill="{c}" font-weight="{w}" font-size="{f}">{s}</text>')
def l(x0,z0,x1,z1,c='#5b6770',d=''): o.append(f'<line x1="{X(x0):.1f}" y1="{Z(z0):.1f}" x2="{X(x1):.1f}" y2="{Z(z1):.1f}" stroke="{c}" stroke-width="1.6" {d}/>')
PL='#d9d3c7'
# printed walls: left tile wall -8..0 (shown from -2), openings 11.2..18.2
for a,b in ((-2.2,0),(0.06,2.26)): r(a,9.2,b,11.2,PL,'#a79f8f'); r(a,18.2,b,20,PL,'#a79f8f')
# left board with card: board edge at -1.8, card -1.8..-0.2
r(-9.5,13,-1.8,14.6,'#e9eee9','#6c7a6c'); r(-1.8,11.4,-.2,17.8,'#2f6f4f'); r(-.28,12.4,-.2,16.8,'#d8a520'); r(-1.8,12.4,-1.72,16.8,'#d8a520')
o.append(f'<path d="M{X(-1.8)},{Z(14.6)} L{X(-1.8)},{Z(16.2)} L{X(-3.6)},{Z(14.6)} Z" fill="#9aa3aa"/><path d="M{X(-1.8)},{Z(13)} L{X(-1.8)},{Z(12.4)} L{X(-3.2)},{Z(13)} Z" fill="#9aa3aa"/>')
# right board and pin: tile face 0.06.., board edge at +1.86, pin axis 15.4, barrel end .71.., tip at -0.2
r(1.86,13,9.5,14.6,'#e9eee9','#6c7a6c'); r(.71,14.65,4.7,16.15,'#c9a227','#8a6d10'); r(-.2,14.95,.71,15.85,'#e0bc45','#8a6d10'); r(4.7,14.4,5.2,16.4,'#c9a227','#8a6d10')
t(-9.4,13.65,'Park A, board',c='#3e4a3e'); t(9.4,13.65,'Park B, board','end',c='#3e4a3e')
t(-2.6,18.9,'gold card, 15 x 6.4 mm, soldered upright','end',w=600); l(-2.5,18.7,-1.2,17.4); t(2.7,17.5,'spring pin, as before',w=600); l(3.1,17.3,2.6,16.2)
t(-3.8,16.9,'solder','end',c='#5b6770'); l(-3.7,16.7,-2.6,15.3); t(-.9,8.45,'printed walls: one opening, 11.2 to 18.2 mm above the table','middle',c='#5b6770')
l(-5.6,12.4,-5.6,12.4)
t(2.7,11.9,'bare gold is 4.4 mm tall, the old brass block was 2 mm:',c='#22272b'); t(2.7,11.3,'a pin may sit 0.95 mm too high or too low',c='#22272b')
svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="560" viewBox="-240 0 1200 560" font-family="Inter,Helvetica,Arial,sans-serif"><rect x="-240" width="1200" height="560" fill="#fbfaf7"/><text x="-215" y="40" font-size="25" font-weight="700" fill="#22272b">How two parks touch now</text><text x="-215" y="66" font-size="17" fill="#5b6770">Cut from the side, parks pushed together, to scale</text>'+''.join(o)+'</svg>'
open('/tmp/viz3/j.svg','w').write(svg)
open('/tmp/viz3/s.js','w').write("const{chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1120,height:523},deviceScaleFactor:2});await p.goto('file:///tmp/viz3/j.svg');await p.screenshot({path:'/tmp/viz3/j.png'});await b.close()})()")
