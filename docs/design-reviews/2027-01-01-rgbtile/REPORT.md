# Design review of rgbtile rev R, 2027-01-01

16 fresh agents: 13 reviewers by topic, then 3 sceptics who tried to disprove all 69 findings. 42 confirmed, 22 partly, 3 unproven, 2 refuted. **None blocks.** Nothing was measured on hardware; heat and transistor results come from models. Verdict, severity and fix below are the sceptics'. Raw files: `<role>.json`.

## Should fix

| Id | Finding | Checked | Fix | Board change |
|---|---|---|---|---|
| 1-1 (same as 6-2) | If the single HERE-to-DETECT contact pair that wakes the receiving park's switch is lost, that park keeps running with all its current through a body diode, and neither firmware nor map says so | confirmed | See 6-2. | no |
| 2-1 | The bring-up plan treats all five P-channel switches (Q1 to Q4, Q6) as N-channel, so its stage 2 tables condemn a good board and accept a live open side | confirmed | Add both names to the regex AND force Q6 off in the bench19 state (through hints if the tool has a per-state field, otherwise by teaching it Q7). Regenerate, then check by eye: bench19 EDGE1-4, VBUS, CHARGER about 0 V; usb19 20V about 19 V, 5 V and 3.3 V up; usb5 20V about 4.3 V and START about 0.39 V. Also reported as 4-1 and 13-1. | no |
| 3-1 (same as 2-1) | The first-power part of the bring-up plan has wrong expected voltages: a good board is told to stop, and a board with side transistors fitted backwards passes | confirmed | See 2-1; take this finding's usb5 values. | no |
| 4-1 (same as 2-1) | The first-power tables expect the USB-C and side transistors to work backwards, so a good board is stopped and a board with a live 'dead' side passes | confirmed | Make the role check know these parts as P channel (or an override), regenerate the plan, check that open sides and VBUS read under 0.5 V, S2USB19 rails on. Do not touch the body diode line. | no |
| 5-1 | The maker allows 0.1 mm of depth error at the plug, the design counts on 0 to 0.8 mm. | partly | No board change. Let the plugs set the final place (soft springs, free +/-0.9 mm), base pitch as installed 101.6 +0/-0.15 mm, and S6.KNOCK must pass on millivolts in the seated place. | no |
| 5-2 | Height difference between two joined boards has no budget, and the maker allows 0.1 mm. | partly | Firm support 0.3 mm below the nominal height and a stop 0.3 mm above it (0.6 mm in all: covers 0.6 + 0.1 = 0.7 mm between neighbors). Seat the board by pressing right beside each plug BEFORE the top goes on; the top then only keeps it in, with under 2 N a side. | no |
| 5-3 | Seating a park can take 30 N a side and 120 N in the middle of four, twice what the README gives the print designer. | confirmed | 30 N a side and 120 N in all for the supports UNDER the board close to the plugs; press one side after the other. Measure in S6.PIN. | no |
| 6-1 | Powering up into a dead short overheats the HL3407A side switch that feeds the shorted park even if the charger cuts off instantly, and the setup guide tells the user to do exactly that, repeatedly. | confirmed | Guide: after a cut-off, unplug, take ALL parks apart, measure 20V to GND on each with a meter; only then plug the charger into each good one alone. Then check that open sides read under 0.5 V. In S6.SHORT add plugging in with the short present, on sacrificial boards, then S6.SIDE.dead. | no |
| 6-2 | One open DETECT contact in the receiving park leaves its side switch off while it still carries the whole current through its body diode, about 0.8 W in a SOT-23, and the lights look normal. | confirmed | Firmware only: B hears A, A's fresh packets show NOBODY on every side that could be B, for 60 s: 'bad joint, unplug and reseat', and lower the LED limit. Test case in test_park_map.cpp; line in the guide. | no |
| 7-5 (same as 6-2) | One bad DETECT contact makes a joint run through the side transistor's body diode: 6 to 10 times the heat, and the map does not say so | confirmed | See 6-2. | no |
| 10-1 | The LEDs are moisture sensitive and recommended for 240 C, but the order notes ask for neither baking nor the cooler Standard reflow. | partly | Ask for baking of C22461793 (60 C, 24 h) in the order. Standard assembly is a preference, not a must. | no |
| 10-2 | The USB-C socket's four shell legs get no solder from the factory files, and nobody is told to solder them. | confirmed | One line in ORDER-NOTES, and a step in the guide: look, and fill the four slots from the underside if empty. | no |
| 10-3 | The order notes describe a board that JLCPCB's Economic table does not offer, and moving to Standard adds about $88 per order before duty. | partly | Owner picks: Economic, white, leaded HASL (cheapest that is offered), if JLCPCB agrees to the overhanging plugs in writing; else Standard. Show both prices. | no |
| 11-1 | With its LEDs off the charger park still makes 60 to 70 % of its heat, so the 45/50 C guard cannot hold down the corner beside the USB socket | partly | PETG for everything that touches the board; measure U6's current and the PEG2 corner on the first board, stop above about 5 mA. | no |
| 11-4 | The rev R print list never says which parts must be PETG, though the model and the 45/50 C limits assume a PETG base | confirmed | Put in the print request: base, pins, springs, cover, caps in PETG or ASA; PLA only for the hollow park, never touching the board. Get a yes before printing. | no |
| 12-1 | The 240 mA ceiling can be lost for good from WLED's LED page: unticking the brightness limiter leaves no current limit, while the guard believes it set one | confirmed | Own current limit in handleOverlayDraw() at a fixed 36 mA a LED, after gamma. Calling initializeABL() alone does not cover a wrong LED mA. | no |
| 12-2 | Between 45 and 50 C the heat guard hardly dims bright or white tiles; they stay at full allowed current and then switch off | confirmed | Scale the allowed current, in the same code as 12-1. Then handle 11-6. | no |
| 12-3 | WLED's LED page will not save 160 mA: it demands 250 or more, which our firmware turns into 240, twice the LED current tiles should start with | confirmed | LED current as a setting of the heat guard (20 to 160 mA, start 80). | no |
| 12-5 | The guide powers the whole set first, so up to 19 parks open the same network WLED-AP at the same address and the owner cannot tell which one is being set up | confirmed | Add WLED_AP_SSID_UNIQUE, set up and name each park alone on the adapter's 5 V, then join. | no |
| 13-1 (same as same as 2-1, 3-1, 4-1) | The power-up plan has the side and USB transistors the wrong way round: it expects 18.3 V where a good board reads 0 V, and 0 V where a good board is fully on | confirmed | Add HL3407 and SI2319 to the pattern, regenerate the plan, check other boards made with the tool. | no |
| 13-2 | Unplugging the charger, or a tug on its cable, can pull the loose board out of its joint on side 3 | partly | Guide: switch off at the wall. Print: hold the CABLE a few cm from the plug with a little slack, not the plug. Add a 20 N pull to S6.KNOCK. | no |
| 13-3 | The USB opening given to the print designer is narrower than the board's own USB shelf and leaves no room for the board's float | confirmed | Opening x 18 to 34 mm, 12.4 to 20 mm above the table, through wall and cap. Anything magnetic starts after 34. | no |
| 13-4 | The channel for the neighbour's fingers is 2.5 mm deep but needs about 3.1 mm or more | confirmed | Channel 3.5 mm deep, 24 mm wide, same notch in the cover, 45 degree start at the top. | no |

