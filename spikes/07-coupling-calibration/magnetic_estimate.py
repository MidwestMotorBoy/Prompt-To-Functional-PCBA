"""How big is the magnetic coupling that coup.py leaves out?  Closed form: two long parallel filaments at heights h1, h2
over a perfect ground plane (image method), lateral distance d:  M' = mu0/(4 pi) ln((d^2 + (h1+h2)^2) / (d^2 + (h1-h2)^2))
per unit length.  The induced voltage in the victim's loop (victim track + its return in the plane) is M di/dt.
Compared with the capacitive step coup_post.py reports for the same pair (Vsw * Cc / (Cc + Cnode))."""
import math
MU0_4PI = 1e-7            # H/m
E0 = 8.854e-12            # F/m
h = 0.235e-3              # F.Cu centre above In1 (m)
L = 5e-3                  # parallel run (m)
didt = 5 / 3e-9           # hot-loop current edge: 5 A in 3 ns
dvdt_v = 20.0             # switch-node swing (V) for the capacitive step
print("aggressor and victim on F.Cu over an In1 plane, 5 mm parallel run")
print(f"{'gap d':>8s} {'M (nH)':>8s} {'M di/dt (mV)':>14s}")
for d in (0.3e-3, 0.5e-3, 1e-3, 2e-3, 4e-3):
    M = MU0_4PI * math.log((d * d + (2 * h) ** 2) / (d * d)) * L
    print(f"{d*1e3:6.1f}mm {M*1e9:8.3f} {M*didt*1e3:14.1f}")
