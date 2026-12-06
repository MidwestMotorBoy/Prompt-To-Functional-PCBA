"""Closed-form references."""
import numpy as np
from scipy.special import ellipk
E0 = 8.854e-15  # F/mm


def coplanar_strips(w, s, er):
    """two zero-thickness strips, width w, gap s, homogeneous er, infinite length: capacitance per mm between them"""
    k = s / (s + 2 * w); kp = np.sqrt(1 - k * k)
    return er * E0 * ellipk(kp * kp) / ellipk(k * k)


def palmer_plates(w, l, d, er):
    """two square-ish plates in free space, Palmer's fringing correction (good to about 1 %)"""
    f = lambda a: 1 + d / (np.pi * a) * (1 + np.log(2 * np.pi * a / d))
    return er * E0 * w * l / d * f(w) * f(l)