## Found by the sceptics

| By | Severity | Finding | Fix |
|---|---|---|---|
| 14 | should_fix | Adding the two transistor names to the bring-up tool, as four reviewers advise, still leaves a wrong expected voltage at the USB socket | See 2-1: also hold Q6 off in the bench19 state, and read the regenerated tables by eye before use. |
| 14 | improve | A short on a park's own 20 V ring heats that park's USB transistor through its body diode while the charger is still at 5 V | Meter first, then charger: same guide line as 6-1. Watch Q6 in S6.SHORT. |
| 15 | should_fix | The plug has no stop below, and nothing in the print notes says what stops the board when it is pressed down | Supports under the board on both sides of each plug, 0.3 mm below the nominal height, able to take 30 N each side. Press first, close the top after. |
| 15 | should_fix | The centering springs may be strong enough to hold two joined boards off their seated place | 1 to 2 N/mm in each direction, total over the board. |
| 15 | improve | Four parks in a square close a ring of four plugs that each give only 0.1 mm | Add one 2 x 2 set of bare boards to the tests before a large order; measure every joint. |
| 16 | should_fix | Stock WLED freshly loaded and set up can heat a closed tile far past PLA's and PETG's limits, yet the guide says it runs on the board and the bring-up hints tell the tester to load it | Remove the sentence, point hints.json to park-wled-16.0.1.bin, say 'never stock WLED in a closed tile'. 13-7 names the hints part. No hardware backstop exists, by the owner's decision. |
| 16 | improve | The fixes of 12-2 and 11-6 depend on each other, and the +8 C of 11-2 can turn a healthy charger park dark | Change limiter, dim start and correction together, with one test on resulting mA. |

