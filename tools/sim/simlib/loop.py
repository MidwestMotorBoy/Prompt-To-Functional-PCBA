"""Loop-gain figures from a Middlebrook injection sweep: crossover, phase margin, gain margin.

T(f) is the complex loop gain with the convention T = -V(return)/V(inject side): at low frequency T is large and its
phase is near 0 deg; the loop is unstable when the phase reaches -180 deg with |T| >= 1.
"""
import math


def figures(rows):
    """rows: [freq, re, im] (or wrdata's [freq, re, freq, im]). Returns dict fc_hz, pm_deg, gm_db, f180_hz, dc_db,
    n_cross (number of 0 dB crossings; more than one is reported, the gate uses the last one)."""
    pts = []
    for r in rows:
        if len(r) >= 4:
            f, re_, im = r[0], r[1], r[3]
        else:
            f, re_, im = r[0], r[1], r[2]
        pts.append((f, re_, im))
    pts.sort()
    f = [p[0] for p in pts]
    mag = [20 * math.log10(max(math.hypot(p[1], p[2]), 1e-300)) for p in pts]
    ph = [math.degrees(math.atan2(p[2], p[1])) for p in pts]
    for i in range(1, len(ph)):                       # unwrap
        while ph[i] - ph[i - 1] > 180: ph[i] -= 360
        while ph[i] - ph[i - 1] < -180: ph[i] += 360
    # the low-frequency phase of a stable regulator loop starts near 0 (integrator: -90); fold the start to (-270, 90]
    k = round(ph[0] / 360.0)
    if ph[0] - 360 * k > 90: k += 1
    ph = [x - 360 * k for x in ph]

    def interp(i, y, target):
        x0, x1 = math.log10(f[i - 1]), math.log10(f[i])
        t = (target - y[i - 1]) / (y[i] - y[i - 1])
        return 10 ** (x0 + t * (x1 - x0)), t

    cross = []
    for i in range(1, len(f)):
        if mag[i - 1] >= 0 > mag[i]:
            fc, t = interp(i, mag, 0.0)
            cross.append((fc, ph[i - 1] + t * (ph[i] - ph[i - 1])))
    out = {"dc_db": mag[0], "f_start": f[0], "f_stop": f[-1], "n_cross": len(cross)}
    if not cross:
        out.update(fc_hz=None, pm_deg=None)
    else:
        fc, phc = cross[-1]
        out.update(fc_hz=fc, pm_deg=180.0 + phc)
        out["pm_min_deg"] = min(180.0 + c[1] for c in cross)
    g = None
    for i in range(1, len(f)):
        if (ph[i - 1] > -180 >= ph[i]) and mag[i] > -200:
            f180, t = interp(i, ph, -180.0)
            g = (f180, -(mag[i - 1] + t * (mag[i] - mag[i - 1])))
            break
    out["f180_hz"], out["gm_db"] = (g if g else (None, None))
    out["min_phase_deg"] = min(ph)
    return out
