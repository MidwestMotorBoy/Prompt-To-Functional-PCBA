"""PD Tap two-part enclosure (base + lid), generated in build123d from designs/pdtap/mech.json.

  /home/user/venv-mech/bin/python tools/mech/enclosure_pdtap.py [--mech designs/pdtap/mech.json] [--out DIR]
        [--board-step board.step]   measure the tallest part from the board STEP instead of TALLEST_PART_H
        [--set NAME=VALUE ...]      override any parameter below (e.g. --set LID_MARGIN=-2 for a fault test)

Writes DIR/enclosure_pdtap.step (assembly: base, lid, screw_H1..H4, each a labelled solid) and
DIR/enclosure_pdtap.spec.json, the machine-readable description tools/mech/fitcheck.py checks against (bosses, lid
ceiling, cut-outs with expected mating faces and axes, plug envelopes, keep-outs, clearances).

Enclosure frame (all of the STEP and the spec): X = kicad_x - board_centre_x, Y = -(kicad_y - board_centre_y),
Z = 0 on the inner floor surface, Z up.  The fit check does NOT assume this mapping: it places the board on the bosses
by fitting the board's mounting holes to the boss axes, then reports everything back in KiCad board coordinates.

What is PD Tap-specific: the connector table CONNECTORS (mating faces in footprint coordinates, read off the KiCad
footprints / 3D models: F.Fab outline of the HRO USB-C, wire-entry face of the Phoenix MKDS-1,5, pin tips of the 2.54 mm
headers, actuator top of the B3U) and the choice of which wall or lid each opening is in.  Everything else comes from
mech.json and the named parameters.
"""
import argparse
import json
import math
import os
import sys

# ----------------------------------------------------------------------------------------------- parameters (mm, deg)
P = dict(
    BOARD_THICKNESS=1.62,       # finished board thickness (stackup in designs/pdtap/layout/pdtap.kicad_pcb, 1.62 mm)
    WALL_T=2.0,                 # side wall thickness (FDM/SLA printable, ~5 perimeters at 0.4 mm)
    FLOOR_T=2.0,                # base floor thickness
    LID_T=2.0,                  # lid top plate thickness
    GAP_XY=0.5,                 # board edge to inner wall face, every side (board outline tolerance +-0.2 plus fit)
    FLOOR_GAP=4.0,              # inner floor to board bottom = boss height; THT pins stick out <= 1.9 mm below board
    OUTER_R=2.0,                # outer vertical edge radius of base and lid
    SPLIT_ABOVE_TOP=4.0,        # base walls end this far above the board top surface; lid walls start there
    TALLEST_PART_H=13.8,        # tallest part above board top (J301 Phoenix MKDS-1,5 model: 13.8); --board-step measures
    LID_MARGIN=1.5,             # lid ceiling above the tallest part (stated margin; the check requires >= LID_MIN_GAP)
    BOSS_OD=5.5,                # standoff boss outer diameter (M2.5 self-tapping into plastic, >= 2.2 x screw)
    BOSS_PILOT_D=2.1,           # pilot hole for M2.5 thread-forming screw in PC/ABS/PETG (~0.85 x d)
    BOSS_PILOT_DEPTH=5.0,       # pilot depth from boss top (screw engagement 4-5 mm), leaves floor closed
    SCREW_D=2.5,                # M2.5 screw shank
    SCREW_HEAD_D=5.0,           # ISO 7045 M2.5 pan head dk max 5.0
    SCREW_HEAD_H=1.75,          # ISO 7045 M2.5 pan head k max 1.75
    SCREW_LEN=6.0,              # screw length under the head (board 1.62 + ~4.4 into the boss)
    HEAD_KEEPOUT_MARGIN=0.4,    # copper / courtyard keep-out radius = head radius + this (head seating, washer creep)
    BOSS_KEEPOUT_MARGIN=0.25,   # bottom copper keep-out radius = boss radius + this (boss face on B.Cu side)
    HOLE_EDGE_COPPER_CLR=0.3,   # any copper this close to a screw hole edge -> WARN (thread scrapes the hole wall)
    APERTURE_CLR=0.3,           # clearance around a connector face / plug in its cut-out, each side
    LID_HOLE_CLR=0.3,           # clearance around lid openings (header plugs, plunger, screwdriver)
    MIN_CLEARANCE=0.25,         # parts to enclosure: smallest gap the check accepts (print tolerance ~0.2)
    LID_MIN_GAP=1.0,            # tallest part to lid ceiling: smallest gap the check accepts
    FACE_TOL_MM=0.3,            # connector mating face vs its cut-out: position tolerance
    FACE_TOL_DEG=1.0,           # connector mating axis vs its cut-out axis: angle tolerance
    HOLE_TOL_MM=0.1,            # board mounting hole axis vs boss axis after the best fit
)

