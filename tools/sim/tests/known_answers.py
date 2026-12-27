"""Known-answer tests: every model and check has at least one case with a closed-form answer, so a broken deck, a
sign error or a silently ignored parameter fails here instead of passing a design. Each tests/ka_*.py module has
CASES = [(name, fn)], fn() -> (ok: bool, message: str)."""
import importlib, os, pkgutil, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    sys.path.insert(0, os.path.dirname(HERE))
    n_fail, n = 0, 0
    for m in sorted(x.name for x in pkgutil.iter_modules([HERE]) if x.name.startswith("ka_")):
        mod = importlib.import_module("tests." + m)
        for name, fn in mod.CASES:
            n += 1
            t0 = time.time()
            try:
                ok, msg = fn()
            except Exception as e:                 # a crash is a failure, with its message
                ok, msg = False, "%s: %s" % (type(e).__name__, e)
            n_fail += not ok
            print("%-4s %-14s %-40s %5.1fs  %s" % ("ok" if ok else "FAIL", m[3:], name, time.time() - t0, msg))
    print("selftest: %d of %d passed" % (n - n_fail, n))
    return 1 if n_fail else 0
