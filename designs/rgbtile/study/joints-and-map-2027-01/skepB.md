# skepB
Simulated on my own netlist, W on mapwire's; generic transistors. Nothing measured.

**Pick: H's wiring, a transistor listener, W's self-limiting drive. $2.35 / $4.37 for 10 / 19 parks** (same cost model: W $2.11 / $3.89, H $1.44 / $2.51).

## Parts per park: 16 more, no loading fee
**Each side**
- Listen: lift the ground end of the 27k (R4k5). It goes to an MMBT3904 base (C20526) and through 4.7k (C23162) to ground; emitter to ground, collector to a GPIO with internal pull-up. Low = live neighbor.
- Talk: 1N4148WS (C2128), anode DETECT, cathode PING line.

**Once:** GPIO16 - 10n (C57112) - 1k (C21190) - base of a C20526, emitter to ground, collector on PING; 1M (C22935) base to ground.

Listen on GPIO14, 12, 5, 4. GPIO16 talks: it has no interrupt.

**Power board:** third block plus 22k to 20 V (not simulated). Reads "live but silent", like a dead module or shifted tile: warn.

## What I broke
**H**
- HERE on a live 20 V pin: 5.7 V on the GPIO, limit 3.6.
- Talk pin toggling at 1 kHz: its own sides turn off.

**W**
- One neighbor's toggling pin jams the shared listener: all four sides deaf.
- Its 13 to 29 us pulse can vanish: the Arduino core drops RISING if the pin has already fallen ([read](https://raw.githubusercontent.com/esp8266/Arduino/3.1.2/cores/esp8266/core_esp8266_wiring_digital.cpp)). Use CHANGE, in the hybrid too.
- Ripple did not: 19 radios stepping together give 0.40 V in 50 us; false pulses start above 0.5 V.

## Hybrid, same attacks
| Attack | Result |
|---|---|
| 144 corners, 18 to 21 V, 0 to 60 C | every ping seen; gate drive at least 4.76 V |
| HERE on 21 / 23.7 V | base 0.7 V, GPIO safe |
| Listener unpowered | neighbor's side stays on |
| 9 V bus step | no false ping |
| Talk pin stuck high, or high at boot | one 46 us dip, harmless |
| Talk pin toggling | nominal 4.4 V, on; worst corner, 200 to 500 Hz: **own sides weaken or go dark** |
| Fast-off, nominal | 1 to 5 ms, pinging or not |
| 12k to 150k window | unchanged by the sender |

A shorted talk transistor turns off that park's four outgoing sides.

**ID:** 16 bits at 30 ms is safe (4.81 V worst corner) but unnecessary. Announce over Wi-Fi, ping five times; neighbors report the side; three suffice.

**Interrupts:** WLED uses DMA for GPIO3 ([read](https://raw.githubusercontent.com/wled/WLED/v16.0.1/wled00/bus_wrapper.h)). Edges should latch, so delay costs timing, not pings. Untested under Wi-Fi.

**ESP8266 limits:** 0.83 / 2.48 / 3.6 V are mapwire's reading; I could not open the sheet.

**Simpler?** Listeners alone, $1.08 / $2.05: joined sides and dark contacts, no names.

## Room
A rough router on rev L's copper (`route.png`) fits all five nets, cutting no 20 V copper. W needs the same five.
- **One signal per side:** 12, 80, 82, 41 mm for sides 1 to 4. 2 and 3 cross the 20 V ring underneath, in 12 mm gaps; 1 and 4 use the open corner.
- **Second signal:** one shared line, mostly outside the ring, about 230 mm. Harder: it slices the tabs' ground. Add stitching vias, rerun the heat solver.
- New parts are not placed.

## Against the tap map
$0, same map, but misses parks moved while unplugged. Write it first, keep it as fallback. The hybrid adds live updates and contact warnings.

## Breadboard
Two ESP8266 boards, two side circuits, limited 20 V, WLED and Wi-Fi busy. Pass:
- 10,000 pings: over 99 % seen, none false, gate drive above 4.5 V
- side off within 20 ms of pulling the signal wire
- talk pin at 500 Hz: side stays on
