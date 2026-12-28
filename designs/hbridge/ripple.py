#!/usr/bin/env python3
"""ripple.py: ripple current of the VM bulk bank (C102, C103, C105, C106) at the motor PWM, and how it divides. No arguments.

Ratings, read 2026-12-27 on Panasonic's model page for EEHZS1H221P (industrial.panasonic.com/ww/products/pt/hybrid-aluminum/models/EEHZS1H221P):
50 V, 220 uF +-20 %, 13 mohm max at 100 kHz, 3700 mA rms at 100 kHz and 125 C, 2600 mA rms at 135 C, 4000 h, 10 x 16.5 mm.
Frequency factor: from the ZS series PDF (RDD0000C1244) read through a text extraction whose table is scrambled, so bands and numbers are
paired by order; one pairing gives 0.60 for 20 to 30 kHz, and Panasonic's ZC table (same row, C >= 150 uF) reads 0.45 0.50 0.60 0.65 for
10-15, 15-20, 20-30, 30-40 kHz. 0.60 is used, 0.50 (the band below) is printed too. CHECK the PDF by eye before ordering: UNVERIFIED pairing.
PWM mode: the sums hold for drive/brake only (one IN held high, PWM on the other). In drive/coast (one IN low, PWM on the other) the motor
current returns into VM through two body diodes during the off time: the square wave runs from +I to -I, the ripple doubles (10 A rms at
D = 0.5, over the bank's rating) and the diodes burn about 2 x 0.8 V x I x (1 - D). Requirement CTL-004 forbids it.
Worst case taken: all ripple in the bank, none in the ceramics (about 12 uF effective) or the supply leads."""
import math
F, I, N, C, TOL, ESR, RATED = 20e3, 10.0, 4, 220e-6, 0.20, 0.013, 3.7
K = lambda f: 0.60 if f < 30e3 else 0.65 if f < 40e3 else 0.75 if f < 50e3 else 0.80 if f < 100e3 else 1.0
# path from the bridge to each can, mohm and nH: (near, far) pairs on the two VM arms; the planner's solver gives about 0.4 mohm for the 13.4 mm between them
R_PATH, L_PATH = (0.0002, 0.0002, 0.0006, 0.0006), (1e-9, 1e-9, 3e-9, 3e-9)
def share(f, caps):
    y = [1 / complex(ESR + r, 2 * math.pi * f * l - 1 / (2 * math.pi * f * c)) for c, r, l in zip(caps, R_PATH, L_PATH)]
    s = sum(y); return [abs(q / s) for q in y]
def cans(D, caps, n=60):
    """-> rms per can, and per can the rms weighted by the frequency factor (compare with RATED)"""
    a, w = [0.0] * N, [0.0] * N
    for k in range(1, n):
        ik = math.sqrt(2) * I / (k * math.pi) * abs(math.sin(math.pi * k * D))
        for j, s in enumerate(share(k * F, caps)): a[j] += (ik * s) ** 2; w[j] += (ik * s / K(k * F)) ** 2
    return [math.sqrt(x) for x in a], [math.sqrt(x) for x in w]
if __name__ == "__main__":
    print(f"bank rating at 20 kHz: {N} x {RATED} x 0.60 = {N * RATED * .6:.1f} A rms (factor 0.50: {N * RATED * .5:.1f} A)")
    for name, caps in (("equal cans", [C] * N), ("worst: one can +20 %, the others -20 %", [C * (1 + TOL)] + [C * (1 - TOL)] * (N - 1))):
        for D in (0.1, 0.25, 0.5):
            a, w = cans(D, caps)
            print(f"{name:40s} D={D:4.2f}  bank {I * math.sqrt(D * (1 - D)):.2f} A rms  hottest can {max(a):.2f} A rms = {max(w) / RATED:.0%} of its rating")
    a, w = cans(0.5, [C] * N)
    print(f"NOT ALLOWED, drive/coast PWM: bank {2 * I * 0.5:.1f} A rms at D=0.50, hottest can {2 * max(w) / RATED:.0%} of its rating, diodes {2 * 0.8 * I * 0.5:.0f} W at D=0.50")
    e = 0.5 * N * C * (38.9 ** 2 - 24 ** 2)
    print(f"regeneration: the bank takes {e:.2f} J from 24 V to the 38.9 V clamp (two old 220 uF cans: {e / 2:.2f} J)")
