#!/usr/bin/env python3
"""Spike 09 tests: does the drawer keep a person's tidy-up across rebuilds (DRAW_KEEP)?

usage: run_tests.py <scratch dir> [--jobs 4]
Needs SYMBOL_DIRS (KiCad 10 symbols), docker image kicad/kicad:10.0.9 (run with sudo), pdftoppm.

Cases
  rail (spike-08 3V3 rail, 10 parts): tidy-up by text edit (tools/tidy.py, the same moves as spike 08), then each code
    change drawn with DRAW_KEEP from the tidied sheet, from the untouched generated sheet, and from the tidied sheet
    after KiCad re-saved it in its own format (kicad-cli sch upgrade --force). Plus: no code change (idempotent), add
    then remove again (round trip), a careless move (symbol shifted without its wires), a corrupt previous sheet
    (must fall back to a full redraw, loudly), and the drawer without DRAW_KEEP (what happens today).
  pdtap (designs/pdtap, 60 parts on 4 sheets): MCU sheet tidied (5 parts, 1 label), then add a cap, add a pull-up,
    remove a cap, add + remove.
Every case: KiCad's netlist of the result compared by pin groups with the code's netlist.json, ERC, a PNG of the sheet.
Writes <scratch>/results.json, <scratch>/results.md and PNGs under <scratch>/png/.
"""
import collections, json, os, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "tools")
D = os.path.abspath(os.path.join(HERE, "../01-blocks-as-code/design"))
REPO = os.path.abspath(os.path.join(HERE, "../.."))
sys.path.insert(0, T)
sys.path.insert(0, D)
from sch_diff import diff
import reconcile

SCR = os.path.abspath(sys.argv[1])
JOBS = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 4
IMG = "kicad/kicad:10.0.9"
RAIL_TIDY = ["C207=0,5.08", "C206=0,7.62", "label:SW_3V3#0=0,-5.08", "label:3V3_SLEEP#0=-7.62,0", "label:PACK_P#1=-7.62,0"]
PD_TIDY = ["D401=-25.4,-12.7", "D402=-38.1,-12.7", "J402=0,-7.62", "C403=0,5.08", "SW401=-5.08,0", "label:5V#0=-5.08,0"]


def sh(cmd, env=None, cwd=None):
    r = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, env=env, cwd=cwd)
    return r.returncode, r.stdout + r.stderr


def netlist(kind, out, v):
    script = {"rail": "variants/rail_top.py", "pdtap": "variants/pdtap_variant.py"}[kind]
    rc, o = sh(["python3", os.path.join(HERE, script), out, v]); assert rc == 0, o
    return os.path.join(out, "netlist.json")


def draw(build, out, project, keep=None):
    env = dict(os.environ); env.pop("DRAW_KEEP", None)
    if keep: env["DRAW_KEEP"] = keep
    shutil.rmtree(out, ignore_errors=True)
    rc, o = sh(["python3", os.path.join(D, "draw.py"), build, out, project], env=env, cwd=D); assert rc == 0, o
    return o


def tidy(src_dir, dst_dir, sheet, moves):
    shutil.rmtree(dst_dir, ignore_errors=True); shutil.copytree(src_dir, dst_dir)
    rc, o = sh(["python3", os.path.join(T, "tidy.py"), f"{src_dir}/{sheet}", f"{dst_dir}/{sheet}"] + moves); assert rc == 0, o


def kicad_resave(d, sheets):
    rc, o = sh(f'sudo docker run --rm -u 0 -v "{d}":/w -w /w {IMG} sh -c "'
               + "; ".join(f"kicad-cli sch upgrade --force {s} >/dev/null" for s in sheets) + '; chmod -R a+rw /w"')
    assert rc == 0, o


