"""thermal_param.py --kfr4=<W/mK> --kcu=<W/mK> <thermal.py arguments...>
Runs tools/copper/thermal.py's own main() with its two material constants set (K_FR4, K_CU), for the calibration's
spreading-factor fit. With the defaults (0.3, 385) it is the kit's model exactly; nothing else is changed."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "copper"))
import thermal
a = [x for x in sys.argv[1:] if not (x.startswith("--kfr4=") or x.startswith("--kcu="))]
for x in sys.argv[1:]:
    if x.startswith("--kfr4="): thermal.K_FR4 = float(x[7:])
    if x.startswith("--kcu="): thermal.K_CU = float(x[6:])
sys.argv = [thermal.__file__] + a
thermal.main()