# Nets allowed inside the keep-outs.  Metal screw head on the top side: none (a scratched mask would connect it).
# Plastic boss face on the bottom side: GND pour is harmless under a printed boss (the boss is an insulator).
HEAD_ALLOWED_NETS = []
BOSS_ALLOWED_NETS = ["GND"]

# Connector table: ref -> where its mating face is in FOOTPRINT coordinates (x right, y down, z up from board top),
# the mating axis in footprint coordinates, the opening, and the body that must pass through it when mated.
#   face: [x, y, z] centre of the mating face; axis: unit vector out of the face
#   aperture: [w, h] of the opening (w across the axis in the board plane, h vertical; lid openings: w along footprint x
#             after rotation, h along y), kind: "wall" (side wall) or "lid"
#   envelope: the mating body (plug, wire, plunger, screwdriver): [w, h, length, standoff] - a box of w x h starting
#             standoff mm out from the face along the axis (negative = starts behind the face) and running length mm.
CONNECTORS = {
    # USB-C HRO TYPE-C-31-M-12 (16 pin, top mount): mouth = F.Fab front edge at local y = +3.70, shell 8.94 x 3.2 mm
    # (3D model missing in KiCad's library; the board STEP uses a substituted box).  Opening sized for the plug
    # overmold, 12.35 x 6.5 mm (USB Type-C spec recommended max; assumption, not re-checked).  Overmold mated stand-off
    # from the receptacle mouth unknown: 0.0 assumed (worst case) -> the envelope check is advisory.
    "J101": dict(kind="wall", face=[0.0, 3.70, 1.60], axis=[0, 1, 0], aperture=[12.35, 6.5],
                 envelope=[12.35, 6.5, 15.0, 0.0], advisory_envelope=True,
                 note="USB-C mouth; plug overmold 12.35 x 6.5 assumed"),
    # Phoenix MKDS-1,5-2-5.08 horizontal: wire-entry face at local y = +4.60 (model y = -4.60), entries 3.4 x 4.6 mm at
    # x = 0 and 5.08, z 1.79..6.40 above the board (sectioned from the KiCad 3D model).
    "J301": dict(kind="wall", face=[2.54, 4.60, 4.10], axis=[0, 1, 0], aperture=[8.50, 4.61],
                 envelope=[8.50, 4.61, 12.0, 0.0], advisory_envelope=False,
                 note="screw terminal wire entries"),
    # 2.54 mm vertical headers: pin tips at z = 8.54 above board top, pins along local +y from pin 1.
    "J401": dict(kind="lid", face=[0.0, 5.08, 8.54], axis=[0, 0, 1], aperture=[2.54, 12.70],
                 envelope=[2.54, 12.70, 25.0, -6.0], advisory_envelope=False,
                 note="SWD 1x5 header, mated from above through a lid slot (female housing)"),
    "J402": dict(kind="lid", face=[0.0, 6.35, 8.54], axis=[0, 0, 1], aperture=[2.54, 15.24],
                 envelope=[2.54, 15.24, 25.0, -6.0], advisory_envelope=False,
                 note="I2C/UART 1x6 header, mated from above through a lid slot"),
    # Omron B3U-1000P top-push switch: actuator top at z = 1.60 above board top; a plunger runs up through the lid.
    "SW401": dict(kind="lid", face=[0.0, 0.0, 1.60], axis=[0, 0, 1], aperture=[2.5, 2.5],
                  envelope=[2.5, 2.5, 30.0, 0.0], advisory_envelope=False,
                  note="top-push button: needs a plunger from the lid down to the actuator"),
}
# extra lid openings that belong to a connector but are not its mating face: screwdriver access to J301's screws
# (screw axes at model (0,-0.2) and (5.08,-0.2) -> footprint (0, 0.2), (5.08, 0.2); screw tops at z ~13.7)
ACCESS = {
    "J301.S1": dict(ref="J301", kind="lid", face=[0.0, 0.2, 13.7], axis=[0, 0, 1], aperture=[3.5, 3.5],
                    envelope=[3.0, 3.0, 30.0, 0.0], advisory_envelope=False, note="screwdriver to J301 screw 1"),
    "J301.S2": dict(ref="J301", kind="lid", face=[5.08, 0.2, 13.7], axis=[0, 0, 1], aperture=[3.5, 3.5],
                    envelope=[3.0, 3.0, 30.0, 0.0], advisory_envelope=False, note="screwdriver to J301 screw 2"),
}


