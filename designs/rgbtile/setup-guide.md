# Set up a park board

Draft. Written from the WLED documentation and forum, not yet tried on a built board.

You need:
- a USB-C charger with **one port**, made by a known brand, that lists a **20 V** output and is rated **45 W at most** (details below);
- once per board: a USB serial adapter with 3.3 V signals and a 5 V pin, plugged into a port or charger good for 1 A, and a 4 pin clip with spring pins, 2.54 mm apart, because the setup holes are empty;
- a soldering iron with a fine chisel tip, thin solder, flux, tweezers, a multimeter;
- the printed plug guide (`plug-guide.stl`), printed standing on its flat face, without supports.

The order that saves work: solder one board, load its firmware, name it, then go on. Join the parks only when each one works alone.

## 0. Solder each board
Not tried yet. Do one board completely before the others.

**Side plugs, 4 a board, first.** The guide sets their place, not your eye.
1. Put a thin film of solder on ONE of the six pads, at the end of the row. Leave the other five and the two big corner pads bare: a lump under the plug tilts it.
2. Push the plug's fingers into the guide's pocket until they stop. They go in one way only.
3. Slide the guide onto the board's edge, plug side up, until it stops. The plug's legs now lie on their pads, inside the printed corner marks.
4. Hold guide and board together, heat the pad with solder on it and let the leg sink in. Look: every leg in the middle of its pad, body flat and even with the marks. If not, heat it again and push.
5. Solder the leg at the other end, then pull the guide off and solder the rest: six legs and the two metal tabs at the ends. The tabs take the force when parks are joined, so give them a full fillet.
6. Check with the meter that no two neighboring contacts are joined. Contacts 1 and 6 (20V) belong together, and so do 2 and 5 (GND).

Try this first on one board, with two or three spare plugs. If a plug does not drop into the guide, print it again with `SLIP` raised from 0.1 to 0.15 in `plug_jig.py`; if it rattles, lower it.

**Then the underside.**
1. Lay the Wi-Fi module on its 16 side pads, antenna towards the empty corner. Tack one corner, check that it sits straight, solder the rest. Half a millimeter out of place does no harm.
2. Solder the button SW1 beside it, either way round.
3. Look at the USB-C socket: its four metal legs sit in slots. If a slot is not filled with solder, fill it from the underside. They hold the socket when someone pulls the cable.
4. With no power connected, measure from GND (hole TP4) to 5V (TP1), 20V IN (TP2) and 3V3 (TP3): none may read near 0 ohms. Then 20V to GND on every side plug.
5. If you soldered test wires into 20V IN (TP2) or GND (TP4) for the first power-up, take them out again and leave nothing sticking out underneath. 20V IN is about 3 mm from the button's metal end, where your finger goes. 20 V does not hurt dry skin, but a tool or a ring that joins it to the button can destroy the Wi-Fi module.

**Joining two parks:** unplug the charger. Set one base on the table, hold the next one right above its place and lower it straight down until it sits flat. Do not slide parks together along the table. To take one out, lift it straight up. Press it down firmly beside each plug, one side after the other: a plug can take 30 N (3 kg). The plugs are made for 10 joins, 20 at most, so plan the layout first. Put the printed end caps on sides that stay open.

### The charger
Any park can take the charger: each has a USB-C socket beside side 1. Use one charger for the whole set, and give it to a park whose side 1 has no neighbor. Sockets you don't use are dead.

The small print on the charger must list 20 V. Use one with a single port, or leave its other ports empty: many chargers lower or interrupt the voltage when a phone is plugged in, and the whole set restarts. Not more than 45 W: a stronger one may not cut off when there is a short at the far end of the set. 30 W is enough for about 10 parks.

Signs of a wrong charger: the set stays dark (it gives only 5, 9 or 12 V), or the near parks light and the far ones do not (15 V). Check the first time, on one park alone: 20V IN (TP2) to GND (TP4) reads 19 to 21 V.

## 1. First firmware and name, once per board, one park at a time
**Not joined to any other park, and with the 20 V charger unplugged.** The adapter's 5 V is enough for all of this part.

1. Connect the adapter to the four holes, which are marked, with the clip: its 5V to 5V (the square hole), its RX to TX, its TX to RX, its GND to GND. The signals must be 3.3 V, not 5 V.
2. Hold BUTTON (on the underside), plug the adapter into the computer, let go.
3. Load our own firmware, the file `park-wled-16.0.1.bin`, at address 0 with a full erase. In Chrome or Edge, https://web.esphome.io does it: Connect, Install, choose the file. Or: `esptool.py --port <port> write_flash --erase-all 0x0 park-wled-16.0.1.bin`. The LEDs may flash bright white while it loads, because they see the same data. That takes more than some computer ports give: if loading breaks off, use a powered hub or a 1 A port.
4. Unplug the adapter and plug it in again, without the button.
5. On your phone, join the Wi-Fi network named **WLED-** and six digits, password wled1234. Every park has its own digits.
6. Open http://4.3.2.1 and enter your home Wi-Fi.
7. Give the park its name under Config, User Interface, for example "Yosemite", and write it on the NAME line on the underside.
8. On the Info page, "Board temperature" should be within 3 °C of the room. Look at all 16 LEDs in red, green and blue. Then unplug the adapter and take the next board.

**Only ever use our file, never normal WLED.** Normal WLED has no heat guard and no LED limit that holds, and a closed tile could get hot enough to soften the print. Our build calls itself PARK, so WLED refuses a normal WLED file. Never tick "Ignore firmware validation".

