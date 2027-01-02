R='#c8452f';G='#3d4650';B='#2a6fc9';GO='#d8a520';BD='#e4ebe4';INK='#22272b';MU='#5b6770'
o=[]
def rect(x,y,w,h,f,s='none',r=0,sw=2): o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{f}" stroke="{s}" stroke-width="{sw}"/>')
def t(x,y,s,a='middle',c=INK,f=24,w=400): o.append(f'<text x="{x}" y="{y}" text-anchor="{a}" fill="{c}" font-size="{f}" font-weight="{w}">{s}</text>')
def l(x0,y0,x1,y1,c=MU,w=2): o.append(f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y1}" stroke="{c}" stroke-width="{w}"/>')
t(40,56,'1. One side of a park, seen from outside','start',f=32,w=700)
t(40,92,'All four sides are the same. Drawn to scale.','start',MU)
K=23; cx=500; X=lambda m:cx+m*K; Z=lambda z:200+(20-z)*K*.9
# wall 20mm tall part, width +-21
rect(X(-21),Z(20),42*K,(20-8)*K*.9,'#ddd7cb','#a79f8f',6)
rect(X(-19.25),Z(18.2),16.5*K,7*K*.9,'#6d6a63','none',4); rect(X(3.4),Z(16.9),15.2*K,3*K*.9,'#6d6a63','none',4)
rect(X(-18.5),Z(17.8),15*K,6.4*K*.9,'#2f6f4f')
for m in(-6,-11,-16): rect(X(m-1.6),Z(16.8),3.2*K,4.4*K*.9,GO)
for m in(6,11,16): o.append(f'<circle cx="{X(m)}" cy="{Z(15.4)}" r="{.76*K:.0f}" fill="{GO}" stroke="#8a6d10" stroke-width="3"/>')
yb=Z(8)
for m,n,c in((-16,'20 V',R),(-11,'DETECT',B),(-6,'ground',G),(6,'ground',G),(11,'HERE',B),(16,'20 V',R)): t(X(m),yb+34,n,c=c,f=23,w=700)
t(X(-11),182,'gold card: three flat pads',f=24,w=600); t(X(11),182,'three spring pins',f=24,w=600)
# 2 top view
y0=590
t(40,y0,'2. Two parks pushed together, seen from above','start',f=32,w=700)
t(40,y0+36,'Each park’s pins press on the other park’s card.','start',MU)
ya=y0+70; H=300; s=ya+H/2
rect(60,ya,880,118,BD,'#6c7a6c',8); rect(60,ya+H-118,880,118,BD,'#6c7a6c',8)
t(500,ya+46,'Park A',f=26,w=700); t(500,ya+H-28,'Park B',f=26,w=700)
# park A bottom edge faces down; viewed from above, A's outward dir is down: outside viewer's right = A's... viewer below looking up(-y): right = +x
def pin(x,y,d,c):  # d=+1 down
    rect(x-15,y if d>0 else y-58,30,58,c,'none',4); rect(x-9,y+58 if d>0 else y-58-24,18,24,GO)
K2=22; P=lambda m:500+m*K2
cA=ya+118; cB=ya+H-118
rect(P(-18.5),cA,15*K2,20,'#2f6f4f'); rect(P(3.5),cB-20,15*K2,20,'#2f6f4f')
for m in(-6,-11,-16):
    rect(P(m-1.6),cA+20,3.2*K2,5,GO); rect(P(-m-1.6),cB-25,3.2*K2,5,GO)
gap=cB-cA
for m,c in((6,G),(11,B),(16,R)):
    yy=cB-25; rect(P(m)-15,cA-38,30,yy-cA+38-16,c,'none',4); rect(P(m)-8,yy-16,16,16,GO,'#8a6d10',0,1)
    yy=cA+25; rect(P(-m)-15,yy+16,30,cB+38-yy-16,c,'none',4); rect(P(-m)-8,yy,16,16,GO,'#8a6d10',0,1)
for m,n,c in((6,'ground',G),(11,'HERE',B),(16,'20 V',R)):
    t(P(m),cA-50,n,c=c,f=21,w=700); t(P(-m),cB+62,n,c=c,f=21,w=700)
for m,n,c in((6,'ground',G),(11,'DETECT',B),(16,'20 V',R)):
    t(P(m),cB+30,n,c=c,f=21); t(P(-m),cA-12,n,c=c,f=21)
yl=ya+H+50
t(40,yl,'Turning a park around changes nothing: pins always meet a card, and each','start',f=23); t(40,yl+30,'name lands on its partner. HERE meets DETECT, 20 V meets 20 V.','start',f=23)
svg=f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="1070" font-family="Inter,Helvetica,Arial,sans-serif"><rect width="1000" height="1070" fill="#fbfaf7"/>'+''.join(o)+'</svg>'
open('/tmp/viz3/t.svg','w').write(svg)
