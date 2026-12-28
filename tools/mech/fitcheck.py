"""Mechanical fit check: a KiCad board STEP against an enclosure STEP + its spec JSON.  Generic (no board names inside).

  /home/user/venv-mech/bin/python tools/mech/fitcheck.py --board-step B.step --board-dump B.json \
      --enclosure-step E.step --spec E.spec.json [--model-report M.json] [--accept-substitutes] \
      [--placement moves.json] [--parts REF,REF] [--out result.json] [--save-scene scene.npz]

Inputs
  board STEP     from `kicad-cli pcb export step` (components included).  KiCad 10 labels each component instance with
                 its MODEL file name, not its reference, so parts are matched to references by model name + placement
                 against the board dump.
  board dump     from tools/mech/board_dump.py (pcbnew): footprint poses, courtyards, pads, outer-layer copper, holes.
  enclosure      STEP whose top-level children are labelled solids: "base", "lid", "screw_<hole>" (any others are
                 treated as enclosure bodies too), and the spec JSON next to it (bosses, z levels, cut-outs with expected
                 mating faces and axes, plug envelopes, keep-out radii, tolerances).  See enclosure_pdtap.py.
  model report   from tools/mech/model_resolve.py: which 3D models were found, missing or substituted.
  placement      optional {ref: [x, y, rot]} in KiCad coordinates: those parts are re-posed rigidly from the board's
                 pose to the new one (the Monolith mechcheck trick) - no STEP re-export needed per placer move.
  --parts        only run the per-part checks for these references (a placer checking the parts it just moved).

Checks (each PASS / FAIL / WARN / ERROR, coordinates in KiCad board mm, z measured up from the board top surface)
  model_coverage    every footprint that should have a 3D model has one in the STEP (missing = ERROR, substituted =
                    ERROR unless --accept-substitutes, then WARN)
  holes_vs_bosses   board placed on the bosses by a best rigid fit of mounting holes to boss axes; residual per hole,
                    screw shank vs board hole
  interference      common volume of every part (and the bare board) with every enclosure body (exact OCC boolean,
                    run only where the exact distance is 0)
  clearance         exact minimum distance (OCC BRepExtrema) of every part to every enclosure body, with the body
                    region (floor / wall / boss Hn / lid wall / lid ceiling / cut-out X) and the closest point
  lid_height        each part's top vs the lid ceiling
  connector_faces   each cut-out's connector: mating face position (axial from the 3D model's front, lateral from the
                    placement) and mating axis vs the cut-out's expected face and axis
  plug_envelopes    the mating body (plug, wire, plunger, screwdriver) drawn from the actual connector face must not
                    hit the enclosure, the board or other parts (advisory ones give WARN)
  keepouts          screw-head keep-out on the top copper / courtyards, boss-face keep-out on the bottom copper
"""
import argparse
import json
import math
import os
import re
import sys
import time

import numpy as np

EPS_VOL = 1e-3      # mm^3: common volume below this counts as touching, not interfering
TESS = 0.02         # mm: tessellation tolerance used to find mating-face extremes


def lazy_b3d():
    import build123d as b
    return b


# ------------------------------------------------------------------------------------------------------- geometry

def trsf_matrix(loc):
    t = loc.wrapped.Transformation()
    return np.array([[t.Value(r, c) for c in (1, 2, 3, 4)] for r in (1, 2, 3)])


def rot_deg_of(loc):
    m = trsf_matrix(loc)
    return math.degrees(math.atan2(m[1, 0], m[0, 0]))


def angle_diff(a, b):
    return (a - b + 180.0) % 360.0 - 180.0


def kabsch2d(P, Q):
    """Rigid R, t minimising |R P + t - Q| (P, Q: n x 2)."""
    pc, qc = P.mean(0), Q.mean(0)
    H = (P - pc).T @ (Q - qc)
    U, _, Vt = np.linalg.svd(H)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ np.diag([1, d]) @ U.T
    return R, qc - R @ pc


