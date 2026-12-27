"""Resolve every footprint's 3D model against a local model library, and build a model folder kicad-cli can use.

  model_resolve.py <board_dump.json> <library_dir> <out_model_dir> <report.json> [--subst REF=HEIGHT_MM[:why]] ...

For each footprint with a 3D model entry: copy the model from <library_dir> (the path after ${KICAD10_3DMODEL_DIR}/ or
${KICADn_3DMODEL_DIR}/) into <out_model_dir> at the same relative path.  A model that is not in the library is an
ERROR in the report.  With --subst REF=H a missing model is replaced by a box: footprint F.Fab bounding box (courtyard
if no fab outline) by H mm tall, written as STEP at the same relative path, and the report marks the part
SUBSTITUTED (still an error for the verdict unless the caller accepts substitutes).  Footprints with no model at all are
listed as "no_model" (board-only parts such as mounting holes and fiducials are expected to have none).

Run with the build123d venv:  /home/user/venv-mech/bin/python model_resolve.py ...
"""
import json
import math
import os
import re
import shutil
import sys

VAR = re.compile(r"^\$\{KICAD\d*_3DMODEL_DIR\}/")


def local_bbox(fp, bbox):
    """Board-frame bbox of a footprint drawn at fp rotation -> bbox in the footprint's own frame (x right, y down)."""
    a = math.radians(fp["rot"])
    c, s = math.cos(a), math.sin(a)
    xs, ys = [], []
    for X in (bbox[0], bbox[2]):
        for Y in (bbox[1], bbox[3]):
            dx, dy = X - fp["x"], Y - fp["y"]
            # KiCad: board = R(-rot) * local in y-down coordinates; invert it
            xs.append(c * dx - s * dy)
            ys.append(s * dx + c * dy)
    return min(xs), min(ys), max(xs), max(ys)


def write_box_step(path, x0, x1, y0, y1, z0, z1, name):
    from build123d import Box, Location, export_step
    b = Box(x1 - x0, y1 - y0, z1 - z0).moved(Location(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)))
    b.label = name
    export_step(b, path)


def main():
    dump, lib, out, rep = sys.argv[1:5]
    subst = {}
    for a in sys.argv[5:]:
        if a.startswith("--subst"):
            continue
        k, v = a.split("=", 1)
        h, _, why = v.partition(":")
        subst[k] = (float(h), why)
    d = json.load(open(dump))
    report = {"library": lib, "parts": {}, "errors": [], "substituted": []}
    done_subst = {}
    for fp in d["footprints"]:
        ref = fp["ref"]
        if not fp["models"]:
            report["parts"][ref] = {"status": "no_model", "fpid": fp["fpid"],
                                    "expected": bool(fp["attrs"]["board_only"] or fp["fpid"].startswith("MountingHole")
                                                     or "Fiducial" in fp["fpid"])}
            if not report["parts"][ref]["expected"]:
                report["errors"].append("%s: footprint %s has no 3D model entry" % (ref, fp["fpid"]))
            continue
        for m in fp["models"]:
            rel = VAR.sub("", m["path"])
            src = os.path.join(lib, rel)
            dst = os.path.join(out, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.isfile(src) and open(src, "rb").read(64).lstrip().startswith(b"ISO-10303-21"):
                shutil.copyfile(src, dst)
                report["parts"][ref] = {"status": "found", "model": rel}
                continue
            report["errors"].append("%s: 3D model not found: %s" % (ref, rel))
            if ref in subst:
                h, why = subst[ref]
                bb = fp["fab_bbox"]
                src_layer = "F.Fab"
                if bb is None:
                    pts = [p for c in fp["courtyard"] for p in c]
                    bb = [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]
                    src_layer = "courtyard"
                x0, y0, x1, y1 = local_bbox(fp, bb)
                # model frame: +X = footprint +x, +Y = footprint -y, +Z up; undo the model offset so the box lands on the fab outline
                ox, oy, oz = m["offset"]
                if rel not in done_subst:
                    write_box_step(dst, x0 - ox, x1 - ox, -y1 - oy, -y0 - oy, -oz, h - oz, "SUBST_" + ref)
                    done_subst[rel] = ref
                report["parts"][ref] = {"status": "SUBSTITUTED", "model": rel, "box_from": src_layer,
                                        "local_bbox": [round(v, 3) for v in (x0, y0, x1, y1)], "height": h, "why": why}
                report["substituted"].append(ref)
            else:
                report["parts"][ref] = {"status": "MISSING", "model": rel}
    report["summary"] = {k: sum(1 for p in report["parts"].values() if p["status"] == k)
                         for k in ("found", "SUBSTITUTED", "MISSING", "no_model")}
    json.dump(report, open(rep, "w"), indent=1)
    print(json.dumps(report["summary"]), "\n" + "\n".join("ERROR " + e for e in report["errors"]))


if __name__ == "__main__":
    main()
