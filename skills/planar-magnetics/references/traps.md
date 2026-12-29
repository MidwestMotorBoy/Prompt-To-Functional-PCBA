# Mistakes already made

1. A pour shorted a turn; KiCad's rule check passed. Only `short_check.py` and a zoomed picture show it.
2. KiCad silently gives a via the net of whatever copper it touches. Compare via nets before and after the fill and stop on a change.
3. Simulations used perfect windings. Put the solved L, leakage and ohms back into the converter simulation and look again.
4. Low ripple hides a bad AC ratio, and a good AC ratio hides thin copper. Compare total watts only.
5. The eddy currents in the copper lower inductance (about 8 % at 2 MHz with 3 turns). `solve` gives the static value.
6. Changing from 2 oz to 1 oz inside raised transformer loss from 3.1 to 4.4 W. Fix the stack-up before the turns.
7. The rest of the converter moved with the transformer: rectifier gate charge x frequency went over the driver's supply limit, and snubber and gate resistors went over their wattage.
   Recheck both after every change of frequency or FET.
8. A 2-D window model misses the fringing at the core's ends (AL 79 against 100 on the small E14). Use the 3-D figure in `solve` or the maker's.
9. An open or unused winding still heats: its copper carries eddy currents. `loss` includes it if the layer is in the spec.
10. Core loss typical against limit is a factor of two. A design that needs the typical figure is not finished.
11. The sourcing gate reports the wound part as "FAIL" because cores have no LCSC number. Expected; buy cores separately and say so in the order notes.