**Later updates** go over Wi-Fi, one park at a time: open `http://<park>/update` and choose our newer `park-wled-....bin`. The WLED app and Home Assistant cannot update these parks; ignore it if they offer to.

**With a Tag-Connect cable instead of the clip:** use the six pads on the underside marked TAG-CONNECT. They take **5 V power on pin 1 and 3.3 V signals**, such as [TC2030-NL-FTDI-TTL-232R-3V3](https://www.tag-connect.com/?p=112535). A cable with 5 V signals damages the Wi-Fi module; one that gives 3.3 V on pin 1 does no harm, but the park does not start from it. Press it on, hold BUTTON while the installer connects, then let go. Keep the cable pressed until the install ends.

## 2. Join the parks and switch on
**There is no switch and no fuse. The charger is the only thing that stops a short, so unplug it before you touch anything.**

1. Charger out of the wall. Join the parks.
2. Plug the USB-C cable into one park whose side 1 is free, then the charger into the wall. Switch on and off at the wall, not at the park: pulling on the cable pulls on the joints. Hold the cable in the printed cable holder.
3. Open `http://<any park>/map`. Within half a minute every park should be there, with no red mark and no warning.

**Rules**
- Open sides of a park are dead until another tile is joined. Put the end caps on them: damp or a bit of metal across the two middle contacts can wake a side.
- Use the parks indoors, dry. **If anything gets wet, smells or gets hot, unplug first.**
- One charger per set. If the map says two parks have one and only one does, that other park's USB-C socket is live: plug nothing into it and replace the park.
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

The brightness limit is ours, in the heat guard below, not WLED's "maximum current" on the LED page. Leave WLED's own field as it is: nothing you do there gets past our limit.

**Heat guard (Config, Usermods, Park heat guard):**
| Setting | Start value | Meaning |
|---|---|---|
| limit | 50 | LEDs go off when the board reaches this, in °C, and come back 5 °C lower. 35 to 60. Above 50 only with a hollow park on a PETG base |
| LED current | 80 | mA for all 16 LEDs of the park, 20 to 160. Raise it only after a closed tile has been measured |
| dim below | 3 | dimming starts this many °C before the limit |
| offset | 0 | added to the reading, to correct it against a thermometer, -5 to 5. The LEDs always go off at 60 °C before this correction |

The Info page shows the temperature and what the guard is doing.

White: the LEDs mix it from red, green and blue, and all three at full look a little warm or pink through the print. Start from red 150, green 210, blue 255, adjust by eye, and save it as a preset. This is a guess to start from, not a measured value.

Rows, in WLED's numbering: 0 to 3, 4 to 7 (back again), 8 to 11, 12 to 15 (back again).
If a park dims or goes dark by itself, look at its Info page: "dimmed, warm" or "LEDs off, too hot" is the heat guard, "sensor fault" means the thermistor is not connected.
**"Still heating with the LEDs off: unplug"** means what it says: something other than the LEDs makes heat, or the sensor is shorted. Unplug the set, then find the park as in part 2.
If only the park with the charger goes dark and comes back, it is the warmest because it passes on everyone's power. Set it dimmer, or move the charger to a park with more open sides.
If one park alone stays dark, unplug the set, take that park out and check its contacts.
If the whole set goes dark, see part 2.

## 4. Home Assistant
Home Assistant finds each park by itself: Settings, Devices and services, WLED, Add. Each park is its own light with its own name. Group them there to switch all at once.
To make parks change together without Home Assistant, turn on sync in WLED under Config, Sync Interfaces.

The board temperature appears in Home Assistant by itself if you use MQTT there and fill in the MQTT page in WLED. Without MQTT, add this to Home Assistant's `configuration.yaml`, once per park with its address:
```yaml
rest:
  - resource: http://PARK-ADDRESS/json/info
    scan_interval: 30
    sensor:
      - name: "Yosemite board temperature"
        value_template: "{{ value_json.sensor.temperature[0] }}"
        unit_of_measurement: "°C"
        device_class: temperature
```

## The map
Nothing to set up. Once the parks are joined and on your Wi-Fi, open `http://<any park>/map` in a browser, or "Park map" on a park's Info page. It shows which park sits where and how it is turned, with the charger's park at the back, marked USB. A new or moved park shows up within about half a minute; a removed one after 45 seconds. With MQTT on, Home Assistant also gets each park's place ("row 1, column 2"), and any program can read `http://<any park>/map.json`.

- Green dots are working joints. A park under "Not placed yet" is on the Wi-Fi, but its contacts are not heard from both sides.
- "USB" marks the park with the charger, on the side with the plug. "?" marks a live neighbor that never says a number: a park whose Wi-Fi module is dead.
- **A red mark, or "bad contact" in the list below the map:** the parks light, but the contact that switches a side on does not touch, and a small transistor gets hot instead. The whole set goes down to 40 mA until it is fixed. Unplug, lift that park out, look at its plug, seat it again.
- Only parks joined to the one you opened are drawn. Another set on the same Wi-Fi is listed below the map.

## Hard reset to factory settings
Hold the button on the underside for 10 seconds while the park has power. After 7 seconds the LEDs blink red: let go now and nothing is erased. At 10 seconds they stay red, and the park restarts as new: no Wi-Fi, name, presets, schedules, passwords or heat limit, and its own setup network is open again. It works whatever is set in the app. The firmware version stays; to replace that too, load it again through the Tag-Connect pads (part 1).
