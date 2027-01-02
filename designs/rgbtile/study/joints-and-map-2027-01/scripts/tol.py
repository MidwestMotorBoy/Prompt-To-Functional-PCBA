"""Tolerance stack of one joint between two park tiles. +/- limits in mm, taken as 3 sigma of a normal spread for the RSS line. All limits are assumptions unless marked R (read)."""
import math, random
tile = {  # per tile, so each counts twice in a joint
 "along the side (x)":  {"print: screw posts to the locating bumps":.20,"board: screw hole play (3.2 mm hole, M3)":.10,"board: hole to pad":.10,"part on its pad, by hand":.15},
 "height (z)":          {"print: screw post height":.15,"board thickness 1.6 +/- 10 % (R)":.16,"board bow at mid side, screwed at corners":.20,"tile rocks on table or base is warped":.25,"solder under the part":.05},
 "depth, face to contact (y)": {"print: tile face to screw posts":.20,"board: screw hole play":.10,"board: hole to pad":.10,"part on its pad, by hand":.15,"part length":.10}}
pair = {"along the side (x)":("play in the locating bumps",.50),"height (z)":None,"depth, face to contact (y)":("gap between faces 0 to 0.4, so 0.2 +/-",.20)}
for a,d in tile.items():
    L=[v for v in d.values() for _ in (0,1)]+([pair[a][1]] if pair[a] else [])
    print(f"{a:28s} worst case +/-{sum(L):.2f}  RSS(3 sigma) +/-{math.sqrt(sum(v*v for v in L)):.2f}", "| +centred gap 0.2" if a[0]=='d' else "")
# A grid: tiles in two neighbouring rows, each row pushed tight from a common start; random size error of a tile +/-0.2 (3 sigma). Offset between rows at column k
random.seed(1); N=20000
for e in (.2,.3):
    for k in (2,5,7,10):
        r=sorted(abs(sum(random.gauss(0,e/3) for _ in range(k))-sum(random.gauss(0,e/3) for _ in range(k))) for _ in range(N))
        print(f"tile size +/-{e}: sideways offset between rows after {k:2d} tiles: 95 % within {r[int(.95*N)]:.2f}, 99.7 % within {r[int(.997*N)]:.2f} mm")
print("tilt: 0.4 mm gap difference over 101.6 mm = %.2f deg; 0.3 mm height over 101.6 = %.2f deg"%(math.degrees(.4/101.6),math.degrees(.3/101.6)))
