# Set up a park board

Draft. Written from the WLED documentation and forum, not yet tried on a built board.

You need a USB-C charger with a 15 V output (45 W runs about ten parks), and once per board a USB-A cable that ends in four loose pins (5V, D-, D+, GND).

## 1. First firmware, once per board
1. Leave the 15 V supply off. Put the four pins into the holes marked USB SETUP; the square hole is 5V, then D-, D+, GND.
2. Hold BUTTON, plug the cable into the computer, let go.
3. Open https://wled-install.github.io in Chrome or Edge. Pick WLED 16.0.1 and the ESP32-S3 4 MB "qspi" build. Choose a full erase, then install.
4. Unplug the cable. Do not use the command line tool with only the WLED file: on this same module it was reported to restart in a loop.

Every later update goes over Wi-Fi from the WLED app or Home Assistant.

## 2. Join your Wi-Fi
1. Power the group. Join the Wi-Fi network WLED-AP, password wled1234, within a few minutes. Do one park at a time.
2. Open http://4.3.2.1 and enter your home Wi-Fi.
3. Give the park its name under Config, User Interface, for example "Yosemite". Write it on the NAME line of the board as well.

## 3. LED settings (Config, LED Preferences)
| Setting | Value |
|---|---|
| Type | SK6812 / WS2814 RGBW |
| Length | 36 |
| Data GPIO | 16 |
| Color order | GRB |
| Maximum current | 750 mA |
| Milliamps per LED | custom, 66 mA |
| Relay GPIO | 12, active high |
| Button GPIO | 0 |

Segments: outer ring 0 to 17, middle ring 18 to 29, inner ring 30 to 35.
If the LEDs go dark at full brightness, the current cut-off has tripped: check the 750 mA setting, then turn the light off and on.

## 4. Home Assistant
Home Assistant finds each park by itself: Settings, Devices and services, WLED, Add. Each park is its own light with its own name. Group them there to switch all at once.
To make parks change together without Home Assistant, turn on sync in WLED under Config, Sync Interfaces.
