# Park firmware
WLED 16.0.1 plus four add-ons, for board **rev T, U and V** (same pins); the files of earlier boards read the sensor too cold, and WLED refuses to mix them over Wi-Fi. Compiled and tested on a computer, never run on a board. Never load normal WLED into a closed tile: it has no heat guard.

**What is in it**
- `park_heat`: temperature limit with dimming, its own LED current limit worked out from every frame (36 mA an LED, 80 mA a park to start, 20 to 160; nothing on WLED's LED page changes it), a fault when the board heats with its LEDs off, a watchdog for a hung main loop, and the trouble lights.
- `park_map`: the set finds its own map, warns about a bad contact, two chargers and a park that heats with its LEDs off, dims the set to 40 mA while a contact is bad and 20 mA while a park is hot, runs the whole set from `/map`, and lets the park with the charger switch off all others. `park_map.h` has the rules. Uses GPIO16, 14, 12, 4, 5, GPIO13 for "the charger is here" and UDP port 21326.
  - One park passes the Wi-Fi on: a park without Wi-Fi asks over DETECT, a joined neighbor that is online and has a settings PIN sends name, password and PIN through the contacts (`Gift`). If the timers often come more than 30 ms late it gets much slower: measure this on the breadboard (`S6.MAP`).
  - Setup page (`setup_page.h`): opens by itself on a phone that joins the setup network; asks for Wi-Fi and PIN together, also after a wrong password or for a new router.
  - Only the park with the charger opens a setup network. What is set up there counts for the whole set and replaces the Wi-Fi and PIN of all joined parks (`Spread`), also after a factory reset of that park, which is the way out of a forgotten PIN. Simulated: 20 parks have it after 5 minutes.
  - Web guard (`HomeOnly`): requests with a foreign Origin or Host are refused. The setup network opens only by button after the first connection.
- `park_reset`: button held 10 s erases all settings but the original name, and wipes the old Wi-Fi password and PIN from the flash.
- `park_test` (rev 7): a park without Wi-Fi says once a second over its TX hole how it is: flash, temperature, button, charger, Wi-Fi networks heard, sides. It only sends. New parks show all LEDs red, green and blue once at the start.
- `load_parks.py`: loads many boards one after the other, each with its name, listens to that self-test and says GOOD or BAD; `--sides` tests the side plugs after soldering, `--labels` prints the labels. The name lies at 0x3FB000, outside settings and firmware, and survives resets (`park_reset/park_name.h`).
- `platformio_override.ini`: the build.

**Files and tests**
- `build/`: load the newest file at address 0 (`../setup-guide.md`).
- The `.h` files with the rules have no hardware in them: `for t in heat map name test; do g++ -std=c++17 -o /tmp/t test/test_park_$t.cpp && /tmp/t; done`.
- Build: get the [WLED 16.0.1 source](https://github.com/wled/WLED/releases/tag/v16.0.1), copy the four `park_` folders into `usermods/` and `platformio_override.ini` beside `platformio.ini`, then `npm ci`, `pio run -e park`. The result is in `build_output/release/`. Check that the build lists all four add-ons under Dependency Graph: a missing one does not stop it.

**What changed in rev 7** (from the second review, `docs/design-reviews/2027-01-02-rgbtile-2`): a forgotten PIN reset reaches the whole set even when parks were off for a while; alarms travel within 90 s; a light that was off goes off again after an alarm and comes back with its old brightness; the map page refuses changes from other websites in all forms; updates no longer trip the heat guard; the self-test.

The files in `build/` were made where PlatformIO's package server could not be reached, from the GitHub sources of the same versions: ESP8266 core 3.1.2, xtensa gcc 10.3 (220621), ESPAsyncTCP 7b537d0 (1.2.2), IRremoteESP8266 2.8.2, async-mqtt-client 0.9.0, ESPAsyncUDP from its main branch. A newer WLED needs a new build: WLED's own update files leave the add-ons out.
WLED is under the EUPL 1.2. Passing the file on to others means passing on this source too.