## Improve

| Id | Finding | Checked | Fix | Board change |
|---|---|---|---|---|
| 1-2 | README's statement that two contacts out of place keeps the side dead is wrong for the new plug, and the shift test still uses the old pins' distances | confirmed | Correct the README line; S6.SHIFT at 3, 6 and 9 mm both ways, 0.2 A limit, no common ground (no second serial adapter). | no |
| 1-3 | Open plug contacts can be touched, and a static discharge on DETECT has only Q5's 40 V collector to go to; if Q5 shorts, all four sides of that park go off | unproven | Accept with end caps. If the layout is reopened, one bidirectional 24 V ESD part per DETECT contact rather than one on PING. | yes |
| 2-2 | The setup guide does not say to use a single-port charger: on many multi-port chargers, plugging in a phone interrupts or lowers the 20 V and the whole set restarts or goes dark | confirmed | One line in the guide: single-port charger, or leave the other ports empty. | no |
| 2-3 | A charger without 20 V gives no sign of itself: at 5, 9 or 12 V the set is simply dark, at 15 V it lights and the 'charger here' input sits between the chip's low and high limits | confirmed | Text in the guide only; leave R18/R19. | no |
| 3-2 | Loading the first firmware can drive all 16 LEDs to full white from the serial adapter's 5 V, more than a USB port's 500 mA | partly | Guide: LEDs may flash white while loading; use a 5 V source good for 1 A, or 460800 baud. Role 4 reports the same as 4-3. | no |
| 3-3 | The 3.3 V regulator has only ceramic output capacitors, which its data sheet does not cover, and no check looks for oscillation | confirmed | One scope check on TP3 with the radio sending. No part change before that. | no |
| 3-4 | CHANGES-FROM-SPEC lists a 'power light' as kept, but the board has none | confirmed | Correct the document. Do not change the board for it. | no |
| 4-2 | The Tag-Connect pads take 3.3 V from the cable, which may be too weak for the radio, and the common 5 V cable destroys the module; 5 V on that pad would solve both | partly | Make J7 the normal way. If the layout is opened anyway: J8.1 to 5V, 1k in J8.2 and J8.6, new silk text. | yes |
| 4-3 (same as 3-2) | Programming data goes straight into the LED chain and may light it full white from the adapter's 5 V | unproven | Power the 5 V pin from a 1 A source while loading; measure the current on the first board. | no |
| 4-4 | The heat test asks for the thermistor to be shorted, which puts 3.3 V on an input made for 0 to 1 V | confirmed | Test with 10k across RT1, never a short. Series 10k at the next layout change. | no |
| 5-5 (same as 1-2) | Two contacts out of line the other way DETECT lands on the neighbor's 20 V, not on ground, and the lock-out does not hold the side off. | confirmed | Correct the README sentence, add the 6 mm shift both ways to the bench plan; loose boards only with the charger out. | no |
| 5-6 | The plug's two hold-down pads carry two to three times the joining force and have no via near them. | confirmed | If the board is made again anyway: 0.6/0.3 GND vias outside the pads, e.g. J11 (163.06,52.65) and (136.77,52.55), J21 (197.35,113.06) and (197.45,86.77), J31 (136.62,147.13) and (163.23,147.45), J41 (102.65,113.06) and (102.26,86.97). All inside ground on both layers, 2.9 mm or more from any other net. | yes |
| 5-7 | The order notes leave out the maker's soldering conditions for this plug. | confirmed | Put the three numbers in ORDER-NOTES and inspect the plug joints of the first board. | no |
| 6-3 | A dead short at the far end of a long line draws only about 3 to 4.4 A, so a 65 W charger may not cut off and a 100 W one does not, until a side switch has burned. | confirmed | State the reason beside the 45 W rule; feed long lines in the middle. | no |
| 6-4 | With a charger that falls back to 15 V a long line half works: the last parks never start and the line sits below the 14 V under which the guide says sides can wake wrongly. | partly | Leave R2 at 10k. Guide text: charger must list 20 V, single port (with 2-2, 2-3). | no |
| 7-1 | Worst single fault: a partial short from 20 V to ground burns up to the charger's whole power in one spot, and the heat guard neither stops it nor reports it as a fault | partly | Firmware fault state when RT1 stays over 60 C or rises 2 minutes after LEDs off, shown on the map and in Home Assistant; recommend 30 W up to 10 parks. Flex-termination C1 is a same-pad part swap. | no |
| 7-2 | If the 5 V converter's upper switch fails short, 20 V goes straight onto the 5 V rail and into all 16 LEDs, the buffer and the 3.3 V regulator | partly | Optional SMAJ5.0A on 5V if the layout is opened for another reason. | yes |
| 7-3 | A short on the 3.3 V rail is held for good by the AMS1117 at its overheat limit, while the heat guard is without power | partly | S1/S2 tests find assembly shorts. Keep print 10 mm from U3. Guide: a park that stays dark must be taken out, not left in. | yes |
| 7-4 | D1 is a leaky Schottky always across 20 V in the warmest part of the board; a part at its data sheet limit can heat itself up without end | partly | Keep D1. Measure its leakage hot on the first boards (20 V, 80 C, under 2 mA). README: say D1 is sacrificial in the reversed case. | no |
| 7-6 | If Q6 shorts, or Q7 or R20 opens, the unused USB-C socket carries 20 V, and the firmware knows it but says nothing | confirmed | Firmware warning: 'two chargers, or the socket of park X is live: do not plug anything in'. | no |
| 7-7 (same as 3-2) | While firmware is loaded through the serial pins, the LED chain reads the serial data and can go to full white, more than a USB port's 5 V pin may give | partly | See 3-2. | no |
| 7-8 | Damp on an open side switches on exactly the 20 V contact that the damp then lies across; end caps are not in the setup guide | partly | End caps in the printed set and in the guide; 'unplug if wet'. | no |
| 8-1 | All ground current of the USB-C socket, for the whole set, leaves its corner through only two 0.3 mm vias. | confirmed | Vias as proposed: all three lie in GND on both layers, 1.5 mm or more from the edge, no keep-out hit. | yes |
| 8-2 | The ground beside the USB-C socket is not joined to side 2 right next to it, so that return current, and U6's capacitor C17, go the long way around the board. | confirmed | Add this one via first: it fixes 8-2 and gives 8-1 a third way out. | yes |
| 9-1 | Magnets where the README puts them would sit about 10 mm from the Wi-Fi antenna, and the Wi-Fi test does not cover a joined set | unproven | Keep metal away from the antenna corner and run S6.WIFI once in a joined set. | no |
| 9-3 | Connector, warning and pin labels are 0.8 to 0.9 mm high, under the 1.0 mm noted for JLCPCB, and the DFM gate has no text-height check | partly | If the board is made again, set the Tag-Connect warning to 1.0 mm. Leave the side names. | yes |
| 9-4 | The two CC contacts of the USB-C socket run to U6 with no ESD part | partly | Leave it for a later revision. | yes |
| 10-4 (same as known.md (rails)) | There is no panel drawing, and the 5 mm rail JLCPCB adds by itself would sit under the plugs' fingers. | partly | Put numbers in the note: rails only at sides 1 and 3, beginning at y <= 46 and y >= 154, held at the straight edges y 57.5 and 142.5. | no |
| 10-5 | The plug purchase cannot be undone and carries fees and spares that the order notes do not list. | partly | Buy 5 to 10 loose plugs first, add spares to the count. | no |
| 11-2 (same as 11-1) | RT1 reads 5 to 8 C below the board at the hot corner and about 15 C below U6, so a 50 C limit is not a 50 C board | partly | Keep the correction at 0 until the first board is measured, then set it for the charger park only. Moving RT1 is not worth a new layout. | no |
| 11-3 (same as 8-2) | U6's heat is caught in a 195 mm2 ground island | confirmed | Join the island when the layout is opened for 8-1/8-2. | yes |
| 11-5 | The power-up plan's heat check S6.FIRST still has the older boards' numbers and no probe at the hot corner | confirmed | Expect 48 to 54 C, add probes at U6, PEG2 and its pin; repeat with LEDs off. | no |
| 11-6 | At normal temperatures middle parks already sit at the 45 C dimming point, so tiles of one set will differ in brightness | partly | Together with the 12-2 fix: start dimming at 47 C, or share the lowest level between parks. | no |
| 11-7 | README reads the CH224A's 1.8 mA as a minimum; the data sheet lists it as typical | partly | Write 'columns shifted in the data sheet, probably 1.8 typical, 12 maximum' and measure it. | no |
| 12-4 | The guide says later updates come from the WLED app or Home Assistant, but neither can update this firmware | confirmed | Correct the sentence in the guide: own .bin only, at /update, never ignore the validation. | no |
| 12-6 (same as 11-2) | The offset setting lets the board reach 65 C although code and README say no setting passes 60 C | confirmed | Also cut off at an uncorrected 60 C. | no |
| 12-7 | First firmware goes through four empty holes with nothing in them to hold a cable, and the guide does not say so | confirmed | Name a 4 pin, 2.54 mm pogo clip in the guide. | no |
| 12-8 | Two sets on one home network break the map: only the first set is placed, and 24 parks are the most in total | confirmed | Map only the parks reached from this one; say the limit in the guide. | no |
| 13-5 | The first 19 V is to be fed through clip leads on flat 1.5 mm pads, which a clip cannot hold | confirmed | Solder two wires. Plated holes at the same places fit both layers after a refill, if the board is made again. | yes |
| 13-6 | The guide's only check after hand soldering looks at nets the module and the button do not touch | confirmed | Measure TP3, TP1 and TP2 to TP4. | no |
| 13-7 | The power-up plan never programs the board, and its hint file names stock WLED, which has no heat guard | confirmed | Add the programming step, correct the hint. | no |
| 13-8 (same as 4-4) | S6.CUTOFF tells the tester to short RT1, which puts 3.3 V straight on an input made for 0 to 1 V | confirmed | Bridge with 15k as proposed. | no |
| 13-9 (same as 3-4) | CHANGES-FROM-SPEC says the power light was kept, but the board has none | confirmed | Correct the line. | no |
| 13-10 | The 8.4 mm post under the antenna corner can touch the module now that the board floats | confirmed | Keep 8.4 mm and cut a flat toward the module, 2 mm or more from it. | no |

