# Set up a park board

Draft for board rev U. Written from the WLED documentation and forum, not yet tried on a built board.

You need:
- a USB-C charger with **one port**, made by a known brand, that lists a **20 V** output and is rated **45 W at most** (details below);
- once per board: a USB serial adapter with 3.3 V signals and a 5 V pin that can give **500 mA or more**, plugged into a port or charger good for 1 A, and a 4 pin clip with spring pins, 2.54 mm apart, because the setup holes are empty. This is the normal way; the Tag-Connect pads underneath are for repairs in a finished park;
- a soldering iron with a fine chisel tip, thin solder, flux, tweezers, a multimeter, heat-proof (polyimide) tape;
- four printed plug guides (`plug-guide.stl`), standing on their flat face, without supports, and two dummy tabs (`dummy-tab.stl`), flat;
- for the very first board: a bench supply set to 19 V and 0.1 A (`bringup/plan.md`);
- a tester plug: one spare side plug with a wire from leg 3 to leg 4, and a normal LED with a 10k resistor in series from leg 1 (20V, the long LED leg) to leg 2 (GND). Cover its bare legs with tape.

The order that saves work: solder one board, load its firmware, test it alone on the charger (part 1b), then go on. Join the parks only when each one works alone. **You enter your Wi-Fi once, in one park:** the others get it through their plugs (part 2).

**Before you order boards:** print one guide and the two dummy tabs, buy four loose plugs, and rehearse part 0 without solder. Lower one tab onto the other ten times. If a plug does not fit, nothing is lost yet.

## 0. Solder each board
Not tried yet. Do one board completely before the others.

**Before soldering:** with no power, measure from GND (hole TP4) to 5V (TP1), 20V IN (TP2) and 3V3 (TP3): none may read near 0 ohms.

**Side plugs, 4 a board, first.** The guides set their place, not your eye. Put no solder on any pad first: a lump under the plug tilts it or pushes it out.
1. Push each plug's fingers into a guide's pocket until they stop. They go in one way only.
2. Slide each guide onto one of the board's four edges, THIS SIDE UP, until it stops. The plug's legs now lie on their pads, inside the printed corner marks. With all four on, the board stands level.
3. Stick a strip of polyimide tape, 4 mm wide at most, over the top of each plug, from one cheek of the guide to the other. It pulls the plug down.
4. Press the plug down and into the guide, and solder one leg at each end with iron and wire. Do all four sides.
5. Look: every leg in the middle of its pad, body flat and even with the marks. If not, heat the leg again and push.
6. Tape and guides off. Solder the rest: six legs and the two metal tabs at the ends. The tabs take the force when parks are joined, so give them a full fillet.
7. Check with the meter that no two neighboring contacts are joined. Contacts 1 and 6 (20V) belong together, and so do 2 and 5 (GND).

If a plug does not drop into the guide, change `POCKET_SLIP` (sideways) or `POCKET_TOP` (height) in `plug_jig.py` by 0.05 and print again. `TAB_SLIP` is the fit on the board.

**Then the underside.**
1. Solder the button SW1, either way round. It is the only part there. The Wi-Fi module comes already soldered, on top.
2. Look at the USB-C socket: its four metal legs sit in slots. If a slot is not filled with solder, fill it from the underside. They hold the socket when someone pulls the cable.
3. Repeat the three measurements from the start, then 20V to GND on every side plug.
4. If you soldered test wires into 20V IN (TP2) or GND (TP4) for the first power-up, take them out again and leave nothing sticking out underneath. 20V IN is about 3 mm from the button's metal end, where your finger goes. 20 V does not hurt dry skin, but a tool or a ring that joins it to the button can destroy the Wi-Fi module.

**Joining two parks:** unplug the charger. Set one base on the table, hold the next one right above its place and lower it straight down until it sits flat. Do not slide parks together along the table. To take one out, lift it straight up. Press it down firmly beside each plug, one side after the other: a plug can take 30 N (3 kg). A small bar of wood or print laid across the two plug bodies spreads your thumb's force. The plugs are made for 10 joins, 20 at most, so plan the layout first. Put the printed end caps on sides that stay open.

### The charger
Any park can take the charger: each has a USB-C socket beside side 1. Use one charger for the whole set, and give it to a park whose side 1 has no neighbor. Sockets you don't use are dead.