def fp_to_board(pose, v, vec=False):
    """Footprint-local (x right, y down) -> KiCad board (y down); KiCad rotation is CCW on screen."""
    x0, y0, rot = pose
    a = math.radians(rot)
    c, s = math.cos(a), math.sin(a)
    bx, by = c * v[0] + s * v[1], -s * v[0] + c * v[1]
    return (bx, by) if vec else (x0 + bx, y0 + by)


def tallest_from_step(path):
    """Tallest part top above the board top surface, from a KiCad board STEP (components are its children)."""
    from build123d import import_step
    asm = import_step(path)
    pcb = [c for c in asm.children if c.label.endswith("_PCB")][0]
    top = pcb.bounding_box().max.Z
    parts = [c for c in asm.children if not c.label.endswith("_PCB")]
    best = max(parts, key=lambda c: c.bounding_box().max.Z)
    # component bodies sit on the board top surface (KiCad puts them at the outer copper+mask level)
    zs = sorted(round(c.bounding_box().min.Z, 3) for c in parts)
    base = max(set(zs), key=zs.count) if parts else top           # most common part bottom = SMD seating level
    return best.bounding_box().max.Z - base, best.label


def build(mech, p, tallest_label="parameter"):
    from build123d import (Axis, Box, Compound, Cylinder, Location, Rectangle, RectangleRounded, Pos, Solid, extrude,
                           export_step)
    x0, y0, x1, y1 = mech["outline"]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    to_enc = lambda kx, ky: (kx - cx, -(ky - cy))
    bw, bh = x1 - x0, y1 - y0
    iw, ih = bw + 2 * p["GAP_XY"], bh + 2 * p["GAP_XY"]          # cavity
    ow, oh = iw + 2 * p["WALL_T"], ih + 2 * p["WALL_T"]          # outside
    z_seat = p["FLOOR_GAP"]                                       # board bottom
    z_top = z_seat + p["BOARD_THICKNESS"]                         # board top surface
    z_split = z_top + p["SPLIT_ABOVE_TOP"]
    z_ceil = z_top + p["TALLEST_PART_H"] + p["LID_MARGIN"]         # lid inner ceiling
    z_lid_top = z_ceil + p["LID_T"]
    if z_ceil <= z_split:
        z_split = z_ceil - 0.5                                    # very low lid (fault tests): keep the lid a solid

    def ring(z0, z1):
        outer = extrude(RectangleRounded(ow, oh, p["OUTER_R"]), z1 - z0).moved(Location((0, 0, z0)))
        inner = Box(iw, ih, z1 - z0 + 0.02).moved(Location((0, 0, (z0 + z1) / 2)))
        return outer - inner

    floor = extrude(RectangleRounded(ow, oh, p["OUTER_R"]), p["FLOOR_T"]).moved(Location((0, 0, -p["FLOOR_T"])))
    base = floor + ring(0, z_split)
    bosses = {}
    for name, (hx, hy) in sorted(mech["holes"].items()):
        ex, ey = to_enc(hx, hy)
        boss = Cylinder(p["BOSS_OD"] / 2, z_seat).moved(Location((ex, ey, z_seat / 2)))
        base = base + boss
        bosses[name] = dict(x=ex, y=ey, top_z=z_seat, od=p["BOSS_OD"], kicad=[hx, hy])
    for name, b in bosses.items():
        pilot = Cylinder(p["BOSS_PILOT_D"] / 2, p["BOSS_PILOT_DEPTH"] + 0.01).moved(
            Location((b["x"], b["y"], z_seat - p["BOSS_PILOT_DEPTH"] / 2 + 0.005)))
        base = base - pilot
    lid = ring(z_split, z_ceil) + extrude(RectangleRounded(ow, oh, p["OUTER_R"]), p["LID_T"]).moved(
        Location((0, 0, z_ceil)))

    cutouts = []
    items = [(r, dict(c, ref=r)) for r, c in CONNECTORS.items()] + list(ACCESS.items())
    for name, c in items:
        ref = c["ref"]
        if ref not in mech["fixed"]:
            print("WARN: %s not a fixed part in mech.json; no cut-out" % ref)
            continue
        pose = mech["fixed"][ref]
        fx, fy = fp_to_board(pose, c["face"])
        ax_b = fp_to_board(pose, c["axis"], vec=True) if c["axis"][2] == 0 else (0.0, 0.0)
        ex, ey = to_enc(fx, fy)
        ez = z_top + c["face"][2]
        axis = [ax_b[0], -ax_b[1], float(c["axis"][2])]             # enclosure frame (y flipped)
        w, h = c["aperture"]
        if c["kind"] == "wall":
            W, H = w + 2 * p["APERTURE_CLR"], h + 2 * p["APERTURE_CLR"]
            # through the wall: from 1 mm inside the inner wall face to 1 mm outside the outer face
            if abs(axis[0]) > 0.5:
                xin = math.copysign(iw / 2 - 1.0, axis[0])
                xout = math.copysign(ow / 2 + 1.0, axis[0])
                L, mid = abs(xout - xin), (xin + xout) / 2
                cut = Box(L, W, H).moved(Location((mid, ey, ez)))
            else:
                yin = math.copysign(ih / 2 - 1.0, axis[1])
                yout = math.copysign(oh / 2 + 1.0, axis[1])
                L, mid = abs(yout - yin), (yin + yout) / 2
                cut = Box(W, L, H).moved(Location((ex, mid, ez)))
        else:
            W, H = w + 2 * p["LID_HOLE_CLR"], h + 2 * p["LID_HOLE_CLR"]
            # lid opening: w along footprint x, h along footprint y, rotated with the footprint
            rot = pose[2]
            cut = Box(W, H, (z_lid_top - z_split) + 2).rotate(Axis.Z, rot).moved(
                Location((ex, ey, (z_split + z_lid_top) / 2)))
        base = base - cut
        lid = lid - cut
        cutouts.append(dict(name=name, ref=ref, kind=c["kind"], face_local=c["face"], axis_local=c["axis"],
                            expected_face=[ex, ey, ez], expected_axis=axis, aperture=[W, H],
                            envelope=c["envelope"], advisory_envelope=c["advisory_envelope"], note=c["note"],
                            design_pose=pose))
    screws = {}
    for name, b in bosses.items():
        head = Cylinder(p["SCREW_HEAD_D"] / 2, p["SCREW_HEAD_H"]).moved(
            Location((b["x"], b["y"], z_top + p["SCREW_HEAD_H"] / 2)))
        shank = Cylinder(p["SCREW_D"] / 2, p["SCREW_LEN"]).moved(Location((b["x"], b["y"], z_top - p["SCREW_LEN"] / 2)))
        screws["screw_" + name] = head + shank

    def one_solid(shape, label):
        s = shape.solids()
        sol = s[0] if len(s) == 1 else Compound(s)
        sol.label = label
        return sol

    children = [one_solid(base, "base"), one_solid(lid, "lid")] + [one_solid(s, n) for n, s in sorted(screws.items())]
    asm = Compound(children=children)
    asm.label = "enclosure_pdtap"
    spec = dict(
        _doc="Enclosure description for tools/mech/fitcheck.py. Enclosure frame: X = kicad_x - %.3f, Y = -(kicad_y - "
             "%.3f), Z = 0 at the inner floor; mm, degrees." % (cx, cy),
        name="enclosure_pdtap", step="enclosure_pdtap.step", params=p, tallest_from=tallest_label,
        board_centre_kicad=[cx, cy],
        bodies=dict(base="base: floor, walls up to z_split, bosses", lid="lid: walls from z_split, top plate",
                    screws="screw_<hole>: M2.5 pan head + shank (checked against parts and copper, not against "
                           "the boss it threads into)"),
        z=dict(floor=0.0, board_seat=z_seat, board_top=z_top, split=z_split, ceiling=z_ceil, lid_top=z_lid_top),
        cavity=[iw, ih], outside=[ow, oh, z_lid_top + p["FLOOR_T"]],
        bosses=bosses,
        screws=dict(d=p["SCREW_D"], head_d=p["SCREW_HEAD_D"], head_h=p["SCREW_HEAD_H"],
                    head_keepout_r=p["SCREW_HEAD_D"] / 2 + p["HEAD_KEEPOUT_MARGIN"],
                    boss_keepout_r=p["BOSS_OD"] / 2 + p["BOSS_KEEPOUT_MARGIN"],
                    hole_edge_copper_clr=p["HOLE_EDGE_COPPER_CLR"], head_allowed_nets=HEAD_ALLOWED_NETS, boss_allowed_nets=BOSS_ALLOWED_NETS),
        cutouts=cutouts,
        tolerances=dict(min_clearance=p["MIN_CLEARANCE"], lid_min_gap=p["LID_MIN_GAP"], face_mm=p["FACE_TOL_MM"],
                        face_deg=p["FACE_TOL_DEG"], hole_mm=p["HOLE_TOL_MM"]),
    )
    return asm, spec


