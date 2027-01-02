"""joint_clip.py: printed clip over two joined side plugs, so that no pull can open a joint past about 0.2 mm (contact holds to 0.6). Needs cadquery and Amphenol's own 3D model turned to our frame (maker's file, not in git)."""
import cadquery as cq
# two real housings mated: fronts face each other, back to back 13.10; frame of the model: back face at y=0, front fingers at -8.75
a=cq.importers.importStep('/tmp/amph/plug-aligned.step')
# mate at y=-13.1/2
b=a.rotate((0,-6.55,0),(0,-6.55,1),180)
pair=a.val().fuse(b.val()) if False else None
inner=13.30; W=18.0; z0=1.5; lip=1.2; roof=1.6; ztop=3.85
c=cq.Workplane('XY').box(W,inner+2*lip,roof,centered=(True,True,False)).translate((0,-6.55,ztop))
for s in(1,-1): c=c.union(cq.Workplane('XY').box(W,lip,ztop-z0,centered=(True,True,False)).translate((0,-6.55+s*(inner+lip)/2,z0)))
# to lift it off: a thread loop through two 2 mm holes, lying in a 0.8 deep groove under the roof, so nothing stands out
for x in(3,-3): c=c.cut(cq.Workplane('XY').circle(1).extrude(9).translate((x,-6.55,0)))
c=c.cut(cq.Workplane('XY').box(6,1.6,.8,centered=(True,True,False)).translate((0,-6.55,ztop)))
def ov(x,y):
    r=x.intersect(y); return round(sum(s.Volume() for s in r.solids().vals()),3)
print('clip vs plug A',ov(c,a),' B',ov(c,b),'A-B',ov(a,b))
for e in(.1,.2,.3,.4): print('pulled apart',e, ov(c,a.translate((0,e/2,0)))+ov(c,b.translate((0,-e/2,0))))
P='/mnt/project-files/rgbset/square-tile/plug-guide/'
cq.exporters.export(c.rotate((0,0,0),(1,0,0),180),P+'joint-clip.stl'); cq.exporters.export(c,P+'joint-clip.step')
