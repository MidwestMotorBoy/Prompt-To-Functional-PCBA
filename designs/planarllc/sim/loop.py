"""loop.py: loop gain of the LLC by injecting a sine into the feedback in the switching simulation. python3 loop.py [name=value ...]"""
import subprocess, sys, os, tempfile
import numpy as np
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); EXE = os.path.join(tempfile.gettempdir(), "llc_sim")
subprocess.run(["gcc", "-O2", "-o", EXE, os.path.join(H, "llc.c"), "-lm"], check=True)
def sim(**k):
    w = subprocess.run([EXE] + ["%s=%s" % x for x in k.items()], capture_output=True, text=True).stdout.split(); r = {}
    for i, x in enumerate(w):
        if x == "bode": r["bode"] = [float(v) for v in w[i + 1:i + 5]]; break
        if i % 2 == 0: r[x] = float(w[i + 1])
    return r
def gain(f, **k):
    per = max(4, int(2e-3 * f)); tm = per / f; r = sim(loop=1, finj=f, inj=k.pop("inj", 0.03), t=6e-3 + tm, tm=tm, **k); s0, c0, s1, c1 = r["bode"]
    return -(s0 + 1j * c0) / (s1 + 1j * c1)            # what comes back over what goes in
def margins(**k):
    fs = np.geomspace(300, 60e3, 28)
    with ThreadPoolExecutor(4) as p: g = np.array(list(p.map(lambda f: gain(f, **k), fs)))
    m = 20 * np.log10(abs(g)); ph = np.unwrap(np.angle(g)); ph = np.degrees(ph); ph -= 360 * np.round((ph[0] + 90) / 360); o = {}
    i = np.where((m[:-1] > 0) & (m[1:] <= 0))[0]
    if len(i): j = i[0]; t = m[j] / (m[j] - m[j + 1]); o["fc_kHz"] = fs[j] * (fs[j + 1] / fs[j]) ** t / 1e3; o["pm_deg"] = 180 + ph[j] + t * (ph[j + 1] - ph[j])
    i = np.where((ph[:-1] > -180) & (ph[1:] <= -180))[0]
    if len(i): o["gm_dB"] = -m[i[0]]
    return o, fs, m, ph
if __name__ == "__main__":
    k = dict(a.split("=") for a in sys.argv[1:]); full = k.pop("table", None)
    o, fs, m, ph = margins(**k); print({a: round(float(b), 1) for a, b in o.items()})
    if full: [print("%8.0f Hz %7.1f dB %7.0f deg" % x) for x in zip(fs, m, ph)]
