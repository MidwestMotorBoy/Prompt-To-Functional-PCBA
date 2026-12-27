"""kct_view.py <view.html> [--json] : decode the per-layer temperature maps that `kct check --view` embeds in view.html.

kct's report.json carries temperatures only per configured net, not for a board driven only by component heat
(heat_sources), so the maps in view.html are the only way to read a part's rise. Encoding (kct 0.1.0,
report/html_view.py): uint16 little-endian, value = offset + code / 10 (0.1 K), 65535 = no copper/board.
load(path) -> dict(layers={name: dict(x0, y0, cell, T=(ny, nx) array in degC, NaN = none)}, nets=[...]).
peak(maps, pads=None): max temperature, optionally only in cells whose centre is inside one of the pad rings
(list of [[x, y], ...] polygons in board mm)."""
import sys, json, base64, re
import numpy as np

def load(path):
    s = open(path, encoding="utf-8").read()
    m = re.search(r'<script id="data" type="application/json">(.*?)</script>', s, re.S)
    d = json.loads(m.group(1))
    out = {}
    for mp in d["maps"]:
        c = np.frombuffer(base64.b64decode(mp["data"]), dtype="<u2").reshape(mp["ny"], mp["nx"]).astype(float)
        T = np.where(c == 65535, np.nan, mp["offset"] + c / 10.0)
        out[mp["name"]] = dict(x0=mp["x0"], y0=mp["y0"], cell=mp["cell_mm"], T=T)
    return dict(layers=out, nets=d.get("nets", []))

def _inside(px, py, ring):
    ring = np.asarray(ring); x, y = ring[:, 0], ring[:, 1]; ins = np.zeros(px.shape, bool); j = len(ring) - 1
    for i in range(len(ring)):
        c = ((y[i] > py) != (y[j] > py)) & (px < (x[j] - x[i]) * (py - y[i]) / (y[j] - y[i] + 1e-30) + x[i]); ins ^= c; j = i
    return ins

def peak(maps, layer=None, pads=None):
    best = -np.inf
    for name, m in maps["layers"].items():
        if layer and name != layer: continue
        T = m["T"]
        if pads is not None:
            if not pads: continue
            ny, nx = T.shape; xs = m["x0"] + (np.arange(nx) + 0.5) * m["cell"]; ys = m["y0"] + (np.arange(ny) + 0.5) * m["cell"]
            PX, PY = np.meshgrid(xs, ys); sel = np.zeros(T.shape, bool)
            for r in pads: sel |= _inside(PX, PY, r)
            T = np.where(sel, T, np.nan)
        if np.isfinite(T).any(): best = max(best, float(np.nanmax(T)))
    return best

if __name__ == "__main__":
    M = load(sys.argv[1])
    print(json.dumps({k: dict(max_c=float(np.nanmax(v["T"])), shape=v["T"].shape, cell=v["cell"]) for k, v in M["layers"].items()}))