class Frame:
    """Board STEP frame (x = kicad x, y = -kicad y, z from the PCB body) -> enclosure frame."""

    def __init__(self, R2, t2, dz, z_top_enc):
        self.R2, self.t2, self.dz, self.z_top = R2, t2, dz, z_top_enc
        self.theta = math.degrees(math.atan2(R2[1, 0], R2[0, 0]))

    def location(self):
        b = lazy_b3d()
        return b.Location((self.t2[0], self.t2[1], self.dz), (0, 0, self.theta))

    def enc_to_kicad(self, p):
        """Enclosure point -> [kicad_x, kicad_y, z above board top]."""
        q = self.R2.T @ (np.array(p[:2]) - self.t2)
        return [round(float(q[0]), 3), round(float(-q[1]), 3), round(float(p[2] - self.z_top), 3)]

    def kicad_to_enc(self, x, y, z_above_top=0.0):
        q = self.R2 @ np.array([x, -y]) + self.t2
        return [float(q[0]), float(q[1]), self.z_top + z_above_top]

    def vec_kicad_to_enc(self, v):
        """Direction in footprint/board terms (x right, y DOWN, z up) -> enclosure frame."""
        q = self.R2 @ np.array([v[0], -v[1]])
        return np.array([q[0], q[1], v[2]])


def fp_to_board(x0, y0, rot, v):
    a = math.radians(rot)
    c, s = math.cos(a), math.sin(a)
    return x0 + c * v[0] + s * v[1], y0 - s * v[0] + c * v[1]


def fp_vec(rot, v):
    a = math.radians(rot)
    c, s = math.cos(a), math.sin(a)
    return np.array([c * v[0] + s * v[1], -s * v[0] + c * v[1], v[2]])


# ------------------------------------------------------------------------------------------------------- loading

def load_board(step_path, dump, placement):
    """Return pcb solid, {ref: shape} (in board STEP frame, re-posed if asked), unmatched lists."""
    b = lazy_b3d()
    asm = b.import_step(step_path)
    kids = list(asm.children)
    pcbs = [k for k in kids if k.label.endswith("_PCB")]
    if len(pcbs) != 1:
        raise SystemExit("board STEP: expected one '<name>_PCB' child, found %d" % len(pcbs))
    comps = [k for k in kids if k is not pcbs[0]]
    used, parts, poses, errors = set(), {}, {}, []
    for fp in dump["footprints"]:
        if not fp["models"]:
            continue
        stems = {os.path.splitext(os.path.basename(m["path"]))[0] for m in fp["models"] if m["show"]}
        best = None
        for i, k in enumerate(comps):
            if i in used or k.label not in stems:
                continue
            m = trsf_matrix(k.location)
            dx, dy = m[0, 3] - fp["x"], m[1, 3] + fp["y"]
            dr = abs(angle_diff(rot_deg_of(k.location), fp["rot"])) if fp["side"] == "F" else 0.0
            err = math.hypot(dx, dy) + dr * 0.01
            if best is None or err < best[0]:
                best = (err, i)
        if best is None or best[0] > 0.05:
            errors.append("%s: no component with model %s at its position in the STEP (missing 3D model?)"
                          % (fp["ref"], "/".join(sorted(stems))))
            continue
        used.add(best[1])
        parts[fp["ref"]] = comps[best[1]]
        poses[fp["ref"]] = (fp["x"], fp["y"], fp["rot"])
    extra = [comps[i].label for i in range(len(comps)) if i not in used]
    if extra:
        errors.append("STEP components not matched to any footprint: %s" % ", ".join(extra))
    moved = {}
    for ref, new in (placement or {}).items():
        if ref not in parts:
            errors.append("placement: %s has no 3D part to move" % ref)
            continue
        x0, y0, r0 = poses[ref]
        x1, y1, r1 = new
        # rigid move in the STEP frame (y up): rotate about the old origin by (r1 - r0), then translate
        to0 = b.Location((-x0, y0, 0))
        rot = b.Location((0, 0, 0), (0, 0, r1 - r0))
        to1 = b.Location((x1, -y1, 0))
        parts[ref] = parts[ref].moved(to1 * rot * to0)
        poses[ref] = (x1, y1, r1)
        moved[ref] = [x1, y1, r1]
    return pcbs[0], parts, poses, errors, moved


