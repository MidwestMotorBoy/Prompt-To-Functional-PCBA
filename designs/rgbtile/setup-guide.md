# Set up a park board

Draft. Written from the WLED documentation and forum, not yet tried on a built board.

You need a USB-C charger with a 20 V output (45 W or more; nearly every laptop charger), and once per board a USB serial adapter with 3.3 V signals and a 5 V pin.

## 0. Solder the spring pins and the Wi-Fi module
Not tried yet. First check one loose pin: free it is 6.5 mm long, and it must still spring when pushed down to 5.35 mm.

1. Pins first, 12 on a park board and 3 on the power board. Lay a pin flat on its pad at the board's edge, tip pointing out, and drop its wider foot into the slot.
2. Hold it level and straight. Put a little flux on the pad, solder the foot in the slot, check that it still lies straight, then solder along both sides of the barrel.
3. Keep solder and flux away from the moving tip. Push the tip afterwards: it must move freely.
4. Turn the board over and solder the Wi-Fi module to the underside, antenna towards the empty corner.
5. With no power connected, check with a meter that 20V and GND are not shorted, on every side.

## 1. First firmware, once per board
1. Leave the 20 V supply off. Connect the adapter to the four holes, which are marked: its 5V to 5V (the square hole), its RX to TX, its TX to RX, its GND to GND. The signals must be 3.3 V, not 5 V.
2. Hold BUTTON, plug the adapter into the computer, let go.
3. Open https://wled-install.github.io in Chrome or Edge. Pick WLED 16.0.1 and the ESP8266 build for 4 MB (the file named "ESP8266", not "ESP02", which is for 2 MB). Choose a full erase, then install.
4. Unplug the adapter.

**With a Tag-Connect cable instead:** use the six pads on the underside marked TAG-CONNECT 3.3V ONLY. The cable must be a TC2030-NL type with 3.3 V on pin 1, such as TC2030-NL-CIC-FT232H-3V3. One with 5 V on pin 1 destroys the Wi-Fi module. Leave the 20 V off. Press the cable on, hold BUTTON on the top while the installer connects, then let go. Keep the cable pressed until the install ends.

Every later update goes over Wi-Fi from the WLED app or Home Assistant.

## 2. Join your Wi-Fi
**Fit the printed cover under every tile, and check that its locating bumps are whole, before it gets power.** Without the cover, tiles pushed together out of line can touch the wrong contacts.

**How many parks:** the power board comes set for a small group. For a larger one, close the solder bridge JP1 on it with a blob of solder, with the charger unplugged.

| WLED maximum current | JP1 open (as delivered) | JP1 closed |
|---|---|---|
| 160 mA | up to 10 parks | 11 to about 24 |
| 240 mA | up to 8 | 9 to about 18 |

Leave JP1 open if you can: if something goes wrong, half the power is there to heat it. Keep the contacts dry and clean, and use the parks indoors, away from metal dust. Lift tiles apart, don't drag them along each other while they are on.

1. Join the tiles with the power board's switch off, then switch on. Join the Wi-Fi network WLED-AP, password wled1234, within a few minutes. Do one park at a time.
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
If the LEDs go dark at full brightness, the current cut-off has tripped: or the board got hotter than its heat cut-off (50 C, or 60 C with R13 fitted) and will come back by itself. Check the maximum current, then turn the light off and on.
If only the park beside the power board goes dark and comes back, it got too warm passing on everyone's power. Leave one of its sides open, or set it dimmer.
If one park alone stays dark, its own fuse may have acted. Take it away from the group; if it is dark again after a few minutes of cooling, it has a fault.
If the whole group goes dark, there may be too many parks for the setting of JP1, or one park may have a fault. Switch off, take parks away one at a time, and switch on again.

## 4. Home Assistant
Home Assistant finds each park by itself: Settings, Devices and services, WLED, Add. Each park is its own light with its own name. Group them there to switch all at once.
To make parks change together without Home Assistant, turn on sync in WLED under Config, Sync Interfaces.