The small print on the charger must list 20 V. Use one with a single port, or leave its other ports empty: many chargers lower or interrupt the voltage when a phone is plugged in, and the whole set restarts. Not more than 45 W: a stronger one may not cut off when there is a short at the far end of the set. 30 W is enough for about 10 parks at the start setting.

Signs of a wrong charger: the set stays dark (it gives only 5, 9 or 12 V), or the near parks light and the far ones do not (15 V). Check the first time, on one park alone: 20V IN (TP2) to GND (TP4) reads 19 to 21 V.

## 1. Load the firmware, once per board
**Not joined to any other park, and with the 20 V charger unplugged.** The adapter's 5 V is enough. About a minute per board, and no phone or Wi-Fi yet.

1. Once: install [Python](https://www.python.org/downloads/), then `pip install esptool`. Put `load_parks.py` and `park-wled-16.0.1-rev6.bin` in one folder.
2. Connect the clip's wires to the adapter: 5V to 5V (the square hole), RX to TX, TX to RX, GND to GND. The signals must be 3.3 V, not 5 V. Plug the adapter into the computer and leave it there.
3. Run `python load_parks.py <port>`, such as `python load_parks.py COM3`.
4. For each board: type the park's name, up to 23 letters, press Enter, hold BUTTON (on the underside), press the clip into the four marked holes, let go of BUTTON when the numbers start to run. The LEDs may flash bright white. If loading breaks off, the computer's port is too weak: use a powered hub or a 1 A port.
5. This is the park's **original name**: a factory reset and firmware updates leave it alone. To change it later without touching anything else: `python load_parks.py <port> --name-only`. A park already in use shows it after a reset, or after Rename with an empty name on the map.
6. It tells you six digits. Write them on the NAME line on the underside. They are also kept in `parks.csv`, with the name. Lift the clip, take the next board.
7. Press the clip on once more without the button: all LEDs glow steady blue, a new park without Wi-Fi. Then clip off. It opens no setup network here: only the park with the 20 V charger does.

Without Python: https://web.esphome.io in Chrome or Edge loads one board at a time: Connect, Install, choose the file. Never load a file with your Wi-Fi built in onto a board you give away.

**Only ever use our file, never normal WLED.** Normal WLED has no heat guard and no LED limit that holds, and a closed tile could get hot enough to soften the print. Our build calls itself PARK2, so WLED refuses a normal WLED file, and the older park file too: that one reads this board's sensor too cold. Never tick "Ignore firmware validation".

**Later updates** go over Wi-Fi, one park at a time: open `http://<park>/update` and choose our newer `park-wled-....bin`. **Do not touch the charger until the park is back**, and check its Info page before you do the next. If power drops in the middle, the park is dead until you load it again through the cable: take it out, load the file as above but **without** the erase (`esptool.py --port <port> write_flash 0x0 <file>`), and name and Wi-Fi are still there. The WLED app and Home Assistant cannot update these parks; ignore it if they offer to.

**With a Tag-Connect cable instead of the clip:** use the six pads on the underside marked TAG-CONNECT. They take **5 V power on pin 1 and 3.3 V signals**, such as [TC2030-NL-FTDI-TTL-232R-3V3](https://www.tag-connect.com/?p=112535). A cable with 5 V signals damages the Wi-Fi module; one that gives 3.3 V on pin 1 does no harm, but the park does not start from it. Press it on, hold BUTTON while the installer connects, then let go. Keep the cable pressed until the install ends.

## 1b. Each park alone on the charger
Two minutes per park, before it meets another one or goes into its print.
1. Adapter off and away. Nothing on the side plugs. Charger into this park's USB-C socket.
2. The lights come on. 20V IN (TP2) to GND (TP4) reads 19 to 21 V. On every side, 20V to GND reads under 0.5 V one second after power comes on.
3. Charger out. Lower the tester plug onto side 1, charger in: its LED lights, and within half a minute the two LEDs at this side turn from blue to green, because the park hears itself. Charger out, next side.
4. All four sides good: tick the board. A side that stays dark has a bad joint at DETECT or HERE, the two middle legs.

The tester cannot see whether both legs of a pair (1 and 6, 2 and 5) are soldered: look at those.

## 1c. Build it into the print
Draft, until the print has been tried. No wires left in TP2 or TP4. Lower the board over its three pins and the support in the corner of the Wi-Fi module, with side 1 at the USB opening. It must move a little every way and spring back: do not screw or glue it down. The button must be reachable from below. Join the bases first, press beside each plug, charger in, look at the map. Only when it shows no warning put on the covers and the parks.

## 2. Join the parks and switch on
**There is no switch and no fuse. The charger is the only thing that stops a short, so unplug it before you touch anything.**

1. Charger out of the wall. Join the parks.
2. Plug the USB-C cable into one park whose side 1 is free, then the charger into the wall. Switch on and off at the wall, not at the park: pulling on the cable pulls on the joints. Hold the cable in the printed cable holder.
3. **First time only.** The park with the charger breathes blue, the others glow steady blue, with green at every joint. Only the park with the charger opens a network: on your phone join **WLED-** and six digits, password wled1234. A setup page opens by itself. If it does not, open http://4.3.2.1. Choose your home Wi-Fi (2.4 GHz, WPA2), enter its password, choose a 4 digit **PIN**, Save. Write the PIN down.
4. Phone back on your home Wi-Fi. Open the address the page showed, such as `http://wled-a1b2c3.local/map` (if `.local` does not open, look up the address in the router). The park passes the Wi-Fi and the PIN to the parks that touch it, and they pass it on. Each step takes about a minute, a set of 20 about ten minutes. No park is blue any more when all have it. Leave the charger in until all are done. If the first park's network comes back, the password was wrong: join it again, enter the same PIN.
5. All parks on the map, no red mark and no warning? Each park shows the name it was loaded with. To give it your own: tap it, type the name (up to 23 letters) and your PIN, press Rename. Left empty, the original name comes back. The page remembers the PIN while it is open. "Find it" shows which one it is.

**Later,** a new park needs nothing but joining. The same goes for one that was reset.

After the first time, the map is there within half a minute of switching on.

**Rules**
- Open sides of a park are dead until another tile is joined. Put the end caps on them: damp or a bit of metal across the two middle contacts can wake a side.
- Use the parks indoors, dry. **If anything gets wet, smells or gets hot, unplug first.**
- One charger per set. If the map says two parks have one and only one does, that other park's USB-C socket is live: plug nothing into it and replace the park.
- Do not leave the set running with nobody at home until a closed tile has been measured (`bringup/plan.md`, HEAT).
- On a metal table or shelf, put the set on a mat or a thin board: the contacts and the solder joints underneath are bare.
- A park that stays dark must be taken out, not left in: its parts may still be heating.
- If a lit tile was ever pulled away, measure its open sides before using it again: 20V to GND must read under 0.5 V. If not, that side is live for good; do not use that park.

**How many parks:** up to about 19 at the start setting (80 mA). At most about 10 in one straight row until the fit has been measured. Put the charger near the middle of a long set.

### If the set goes dark, or keeps switching on and off
The charger is cutting off a short, or it is too weak. **Do not keep trying with everything joined:** each try can burn a transistor.
1. Unplug the charger. Look for metal at the contacts.
2. Take ALL parks apart.
3. Measure 20V IN (TP2) to GND (TP4) on each one, no power on it. Near 0 ohms: that park is faulty, leave it out.
4. Plug the charger into each good park alone, for a minute. It should light, and its open sides should read under 0.5 V.
5. Charger out, join two, try; then add one at a time, charger out each time.

## 3. LED settings
Already set in our firmware: 16 LEDs on GPIO 3, color order GRB, button on GPIO 0.

The brightness limit is ours, in the heat guard below, not WLED's "maximum current" on the LED page. Leave WLED's own field as it is: nothing you do there gets past our limit. The brightness slider covers what the limit allows, so full is the brightest this color may be. If you change the number of LEDs or the pin there, switch the park off and on once afterwards.

**Heat guard (Config, Usermods, Park heat guard):**
| Setting | Start value | Meaning |
|---|---|---|
| limit | 50 | LEDs go off when the board reaches this, in °C, and come back 5 °C lower. 35 to 60. Above 50 only with a hollow park on a PETG base |
| LED current | 80 | mA for all 16 LEDs of the park, 20 to 160. Raise it only after a closed tile has been measured |
| dim below | 3 | dimming starts this many °C before the limit |
| offset | 0 | added to the reading, to correct it against a thermometer, -5 to 5. The LEDs always go off at 60 °C before this correction |

The Info page shows the temperature and what the guard is doing.

White is mixed from red, green and blue. To start from, calculated from the LED's data sheet and not measured: 255, 244, 165 for daylight, 255, 221, 117 for neutral, 255, 196, 72 for warm. Adjust by eye through the print and save it as a preset.

**After a power cut or the wall switch** every park comes up orange at half brightness, until you choose a look: set the parks as you want them and press **Keep this look** on the map page. A look saved while the lights are off also comes back off.

Rows, in WLED's numbering: 0 to 3, 4 to 7 (back again), 8 to 11, 12 to 15 (back again).

**What the lights say by themselves** (they stay under the same current limit):
| Lights | Meaning |
|---|---|
| all breathe blue | the park with the charger has no Wi-Fi yet: join its network with your phone. Green LEDs at a side: it hears a neighbor there |
| all steady blue | no Wi-Fi yet, waits for a neighbor to pass it on |
| two LEDs at one side blink red | bad contact at that side: unplug, lift, seat again |
| all red, slow | a park of this set is heating with its LEDs off: **unplug the charger** |
| all white, blinking 5 s | you pressed "Find it" on the map page |
| all red, fast, then steady | the button is being held: factory reset at 10 s |

**More LEDs inside the model:** the three holes above LED 16, marked 5V, OUT and GND, take a few more LEDs of the same kind (WS2812B type): 5V to 5V, OUT to data in, GND to GND, wires up to about 10 cm. Then raise the LED count on WLED's LED page and switch off and on. They share the park's current limit, so each one dims the others a little. Solder with the charger out.

If a park dims or goes dark by itself, look at its Info page: "dimmed, warm" or "LEDs off, too hot" is the heat guard, "sensor fault" means the thermistor is not connected.
**"Still heating with the LEDs off: unplug"** means what it says: something other than the LEDs makes heat, or the sensor is shorted. Unplug the set, then find the park as in part 2.
If only the park with the charger goes dark and comes back, it is the warmest because it passes on everyone's power. Set it dimmer, or move the charger to a park with more open sides.
If one park alone stays dark, unplug the set, take that park out and check its contacts.
If the whole set goes dark, see part 2.

## 4. Home Assistant (optional)
The parks need nothing but your Wi-Fi: setup, map, names, colors, effects, schedules, the heat guard and the warning lights all work without it. Home Assistant adds messages on your phone, control together with your other devices, and the smart plug below. Skip this part if you do not use it.

Needs Home Assistant 2026.11 or newer. Name the parks before you add them: the name becomes the name of the light.
1. Home Assistant finds each park by itself: Settings, Devices and services, WLED, Add. Each park is its own light and has its board temperature.
2. Copy `homeassistant/parks.yaml` into Home Assistant as its first lines say, and change the lines marked CHANGE. You get one light "Parks" for the whole set, a message on the phone when a park reports trouble or stops answering, and "start with this look" and "restart the others" as scripts. Do not leave the warning out: it is the only thing that reaches you when you are not looking at the set.
3. Paste `homeassistant/map-card.yaml` into a dashboard for the map.

**A smart plug for the charger** is worth having. Home Assistant then switches the charger off by itself when a park heats with its LEDs off, and leaves it off. The message goes out first. If the plug measures power, add a limit of about 5 W over what your set normally takes: a slow fault inside a park can take tens of watts without the charger noticing. Until then none of this replaces a look at the set. It needs Wi-Fi and Home Assistant running.

Changing together without Home Assistant: use the buttons on the map page, or turn on sending under Config, Sync Interfaces in **one** park only; that park then speaks for all. With sending on everywhere, no park keeps its own color.

With MQTT filled in, Home Assistant also gets each park's place in the set and a "Trouble" sensor per park.

## The map
Nothing to set up. Once the parks are joined and on your Wi-Fi, open `http://<any park>/map` in a browser, or "Park map" on a park's Info page. It shows which park sits where and how it is turned, with the charger's park at the back, marked USB. A new or moved park shows up within about half a minute; a removed one after 45 seconds. Any program can read `http://<any park>/map.json`.

**Buttons:** All on, All off and brightness for the whole set; Keep this look; tap a park to open it, find it (it blinks white) or rename it. **Restart the others** takes the power from all parks except the one with the charger for 2 seconds: for a park whose lights froze. **Others off** keeps them off until you press Others on or unplug the charger. Both work only on the map of a set whose charger park answers, and not across a second charger.

- Green dots are working joints. A park under "Not placed yet" is on the Wi-Fi, but its contacts are not heard from both sides.
- "USB" marks the park with the charger, on the side with the plug. "?" marks a live neighbor that never says a number: a park whose Wi-Fi module is dead.
- **A red mark, or "bad contact" in the list below the map:** the parks light, but the contact that switches a side on does not touch, and a small transistor gets hot instead. The whole set goes down to 40 mA until it is fixed. Unplug, lift that park out, look at its plug, seat it again.
- **A dashed square:** that park is joined but not on the Wi-Fi. Give it a few minutes; no park passes the Wi-Fi on before a PIN is set. If every park shows its neighbors dashed, the router keeps devices apart: turn off "client isolation", or use another network than the guest one.
- **"Kept heating with its LEDs off, so this park switched all others off":** the park with the charger cut the power by itself. Take the named park out, then press Others on.
- Only parks joined to the one you opened are drawn. Another set on the same Wi-Fi is listed below the map.

## New router or password
Easiest: give the new router the old network name and password, then nothing has to be done. Otherwise hold the button of **the park with the charger** for 6 seconds and let go, before the LEDs blink red at 7. Join its WLED-###### network: the setup page opens. Choose the new Wi-Fi and enter your PIN. The others take it over through the plugs, 20 parks in about ten minutes. Names and looks stay. Do not use the factory reset for this.

## Forgot the PIN?
1. Leave the parks joined and the charger in. Hold the button under **the park with the charger** for 10 seconds, until its LEDs stay red. Let go.
2. It starts again, breathing blue, and opens its WLED-###### network, password wled1234. Join it with your phone: the setup page opens.
3. Enter your Wi-Fi and a **new PIN**, Save.
4. Leave the charger in for about ten minutes. All joined parks take over the new PIN by themselves.

Only the park you reset loses its looks and settings, and a name you gave it on the map: the original name comes back. A park loaded without a name keeps the one it has. Its heat settings are at their start values again: set those anew if you had changed them. A park that was not joined at that time keeps the old PIN. Reset that one too: once it is joined again, away from the charger, it gets the Wi-Fi and the new PIN from its neighbors.

## Keeping strangers out
**What the parks do by themselves:**
- The Wi-Fi password goes from park to park through the contacts, never through the air.
- The PIN locks settings, firmware updates and files. Turning lights on and off, colors and "Others off" need no PIN.
- The setup network, whose password anyone can look up, no longer opens by itself once a park has been on your Wi-Fi. Only the button opens it, and only in the park with the charger. Who can reach that button can also set a new PIN for the whole set.
- A website open in your browser cannot send commands to the parks. Open them by number or `.local` name.
- Alexa, Hue, infrared, Loxone and ESP-NOW remotes are not in the firmware at all.
- No command can switch off the heat guard: whatever is sent, the LEDs go off at 60 °C and stay under 160 mA.

**What you do:**
- **Put the parks on their own Wi-Fi network** with its own long password, WPA2, if your router can do that (often called IoT network). Devices on it must be able to talk to each other, and Home Assistant must reach them. Many guest networks block both: then the map stays empty.
- Never forward a port of your router to a park. From outside, go through Home Assistant.
- Before you give a park away: take it out of the set, then reset it to factory settings **alone**. Joined to the set it would get the Wi-Fi back.
- If strangers can get at the set, switch off "pass on Wi-Fi" in every park when all have it (Config, Usermods, Park map).

**What stays open:** these modules speak WPA2, not WPA3. Anyone on the same Wi-Fi can change the lights, and could read the PIN while you type it, because the pages are not encrypted. Four digits stop a visitor, not someone with time. Anyone with a park in their hands can read the Wi-Fi password out of it with a cable. That is why the separate network matters most.

## Hard reset to factory settings
Hold the button on the underside for 10 seconds while the park has power. After 7 seconds the LEDs blink red: let go now and nothing is erased. At 10 seconds they stay red, and the park restarts as new: no Wi-Fi, presets, schedules, passwords or heat limit, and its setup network is open again if it has the charger. A park without the charger gets the Wi-Fi and the PIN back from its neighbors. It works whatever is set in the app. Its original name stays. The firmware version stays; to replace that too, load it again through the Tag-Connect pads (part 1).
