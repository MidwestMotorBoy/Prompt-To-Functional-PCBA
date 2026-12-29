# Volt-seconds and currents by topology

T = period, D = duty of the main switch, n = Np/Ns, Lm seen from the primary. Currents go into `op.json` as [t/T, A] corners, positive into the
first pin (dot). Add two corners 0.002 apart for a step. `Vs_pp` is the peak-to-peak volt-seconds on the named winding.

| Topology | Volt-seconds (peak to peak) | Lm | Primary | Secondary |
|---|---|---|---|---|
| Buck inductor | Vout (1-D) T | L sets ripple = Vs/L | Iout +- ripple/2, triangle | none |
| Boost inductor | Vin D T | same | Iin +- ripple/2 | none |
| Flyback (dots wired opposite; as entered here BOTH currents are positive) | Vin D T | small, stores the energy | ramp Ipk-dI to Ipk during D, then 0 | 0 during D, then n Ipk falling to n (Ipk-dI) |
| Forward, active clamp forward | Vin D T | large, no gap or a few um | Iout/n during D, plus small ramp | -Iout during D, else 0 |
| Push-pull, half and full bridge, hard switched | Vpri D T, D = one pulse | large, centre zero | +Iout/n, 0, -Iout/n, 0 | opposite sign, n times larger; centre tap: each half takes one pulse, and half of Iout each in the dead times |
| LLC half bridge | about n (Vout+Vf) T/2 at resonance | 3 to 8 times Lr | sine of Iout pi/(2n) peak plus Lm triangle | half sines of Iout pi/2 peak, one per half, opposite sign |

Flyback: `Lm Ipk = Vs + valley`, power `P = 1/2 Lm (Ipk^2 - Ivalley^2) f`. RMS follows from the corners; do not hand-compute it, `loss` prints it.
Half bridge with a series capacitor: Vpri = Vin/2. Full bridge: Vpri = Vin.
Check for all isolated types: Np x Ip + Ns x Is (signed) is the magnetising current x Np at every instant.

Leakage: in hard-switched parts the energy 1/2 Llk I^2 f goes into the clamp or snubber: compute it and add it to the loss budget. Leakage includes only the winding;
the board's loop from the tabs to the switches adds some nH and, on a 1-turn secondary, can be larger than the winding's own.
