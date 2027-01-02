# mapwire: the map fits through HERE and DETECT, no extra contact
Simulated (ngspice, generic transistors) or calculated unless marked "read". Nothing measured.

## Pick: a beacon through capacitors (5 GPIOs, 20 small parts a park)
Each side's GPIO puts small pulses on its own HERE pin: "park 7, side 2". The neighbor's four DETECT lines share one transistor and one GPIO. Its own side comes from the reverse message: two square parks share only one joint, so "B side 4" heard by A plus "A side 2" heard by B gives A2-B4, so also the rotation.

**Per side k**
- Send: `GPIO - node - 4.7k - 10n - HEREk`; `470R` node to GND. R4k5 (27k) stays.
- Hear: `DETECTk - 1n - SUM`.

**Once**
- `SUM - 470R - base` of an MMBT3904, emitter to GND, collector to GPIO5 (internal pull-up).
- `100k` 3.3 V to SUM; 1N4148WS, anode GND, cathode SUM.
- Normally on, GPIO5 low; each falling GPIO edge makes one 13 to 29 us high pulse for the interrupt.

Send: GPIO16, 14, 12, 13. Hear: GPIO5.

| Check | Result |
|---|---|
| DETECT joined | 10.8 V at 20 V, pulses +/-1.7; 9.5 to 12.3 (18 to 21 V, 0 to 60 C, 1 %). Open: bus voltage |
| GPIO5 | 0.03 V at rest, 3.25 V in a pulse; needs 0.83 / 2.48 ([read](https://documentation.espressif.com/0a-esp8266ex_datasheet_en.html)) |
| 144 corners, 1, 2, 4 sides joined | no pulse lost |
| Margin | works at 0.9 V of GPIO swing; 2.64 guaranteed |
| False pulse | needs a 50 us bus step of about 0.6 V (1 side joined) to 0.9 V (4) |
| Neighbor's gate drive, worst corner | 4.97 V, 4.88 while sending; 4.4 with a GPIO toggling endlessly up to 50 kHz: stays on |
| Unpowered sending pin, HERE on live DETECT / 21 V | 0.7 / 1.9 V, gone within 1 ms (limit 3.6) |
| DETECT to GND / 20 V | off in 2.6 / 1.6 ms, as before; neighbor leaves: 7.5, was 7.4 |

**Boot.** GPIO16 is driven high, 12 to 14 pulled high, 4 and 5 float ([read](https://kevinstadler.github.io/notes/esp8266-wemos-d1-mini-pin-state-reset)). Harmless: capacitors block steady levels, so the 12k to 150k window is unchanged and no level opens, closes or latches a side. The checksum rejects boot edges. A dark neighbor still shows 27k.

**Parts, all without loading fee:** 4x C23162 4.7k, 4x C57112 10n, 4x C1588 1n, 5x C23179 470R, C25803 100k, C20526, C2128. **$2.10 for 10 parks, $3.90 for 19**, joints and duty included.

**Firmware.** 26 bits (16 ID, 2 side, 8 check) as 1 or 2 ms gaps: 40 ms a side, 3 s for 19 parks taking turns over Wi-Fi, repeated. Live: a new park appears seconds after it boots; a removed one goes after three missed rounds.

**Failure modes**
- Real 20 V ripple is unknown; the cure is a part value.
- One bad signal contact: one side unknown.
- **The power board has no processor: the map cannot show where it plugs in.** Mark it by hand.
- Board: 20 parts and five tracks to crowded sides, the real cost. Print: none.

## Others
| Rank | Idea | Verdict |
|---|---|---|
| 2 | Joint of 24k + 3.3k driven by the GPIO, 12 fewer sending parts | Saves about $1 per 10 parks. DETECT 10.7 to 11.7 V, fast edge only 0.5 V: noise margin gone |
| 3 | One sender, 4051 (C21379) listening | Same map, $5.90 / $11.20 |
| 4 | Transistor adds 47k across 27k | DETECT 8.4 V, nearer lock-out; a stuck pin stays there |
| 5 | Hard open / short of HERE | Gate loses 0.15 / 0.55 V in 50 us, 2.2 / 4.4 V in 500 us. Safe to about 50 us; a stuck pin turns the neighbor off |
| 6 | DETECT divided into a GPIO | 21 V open at 3.5 V makes joined 1.8 V: undefined level |

## The cheap test
Breadboard: two ESP8266 boards, one real side circuit, three dummy sides (same resistors), 20 V supply. One sends; the other runs our WLED, Wi-Fi and LEDs busy, and counts frames for an hour with 1 and 4 sides joined. Scope GPIO5, gate, bus; step a 0.5 A load.
**Pass:** over 90 % of frames good, no false ID, gate drive moves under 0.2 V, bus steps under 0.3 V.
