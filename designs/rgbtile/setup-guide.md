# Set up a park board

Draft. Written from the WLED documentation and forum, not yet tried on a built board.

You need a USB-C charger with a 20 V output (45 W at most), and once per board a USB serial adapter with 3.3 V signals and a 5 V pin.

## 0. Solder the spring pins and the Wi-Fi module
Not tried yet. First check one loose pin: free it is 6.5 mm long, and it must still spring when pushed down to 5.35 mm.

1. Pins first, 8 on a park board and 2 on the power board. Lay a pin flat on its pad at the board's edge, tip pointing out, and drop its wider foot into the slot.
2. Hold it level and straight. Put a little flux on the pad, solder the foot in the slot, check that it still lies straight, then solder along both sides of the barrel.
3. Keep solder and flux away from the moving tip. Push the tip afterwards: it must move freely.
4. Turn the board over and solder the Wi-Fi module to the underside, antenna towards the empty corner.
5. With no power connected, check with a meter that 20V and GND are not shorted, on every side.

### The USB-C power board
It is soldered by hand from a bare board. Print `rgbpower-assembly.pdf` and have `rgbpower-bom.csv` beside you.

1. U1 first, the smallest pitch (1 mm). Its dot goes next to the dot printed on the board. Tack one corner, check, solder the legs. Then turn the board over and fill the large hole under it with solder: that is its only ground connection.
2. The USB-C connector J1: shell tabs first, then the six pads.
3. The small parts, then D1. Check the stripe on D1 and the mark on D2.
4. Brass blocks B11 and B12, flat and hanging 1.8 mm over the edge. They need a hot iron or hot air. Spring pins last, as above.
5. Before plugging in: no short between 20V and GND. Then plug in the charger with no park attached. The yellow light comes on and 20V reads 19 to 21 V. The same voltage is on the contacts at the edge, so let nothing metal touch them.

If you only have a charger without 20 V, the yellow light comes on but the parks stay dark.

## 1. First firmware, once per board
1. Do one park at a time, not joined to any other: the adapter also puts about 4 V on the side contacts. Leave the 20 V supply off. Connect the adapter to the four holes, which are marked: its 5V to 5V (the square hole), its RX to TX, its TX to RX, its GND to GND. The signals must be 3.3 V, not 5 V.
2. Hold BUTTON, plug the adapter into the computer, let go.
3. Open https://wled-install.github.io in Chrome or Edge. Pick WLED 16.0.1 and the ESP8266 build for 4 MB (the file named "ESP8266", not "ESP02", which is for 2 MB). Choose a full erase, then install.
4. Unplug the adapter.

**With a Tag-Connect cable instead:** use the six pads on the underside marked TAG-CONNECT 3.3V ONLY. The cable must be a TC2030-NL type with 3.3 V on pin 1, such as TC2030-NL-CIC-FT232H-3V3. One with 5 V on pin 1 destroys the Wi-Fi module. Leave the 20 V off. Press the cable on, hold BUTTON on the top while the installer connects, then let go. Keep the cable pressed until the install ends.

Every later update goes over Wi-Fi from the WLED app or Home Assistant.

## 2. Join your Wi-Fi
**The contacts are live whenever the charger is plugged in. There is no switch and no fuse on the power board: pulling the plug turns the set off.**

- Unplug the charger before you join, move or separate tiles.
- Keep metal away from the contacts, including the ones on open sides: coins, screws, jewelry, foil. The charger is the only thing that stops a short there, and a partial one can get hot.
- Use a charger of a known brand with a 20 V output and **45 W at most**.
- Fit the printed cover under every tile and check that its locating bumps are whole. They keep tiles from touching 20 V to ground when they are about 10 mm out of line.
- Use the parks indoors, dry, away from metal dust. Unplug if anything smells or gets hot.

**How many parks:** up to about 19 at WLED maximum current 160 mA, about 15 at 240 mA. A 30 W charger that offers 20 V is enough for about 10. Add parks step by step the first time: some chargers may refuse to start a large set.

1. Join the tiles with the charger unplugged, then plug it in. Join the Wi-Fi network WLED-AP, password wled1234, within a few minutes. Do one park at a time.
2. Open http://4.3.2.1 and enter your home Wi-Fi.
3. Give the park its name under Config, User Interface, for example "Yosemite". Write it on the NAME line of the board as well.

## 3. LED settings (Config, LED Preferences)
| Setting | Value |
|---|---|
| Type | WS281x (RGB) |
| Length | 16 |
| Data GPIO | 3 |
| Color order | GRB |
| Maximum current | **160 mA** for every park. WLED 16.0.1 keeps 80 mA of this number for the Wi-Fi module, so 160 gives the LEDs 80 mA, the limit for heat. A setting of 80 would leave the LEDs almost dark. Raise it only after a closed tile has been measured, and never above 240 mA (160 mA of LEDs): each park's own fuse is chosen for that |
| Milliamps per LED | custom, 36 mA |
| Relay GPIO | 13, active high |
| Button GPIO | 0 |

White: the LEDs mix it from red, green and blue, and all three at full look a little warm or pink through the print. Start from red 150, green 210, blue 255, adjust by eye, and save it as a preset. This is a guess to start from, not a measured value.

Rows, in WLED's numbering: 0 to 3, 4 to 7 (back again), 8 to 11, 12 to 15 (back again).
If the LEDs go dark and come back by themselves, the board got hotter than its heat cut-off (50 C, or 60 C with R13 fitted). Check the maximum current.
If only the park beside the power board goes dark and comes back, it got too warm passing on everyone's power. Leave one of its sides open, or set it dimmer.
If one park alone stays dark, its own fuse may have acted. Take it away from the group; if it is dark again after a few minutes of cooling, it has a fault.
If the whole group goes dark, the charger has cut off: too many parks, a fault, or something touching the contacts. Unplug it, look for metal at the contacts, take parks away one at a time, and plug it in again.

## 4. Home Assistant
Home Assistant finds each park by itself: Settings, Devices and services, WLED, Add. Each park is its own light with its own name. Group them there to switch all at once.
To make parks change together without Home Assistant, turn on sync in WLED under Config, Sync Interfaces.