def main():
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--mech", default=os.path.join(here, "..", "..", "designs", "pdtap", "mech.json"))
    ap.add_argument("--out", default=os.path.join(here, "out"))
    ap.add_argument("--board-step")
    ap.add_argument("--set", action="append", default=[])
    a = ap.parse_args()
    p = dict(P)
    for kv in a.set:
        k, v = kv.split("=", 1)
        if k not in p:
            sys.exit("unknown parameter " + k)
        p[k] = float(v)
    label = "parameter TALLEST_PART_H"
    if a.board_step:
        h, who = tallest_from_step(a.board_step)
        p["TALLEST_PART_H"] = round(h, 3)
        label = "measured from %s: %s" % (os.path.basename(a.board_step), who)
    mech = json.load(open(a.mech))
    asm, spec = build(mech, p, label)
    os.makedirs(a.out, exist_ok=True)
    from build123d import export_step
    export_step(asm, os.path.join(a.out, "enclosure_pdtap.step"))
    json.dump(spec, open(os.path.join(a.out, "enclosure_pdtap.spec.json"), "w"), indent=1)
    z = spec["z"]
    print("enclosure %.1f x %.1f x %.1f mm outside; board top z=%.2f, lid ceiling z=%.2f (tallest %.2f + margin %.2f, %s)"
          % (spec["outside"][0], spec["outside"][1], spec["outside"][2], z["board_top"], z["ceiling"],
             p["TALLEST_PART_H"], p["LID_MARGIN"], label))
    print("cut-outs:", ", ".join(c["name"] for c in spec["cutouts"]))


if __name__ == "__main__":
    main()
