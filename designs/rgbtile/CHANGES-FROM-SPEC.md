# What changed from the written spec

Logan's spec of 2026-12-31 asked for three boards at 12 V: a round LED tile, a link and a master. Logan's later choices the same day replaced much of it. "Logan" below means Logan chose it; "design" means it was decided while designing and Logan can still change it.

## Removed
| Spec | Now | Who |
|---|---|---|
| Board B, the dog-bone link | None. Tiles join directly: each side has the same plug, which fits itself | Logan |
| 1x5 sockets and headers, shared 12V / GND / DIM / GND / 12V | Three circuits per side: ground, a "neighbor is here" signal, 20 V. Park sides are dead until joined | Logan |
| TLC555 dimmer, 100k knob, DIM wire | Brightness and color over Wi-Fi, from Home Assistant | Logan |
| Board C, the master, with its 5.5 x 2.1 mm barrel jack | No separate power board. Every park has a USB-C socket and any one of them takes the charger | Logan |
| Reverse-polarity P-MOSFET | None: USB-C can't be plugged in backwards | design |
| 3 A resettable fuse | None. The charger's own limit, 45 W at most | Logan |

## Changed
| Spec | Now | Who |
|---|---|---|
| Tile: 150 mm circle | 4 inch (101.6 mm) square tile, board 97 mm across | Logan |
| 36 white LEDs, 12 strings, one MOSFET | 16 RGB LEDs, each controlled on its own. White is mixed from the colors | Logan chose RGB, no separate white, and addressable; 16 in an even grid: Logan |
| No microcontrollers | A Wi-Fi module (ESP8266) running WLED in every park | Logan |
| 12 V, up to 3 A | 20 V, up to about 1.5 A. USB-C chargers of 45 W or more offer 20 V, but 12 V is optional | Logan, for more parks |
| Sockets on the bottom | Contacts at the board edge. All parts on top except the Wi-Fi module, which lies underneath so that the LED grid is even | Logan |
| Ten tiles on one supply | About 19 with 80 mA for the LEDs of each. The side plug is rated 3.5 A a contact; heat in the park with the charger is the limit | Logan chose 24 before asking for a lower price |
| Three 3.2 mm holes at 71 mm | Four 4.3 mm holes near the corners, for 2.5 mm printed pins: the board must move a little so that the plugs can line up | design |
| Power light | None: the LEDs themselves show it, and every light leaks into the print | design |
| 3 A slide switch | None. Pull the plug | design |
| SMBJ13A | SMAJ20A, for 20 V, and SMAJ5.0A on the 5 V line in case the converter fails | design |
| 100 uF at the supply | 2 uF at the socket, 10 uF in each park. USB allows 10 uF at plug-in | design |
| Temperature rise under 15 C | About 11 C average for the bare board in open air, 23 C at the hottest part. A closed tile runs warmer, so the LEDs start at 80 mA a park (about 14 % of what the LEDs could draw at full white), and the firmware dims them from 47 C and turns them off at 50 C on the board | not met at the hottest part |
| Parts at most 3 mm tall | The Wi-Fi module and contacts are taller. The print was drawn around the 3D file | not met |

## Kept
Two layers, 1.6 mm, 1 oz copper; no fuse in the tiles (the spec had a 0.5 A resettable one each; Logan, 2027-01-01: rely on the USB charger's protection); ERC, DRC, schematic, PCB, gerbers, drill, parts list with order codes in stock, placement file.

## Not done, or not possible here
- **White solder mask:** not set yet. The files work with any color. JLCPCB's cheaper assembly may allow white only with leaded solder, so it is Logan's choice when ordering.
- **Not measured:** the firmware has never run on a board. Heat, Wi-Fi range, colors through the print, contact force. All are calculated or simulated.
- **JLCPCB has not seen the files:** no upload, quote or order was made. Side plugs, Wi-Fi module and button are soldered by hand, the plugs in a printed guide (Logan, 2027-01-01, to save about 20 %).
- **Wi-Fi approval:** the chosen module's maker shows no certificate that we found. The Ai-Thinker module fits the same pads for about $0.74 more.
- **Few joins:** Amphenol promises 10 joins of the side plug and names 20 as the most. The set is meant to stay put.
