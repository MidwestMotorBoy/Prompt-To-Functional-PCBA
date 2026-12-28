"""designs/pdtap/top.py with a code change, for the reconcile tests.
usage: pdtap_variant.py <outdir> <variant>   variant: base | add_cap | add_pullup | remove | add_remove
  add_cap    : + C406 100n on 3V3 next to C404 (serves U402.VDD)
  add_pullup : + R405 10k pull-up from 3V3 to BTN (a part with no template)
  remove     : - C405 (NRST cap)
  add_remove : add_pullup and remove together
The design file is read and patched as text; nothing in designs/ is changed."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
R = os.path.join(HERE, "../../..")
sys.path.insert(0, os.path.join(R, "spikes/01-blocks-as-code/design"))
src = open(os.path.join(R, "designs/pdtap/top.py")).read()
out, v = sys.argv[1], sys.argv[2]
C404 = '        C("C404", "100n 50V", "0603", v3v3, gnd, serves="U402.VDD", LCSC="C14663", MPN="CC0603KRX7R9BB104")\n'
C405 = '        C("C405", "100n 50V", "0603", nrst, gnd, serves="U402.NRST", LCSC="C14663", MPN="CC0603KRX7R9BB104")\n'
R402 = '        R("R402", "4.7k", "0603", v3v3, sda, LCSC="C23162", MPN="0603WAF4701T5E")\n'
for s in (C404, C405, R402): assert s in src, s
if v == "add_cap":
    src = src.replace(C404, C404 + C404.replace("C404", "C406"))
if v in ("add_pullup", "add_remove"):
    src = src.replace(R402, R402 + '        R("R405", "10k", "0603", v3v3, btn, LCSC="C25804", MPN="0603WAF1002T5E")\n')
if v in ("remove", "add_remove"):
    src = src.replace(C405, "")
sys.argv = ["top.py", out]
exec(compile(src, "pdtap_top_" + v, "exec"), {"__name__": "__main__"})