def kicad(d, project, code, png, page):
    """KiCad netlist (pin groups vs code), ERC counts, PNG of one page."""
    for f in os.listdir(d):
        if f.endswith((".net", ".pdf", ".erc.json")) or f.endswith(".kicad.json"): os.remove(os.path.join(d, f))
    sh(f'sudo docker run --rm -u 0 -v "{d}":/w -w /w {IMG} sh -c "kicad-cli sch export netlist --format kicadsexpr -o {project}.net '
       f'{project}.kicad_sch >/dev/null 2>&1; kicad-cli sch erc --format json --severity-all -o {project}.erc.json {project}.kicad_sch '
       f'>/dev/null 2>&1; kicad-cli sch export pdf -o {project}.pdf {project}.kicad_sch >/dev/null 2>&1; chmod a+rw /w/*"')
    sh(["python3", os.path.join(T, "netlist_truth.py"), f"{d}/{project}.net", f"{d}/{project}.kicad.json"])
    rc, o = sh(["python3", os.path.join(T, "pin_compare.py"), code, f"{d}/{project}.kicad.json"])
    m = re.search(r"(\d+) differences", o)
    erc = collections.Counter()
    try:
        for s in json.load(open(f"{d}/{project}.erc.json")).get("sheets", []):
            for v in s.get("violations", []): erc[(v["severity"], v["type"])] += 1
    except (OSError, ValueError):
        pass
    if png:
        sh(["pdftoppm", "-png", "-r", "90", "-f", str(page), "-l", str(page), "-singlefile", f"{d}/{project}.pdf", png[:-4]])
    return dict(conn_diffs=int(m.group(1)) if m else None, conn_log=o.strip().splitlines()[1:6], erc={f"{k[0]}:{k[1]}": n for k, n in erc.items()})


def dangling(path):
    """Wire ends and labels joined to nothing, and junctions with fewer than 3 branches (our reduction, KiCad's rules)."""
    _, _, _, items = reconcile.load(open(path).read())
    net = reconcile.Net(items)
    ends = labels = junc = 0
    for i, it in enumerate(items):
        if it.kind == "wire": ends += sum(1 for p in it.pts if not reconcile.attached(net, i, p))
        elif it.kind == "label": labels += 0 if reconcile.attached(net, i, it.pts[0]) else 1
        elif it.kind == "junction": junc += 1 if reconcile.junction_arity(net, i) < 3 else 0
    return dict(wire_ends=ends, labels=labels, junctions=junc)


def sheets_diff(a_dir, b_dir, sheets):
    out = dict(parts_moved=0, moved=[], refdes_changed=[], other_moved_or_deleted=0, parts_added=[], parts_removed=[], existing=0)
    for s in sheets:
        if not os.path.exists(f"{b_dir}/{s}"): continue
        d = diff(f"{a_dir}/{s}", f"{b_dir}/{s}")
        out["parts_moved"] += d["parts_moved"]; out["moved"] += d["moved"]; out["refdes_changed"] += d["refdes_changed"]
        out["other_moved_or_deleted"] += d["other_moved_or_deleted"]; out["parts_added"] += d["parts_added"]
        out["parts_removed"] += d["parts_removed"]; out["existing"] += d["parts_before"] - len(d["parts_removed"])
    return out


def tidy_kept(base, tid, after):
    rc, o = sh(["python3", os.path.join(T, "tidy_kept.py"), base, tid, after])
    p = re.search(r"parts kept: (\d+)/(\d+)", o); q = re.search(r"other items kept: (\d+)/(\d+)", o)
    return dict(parts=(int(p.group(1)), int(p.group(2))), other=(int(q.group(1)), int(q.group(2))), text=o.strip())


def careless(src, dst, ref, dx, dy):
    """Move one symbol (with its fields) by text, leaving its wires where they were."""
    text = open(src).read()
    for h, c in reconcile.top_spans(text):
        if h == "symbol" and f'(reference "{ref}")' in c:
            new = re.sub(r"\((at|xy) (-?[\d.]+) (-?[\d.]+)", lambda m: f"({m.group(1)} {round(float(m.group(2)) + dx, 2)} {round(float(m.group(3)) + dy, 2)}", c)
            text = text.replace(c, new); break
    open(dst, "w").write(text)


