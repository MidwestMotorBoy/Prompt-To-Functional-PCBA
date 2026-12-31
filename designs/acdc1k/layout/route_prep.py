"""route_prep.py cu.e.json: adds the router's keep-outs to its board dump: nothing under the transformer board (no ground plane there), and no foreign via in or
within 1.2 mm of the switching copper, whose spacing would push the pour back and cut it."""
import json, sys
f = sys.argv[1]; E=json.load(open(f)); q=[(266,128),(341.5,128),(341.5,235.5),(266,235.5)]
E['keepouts'].append(dict(name='under T302: no ground plane',layers=['F.Cu','In2.Cu','B.Cu'],poly=[dict(ring=[list(p) for p in q],holes=[])],no_footprints=False,no_tracks=True,no_vias=True,no_pours=False)); 
from shapely.geometry import Polygon
H=('LEG_A','LEG_C','PFC_SW','SEC_1','SEC_2','RECT_P','BUS')
for z in E['zones']:
    if z['net'] in H and z['layer'] in('B.Cu','F.Cu'):
        for r in z['outline']:
            g=Polygon(r['ring'] if isinstance(r,dict) else r).buffer(1.2,join_style=2)
            E['keepouts'].append(dict(name='no vias '+z['net'],layers=['F.Cu','In1.Cu','In2.Cu','B.Cu'],poly=[dict(ring=[list(p) for p in g.exterior.coords][:-1],holes=[])],no_footprints=False,no_tracks=False,no_vias=True,no_pours=False))
json.dump(E,open(f,'w'))