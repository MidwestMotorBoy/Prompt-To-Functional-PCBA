"""closed.py - closed-form line formulas, used as known answers for the field solver (xsec.py) and as quick checks.
All lengths in mm (only ratios matter), quasi-static, lossless.

  hammerstad_jensen(w, h, er)          microstrip, zero thickness: Z0, eeff (Hammerstad and Jensen 1980)
  kirschning_jansen(w, s, h, er)       edge-coupled microstrip, zero thickness: Zodd, Zeven, Zdiff, eeff_odd/even
                                       (Kirschning and Jansen, IEEE MTT-32, 1984, static part; written here from
                                       the published equations, as in the Qucs technical papers)
  cohn_stripline(w, b, er)             centred stripline, zero thickness, exact (conformal mapping, Cohn 1954)
  cohn_coupled_stripline(w, s, b, er)  edge-coupled centred stripline, zero thickness, exact (Cohn 1955)
  ipc2141_microstrip(w, h, t, er), ipc2141_diff(w, s, h, t, er)   the old IPC-2141 edge-coupled formula (for
                                       comparison only: it is known to be poor for tight gaps)"""
import math
from scipy.special import ellipk

ETA0 = 376.730313668


def _K_ratio(k):
    """K(k') / K(k) for modulus k (scipy's ellipk takes m = k^2)"""
    return ellipk(1 - k * k) / ellipk(k * k)


def cohn_stripline(w, b, er):
    k = 1.0 / math.cosh(math.pi * w / (2 * b))
    return dict(Z0=ETA0 / (4 * math.sqrt(er)) / _K_ratio(k), eeff=er)


def cohn_coupled_stripline(w, s, b, er):
    a = math.pi * w / (2 * b); c = math.pi * (w + s) / (2 * b)
    ke = math.tanh(a) * math.tanh(c); ko = math.tanh(a) / math.tanh(c)
    ze = ETA0 / (4 * math.sqrt(er)) * _K_ratio(ke); zo = ETA0 / (4 * math.sqrt(er)) * _K_ratio(ko)
    return dict(Zeven=ze, Zodd=zo, Zdiff=2 * zo, Zcomm=ze / 2)


def _hj_a(u):
    return 1 + math.log((u ** 4 + (u / 52) ** 2) / (u ** 4 + 0.432)) / 49 + math.log(1 + (u / 18.1) ** 3) / 18.7


def _hj_b(er):
    return 0.564 * ((er - 0.9) / (er + 3)) ** 0.053


def _hj_z01(u):
    f = 6 + (2 * math.pi - 6) * math.exp(-((30.666 / u) ** 0.7528))
    return ETA0 / (2 * math.pi) * math.log(f / u + math.sqrt(1 + 4 / (u * u)))


def hammerstad_jensen(w, h, er):
    u = w / h
    ee = (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / u) ** (-_hj_a(u) * _hj_b(er))
    return dict(Z0=_hj_z01(u) / math.sqrt(ee), eeff=ee)


def kirschning_jansen(w, s, h, er):
    u = w / h; g = s / h
    one = hammerstad_jensen(w, h, er); z0, e0 = one["Z0"], one["eeff"]
    # even mode permittivity
    v = u * (20 + g * g) / (10 + g * g) + g * math.exp(-g)
    ee = (er + 1) / 2 + (er - 1) / 2 * (1 + 10 / v) ** (-_hj_a(v) * _hj_b(er))
    # odd mode permittivity
    ao = 0.7287 * (e0 - (er + 1) / 2) * (1 - math.exp(-0.179 * u))
    bo = 0.747 * er / (0.15 + er)
    co = bo - (bo - 0.207) * math.exp(-0.414 * u)
    do = 0.593 + 0.694 * math.exp(-0.562 * u)
    eo = ((er + 1) / 2 + ao - e0) * math.exp(-co * g ** do) + e0
    # impedances
    q1 = 0.8695 * u ** 0.194
    q2 = 1 + 0.7519 * g + 0.189 * g ** 2.31
    q3 = 0.1975 + (16.6 + (8.4 / g) ** 6) ** -0.387 + math.log(g ** 10 / (1 + (g / 3.4) ** 10)) / 241
    q4 = 2 * q1 / q2 / (math.exp(-g) * u ** q3 + (2 - math.exp(-g)) * u ** -q3)
    q5 = 1.794 + 1.14 * math.log(1 + 0.638 / (g + 0.517 * g ** 2.43))
    q6 = 0.2305 + math.log(g ** 10 / (1 + (g / 5.8) ** 10)) / 281.3 + math.log(1 + 0.598 * g ** 1.154) / 5.1
    q7 = (10 + 190 * g * g) / (1 + 82.3 * g ** 3)
    q8 = math.exp(-6.5 - 0.95 * math.log(g) - (g / 0.15) ** 5)
    q9 = math.log(q7) * (q8 + 1 / 16.5)
    q10 = (q2 * q4 - q5 * math.exp(math.log(u) * q6 * u ** -q9)) / q2
    ze = z0 * math.sqrt(e0 / ee) / (1 - z0 / ETA0 * math.sqrt(e0) * q4)
    zo = z0 * math.sqrt(e0 / eo) / (1 - z0 / ETA0 * math.sqrt(e0) * q10)
    return dict(Zeven=ze, Zodd=zo, Zdiff=2 * zo, Zcomm=ze / 2, eeff_even=ee, eeff_odd=eo, Z0=z0, eeff=e0)


def ipc2141_microstrip(w, h, t, er):
    return 87 / math.sqrt(er + 1.41) * math.log(5.98 * h / (0.8 * w + t))


def ipc2141_diff(w, s, h, t, er):
    return 2 * ipc2141_microstrip(w, h, t, er) * (1 - 0.48 * math.exp(-0.96 * s / h))
