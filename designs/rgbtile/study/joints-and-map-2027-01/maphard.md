# Neighbor map: dedicated hardware
**No dedicated ID part beats Wi-Fi plus one signal per side. The existing HERE/DETECT contacts can carry that signal for about $0.14 a park.** Nothing built.

## What products do (read)
- **Nanoleaf Aurora** ([teardown](https://www.eevblog.com/forum/projects/nanoleaf-aurora-teardown/msg1158410/)): a data line shared by all tiles, plus one unshared EDGE line per side. The controller raises one EDGE, asks who sees it, and gets a unique ID. Our Wi-Fi replaces the shared line.
- **Cubelets** ([patent](https://patents.google.com/patent/US20120122059A1)): power, ground, data; neighbors talk in pairs.
- **Sifteo** ([patent](https://uspto.report/patent/grant/8,611,817)): coils, about 1 cm; pulse spacing encodes cube and coil.
- **LIFX Tile** ([docs](https://lan.developer.lifx.com/docs/tile-control)): accelerometer for rotation, stored x/y. No help on a flat table.
- **LEGO** ([pinout](https://philohome.com/wedo2reverse/connect.htm)): ID resistors or serial.
- **Blinks** ([docs](https://move38.github.io/Blinks-SDK-Docs-EN/functionality.html)): each face hears its neighbor about 30 times a second.
- Not established: hexagon lights, littleBits, robots.

## Ranked (added cost for 10 / 19 parks)
**1. Ping on the existing contacts: $1.44 / $2.51**
- **Listen:** split each 27k HERE resistor into 20k + 7.5k; a GPIO reads the tap. 2.96 V with a powered neighbor, 0 V without.
- **Talk:** one transistor and two dual diodes pull all four of my DETECT blocks low for 30 us. Each neighbor sees the dip on the side where I sit, then reports it over Wi-Fi. Pulses could also spell a 16-bit ID in about 0.3 s.
- **Parts a park:** 4x C4184, 4x C23234 (replacing the 27k), C20526, 2x C7420335 (BAV70), C57112, C23162, C25804. No loading fees. 5 of 6 free GPIOs.
- **Yields:** neighbor, both sides, so rotation. Live.
- **Add / remove:** the tap changes at once; a new park gets its name once its Wi-Fi is up.
- **Simulated at 19 to 21 V:** tap 2.76 to 3.17 V, 0.17 V in a ping. Open sides stay dead. Fast-off still takes 7 to 12 ms.
- **Hard limit:** pings drain the side switch's gate. One per 10 ms leaves 5.6 V of drive (worst case run 4.35 V); 100 us every 1 ms turned the side OFF. The 10 nF coupling makes a stuck GPIO harmless; a fast-toggling one darkens the sides.
- **Weak points:** logic high needs about 2.5 V (from memory), only 0.26 V below the 19 V case. A tile one contact over may put 20 V on HERE, about 0.8 mA into the GPIO: check or clamp.
- **Gap:** the power board has no DETECT block, so its park sees that side as empty.
- **Work:** tight routing at four sides, WLED add-on.

**2. Infrared pair per side: $15 / $21**
- IR26-21C C73929 ($0.050, 15,047 in stock), PT26-21B C142317 ($0.051, 62,740); 5 GPIOs. Same map.
- Needs clear windows in both prints, aim and light rejection. Side-looking package not confirmed. Worth it only if the signal contacts go away.

**3. Coded HERE resistors: $8 / $13**
- CD4051B C21379 ($0.27, 167,007), sharing the one ADC.
- DETECT spans 6.8 V (12k) to 17.1 V (150k). Distinct values with 1% parts and 500 ohm of contact: **6 to 7**, or **11 to 17** if the 20 V is measured too. Too few for 19 parks.

**4. Hall per side: $8 / $11**
- HAL1254 C22466024 ($0.055, 4,847). Presence at best; the tile's own magnets may swamp it.

**5. ID chip per side: $35 / $63**
- AT21CS01 C616192 ($0.53, 9,569), 3.6 V; DS2401 C518978 costs $1.76. HERE sits at 11 V, so it needs a fifth contact or level shifting.

**6. NFC: $55 / $96 before antenna switching**
- MFRC522B C41361613 ($0.78), 4x NT3H2111 C710403 ($0.54).

**Rejected, not priced**
- UART on a fifth contact: 8 more contacts a park; option 1 already carries slow serial.
- Signals on 20 V: parks differ by millivolts, one 10-bit step is 20 mV.
- Capacitive at 4 mm: 0.1 to 0.5 pF (estimate), an amplifier per side.

## Pick and test
Option 1. If the new connector drops HERE/DETECT, keep one signal per side.
Breadboard two side circuits, current-limited 20 V, two ESP8266 boards, one running WLED effects. Send 10,000 pings at 10 ms with 1 A through the joint. Pass: none missed, none false, gate drive above 4.5 V, side dead within 20 ms of pulling the signal wire.
