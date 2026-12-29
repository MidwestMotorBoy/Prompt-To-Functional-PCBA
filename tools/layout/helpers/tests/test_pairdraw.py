"""pairdraw: both lines from a centre line, vias at layer changes, crossover when the pads mirror"""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); TOOL = os.path.join(HERE, "..", "pairdraw.py")


def run(tmp, spec, pads, *flags):
    d = dict(pads=[dict(ref=r, num=n, net=net, x=x, y=y, shapes={"F.Cu": {}}) for r, n, net, x, y in pads])
    json.dump(d, open(os.path.join(tmp, "cu.e.json"), "w"))
    open(os.path.join(tmp, "spec.txt"), "w").write(spec)
    return subprocess.run([sys.executable, TOOL, str(tmp), os.path.join(tmp, "spec.txt")] + list(flags), capture_output=True, text=True)


PADS = [("U1", "1", "DP", 10.0, 10.0), ("U1", "2", "DM", 10.5, 10.0), ("J1", "1", "DP", 10.0, 30.0), ("J1", "2", "DM", 12.0, 30.0)]


def test_straight_pair_on_pad_layer(tmp_path):
    r = run(tmp_path, "pair DP DM from=U1.1/U1.2 to=J1.1/J1.2 F.Cu 10.25,11 10.25,20 11,21 11,29\n", PADS)
    assert r.returncode == 0, r.stderr
    assert "vias 0 and 0" in r.stdout and "crossover" not in r.stdout
    tr = [l for l in r.stdout.splitlines() if l.startswith("track")]
    assert all(" F.Cu 0.250 " in l for l in tr)          # default class width when no .kicad_pro


def test_layer_change_makes_a_via_pair(tmp_path):
    r = run(tmp_path, "pair DP DM from=U1.1/U1.2 to=J1.1/J1.2 F.Cu 10.25,11 10.25,18 B.Cu 10.25,25 F.Cu 10.25,26 11,27 11,29\n", PADS)
    assert r.returncode == 0, r.stderr
    assert "vias 2 and 2" in r.stdout
    assert "via GND" in r.stdout                          # a stitch via beside each via pair


def test_mirrored_pads_need_the_other_layer(tmp_path):
    mir = PADS[:2] + [("J1", "1", "DP", 12.0, 30.0), ("J1", "2", "DM", 10.0, 30.0)]
    r = run(tmp_path, "pair DP DM from=U1.1/U1.2 to=J1.1/J1.2 F.Cu 10.25,11 10.25,20 11,21 11,29\n", mir)
    assert r.returncode != 0 and "other layer" in (r.stderr + r.stdout)
    r = run(tmp_path, "pair DP DM from=U1.1/U1.2 to=J1.1/J1.2 F.Cu 10.25,11 10.25,14 B.Cu 10.25,20 11,21 11,28\n", mir)
    assert r.returncode == 0, r.stderr
    assert "crossover at the far end" in r.stdout and "vias 2 and 2" in r.stdout


def test_write_replaces_the_pairs_block(tmp_path):
    open(os.path.join(tmp_path, "copper.txt"), "w").write("track GND F.Cu 0.3 0,0 1,1\n")
    for _ in range(2): r = run(tmp_path, "pair DP DM from=U1.1/U1.2 to=J1.1/J1.2 F.Cu 10.25,11 10.25,20 11,21 11,29\n", PADS, "--write")
    txt = open(os.path.join(tmp_path, "copper.txt")).read()
    assert txt.count("# pairdraw DP/DM") == 1 and txt.startswith("track GND")