def repose_dump(dump, moved):
    """Move courtyards and pads of re-posed footprints the same way (for the 2D keep-out checks)."""
    for fp in dump["footprints"]:
        if fp["ref"] not in moved:
            continue
        x1, y1, r1 = moved[fp["ref"]]
        x0, y0, r0 = fp["x"], fp["y"], fp["rot"]
        a = math.radians(r1 - r0)
        c, s = math.cos(a), math.sin(a)

        def mv(p):
            dx, dy = p[0] - x0, p[1] - y0
            return [x1 + c * dx + s * dy, y1 - s * dx + c * dy]
        fp["courtyard"] = [[mv(p) for p in poly] for poly in fp["courtyard"]]
        for pad in fp["pads"]:
            pad["x"], pad["y"] = mv([pad["x"], pad["y"]])
            pad["poly"] = [[mv(p) for p in poly] for poly in pad["poly"]]
        fp["x"], fp["y"], fp["rot"] = x1, y1, r1


def load_enclosure(step_path):
    b = lazy_b3d()
    asm = b.import_step(step_path)
    bodies = {k.label: k for k in asm.children}
    if "base" not in bodies:
        raise SystemExit("enclosure STEP: no child labelled 'base'")
    return bodies


# ------------------------------------------------------------------------------------------------------- checks

def classify(body, p, spec, frame):
    """Name the region of an enclosure body where a closest point lies."""
    z = spec["z"]
    for c in spec["cutouts"]:
        e = np.array(c["expected_face"])
        if c["kind"] == "wall":
            ax = np.array(c["expected_axis"])
            lat = np.array(p) - e
            lat_h = lat - ax * np.dot(lat, ax)
            if abs(lat_h[2]) <= c["aperture"][1] / 2 + 0.6 and np.linalg.norm(lat_h[:2]) <= c["aperture"][0] / 2 + 0.6 \
                    and body in ("base", "lid"):
                return "cut-out %s edge" % c["name"]
        elif body == "lid" and p[2] >= z["ceiling"] - 0.01 and \
                math.hypot(p[0] - e[0], p[1] - e[1]) <= max(c["aperture"]) / 2 * 1.5 + 0.5:
            return "lid opening %s edge" % c["name"]
    if body == "base":
        if p[2] <= z["floor"] + 0.01:
            return "floor"
        for n, bo in spec["bosses"].items():
            if math.hypot(p[0] - bo["x"], p[1] - bo["y"]) <= bo["od"] / 2 + 0.01 and p[2] <= bo["top_z"] + 0.01:
                return "boss %s" % n
        return "wall"
    if body == "lid":
        return "lid ceiling" if p[2] >= z["ceiling"] - 0.01 else "lid wall"
    return body


def bbox_gap(a, b):
    A, B = a.bounding_box(), b.bounding_box()
    g = [max(A.min.X - B.max.X, B.min.X - A.max.X, 0), max(A.min.Y - B.max.Y, B.min.Y - A.max.Y, 0),
         max(A.min.Z - B.max.Z, B.min.Z - A.max.Z, 0)]
    return math.sqrt(sum(v * v for v in g))


def common_volume(a, b, want_box=False):
    try:
        r = a & b
        v = float(r.volume) if r is not None else 0.0
        if want_box:
            return v, (r.bounding_box() if v > EPS_VOL else None)
        return v
    except Exception:  # noqa: BLE001 - report OCC failures instead of passing silently
        return (float("nan"), None) if want_box else float("nan")


def front_extent(shape, axis):
    vs, _ = shape.tessellate(TESS)
    V = np.array([[v.X, v.Y, v.Z] for v in vs])
    d = V @ axis
    i = int(np.argmax(d))
    return float(d[i]), V


