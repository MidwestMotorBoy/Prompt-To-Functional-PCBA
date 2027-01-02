K=34; o=[]; X=lambda x:470+x*K; Z=lambda z:100+(20.4-z)*K
INK='#22272b'; MU='#5b6770'
def r(x0,z0,x1,z1,c,s='none',rx=0): o.append(f'<rect x="{X(x0):.1f}" y="{Z(z1):.1f}" width="{(x1-x0)*K:.1f}" height="{(z1-z0)*K:.1f}" rx="{rx}" fill="{c}" stroke="{s}" stroke-width="1.8"/>')
def t(x,z,s,a='middle',c=INK,w=400,f=23): o.append(f'<text x="{X(x):.1f}" y="{Z(z):.1f}" text-anchor="{a}" fill="{c}" font-weight="{w}" font-size="{f}">{s}</text>')
def l(x0,z0,x1,z1): o.append(f'<line x1="{X(x0):.1f}" y1="{Z(z0):.1f}" x2="{X(x1):.1f}" y2="{Z(z1):.1f}" stroke="{MU}" stroke-width="2"/>')
# side view. spring in park B (right), post in park A (left). contact plane x=0
r(-12,13,.1,14.6,'#e4ebe4','#6c7a6c'); r(-3.575,13.2,-.775,14.6,'#c9ced2','#6f7a82'); r(1.0,13,13,14.6,'#e4ebe4','#6c7a6c')
r(-4.35,14.6,0,20.6,'#c9ced2','#6f7a82',3)
r(.95,14.6,4.45,20,'#2b2f33','#111',3)
o.append(f'<path d="M{X(1.3)},{Z(15.2)} L{X(1.3)},{Z(17.2)} Q{X(.05)},{Z(18.1)} {X(0)},{Z(18.45)} Q{X(.05)},{Z(18.8)} {X(1.3)},{Z(19.3)}" fill="none" stroke="#d8a520" stroke-width="9" stroke-linecap="round"/>')
t(-9,13.6,'Park A'); t(9,13.6,'Park B')
t(-6.7,19.2,'solder post','end',w=600); t(-6.7,18.45,'stub sits in a hole','end',MU,f=20); l(-6.5,19,-3.9,18.6)
t(6.2,19.2,'battery spring connector','start',w=600); t(6.2,18.45,'three gold springs in a housing','start',MU,f=20); l(6,19,4.2,18.6)
svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="470" font-family="Inter,Helvetica,Arial,sans-serif"><rect width="1000" height="470" fill="#fbfaf7"/><text x="36" y="46" font-size="30" font-weight="700" fill="{INK}">A phone battery connector between two parks</text><text x="36" y="76" font-size="21" fill="{MU}">Cut from the side, to scale. The factory places both parts.</text>'''+''.join(o)+f'<text x="500" y="410" text-anchor="middle" font-size="22" fill="{INK}">The spring can land anywhere on the post: up to about 1.5 mm</text><text x="500" y="440" text-anchor="middle" font-size="22" fill="{INK}">off to either side, and about 2 mm too high or 3 mm too low.</text></svg>'
open('/tmp/viz3/b.svg','w').write(svg)
