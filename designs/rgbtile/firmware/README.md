# Park firmware
WLED 16.0.1 plus three add-ons. Compiled, never run on a board.
- `park_heat`: temperature limit with dimming, a watchdog for a hung main loop, and a ceiling on WLED's maximum current.
- `park_map`: the set finds its own map (`park_map.h` has the rules, no hardware in it; test: `g++ -std=c++17 -o /tmp/m test/test_park_map.cpp && /tmp/m`). Uses GPIO16, 14, 12, 4, 5, GPIO13 for "the charger is here" (rev Q) and UDP port 21326.
- `park_reset`: button held 10 s erases all settings.

- `build/park-wled-16.0.1.bin`: load at address 0 (`../setup-guide.md`).
- `park_heat/park_heat.h`: the rules, no hardware in it. Test: `g++ -std=c++17 -o /tmp/t test/test_park_heat.cpp && /tmp/t`.
- `park_heat/park_heat.cpp`: the part that talks to WLED.
- Build: get the [WLED 16.0.1 source](https://github.com/wled/WLED/releases/tag/v16.0.1), copy `park_heat`, `park_map` and `park_reset` into `usermods/` and `platformio_override.ini` beside `platformio.ini`, then `npm ci`, `pio run -e park`. The result is in `build_output/release/`.

The file in `build/` was made where PlatformIO's package server could not be reached, from the GitHub sources of the same versions: ESP8266 core 3.1.2, xtensa gcc 10.3 (220621), ESPAsyncTCP 7b537d0 (1.2.2), IRremoteESP8266 2.8.2, async-mqtt-client 0.9.0, ESPAsyncUDP from its main branch. A newer WLED needs a new build: WLED's own update files leave the add-ons out.
WLED is under the EUPL 1.2. Passing the file on to others means passing on this source too.