def mutate(build, out):
    """A code change made on netlist.json itself: add a 100n cap from the first power net of the busiest block to GND,
    and remove that block's last two-pad R or C that no drawing template names. Returns (page of that block, text)."""
    shutil.rmtree(out, ignore_errors=True); shutil.copytree(build, out)
    d = json.load(open(f"{out}/netlist.json")); cons = json.load(open(f"{out}/constraints.json"))
    comps, nets = d["comps"], d["nets"]
    order = sorted(comps, key=lambda r: comps[r].get("order", 0))
    blocks = []
    for r in order:
        if comps[r]["block"] not in blocks: blocks.append(comps[r]["block"])
    templ = set()
    for t in cons.get("draw", {}).values():
        for v in t.values():
            if isinstance(v, list): templ.update(x for x in v if isinstance(x, str))
            elif isinstance(v, str): templ.add(v)
    pads = collections.Counter(r for n in nets.values() for r, _ in n)
    blk = max(blocks, key=lambda b: sum(1 for r in comps if comps[r]["block"] == b))
    cand = [r for r in order if comps[r]["block"] == blk and comps[r]["lib"] in ("Device:R", "Device:C") and r not in templ and pads[r] == 2]
    gone = cand[-1]
    power = [n for n, k in cons.get("nets", {}).items() if k.get("kind") == "power" and n != "GND" and
             any(comps[r]["block"] == blk for r, _ in nets.get(n, []))]
    pn = sorted(power)[0]
    capref = next(r for r in order if comps[r]["lib"] == "Device:C" and comps[r]["block"] == blk)
    new = "C" + str(max(int(re.sub(r"\D", "", r) or 0) for r in comps if r.startswith("C")) + 1)
    comps[new] = dict(comps[capref], order=comps[gone].get("order", 0), value="100n 50V")
    nets[pn].append([new, "1"]); nets["GND"].append([new, "2"])
    del comps[gone]
    for n in list(nets): nets[n] = [x for x in nets[n] if x[0] != gone]
    json.dump(d, open(f"{out}/netlist.json", "w"), indent=1)
    return blocks.index(blk) + 2, f"add {new} on {pn}, remove {gone} ({blk})"