## Dropped

| Id | Finding | Checked | Fix | Board change |
|---|---|---|---|---|
| 5-4 (same as known.md (missing drawing)) | Public listings do not confirm that 10120045-600LF is the 6 way version of the drawn part. | refuted | Keep the existing gate: read the 6 way drawing or lay a loose plug on a 1:1 print before ordering boards. | no |
| 9-2 | The antenna lies over solid board material, the last of the three ways in the module maker's list | refuted | None. S6.WIFI decides. | no |

## Numbers for the printed base

| Item | Value | Basis |
|---|---|---|
| Force to join | 30 N a side, 120 N with four neighbors; proof load 150 N | GS-12-1079 p. 4 table: 5 N a contact maximum, scaled to 6 contacts; 150 N is margin |
| What takes it | firm support under the board on both sides of each plug, outside the 24 mm channel | the plug has no stop of its own below |
| Force that keeps the board in after joining | under 2 N a side from the top; the top must hold at least the same as a stop | minimum parting force 7.5 N a side (2.5 N per 2 contacts, scaled) |
| Channel for the neighbor's fingers | 3.5 mm deep, 24 mm wide, top to bottom of the wall, same notch in the cover | 2.2 past the face + 0.9 float + 0.2 print = 3.3; width 21 + 2 x 1.1 = 23.2 |
| USB opening, side 1 | x 18 to 34 mm right of the middle, 12.4 to 20 mm above the table, through wall and cap | shelf 19 to 33 and plug 20.4 to 32.8, +/-0.9 and 0.1 to 0.2; height 12.95 to 19.45 +/-0.3 and 0.2 |
| Height play | 0.3 mm up and 0.3 mm down from nominal (0.6 in all) | neighbors can differ 0.63 mm on a good print (99.7 %); 0.6 + 0.1 float = 0.7. A poor print (0.93) does not fit |
| Sideways play | +/-0.9 mm free each way, resting within 0.3 mm of the middle | two boards 0.3 each + 0.2 between bases = 0.8 against about 1.0 mm of lead-in; final place +/-0.1 |
| Depth | same +/-0.9 mm; aim slightly close, never more than 0.3 mm too far apart (my margin, to be tested) | contact is 0.8 mm from the blade's tip; seated float 0.1; round noses push boards apart, nothing pulls them together |
| Springs | 1 to 2 N/mm in all per direction, instead of 4.4 | at 0.8 mm under 2 N, well below the 7.5 N hold; estimate |
| Pitch of installed bases | 101.6 +0/-0.15 mm average, gaps included | joined plugs fix 101.6; the 9th board from the middle then is 1.35 mm off, less 0.9 mm of float in the plugs (9 x 0.1), inside 0.9 mm play less 0.3 rest |
