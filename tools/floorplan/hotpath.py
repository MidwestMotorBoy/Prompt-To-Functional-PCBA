"""The switch of a hot loop, as the circuit code declares it in `switch_pins`, and loop names.

`switch_pins` lists the pins the loop current passes through, from the supply net to the return net, in order. Two
pins of one part one after the other are that part's way in and way out:

  one package (a converter IC, a dual FET):   ["U204.VIN", "U204.PGND"]          ["Q401.D1", "Q401.S2"]
  a discrete half bridge with a low-side shunt: ["Q201.D", "Q201.S", "Q202.D", "Q202.S", "R207.1", "R207.2"]
  a non-synchronous buck (IC plus catch diode): ["U301.VIN", "U301.SW", "D301.K", "D301.A"]

The first part is "the switch" for every rule that needs one part (its limits file, its package); the parts after it
are conducting during the edge. The nets between the parts (the switch node, the source-to-shunt net) are part of
the loop.
"""


def parts(switch_pins):
    """switch_pins -> [(ref, [pin names in order])], one entry per part along the path."""
    out = []
    for t in switch_pins:
        r, p = t.split(".", 1)
        if out and out[-1][0] == r: out[-1][1].append(p)
        else: out.append((r, [p]))
    return out


def path(switch_pins):
    """[(ref, pin in, pin out)] along the loop; one entry for a one-package switch. ValueError for a list that is not a
    path (a part named with one pin only in a path of several parts)."""
    ps = parts(switch_pins)
    if len(ps) == 1:
        r, pins = ps[0]
        return [(r, pins[0], pins[-1])]
    bad = [r for r, pins in ps if len(pins) != 2]
    if bad:
        raise ValueError("switch_pins %s: in a switch of several parts each part is named with two pins, its way in and its way out "
                         "(e.g. [\"Q1.D\", \"Q1.S\", \"Q2.D\", \"Q2.S\", \"R1.1\", \"R1.2\"]); %s %s one" % (switch_pins, ", ".join(bad), "has" if len(bad) == 1 else "have"))
    return [(r, pins[0], pins[1]) for r, pins in ps]


def is_chain(hl):
    return len(parts(hl["switch_pins"])) > 1


def refs(hl):
    """the parts of the switch path, first one first"""
    return [r for r, _ in parts(hl["switch_pins"])]


def supply_pin(hl):
    return hl["switch_pins"][0]


def return_pin(hl):
    return hl["switch_pins"][-1]


def name_matches(sel, name):
    """a loop selector (command line, HOT_LOOPS): the full name, or a part of it that starts and ends at a word or '/'
    boundary and ends the name or a '/' part ("HL_IN", "Port 1/HL_IN", "USB Port 1" all select "USB Port 1/HL_IN").
    Never a plain substring: HL_B does not select HL_BUCK, Port 1 does not select Port 10."""
    import re
    return sel == name or re.search(r"(?:^|[/ ])" + re.escape(sel) + r"(?:$|/)", name) is not None
