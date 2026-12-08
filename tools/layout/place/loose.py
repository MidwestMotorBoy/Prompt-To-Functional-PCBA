"""loose.py <run dir | dc.json> [...]: power pads the planned copper does not reach although their terminal counts as
joined. dc.json marks a terminal joined when ANY of its pads reaches the source and lists the others under
pads_not_joined; power_open does not show them. A chip with two pad groups on one net (the PD controllers: VBUS pad 23
is the PPHV switch output, pad 32 the PP5V switch output) can so lose a whole power path to a 0.2 mm track.
One line per such terminal; exit 1 when any is found. Looks for dc.json, cu.dc.json or the newest *.dc.json in a
run folder. (Team B's loose.py.)"""
import sys, json, os, glob
bad = 0
for run in sys.argv[1:]:
    f = run
    if os.path.isdir(run):
        c = [os.path.join(run, n) for n in ("dc.json", "cu.dc.json")] + sorted(glob.glob(os.path.join(run, "*.dc.json")), key=os.path.getmtime, reverse=True)
        f = next((x for x in c if os.path.exists(x)), None)
        if not f: print("%s: no dc.json" % run); bad += 1; continue
    d = json.load(open(f)); nets = d.get("nets", d); here = 0
    for n, v in nets.items():
        if not isinstance(v, dict): continue
        for t in v.get("terminals", []):
            if t.get("pads_not_joined"):
                bad += 1; here += 1
                print("%s: %s at %s: pads not joined %s (%s A terminal, joined by its other pads at %s mohm)" % (
                    f, n, t["ref"], t["pads_not_joined"], t.get("current_a"), t.get("R_mohm")))
    if not here: print("%s: every pad of every joined power terminal is on planned copper" % f)
sys.exit(1 if bad else 0)
