# Set up a park board

Draft. Written from the WLED documentation and forum, not yet tried on a built board.

You need a USB-C charger with a 20 V output (45 W at most), and once per board a USB serial adapter with 3.3 V signals and a 5 V pin.

## 0. Solder the gold cards, the spring pins, the Wi-Fi module and the button
Not tried yet. First check one loose pin: free it is 6.5 mm long, and it must still spring when pushed down to 4.9 mm.

1. Gold cards first, 4 on a park board and 1 on the power board. A card stands upright against the board's edge, over the three pads marked 20V, DET and GND. Every way round is right. Lay the board face down on 3.2 mm spacers on a flat table, so that the card standing on the table is at the right height (its middle line level with the board's top face). Push it flat against the edge, tack one pad from the underside, check that it is square, solder the other pads on both faces. Keep solder off the card's outer face.
   Then the pins, 12 on a park board and 3 on the power board. Lay a pin flat on its pad at the board's edge, tip pointing out, and drop its wider foot into the slot.
2. Hold it level and straight. Put a little flux on the pad, solder the foot in the slot, check that it still lies straight, then solder along both sides of the barrel.
3. Keep solder and flux away from the moving tip. Push the tip afterwards: it must move freely.
4. Turn the board over and solder the Wi-Fi module to the underside, antenna towards the empty corner, and the button SW1 (either way round).
5. With no power connected, check with a meter that 20V and GND are not shorted, on every side.

### The USB-C power board
It is soldered by hand from a bare board. Print `rgbpower-assembly.pdf` and have `rgbpower-bom.csv` beside you.

1. U1 first, the smallest pitch (1 mm). Its dot goes next to the dot printed on the board. Tack one corner, check, solder the legs. Then turn the board over and fill the large hole under it with solder: that is its only ground connection.
2. The USB-C connector J1: shell tabs first, then the six pads.
3. The small parts, then D1. Check the stripe on D1 and the mark on D2.
4. The gold card B1, then the spring pins, as above.
5. Before plugging in: no short between 20V and GND. Then plug in the charger with no park attached. The yellow light comes on and 20V reads 19 to 21 V. The same voltage is on the contacts at the edge, so let nothing metal touch them.

Use only a charger with a 20 V output. With a weaker one the yellow light still comes on, and at 15 V the parks may even light, but below about 14 V a side can switch on when it should not. If 20V reads under 19 V, unplug it.

## 1. First firmware, once per board
1. Do one park at a time, not joined to any other. Leave the 20 V supply off. Connect the adapter to the four holes, which are marked: its 5V to 5V (the square hole), its RX to TX, its TX to RX, its GND to GND. The signals must be 3.3 V, not 5 V.
2. Hold BUTTON (on the underside), plug the adapter into the computer, let go.
3. Load our own firmware, the file `park-wled-16.0.1.bin`, at address 0 with a full erase. In Chrome or Edge, https://web.esphome.io does it: Connect, Install, choose the file. Or: `esptool.py --port <port> write_flash --erase-all 0x0 park-wled-16.0.1.bin`.
4. Unplug the adapter.

It is WLED 16.0.1 plus the heat guard. Normal WLED also runs on the board, but then nothing watches the temperature. Our build calls itself PARK, so WLED refuses an over-the-air update with a normal WLED file unless you tell it to ignore that.

**With a Tag-Connect cable instead:** use the six pads on the underside marked TAG-CONNECT 3.3V ONLY. The cable must be a TC2030-NL type with 3.3 V on pin 1, such as TC2030-NL-CIC-FT232H-3V3. One with 5 V on pin 1 destroys the Wi-Fi module. Leave the 20 V off. Press the cable on, hold BUTTON, also on the underside, while the installer connects, then let go. Keep the cable pressed until the install ends.

Every later update goes over Wi-Fi from the WLED app or Home Assistant.

## 2. Join your Wi-Fi
**Open sides of a park are dead until another tile is joined. The contacts of the small power board are different: they are live whenever its charger is plugged in. It has no switch and no fuse, so pulling the plug turns the set off.**

