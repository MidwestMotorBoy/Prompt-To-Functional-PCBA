"""Pictures of a fit-check scene (from fitcheck.py --save-scene): top view, sections through the connectors, 3D view.

  /home/user/venv-mech/bin/python tools/mech/render.py scene.npz OUT_DIR TAG

All axes are KiCad board coordinates (mm, y down) and z above the board top surface.  Parts failing a check are red.
Writes OUT_DIR/TAG_top.png, TAG_section_y<Y>.png (one per wall cut-out row and one per lid opening row), TAG_3d.png.
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import trimesh  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402
from shapely.geometry import LineString, Polygon  # noqa: E402
from shapely.ops import polygonize  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

COL = {"base": "#8a9bb0", "lid": "#c9b37e", "screw": "#555555", "PCB": "#2e7d4f", "part": "#3b5ba5", "bad": "#d62728",
       "env": "#ff7f0e"}


def load(path):
    d = np.load(path, allow_pickle=False)
    meta = json.loads(str(d["_meta"]))
    R2, t2, zt = np.array(meta["R2"]), np.array(meta["t2"]), meta["z_top"]
    meshes = {}
    for k in d.files:
        if k.endswith("|v"):
            name = k[:-2]
            V = d[k].astype(float)
            q = (V[:, :2] - t2) @ R2            # enclosure -> board STEP frame (R2^T applied to rows)
            K = np.column_stack([q[:, 0], -q[:, 1], V[:, 2] - zt])   # kicad x, kicad y (down), z above board top
            meshes[name] = (K, d[name + "|f"])
    return meshes, meta


def bad_parts(res):
    bad = set()
    c = res["checks"]
    for r in c["clearance"]["failing"]:
        bad.add(r["part"])
    for r in c["interference"]["interferences"]:
        bad.add(r["part"])
    for r in c["lid_height"]["failing"]:
        bad.add(r["part"])
    for r in c["connector_faces"]["connectors"]:
        if r["status"] != "PASS":
            bad.add(r["ref"])
    for h in c["keepouts"]["holes"]:
        for v in h["violations"]:
            if v["item"].startswith("courtyard"):
                bad.add(v["item"].split()[1])
    return bad


def colour(name, bad):
    if name.startswith("part:"):
        return COL["bad"] if name[5:] in bad else COL["part"]
    if name.startswith("enc:screw"):
        return COL["screw"]
    if name.startswith("enc:"):
        return COL.get(name[4:], "#999999")
    return COL["PCB"]


def outline_xy(V, F):
    tris = [Polygon(V[f, :2]) for f in F]
    tris = [t for t in tris if t.area > 1e-6]
    return unary_union(tris) if tris else None


def draw_poly(ax, g, **kw):
    if g is None or g.is_empty:
        return
    geoms = getattr(g, "geoms", [g])
    for p in geoms:
        if p.geom_type != "Polygon":
            continue
        x, y = p.exterior.xy
        ax.fill(x, y, **kw)
        for i in p.interiors:
            xi, yi = i.xy
            ax.fill(xi, yi, color="white", lw=0)


def top_view(meshes, meta, bad, out, tag):
    fig, ax = plt.subplots(figsize=(11, 7.5))
    spec, res = meta["spec"], meta["result"]
    V, F = meshes["enc:base"]
    draw_poly(ax, outline_xy(V, F), color=COL["base"], alpha=0.45, lw=0)
    V, F = meshes["PCB"]
    draw_poly(ax, outline_xy(V, F), color=COL["PCB"], alpha=0.35, lw=0)
    for name, (V, F) in sorted(meshes.items()):
        if name.startswith("part:") or name.startswith("enc:screw"):
            g = outline_xy(V, F)
            c = colour(name, bad)
            draw_poly(ax, g, color=c, alpha=0.85 if name.startswith("part:") else 0.6, lw=0)
            if name.startswith("part:") and g is not None and (g.area > 6 or name[5:] in bad):
                p = g.representative_point()
                ax.text(p.x, p.y, name[5:], fontsize=7, ha="center", va="center", color="white", weight="bold")
    # lid openings and wall cut-outs (dashed, from the result's expected faces)
    for c in res["checks"]["connector_faces"]["connectors"]:
        e = c.get("expected_face_kicad")
        if e:
            ax.plot(e[0], e[1], "x", color="k", ms=7)
    V, F = meshes["enc:lid"]
    top = F[np.all(np.abs(V[F][:, :, 2] - V[:, 2].max()) < 1e-3, axis=1)]
    g = outline_xy(V, top)
    if g is not None:
        for p in getattr(g, "geoms", [g]):
            for i in p.interiors:
                xi, yi = i.xy
                ax.plot(xi, yi, "--", color="#7a5c00", lw=1.2)
    ax.set_aspect("equal")
    ax.invert_yaxis()
    ax.set_xlabel("KiCad x (mm)")
    ax.set_ylabel("KiCad y (mm, down)")
    ax.set_title("%s: top view, lid removed (dashed = lid openings, x = expected mating faces, red = failing part)\n"
                 "verdict %s, geometry %s" % (tag, res["verdict"], res["geometry_verdict"]), fontsize=10)
    ax.grid(alpha=0.3)
    fn = os.path.join(out, "%s_top.png" % tag)
    fig.tight_layout()
    fig.savefig(fn, dpi=130)
    plt.close(fig)
    return fn


def section(meshes, meta, bad, out, tag, y, title, xlim=None):
    fig, ax = plt.subplots(figsize=(12, 5))
    for name, (V, F) in sorted(meshes.items()):
        if V[:, 1].min() > y or V[:, 1].max() < y:
            continue
        # OCC tessellations are per-face (not welded): slice to segments, then polygonize the segment soup
        seg = trimesh.intersections.mesh_plane(trimesh.Trimesh(V, F, process=False), [0, 1, 0], [0, y, 0])
        if len(seg) == 0:
            continue
        sn = np.round(seg[:, :, [0, 2]], 3)          # snap so neighbouring faces' segments meet
        lines = unary_union([LineString([tuple(a), tuple(b)]) for a, b in sn if np.any(a != b)])
        polys = list(polygonize(lines))
        c = colour(name, bad)
        g = unary_union(polys) if polys else None
        draw_poly(ax, g, color=c, alpha=0.75 if not name.startswith("enc:lid") else 0.6, lw=0)
        for a, b in seg:
            ax.plot([a[0], b[0]], [a[2], b[2]], color="k", lw=0.3)
    res = meta["result"]
    for e in res["checks"]["plug_envelopes"]["envelopes"]:
        for h in e["hits"]:
            (x0, y0, z0), (x1, y1, z1) = h["bbox_kicad"]
            if min(y0, y1) - 0.01 <= y <= max(y0, y1) + 0.01:
                ax.add_patch(plt.Rectangle((min(x0, x1), min(z0, z1)), abs(x1 - x0), abs(z1 - z0), fill=False,
                                           ec=COL["env"], lw=2))
                ax.annotate("%s plug envelope hits %s" % (e["cutout"], h["hits"]), (max(x0, x1), max(z0, z1)),
                            xytext=(15, -28), textcoords="offset points", color=COL["env"], fontsize=8,
                            arrowprops=dict(arrowstyle="->", color=COL["env"]))
    ax.set_aspect("equal")
    if xlim:
        ax.set_xlim(*xlim)
    ax.set_xlabel("KiCad x (mm)")
    ax.set_ylabel("z above board top (mm)")
    ax.set_title("%s: %s (section at KiCad y = %.2f)" % (tag, title, y), fontsize=10)
    ax.grid(alpha=0.3)
    fn = os.path.join(out, "%s_section_y%.1f.png" % (tag, y))
    fig.tight_layout()
    fig.savefig(fn, dpi=130)
    plt.close(fig)
    return fn


def view3d(meshes, meta, bad, out, tag):
    fig = plt.figure(figsize=(11, 8))
    ax = fig.add_subplot(111, projection="3d")
    ax.computed_zorder = False                       # draw in our order: base, board, screws, parts
    V, F = meshes["PCB"]
    bx0, by0, bx1, by1 = V[:, 0].min(), V[:, 1].min(), V[:, 0].max(), V[:, 1].max()
    order = ["enc:base", "PCB"] + sorted(n for n in meshes if n.startswith("enc:screw")) + \
        sorted((n for n in meshes if n.startswith("part:")), key=lambda n: meshes[n][0][:, 2].max())
    for z, name in enumerate(order):
        V, F = meshes[name]
        tri = V[F]
        if name == "enc:base":
            c = tri.mean(1)
            # hide the near walls (board-bottom side and left side) so the board is visible
            tri = tri[~((c[:, 1] > by1 + 0.2) | (c[:, 0] < bx0 - 0.2))]
        pc = Poly3DCollection(tri, facecolor=colour(name, bad), edgecolor="none", zorder=z,
                              alpha=0.30 if name == "enc:base" else 1.0)
        ax.add_collection3d(pc)
    allv = np.vstack([meshes[n][0] for n in order])
    lo, hi = allv.min(0), allv.max(0)
    zr = hi[2] - lo[2]
    ax.set_xlim(lo[0], hi[0])
    ax.set_ylim(hi[1], lo[1])
    ax.set_zlim(lo[2], hi[2])
    ax.set_box_aspect((hi[0] - lo[0], hi[1] - lo[1], zr))
    ax.view_init(elev=35, azim=-60)
    ax.set_xlabel("KiCad x")
    ax.set_ylabel("KiCad y")
    ax.set_zlabel("z")
    ax.set_title("%s: board in the base (lid, near walls hidden); red = failing part" % tag, fontsize=10)
    fn = os.path.join(out, "%s_3d.png" % tag)
    fig.tight_layout()
    fig.savefig(fn, dpi=120)
    plt.close(fig)
    return fn


def main():
    scene, out, tag = sys.argv[1:4]
    meshes, meta = load(scene)
    bad = bad_parts(meta["result"])
    files = [top_view(meshes, meta, bad, out, tag)]
    rows = {}
    for c in meta["result"]["checks"]["connector_faces"]["connectors"]:
        if "actual_face_kicad" in c and not c["cutout"].count("."):
            rows.setdefault(round(c["actual_face_kicad"][1], 1), []).append(c["cutout"])
    for y, names in sorted(rows.items()):
        files.append(section(meshes, meta, bad, out, tag, y, "section through " + ", ".join(names)))
    files.append(view3d(meshes, meta, bad, out, tag))
    print("\n".join(files))


if __name__ == "__main__":
    main()
