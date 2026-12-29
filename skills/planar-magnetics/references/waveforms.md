# Volt-seconds and currents by topology

For these topologies `op.json` can simply name the converter (see `wind.py`'s header). This page is for sizing by hand and for anything else.

T = period, D = duty of the main switch, n = Np/Ns, Lm seen from the primary. Currents go into `op.json` as [t/T, A] corners, positive into the
first pin (dot). Add two corners 0.002 apart for a step. Give `volts` the same way (V instead of A), or `Vs_pp`, the peak-to-peak volt-seconds on a named winding.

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

A third winding takes its share: flyback secondary current is (Np x Im - Nb x Ib) / Ns. `wind.py` gives a bias winding a flat current during the off time; the real one is a spike.
Core loss follows dB/dt: flux that moves only in part of the period costs more (1.67 times at 46 % total duty). `loss` does this from the volts.

Leakage: in hard-switched parts the energy 1/2 Llk I^2 f goes into the clamp or snubber: compute it and add it to the loss budget. The figure from `solve` holds only the turns;
take the one from `drawn.sh`. The board's loop from the tabs to the switches adds some nH and, on a 1-turn secondary, can be larger than the winding's own.

## A bias winding over a wide input range

| Rectifier | Voltage on the winding (Nb turns) | Over a 2 : 1 input |
|---|---|---|
| Flyback, off-time | Vout x Nb/Ns | constant; rises with leakage spikes and light output load |
| Forward, on-time peak | Vin x Nb/Np | follows the input, 2 : 1 |
| Forward, off-time peak | Vin D/(1-D) x Nb/Np | falls as input rises |
| Forward, on-time through a choke and freewheel diode | Vout x Nb/Ns | constant while the choke current flows; add a clamp for light load |

All vanish when the output is off: the controller needs a start-up supply.
