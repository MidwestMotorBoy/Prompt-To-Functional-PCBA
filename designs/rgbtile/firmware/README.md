# Park firmware
WLED 16.0.1 plus three add-ons, for board **rev T and rev U** (same circuit); the files of earlier revs read its sensor too cold, and WLED refuses to mix them over Wi-Fi. Compiled, never run on a board. Never load normal WLED into a closed tile: it has no heat guard.
- `park_heat`: temperature limit with dimming, its own LED current limit worked out from every frame (36 mA an LED, 80 mA a park to start, 20 to 160; nothing on WLED's LED page changes it), a fault when the board heats with its LEDs off, a watchdog for a hung main loop, and the trouble lights.
- `park_map`: the set finds its own map, warns about a bad contact, two chargers and a park that heats with its LEDs off, dims the set to 40 mA while a contact is bad and 20 mA while a park is hot, runs the whole set from `/map`, and lets the park with the charger switch off all others (`park_map.h` has the rules, no hardware in it; test: `g++ -std=c++17 -o /tmp/m test/test_park_map.cpp && /tmp/m`). Uses GPIO16, 14, 12, 4, 5, GPIO13 for "the charger is here" (rev Q) and UDP port 21326.
- **One park passes the Wi-Fi on** (`park_map`, firmware rev 3): a park without Wi-Fi asks over DETECT, a joined neighbor that is online and has a settings PIN sends name, password and PIN through the contacts (`Gift` in `park_map.h`). Simulated with 20 parks: about 9 minutes for a usual password. If the timers often come more than 30 ms late it gets much slower: measure this on the breadboard (`S6.MAP`).
- **Setup page** (`setup_page.h`, rev 4): opens by itself on a phone that joins the setup network; asks for Wi-Fi and PIN together, also after a wrong password or for a new router.
- **Only the park with the charger opens a setup network** (rev 5). What is set up there counts for the whole set: it goes out for half an hour and replaces the Wi-Fi and PIN of all joined parks (`Spread` in `park_map.h`), also after a factory reset of that park, which is the way out of a forgotten PIN. In simulation 20 parks have it after 4 to 6 minutes.
- **Web guard** (`HomeOnly` in `park_map.cpp`): requests with a foreign Origin or Host are refused. The setup network opens only by button after the first connection.
- `load_parks.py`: loads many boards one after the other, each with its name. The name lies at 0x3FB000, outside settings and firmware, and survives resets (`park_reset/park_name.h`).
- `park_reset`: button held 10 s erases all settings but the original name.
- `platformio_override.ini`: every new park opens its own setup network, `WLED-` and six digits.

- `build/park-wled-16.0.1-rev6.bin`: load at address 0 (`../setup-guide.md`).
- `park_heat/park_heat.h`: the rules, no hardware in it. Test: `g++ -std=c++17 -o /tmp/t test/test_park_heat.cpp && /tmp/t`.
- `park_heat/park_heat.cpp`: the part that talks to WLED.
- Build: get the [WLED 16.0.1 source](https://github.com/wled/WLED/releases/tag/v16.0.1), copy `park_heat`, `park_map` and `park_reset` into `usermods/` and `platformio_override.ini` beside `platformio.ini`, then `npm ci`, `pio run -e park`. The result is in `build_output/release/`. Check that the build lists all three add-ons under Dependency Graph: a missing one does not stop it.

The file in `build/` was made where PlatformIO's package server could not be reached, from the GitHub sources of the same versions: ESP8266 core 3.1.2, xtensa gcc 10.3 (220621), ESPAsyncTCP 7b537d0 (1.2.2), IRremoteESP8266 2.8.2, async-mqtt-client 0.9.0, ESPAsyncUDP from its main branch. A newer WLED needs a new build: WLED's own update files leave the add-ons out.
WLED is under the EUPL 1.2. Passing the file on to others means passing on this source too.
