"""Run ngspice in batch mode on a deck and read results.

A deck reports results with control-block lines of the form   echo "RESULT name=value"
(use $&vector for a scalar vector). Everything else ngspice prints is kept for the log. A deck that prints no RESULT
line, or a RESULT that is not a number, is an error: a broken deck must fail loudly, never read as a pass.
"""
import os, re, shutil, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor

NGSPICE = os.environ.get("NGSPICE", "ngspice")
_RES = re.compile(r"^RESULT\s+([A-Za-z_][A-Za-z0-9_]*)=(\S+)")


class SimError(RuntimeError):
    pass


def have_ngspice():
    return shutil.which(NGSPICE) is not None


def version():
    out = subprocess.run([NGSPICE, "-v"], capture_output=True, text=True).stdout
    m = re.search(r"ngspice-(\S+)", out)
    return m.group(1) if m else "unknown"


def run(deck, timeout=120, keep=None, files=()):
    """Run one deck. Returns (results dict name -> float or None, log text). Values ngspice cannot measure (a .meas
    that found no crossing) come back as None, never as a number. files: names the deck writes with wrdata; their
    numeric columns come back in results["_files"][name] as a list of rows."""
    if not have_ngspice():
        raise SimError("ngspice not found (apt-get install ngspice, or set NGSPICE)")
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "deck.cir")
        open(p, "w").write(deck)
        r = subprocess.run([NGSPICE, "-b", p], capture_output=True, text=True, timeout=timeout, cwd=d)
        data = {}
        for f in files:
            fp = os.path.join(d, f)
            if not os.path.exists(fp):
                raise SimError("deck did not write %s; ngspice said:\n%s" % (f, "\n".join((r.stdout + r.stderr).splitlines()[-25:])))
            data[f] = [[float(x) for x in l.split()] for l in open(fp) if l.strip() and not l.lstrip()[0].isalpha()]
    log = r.stdout + "\n" + r.stderr
    if keep:
        os.makedirs(os.path.dirname(keep) or ".", exist_ok=True)
        open(keep, "w").write(deck + "\n* ---- ngspice output ----\n" + "\n".join("* " + l for l in log.splitlines()))
    res = {}
    for line in r.stdout.splitlines():
        m = _RES.match(line.strip())
        if m:
            v = m.group(2)
            try:
                res[m.group(1)] = float(v)
            except ValueError:
                res[m.group(1)] = None          # e.g. a measure that failed prints its own name or nothing
    fatal = [l for l in log.splitlines() if re.search(r"(?i)\berror\b|singular matrix|timestep too small|no such vector", l)
             and "measure" not in l.lower()]
    if re.search(r"(?i)transient op started", log) and "\nop" in deck:
        # gmin and source stepping failed and ngspice fell back to a transient 'op': it is not a DC solution
        raise SimError("no DC operating point (ngspice fell back to a transient op); the model or a corner is not sane")
    if not res:
        raise SimError("deck printed no RESULT line; ngspice said:\n" + "\n".join(log.splitlines()[-25:]))
    if fatal:
        raise SimError("ngspice reported errors:\n" + "\n".join(fatal[:10]))
    if files:
        res["_files"] = data
    return res, log


def run_many(decks, workers=None, timeout=120, keep_dir=None, files=()):
    """Run several decks in parallel: list of (name, deck) -> dict name -> (results, log) or SimError."""
    workers = workers or max(1, (os.cpu_count() or 2))
    out = {}
    def one(item):
        name, deck = item
        try:
            return name, run(deck, timeout, os.path.join(keep_dir, name + ".cir") if keep_dir else None, files)
        except (SimError, subprocess.TimeoutExpired) as e:
            return name, e
    with ThreadPoolExecutor(workers) as ex:
        for name, r in ex.map(one, decks):
            out[name] = r
    return out