- Unplug the charger before you join or separate anything, above all the power board. If a lit tile was ever pulled away sideways, measure its open sides before using it again: 20V to GND must read under 0.5 V. If not, that side's transistor has failed and the side is live.
- Keep metal away from the power board's contacts. Only the charger stops a short there, and a partial one can get hot.
- Use a charger of a known brand with a 20 V output and **45 W at most**.
- Fit the printed cover under every tile and check that its locating bumps are whole. They keep tiles from touching the wrong contacts when they are out of line.
- Plug the power board into side 1 or 2 of the first park. The heat sensor reads up to 4 °C low when power comes in through side 3 or 4.
- Never join two power boards into one group.
- Use the parks indoors, dry, away from metal dust. Unplug if anything smells or gets hot.

**How many parks:** up to about 19 at WLED maximum current 160 mA, about 15 at 240 mA. A 30 W charger that offers 20 V is enough for about 10.

1. Join the tiles with the charger unplugged, then plug it in. Join the Wi-Fi network WLED-AP, password wled1234, within a few minutes. Do one park at a time.
2. Open http://4.3.2.1 and enter your home Wi-Fi.
3. Give the park its name under Config, User Interface, for example "Yosemite". Write it on the NAME line of the board as well.

## 3. LED settings
Already set in our firmware: 16 LEDs on GPIO 3, color order GRB, button on GPIO 0, 36 mA per LED, maximum current 160 mA.

WLED keeps 80 mA of the maximum current for the Wi-Fi module, so 160 gives the LEDs 80 mA. Raise it only after a closed tile has been measured. Our firmware never goes above 240, because of heat.

**Heat guard (Config, Usermods, Park heat guard):**
| Setting | Start value | Meaning |
|---|---|---|
| limit | 50 | LEDs go off when the board reaches this, in °C, and come back 5 °C lower. 35 to 60. Above 50 only with a hollow park on a PETG base |
| dim below | 5 | dimming starts this many °C before the limit |
| offset | 0 | added to the reading, to correct it against a thermometer, -5 to 5 |

The Info page shows the temperature and what the guard is doing.

White: the LEDs mix it from red, green and blue, and all three at full look a little warm or pink through the print. Start from red 150, green 210, blue 255, adjust by eye, and save it as a preset. This is a guess to start from, not a measured value.

Rows, in WLED's numbering: 0 to 3, 4 to 7 (back again), 8 to 11, 12 to 15 (back again).
If a park dims or goes dark by itself, look at its Info page: "dimmed, warm" or "LEDs off, too hot" is the heat guard, "sensor fault" means the thermistor is not connected.
If only the park beside the power board goes dark and comes back, it is the warmest because it passes on everyone's power. Leave one of its sides open, or set it dimmer.
If one park alone stays dark, take it out and check its contacts. If the whole set goes dark or keeps switching on and off, the charger is cutting off a short: unplug it, then join the parks again one at a time, with the charger unplugged each time, to find the faulty one. The parks have no fuses of their own.
If the whole group goes dark, the charger has cut off: too many parks, a fault, or something touching the contacts. Unplug it, look for metal at the contacts, take parks away one at a time, and plug it in again.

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
Nothing to set up. Once the parks are joined and on your Wi-Fi, open `http://<any park>/map` in a browser, or "Park map" on a park's Info page. It shows which park sits where and how it is turned, with the power board at the back. A new or moved park shows up within about half a minute; a removed one after 45 seconds. With MQTT on, Home Assistant also gets each park's place ("row 1, column 2"), and any program can read `http://<any park>/map.json`.

- Green dots are working joints. A park under "Not placed yet" is on the Wi-Fi, but its contacts are not heard from both sides.
- "USB" marks a live neighbor that never says a number: the power board, or a park whose Wi-Fi module is dead.

## Hard reset to factory settings
Hold the button on the underside for 10 seconds while the park has power. After 7 seconds the LEDs blink red: let go now and nothing is erased. At 10 seconds they stay red, and the park restarts as new: no Wi-Fi, name, presets, schedules, passwords or heat limit, and its own setup network is open again. It works whatever is set in the app. The firmware version stays; to replace that too, load it again through the Tag-Connect pads (part 1).