def main():
    os.makedirs(SCR, exist_ok=True); os.makedirs(f"{SCR}/png", exist_ok=True)
    cases = []          # dict(name, design, start, start_dir, out, code, project, page, sheet, tidy)
    logs = {}
    # ---------------- rail ----------------
    R = f"{SCR}/rail"
    base_b = f"{R}/base"; netlist("rail", base_b, "base"); draw(base_b, f"{R}/gen", "rail")
    tidy(f"{R}/gen", f"{R}/tidy", "3v3_rail.kicad_sch", RAIL_TIDY)
    shutil.rmtree(f"{R}/tidy_kicad", ignore_errors=True); shutil.copytree(f"{R}/tidy", f"{R}/tidy_kicad")
    kicad_resave(f"{R}/tidy_kicad", ["rail.kicad_sch", "3v3_rail.kicad_sch"])
    rail = dict(design="rail", project="rail", page=2, sheets=["3v3_rail.kicad_sch"], base=f"{R}/gen")
    for v in ["add", "pullup", "remove", "rename", "rewire"]:
        b = f"{R}/{v}"; code = netlist("rail", b, v)
        for start, sd in (("tidy", f"{R}/tidy"), ("generated", f"{R}/gen"), ("tidy, KiCad-saved", f"{R}/tidy_kicad")):
            tag = {"tidy": "t", "generated": "g", "tidy, KiCad-saved": "k"}[start]
            out = f"{R}/{v}_{tag}"; logs[out] = draw(b, out, "rail", keep=sd)
            cases.append(dict(rail, name=f"rail {v}", change=v, start=start, start_dir=sd, out=out, code=code, keep=True))
        out = f"{R}/{v}_redraw"; draw(b, out, "rail")
        cases.append(dict(rail, name=f"rail {v}", change=v, start="tidy (redraw, no DRAW_KEEP)", start_dir=f"{R}/tidy", out=out, code=code, keep=False))
    # no change; round trip; careless move; corrupt previous sheet
    out = f"{R}/same_t"; logs[out] = draw(base_b, out, "rail", keep=f"{R}/tidy")
    cases.append(dict(rail, name="rail no change", change="none", start="tidy", start_dir=f"{R}/tidy", out=out, code=f"{base_b}/netlist.json", keep=True))
    out = f"{R}/roundtrip_t"; logs[out] = draw(base_b, out, "rail", keep=f"{R}/add_t")
    cases.append(dict(rail, name="rail add then remove", change="add C214, then remove it", start="tidy", start_dir=f"{R}/tidy", out=out,
                      code=f"{base_b}/netlist.json", keep=True))
    shutil.rmtree(f"{R}/careless", ignore_errors=True); shutil.copytree(f"{R}/tidy", f"{R}/careless")
    careless(f"{R}/tidy/3v3_rail.kicad_sch", f"{R}/careless/3v3_rail.kicad_sch", "C207", 7.62, 7.62)
    out = f"{R}/careless_t"; logs[out] = draw(base_b, out, "rail", keep=f"{R}/careless")
    cases.append(dict(rail, name="rail careless move", change="none (C207 moved without its wires)", start="careless", start_dir=f"{R}/careless",
                      out=out, code=f"{base_b}/netlist.json", keep=True))
    shutil.rmtree(f"{R}/corrupt", ignore_errors=True); shutil.copytree(f"{R}/tidy", f"{R}/corrupt")
    t = open(f"{R}/corrupt/3v3_rail.kicad_sch").read(); open(f"{R}/corrupt/3v3_rail.kicad_sch", "w").write(t[: len(t) // 2])
    out = f"{R}/corrupt_t"; logs[out] = draw(f"{R}/add", out, "rail", keep=f"{R}/corrupt")
    cases.append(dict(rail, name="rail corrupt previous sheet", change="add", start="corrupt", start_dir=f"{R}/tidy", out=out,
                      code=f"{R}/add/netlist.json", keep=True))
    # ---------------- pdtap ----------------
    P = f"{SCR}/pdtap"
    pb = f"{P}/base"; netlist("pdtap", pb, "base"); draw(pb, f"{P}/gen", "pdtap")
    tidy(f"{P}/gen", f"{P}/tidy", "mcu.kicad_sch", PD_TIDY)
    pd = dict(design="pdtap", project="pdtap", page=5, sheets=["pd_input.kicad_sch", "buck_5v.kicad_sch", "output.kicad_sch", "mcu.kicad_sch"],
              base=f"{P}/gen")
    for v in ["add_cap", "add_pullup", "remove", "add_remove"]:
        b = f"{P}/{v}"; code = netlist("pdtap", b, v)
        out = f"{P}/{v}_t"; logs[out] = draw(b, out, "pdtap", keep=f"{P}/tidy")
        cases.append(dict(pd, name=f"pdtap {v}", change=v, start="tidy", start_dir=f"{P}/tidy", out=out, code=code, keep=True))
        out = f"{P}/{v}_redraw"; draw(b, out, "pdtap")
        cases.append(dict(pd, name=f"pdtap {v}", change=v, start="tidy (redraw, no DRAW_KEEP)", start_dir=f"{P}/tidy", out=out, code=code, keep=False))
    # ---------------- all five designs: no change, and a netlist-level change (add a cap, remove a part) ----------------
    starts_extra = set()
    for dn in ["hbridge", "hvboost", "pdtap", "sensor", "usbdev"]:
        G = f"{SCR}/designs/{dn}"
        sd = os.environ["SYMBOL_DIRS"] + (os.pathsep + os.path.join(REPO, "designs", dn, "symbols") if os.path.isdir(os.path.join(REPO, "designs", dn, "symbols")) else "")
        env = dict(os.environ, SYMBOL_DIRS=sd, PYTHONPATH=D)
        rc, o = sh(["python3", "top.py", f"{G}/base"], env=env, cwd=os.path.join(REPO, "designs", dn)); assert rc == 0, o
        os.environ["SYMBOL_DIRS"], old_sd = sd, os.environ["SYMBOL_DIRS"]
        try:
            draw(f"{G}/base", f"{G}/gen", dn)
            sheets = sorted(f for f in os.listdir(f"{G}/gen") if f.endswith(".kicad_sch") and f != f"{dn}.kicad_sch")
            out = f"{G}/same"; logs[out] = draw(f"{G}/base", out, dn, keep=f"{G}/gen")
            info = dict(design=dn, project=dn, sheets=sheets, base=f"{G}/gen")
            page, what = mutate(f"{G}/base", f"{G}/mut")
            cases.append(dict(info, name=f"{dn} no change", change="none", start="generated", start_dir=f"{G}/gen", out=out,
                              code=f"{G}/base/netlist.json", keep=True, page=page))
            out = f"{G}/mut_g"; logs[out] = draw(f"{G}/mut", out, dn, keep=f"{G}/gen")
            cases.append(dict(info, name=f"{dn} {what}", change=what, start="generated", start_dir=f"{G}/gen", out=out,
                              code=f"{G}/mut/netlist.json", keep=True, page=page))
            starts_extra.add((f"{G}/gen", dn, f"{G}/base/netlist.json", page))
        finally:
            os.environ["SYMBOL_DIRS"] = old_sd
        for c in cases[-2:]: c["symdirs"] = sd
    # ---------------- KiCad checks, in parallel ----------------
    starts = {(f"{R}/gen", "rail", f"{base_b}/netlist.json", 2), (f"{R}/tidy", "rail", f"{base_b}/netlist.json", 2),
              (f"{R}/tidy_kicad", "rail", f"{base_b}/netlist.json", 2), (f"{R}/careless", "rail", f"{base_b}/netlist.json", 2),
              (f"{P}/gen", "pdtap", f"{pb}/netlist.json", 5), (f"{P}/tidy", "pdtap", f"{pb}/netlist.json", 5)}
    starts |= starts_extra
    jobs = [(d, p, c, f"{SCR}/png/{os.path.relpath(d, SCR).replace('/', '_')}.png", pg) for d, p, c, pg in sorted(starts)]
    jobs += [(c["out"], c["project"], c["code"], f"{SCR}/png/{os.path.relpath(c['out'], SCR).replace('/', '_')}.png", c["page"]) for c in cases]
    with ThreadPoolExecutor(JOBS) as ex:
        res = dict(zip([j[0] for j in jobs], ex.map(lambda j: kicad(*j), jobs)))
    # ---------------- measure ----------------
    rows = []
    for c in cases:
        k, k0 = res[c["out"]], res[c["start_dir"]]
        sd = sheets_diff(c["start_dir"], c["out"], c["sheets"])
        errs = lambda e: collections.Counter({t: n for t, n in e.items() if t.startswith("error:")})
        new_err = sum((errs(k["erc"]) - errs(k0["erc"])).values())
        dang = collections.Counter(); dang0 = collections.Counter()
        for s in c["sheets"]:
            if os.path.exists(f"{c['out']}/{s}"): dang.update(dangling(f"{c['out']}/{s}"))
            if os.path.exists(f"{c['start_dir']}/{s}"): dang0.update(dangling(f"{c['start_dir']}/{s}"))
        tk = None
        if c["start"].startswith("tidy") and c["start"] != "tidy, KiCad-saved":
            s = "3v3_rail.kicad_sch" if c["design"] == "rail" else "mcu.kicad_sch"
            tk = tidy_kept(f"{c['base']}/{s}", f"{c['start_dir']}/{s}", f"{c['out']}/{s}")
        elif c["start"] == "tidy, KiCad-saved":
            tk = tidy_kept(f"{c['base']}/3v3_rail.kicad_sch", f"{SCR}/rail/tidy/3v3_rail.kicad_sch", f"{c['out']}/3v3_rail.kicad_sch")
        log = logs.get(c["out"], "")
        rows.append(dict(name=c["name"], change=c["change"], start=c["start"], out=os.path.relpath(c["out"], SCR),
                         existing=sd["existing"], parts_moved=sd["parts_moved"], moved=sd["moved"], added=sd["parts_added"],
                         removed=sd["parts_removed"], other_moved_or_deleted=sd["other_moved_or_deleted"],
                         tidy_kept=tk, conn_diffs=k["conn_diffs"], conn_log=k["conn_log"], refdes_stable=not sd["refdes_changed"],
                         new_erc_errors=new_err, erc=k["erc"], dangling=dict(dang), dangling_start=dict(dang0),
                         fell_back="FULL REDRAW" in log, log=log.strip().splitlines(),
                         png=os.path.relpath(f"{SCR}/png/{os.path.relpath(c['out'], SCR).replace('/', '_')}.png", SCR)))
    json.dump(rows, open(f"{SCR}/results.json", "w"), indent=1)
    md = ["| Case | Start | Existing parts moved | Tidy kept (parts, other) | Connectivity = code | Refdes stable | New ERC errors | Dangling ends (wire ends, labels) |",
          "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        tk = f"{r['tidy_kept']['parts'][0]}/{r['tidy_kept']['parts'][1]}, {r['tidy_kept']['other'][0]}/{r['tidy_kept']['other'][1]}" if r["tidy_kept"] else "-"
        conn = "yes" if r["conn_diffs"] == 0 else f"NO ({r['conn_diffs']})"
        dg = f"{r['dangling'].get('wire_ends', 0)}, {r['dangling'].get('labels', 0)}"
        fb = " **fell back to full redraw**" if r["fell_back"] else ""
        md.append(f"| {r['name']} | {r['start']}{fb} | {r['parts_moved']} of {r['existing']} | {tk} | {conn} | {'yes' if r['refdes_stable'] else 'NO'} | "
                  f"{r['new_erc_errors']} | {dg} |")
    open(f"{SCR}/results.md", "w").write("\n".join(md) + "\n")
    print("\n".join(md))
    bad = [r["name"] + " / " + r["start"] for r in rows if r["conn_diffs"] != 0]
    if bad: print("CONNECTIVITY DIFFERS:", bad); sys.exit(1)


if __name__ == "__main__":
    main()