def envelope_box(face, axis, rot_enc, w, h, length, standoff):
    """Box of w x h cross-section from face + standoff*axis, running length along axis.  For a horizontal axis w is
    horizontal and h vertical; for a vertical axis w runs along the footprint's x after rotation rot_enc."""
    b = lazy_b3d()
    start = np.array(face) + axis * standoff
    centre = start + axis * length / 2
    if abs(axis[2]) > 0.5:
        bx = b.Box(w, h, length).rotate(b.Axis.Z, rot_enc)
    else:
        yaw = math.degrees(math.atan2(axis[1], axis[0]))
        bx = b.Box(length, w, h).rotate(b.Axis.Z, yaw)
    return bx.moved(b.Location(tuple(centre)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--board-step", required=True)
    ap.add_argument("--board-dump", required=True)
    ap.add_argument("--enclosure-step", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--model-report")
    ap.add_argument("--accept-substitutes", action="store_true")
    ap.add_argument("--placement")
    ap.add_argument("--parts")
    ap.add_argument("--out")
    ap.add_argument("--save-scene")
    ap.add_argument("--label", default="")
    a = ap.parse_args()
    T0 = time.time()
    timing = {}
    res = {"label": a.label, "inputs": {k: getattr(a, k) for k in ("board_step", "board_dump", "enclosure_step", "spec",
                                                                    "model_report", "placement")},
           "frame": "KiCad board coordinates (mm, y down); z = height above the board top surface", "checks": {}}
    spec = json.load(open(a.spec))
    dump = json.load(open(a.board_dump))
    tol = spec["tolerances"]
    placement = json.load(open(a.placement)) if a.placement else None

    t = time.time()
    pcb, parts, poses, load_err, moved = load_board(a.board_step, dump, placement)
    repose_dump(dump, moved)
    bodies = load_enclosure(a.enclosure_step)
    timing["load"] = time.time() - t
    res["moved"] = moved

    # ---- model coverage
    t = time.time()
    errs, subst = list(load_err), []
    if a.model_report:
        mr = json.load(open(a.model_report))
        for ref, p in sorted(mr["parts"].items()):
            if p["status"] == "MISSING":
                errs.append("%s: 3D model missing: %s" % (ref, p["model"]))
            elif p["status"] == "SUBSTITUTED":
                subst.append({"ref": ref, "model": p["model"], "substitute": "box %s outline x %.2f mm" %
                              (p["box_from"], p["height"]), "why": p["why"]})
            elif p["status"] == "no_model" and not p["expected"]:
                errs.append("%s: footprint has no 3D model entry" % ref)
    if errs:
        st = "ERROR"
    elif subst:
        st = "WARN" if a.accept_substitutes else "ERROR"
    else:
        st = "PASS"
    res["checks"]["model_coverage"] = {"status": st, "parts_in_step": len(parts), "errors": errs,
                                       "substituted": subst,
                                       "note": "substituted parts are boxes; their geometric results are only as good "
                                               "as the box"}
    timing["model_coverage"] = time.time() - t

    # ---- place the board on the bosses
    t = time.time()
    holes = []
    fps = {f["ref"]: f for f in dump["footprints"]}
    for name, bo in sorted(spec["bosses"].items()):
        fp = fps.get(name)
        if fp is None:   # fall back: nearest footprint with a large drilled pad to the boss's design position
            cand = [f for f in dump["footprints"] if any(p["drill"] >= 1.5 for p in f["pads"])]
            kx, ky = bo.get("kicad", [None, None])
            fp = min(cand, key=lambda f: math.hypot(f["x"] - kx, f["y"] - ky)) if cand and kx is not None else None
        if fp is None:
            continue
        drill = max([p["drill"] for p in fp["pads"]] + [0])
        holes.append((name, fp, bo, drill))
    P = np.array([[h[1]["x"], -h[1]["y"]] for h in holes])
    Q = np.array([[h[2]["x"], h[2]["y"]] for h in holes])
    R2, t2 = kabsch2d(P, Q)
    zmin_pcb = pcb.bounding_box().min.Z
    body_h = pcb.bounding_box().size.Z
    seat_step = zmin_pcb - max(0.0, dump["thickness"] - body_h) / 2      # bottom copper + mask below the body
    top_step = seat_step + dump["thickness"]
    boss_top = min(h[2]["top_z"] for h in holes)
    dz = boss_top - seat_step
    frame = Frame(R2, t2, dz, top_step + dz)
    L = frame.location()
    hole_rows, hole_bad = [], 0
    for (name, fp, bo, drill), p in zip(holes, P):
        q = R2 @ p + t2
        r = math.hypot(q[0] - bo["x"], q[1] - bo["y"])
        ok = r <= tol["hole_mm"] and drill >= spec["screws"]["d"] + 0.1
        hole_bad += not ok
        hole_rows.append({"hole": fp["ref"], "boss": name, "hole_kicad": [fp["x"], fp["y"]],
                          "boss_axis_kicad": frame.enc_to_kicad([bo["x"], bo["y"], 0])[:2],
                          "offset_mm": round(r, 4), "drill": round(drill, 3), "screw_d": spec["screws"]["d"],
                          "status": "PASS" if ok else "FAIL"})
    res["placement_on_bosses"] = {"rotation_deg": round(frame.theta, 4), "translation_enc": [round(v, 4) for v in t2],
                                  "board_seat_z_enc": round(boss_top, 3), "board_top_z_enc": round(frame.z_top, 3)}
    res["checks"]["holes_vs_bosses"] = {"status": "FAIL" if hole_bad or len(holes) < len(spec["bosses"]) else "PASS",
                                        "tolerance_mm": tol["hole_mm"], "holes": hole_rows}
    timing["holes_vs_bosses"] = time.time() - t

    pcb_e = pcb.moved(L)
    parts_e = {r: s.moved(L) for r, s in parts.items()}
    only = set(a.parts.split(",")) if a.parts else None
    check_refs = sorted(r for r in parts_e if only is None or r in only)

    # ---- clearance + interference (exact OCC)
    t = time.time()
    rows, worst_clear, inter_rows = [], None, []
    t_int = 0.0
    enc_names = sorted(bodies)
    subjects = [("PCB", pcb_e)] + [(r, parts_e[r]) for r in check_refs]
    # the bare board rests on the bosses: check it against the base with the bosses cut away (walls, floor)
    b3 = lazy_b3d()
    base_nb = bodies["base"]
    for bo in spec["bosses"].values():
        base_nb = base_nb - b3.Cylinder(bo["od"] / 2 + 0.05, bo["top_z"] + 1.1).moved(
            b3.Location((bo["x"], bo["y"], (bo["top_z"] + 0.05 - 1.05) / 2)))
    for ref, sh in subjects:
        best = None
        for bn in enc_names:
            body = base_nb if (ref == "PCB" and bn == "base") else bodies[bn]
            if ref == "PCB" and bn.startswith("screw_"):
                continue                      # screw shank sits in the board hole by design
            gap = bbox_gap(sh, body)
            if gap > 5.0:
                d, p1, p2 = gap, None, None
            else:
                d, p1, p2 = sh.distance_to_with_closest_points(body)
            if d <= 1e-6:
                t1 = time.time()
                v, bx = common_volume(sh, body, True)
                t_int += time.time() - t1
                if not (v <= EPS_VOL):        # also catches nan (boolean failed): never a silent pass
                    c = [bx.center().X, bx.center().Y, bx.center().Z] if bx else [p2.X, p2.Y, p2.Z]
                    inter_rows.append({"part": ref, "body": bn, "volume_mm3": round(v, 4),
                                       "region": classify(bn, c, spec, frame),
                                       "overlap_bbox_kicad": [frame.enc_to_kicad([bx.min.X, bx.min.Y, bx.min.Z]),
                                                              frame.enc_to_kicad([bx.max.X, bx.max.Y, bx.max.Z])]
                                       if bx else None})
                if ref == "PCB" and bn == "base":
                    continue                  # board resting on the bosses: contact is expected
            if p1 is not None and (best is None or d < best["min_clearance_mm"]):
                best = {"part": ref, "min_clearance_mm": round(d, 4), "to_body": bn,
                        "region": classify(bn, [p2.X, p2.Y, p2.Z], spec, frame),
                        "part_point_kicad": frame.enc_to_kicad([p1.X, p1.Y, p1.Z]),
                        "enclosure_point_kicad": frame.enc_to_kicad([p2.X, p2.Y, p2.Z])}
        if best is None:
            best = {"part": ref, "min_clearance_mm": ">5", "to_body": None}
        lim = tol["min_clearance"]
        best["status"] = "PASS" if (best["min_clearance_mm"] == ">5" or best["min_clearance_mm"] >= lim) else "FAIL"
        rows.append(best)
    num = [r for r in rows if r["min_clearance_mm"] != ">5"]
    worst = min(num, key=lambda r: r["min_clearance_mm"]) if num else None
    res["checks"]["interference"] = {"status": "FAIL" if inter_rows else "PASS",
                                     "limit": "common volume <= %.0e mm^3 per part per body" % EPS_VOL,
                                     "interferences": inter_rows, "parts_checked": len(subjects)}
    res["checks"]["clearance"] = {"status": "FAIL" if any(r["status"] == "FAIL" for r in rows) else "PASS",
                                  "min_required_mm": tol["min_clearance"], "worst": worst,
                                  "failing": [r for r in rows if r["status"] == "FAIL"],
                                  "per_part": sorted(rows, key=lambda r: (r["min_clearance_mm"] == ">5",
                                                                          r["min_clearance_mm"] if r["min_clearance_mm"] != ">5" else 0))}
    timing["clearance"] = time.time() - t - t_int
    timing["interference"] = t_int

    # ---- lid height
    t = time.time()
    ceil = spec["z"]["ceiling"]
    lrows = []
    for ref in check_refs:
        top = parts_e[ref].bounding_box().max.Z
        lrows.append({"part": ref, "top_above_board_mm": round(top - frame.z_top, 3), "gap_to_ceiling_mm": round(ceil - top, 3)})
    lrows.sort(key=lambda r: r["gap_to_ceiling_mm"])
    bad = [r for r in lrows if r["gap_to_ceiling_mm"] < tol["lid_min_gap"]]
    res["checks"]["lid_height"] = {"status": "FAIL" if bad else "PASS", "ceiling_above_board_mm": round(ceil - frame.z_top, 3),
                                   "min_gap_required_mm": tol["lid_min_gap"], "tallest": lrows[:3], "failing": bad}
    timing["lid_height"] = time.time() - t

    # ---- connector faces and plug envelopes
    t = time.time()
    crow, erow = [], []
    t_env = 0.0
    for c in spec["cutouts"]:
        ref = c["ref"]
        if only is not None and ref not in only:
            continue
        if ref not in parts_e:
            crow.append({"cutout": c["name"], "ref": ref, "status": "ERROR", "why": "no 3D part for %s" % ref})
            continue
        x, y, rot = poses[ref]
        shape = parts_e[ref]
        ax_act = frame.vec_kicad_to_enc(fp_vec(rot, c["axis_local"]))
        ax_act /= np.linalg.norm(ax_act)
        ax_exp = np.array(c["expected_axis"], float)
        ax_exp /= np.linalg.norm(ax_exp)
        ang = math.degrees(math.acos(max(-1.0, min(1.0, float(ax_act @ ax_exp)))))
        fx, fy = fp_to_board(x, y, rot, c["face_local"])
        face_pose = np.array(frame.kicad_to_enc(fx, fy, c["face_local"][2]))
        front, V = front_extent(shape, ax_act)
        exp = np.array(c["expected_face"], float)
        axial = front - float(exp @ ax_act)
        lat = face_pose - exp
        lat -= ax_exp * float(lat @ ax_exp)
        lateral = float(np.linalg.norm(lat))
        ok = abs(axial) <= tol["face_mm"] and lateral <= tol["face_mm"] and ang <= tol["face_deg"]
        actual_face = face_pose + ax_act * (front - float(face_pose @ ax_act))
        # cross-section of the part's front 1 mm, for information (an asymmetric body is not centred on its mating point)
        near = V[(V @ ax_act) >= front - 1.0]
        crow.append({"cutout": c["name"], "ref": ref, "kind": c["kind"], "status": "PASS" if ok else "FAIL",
                     "axial_offset_mm": round(axial, 3), "lateral_offset_mm": round(lateral, 3),
                     "axis_error_deg": round(ang, 3),
                     "expected_face_kicad": frame.enc_to_kicad(exp), "actual_face_kicad": frame.enc_to_kicad(actual_face),
                     "axis_kicad": [round(float(v), 4) for v in (ax_act[0], -ax_act[1], ax_act[2])],
                     "front_section_bbox_kicad": [frame.enc_to_kicad(near.min(0)), frame.enc_to_kicad(near.max(0))],
                     "note": c["note"],
                     "fix": None if ok else "move %s by %s mm (KiCad x, y) / %.2f mm along its axis" % (
                         ref, [round(float(v), 3) for v in (-(actual_face - exp)[0], (actual_face - exp)[1])], -axial)})
        # plug envelope from the ACTUAL face
        w, h, length, standoff = c["envelope"]
        rot_enc = rot + frame.theta
        env = envelope_box(actual_face, ax_act, rot_enc, w, h, length, standoff)
        t1 = time.time()
        hits = []
        others = [("PCB", pcb_e)] + [(k, v) for k, v in bodies.items()] + \
                 [(r, s) for r, s in parts_e.items() if r != ref]
        for on, osh in others:
            if bbox_gap(env, osh) > 0:
                continue
            v = common_volume(env, osh)
            if not (v <= EPS_VOL):
                bbx = (env & osh).bounding_box()
                hits.append({"hits": on, "volume_mm3": round(v, 4),
                             "region": classify(on, [bbx.center().X, bbx.center().Y, bbx.center().Z], spec, frame)
                             if on in bodies else on,
                             "bbox_kicad": [frame.enc_to_kicad([bbx.min.X, bbx.min.Y, bbx.min.Z]),
                                            frame.enc_to_kicad([bbx.max.X, bbx.max.Y, bbx.max.Z])]})
        t_env += time.time() - t1
        est = "PASS" if not hits else ("WARN" if c.get("advisory_envelope") else "FAIL")
        erow.append({"cutout": c["name"], "ref": ref, "envelope_w_h_len_standoff": c["envelope"],
                     "advisory": bool(c.get("advisory_envelope")), "status": est, "hits": hits})
    res["checks"]["connector_faces"] = {"status": "FAIL" if any(r["status"] != "PASS" for r in crow) else "PASS",
                                        "tolerance_mm": tol["face_mm"], "tolerance_deg": tol["face_deg"],
                                        "method": "axial = front of the 3D model along the mating axis; lateral = "
                                                  "mating point from the footprint pose; axis = footprint rotation",
                                        "connectors": crow}
    est = [r["status"] for r in erow]
    res["checks"]["plug_envelopes"] = {"status": "FAIL" if "FAIL" in est else ("WARN" if "WARN" in est else "PASS"),
                                       "envelopes": erow}
    timing["connector_faces"] = time.time() - t - t_env
    timing["plug_envelopes"] = t_env

    # ---- keep-outs around screws and bosses (2D, board copper + courtyards)
    t = time.time()
    from shapely.geometry import Point, Polygon
    from shapely.ops import unary_union
    sc = spec["screws"]
    krows = []
    for (name, fp, bo, drill) in holes:
        cx, cy = fp["x"], fp["y"]
        for layer, rad, what, allowed in (
                ("F.Cu", sc["head_keepout_r"], "screw head", set(sc.get("head_allowed_nets", []))),
                ("B.Cu", sc["boss_keepout_r"], "boss face", set(sc.get("boss_allowed_nets", [])))):
            circ = Point(cx, cy).buffer(rad, 64)
            hits, ok_hits = [], []
            items = [(it["kind"], it["net"], it["poly"], None) for it in dump["copper"][layer]]
            for f2 in dump["footprints"]:
                for pad in f2["pads"]:
                    if layer in pad["layers"] and f2["ref"] != fp["ref"]:
                        items.append(("pad %s.%s" % (f2["ref"], pad["num"]), pad["net"], pad["poly"], f2["ref"]))
            for kind, net, polys, owner in items:
                for poly in polys:
                    if len(poly) < 3:
                        continue
                    pg = Polygon(poly).buffer(0)
                    if pg.intersects(circ):
                        ip = pg.intersection(circ).representative_point()
                        dc = Point(cx, cy).distance(pg)
                        (ok_hits if net in allowed else hits).append(
                            {"item": kind, "net": net, "at_kicad": [round(ip.x, 3), round(ip.y, 3)],
                             "distance_to_hole_centre_mm": round(dc, 3),
                             "distance_to_hole_edge_mm": round(dc - drill / 2, 3)})
                        break
            if layer == "F.Cu":
                for f2 in dump["footprints"]:
                    if f2["ref"] == fp["ref"] or f2["side"] != "F":
                        continue
                    for poly in f2["courtyard"]:
                        if len(poly) >= 3 and Polygon(poly).buffer(0).intersects(circ):
                            ip = Polygon(poly).buffer(0).intersection(circ).representative_point()
                            hits.append({"item": "courtyard %s" % f2["ref"], "net": None,
                                         "at_kicad": [round(ip.x, 3), round(ip.y, 3)],
                                         "distance_to_hole_centre_mm": round(Point(cx, cy).distance(Polygon(poly)), 3)})
            krows.append({"hole": fp["ref"], "layer": layer, "keepout": what, "radius_mm": rad,
                          "centre_kicad": [cx, cy], "allowed_nets": sorted(allowed),
                          "status": "FAIL" if hits else "PASS", "violations": hits, "allowed_copper": ok_hits})
    edge_clr = sc.get("hole_edge_copper_clr", 0.0)
    near_edge = [dict(h, hole=r["hole"], layer=r["layer"]) for r in krows for h in r["violations"] + r["allowed_copper"]
                 if h["item"].startswith(("zone", "track", "via", "pad")) and h["distance_to_hole_edge_mm"] < edge_clr]
    kst = "FAIL" if any(r["status"] == "FAIL" for r in krows) else ("WARN" if near_edge else "PASS")
    res["checks"]["keepouts"] = {"status": kst, "holes": krows,
                                 "hole_edge_copper_clr_mm": edge_clr, "copper_near_screw_hole_edge": near_edge,
                                 "note": "copper from the saved board (tracks, vias, pads, filled zones); a re-posed part "
                                         "moves its pads and courtyard, not its tracks"}
    timing["keepouts"] = time.time() - t

    sts = [c["status"] for c in res["checks"].values()]
    geo = [c["status"] for k, c in res["checks"].items() if k != "model_coverage"]
    res["geometry_verdict"] = "FAIL" if "FAIL" in geo or "ERROR" in geo else ("WARN" if "WARN" in geo else "PASS")
    res["verdict"] = "ERROR" if "ERROR" in sts else res["geometry_verdict"]
    res["timing_s"] = {k: round(v, 3) for k, v in timing.items()}
    res["timing_s"]["total"] = round(time.time() - T0, 3)
    if a.out:
        json.dump(res, open(a.out, "w"), indent=1)
    if a.save_scene:
        save_scene(a.save_scene, pcb_e, parts_e, bodies, spec, frame, res)
    print("verdict %s (geometry %s)  [%s]" % (res["verdict"], res["geometry_verdict"], a.label))
    for k, c in res["checks"].items():
        print("  %-16s %s" % (k, c["status"]))
    print("  time %.1f s" % res["timing_s"]["total"], {k: v for k, v in res["timing_s"].items() if k != "total"})


def save_scene(path, pcb_e, parts_e, bodies, spec, frame, res):
    """Tessellated scene (enclosure frame) for tools/mech/render.py."""
    out = {}

    def tess(name, sh, tol=0.05):
        vs, tr = sh.tessellate(tol, 1.0)
        out[name + "|v"] = np.array([[v.X, v.Y, v.Z] for v in vs], np.float32)
        out[name + "|f"] = np.array(tr, np.int32)
    tess("PCB", pcb_e)
    for r, s in parts_e.items():
        tess("part:" + r, s)
    for n, s in bodies.items():
        tess("enc:" + n, s, 0.05)
    out["_meta"] = np.array(json.dumps({"spec": spec, "R2": frame.R2.tolist(), "t2": frame.t2.tolist(),
                                        "z_top": frame.z_top, "result": res}))
    np.savez_compressed(path, **out)


if __name__ == "__main__":
    main()
