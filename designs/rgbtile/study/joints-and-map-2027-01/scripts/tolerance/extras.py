"""extras.py: uniform shrink, machine-placed parts, and the combined cheap fix on a 19-tile set. Uses mc.py."""
from mc import *
poor = dict(face=.35, bump=.35, post=.35, zpost=.25, rock=.5)
for n, kw in {"all tiles 0.3 % small (PLA)": dict(shrink=.3), "all tiles 0.6 % small (PETG)": dict(shrink=.6)}.items():
    r, L, _ = run(M=1, R=100000, single=True, **kw); print(n, spread(r)); show(r, L, 2.0, 1.4)
mach = dict(pin_t=.1, blk_t=.1, pin_n=.1, blk_n=.1, pin_len=.1, pin_yaw=0, pin_pitch=0, blk_yaw=0)
for n, kw in {"machine placed, good": mach, "machine placed, poor": {**poor, **mach}}.items(): print(n, spread(run(M=1, R=100000, single=True, **kw)[0]))
tall = dict(blkh=3., pinz=1.5); fix = dict(bias=.85)
fixes = {"block 3 tall 3 wide, axis 1.5": tall, "the same + bias .85": {**tall, **fix}, "the same + jig": {**tall, **fix, **dict(pin_t=.05, pin_n=.05, blk_t=.05, blk_n=.07, pin_yaw=.7, pin_pitch=.7, blk_yaw=.5)},
  "no new parts: tab clamped + jig + bias .95": dict(bow=.15, bias=.95, pin_t=.05, pin_n=.05, blk_t=.05, blk_n=.07, pin_yaw=.7, pin_pitch=.7, blk_yaw=.5)}
for m, k0 in (("good", {}), ("poor", poor)):
    for n, kw in fixes.items(): r, L, _ = run(M=60, R=60, **{**k0, **kw}); print("19-set", m, n, spread(r)); show(r, L, 2.0, 1.4)
