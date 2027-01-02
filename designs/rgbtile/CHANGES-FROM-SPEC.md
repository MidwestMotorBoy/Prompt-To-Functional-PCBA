# What changed from the written spec

Logan's spec of 2026-12-31 asked for three boards at 12 V: a round LED tile, a link and a master. Logan's later choices the same day replaced much of it. "Logan" below means Logan chose it; "design" means it was decided while designing and Logan can still change it.

## Removed
| Spec | Now | Who |
|---|---|---|
| Board B, the dog-bone link | None. Tiles touch directly through battery spring connectors pressing on solder posts | Logan |
| 1x5 sockets and headers, shared 12V / GND / DIM / GND / 12V | Three circuits per side: ground, a "neighbor is here" signal, 20 V. Park sides are dead until joined; the power board's contacts are always live | Logan |
| TLC555 dimmer, 100k knob, DIM wire | Brightness and color over Wi-Fi, from Home Assistant | Logan |
| 5.5 x 2.1 mm barrel jack | USB-C | Logan |
| Reverse-polarity P-MOSFET | None: USB-C can't be plugged in backwards | design |
| 3 A resettable fuse on the master | None. The charger's own limit, 45 W at most | Logan |

## Changed
| Spec | Now | Who |
|---|---|---|
| Tile: 150 mm circle | 4 inch (101.6 mm) square tile, board 98 mm across | Logan |
| 36 white LEDs, 12 strings, one MOSFET | 16 RGB LEDs, each controlled on its own. White is mixed from the colors | Logan chose RGB, no separate white, and addressable; 16 in an even grid: Logan |
| No microcontrollers | A Wi-Fi module (ESP8266) running WLED in every park | Logan |
| 12 V, up to 3 A | 20 V, up to about 1.5 A. USB-C chargers of 45 W or more offer 20 V, but 12 V is optional | Logan, for more parks |
| Sockets on the bottom | Contacts at the board edge. All parts on top except the Wi-Fi module, which lies underneath so that the LED grid is even | Logan |
| Ten tiles on one master | About 19 with 80 mA for the LEDs of each. The spring has no current rating yet; 1.5 A has to be proved on the bench | Logan chose 24 before asking for a lower price |
| Three 3.2 mm holes at 71 mm | Four 3.2 mm holes near the corners | design |
| Master: 50 x 40 mm with a 27 mm tongue, two M3 holes | 50 x 47.8 mm with a 40 mm wide edge and four holes | design |
| 3 A slide switch | None: it only worked through the detect circuit, which the power board no longer has. Pull the plug | design, following Logan's choice |
| SMBJ13A | SMBJ20A, for 20 V | design |
| 100 uF on the master | 10 uF, all a USB-C charger should see at its input | design |
| Temperature rise under 15 C | About 11 C average for the bare board in open air, 23 C at the hottest part. A closed tile runs warmer, so the LEDs start at 80 mA a park (about 14 % of what the LEDs could draw at full white), and the firmware dims them from 45 C and turns them off at 50 C on the board | not met at the hottest part |
| Parts at most 3 mm tall | The Wi-Fi module and contacts are taller. The print was drawn around the 3D file | not met |

## Kept
Two layers, 1.6 mm, 1 oz copper; no fuse in the tiles (the spec had a 0.5 A resettable one each; Logan, 2027-01-01: rely on the USB charger's protection); power light; ERC, DRC, schematic, PCB, gerbers, drill, parts list with order codes in stock, placement file.

## Not done, or not possible here
- **White solder mask:** not set yet. The files work with any color. JLCPCB's cheaper assembly may allow white only with leaded solder, so it is Logan's choice when ordering.
- **Not measured:** heat, Wi-Fi range, colors through the print, contact force. All are calculated or simulated.
- **JLCPCB has not seen the files:** no upload, quote or order was made. Springs and posts hang 0.2 to 0.8 mm over the board's edge, so the factory needs edge rails. Module and button are soldered by hand afterwards.
- **Wi-Fi approval:** the chosen module's maker shows no certificate that we found. The Ai-Thinker module fits the same pads for about $0.74 more.
- **Tiles out of line:** a side can switch on when two tiles are pushed together 3 to 7 mm out of line. In simulation nothing is harmed. The printed bumps keep the faces apart there, as long as the printed cover is on.
