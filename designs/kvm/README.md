# KVM: two computers, one HDMI monitor, one set of USB 3.0 devices

Made 2026-12-27 at Logan's request: "do a usb 3.0 and hdmi KVM". This folder is the circuit as code and its checks; the
layout pack is `tools/layout/boards/kvm`. **Nothing has been ordered or built.** Everything beyond that one sentence is an
assumption, listed in `requirements.yaml` as open until Logan accepts or changes it.

Second version, the same day: Logan chose surface-mount USB-C for all six USB ports, and asked for readable, annotated
schematics and for a penalty on tracks that leave pads badly. A design review and two converter changes are in it as well.

What makes this board different from the others: **69 stretches of fast pairs**, 5 Gbit/s USB and 6 Gbit/s per lane HDMI,
through two switches and a hub, on six layers.

## What it does

![Block diagram](docs/block-diagram.svg)

- Two computers, each with one HDMI cable and one USB-C cable, share a monitor and four USB-C device ports (USB 3.0,
  5 Gbit/s). Plugs go in either way round.
- One button moves the monitor and the USB devices together. Two blue LEDs show which computer is selected. A two-pin header
  takes a remote button.
- 12 V, 2.5 A adapter (5.5 x 2.1 mm, centre positive). Each device port gives up to 0.9 A at 5 V, and only while a device is
  plugged in. Neither computer powers the board, and the board does not charge laptops.
- HDMI is passed through by a passive switch rated for 4K at 60 Hz. There is no retimer, so cable length matters.
- With a blank controller the pull resistors select computer 1 with everything on, so it can be tested before any firmware
  exists. Bridging jumper JP601 selects computer 2 instead. **The firmware is not written.**

It does not store the monitor's EDID. The computer that is not selected sees the monitor unplugged, so its windows may move.

## Circuit (253 parts, 244 nets, `top.py`)

| Block | Parts |
|---|---|
| Power (1xx) | jack, 3 A fuse, reverse-polarity FET, SMBJ15A, TPS56637 5 V 4 A buck, TPS562201 1.1 V buck for the hub core, AP7361C 3.3 V |
| Hub (2xx) | TUSB8041I (QFN-64), 24 MHz crystal, coupling capacitors on every transmit pair |
| USB computers (3xx) | two USB-C receptacles, HD3SS3220 at each (finds which way round the plug is and picks the lanes), HD3SS6126 switch between the computers, ESD arrays |
| USB devices (4xx) | four USB-C receptacles with an HD3SS3220 each, two TPS2561 dual port switches (about 1.1 A per port), ESD arrays, 2.2k at each port to empty it within USB-C's 0.65 s |
| HDMI (5xx) | three receptacles, TS3DV642 switch, ESD arrays, TPS2051C for the monitor's 5 V |
| Control (6xx) | STM32G030F6, button, two LEDs, SWD header, remote button header, test pads for every rail |

### Pair order

The chips were turned, and channels assigned, so that the pairs run without crossing each other on one layer:

- HD3SS6126 port B is computer 1 and port C computer 2; channel 0 carries TX (hub to computer), channel 1 carries RX.
- Some SuperSpeed pairs are swapped P/N **on purpose**, at the hub's upstream port, on the hub side of the device ports and in
  one lane of every USB-C port. TI's TUSB8041 datasheet allows it, and a USB 3.0 receiver finds the polarity in training. No USB 2.0 pair is swapped.
- TS3DV642 port A is computer 1, port B computer 2; its channels 0 to 3 carry TMDS D2, D1, D0 and clock.

## Layout

116 x 74 mm, 6 layers, all parts on top. In1 and In4 are unbroken ground, so every pair on F.Cu and B.Cu has ground beside it.
In2 is the 5 V layer, In3 the 3.3 V layer with a 1.1 V island under the hub; the port supplies are islands in both.

- USB pairs 0.15 mm wide, 0.16 mm apart: 90.0 ohm. HDMI pairs 0.13 / 0.22 mm: 100.6 ohm. Both from the field solver
  (`tools/layout/si`) for JLCPCB's JLC06161H-3313 stack. Every layer thickness and material constant was checked against
  <https://jlcpcb.com/impedance> on 2026-12-27. With JLCPCB's thicker solder mask between the lines (1.2 mil) the solver
  gives 87 to 97 ohm, still within 5 %.
- `layout/routes.py` holds the centre lines, `layout/pairs.py` draws both lines of every pair, equalises them and places the
  ground vias; `layout/power.txt` is the hand power copper. The router only laid the slow signals.

To redraw the pairs after a move: `python3 designs/kvm/layout/pairs.py <run folder> > lines.txt`, then put `power.txt` and
those lines in the run's `copper.txt`. After routing and cleanup, `layout/finish.py` puts the connector pins on spokes and names
the layers, and `layout/silk.py` places the text.

## Results

| Check | Result |
|---|---|
| Schematic sheets against the code, ERC | 0 differences, 0 errors |
| Requirements gate (draft) | pass, 21 assumed answers still open |
| Sourcing gate | pass, 59 lines; $383 (Economic) to $390 (Standard) for parts and assembly of five boards, without the bare boards |
| First power-up plan | 111 checks, gate pass |
| Routing | every net joined, 0 DRC errors |
| Layout rules | 171 of 171 hard, 311 of 338 soft |
| Pairs | 69 stretches, length mismatch under 0.1 mm in each; 90.0 ohm (USB) and 100.6 ohm (HDMI) at the drawn width and gap |
| Impedance over the whole length | SuperSpeed 92.4 ohm on average, worst spot 102.2; HDMI 101 to 102, worst spot 109.1 (the highest spots are where the lines spread at a pad) |
| Layout kit's gate | pass |
| Copper loss | 0.077 W of 0.35 W |
| Input loops | 5 V converter 0.54 nH (limit 4.38), 1.1 V converter 0.75 nH (limit 3.89), pass |
| Hottest spot, all ports at 0.9 A | 5 V converter pads 44.5 K above the room (target 45), 49.8 K at one corner of the chip, see open item 6 |
| Tracks that leave a pad badly | 114 of 990 after routing, 38 of 991 after the tidy steps with the pad exit price |
| Fab file check (offline) | pass with warnings, see open item 3 |

Soft rules missed: coupled-gap share of the two transmit pairs at each USB-C port (5 to 7 mm between the connector's 0.5 mm pins and the
capacitors, too short to close the gap), a ground via 2 to 3 mm from the USB 2.0 vias under each USB-C shell (1.5 mm asked), impedance
share on one USB 2.0 pair (68 % of 70 %), stubs to the slow-line ESD parts at the three HDMI connectors, crystal tracks 10.1 and 11.2 mm
(10 asked), and C301, C303 and C318 a little far from their pins.

To rebuild the circuit: `SYMBOL_DIRS=<KiCad symbols folder> ./build.sh`, then `./make_start_board.sh`.

## Open items before anyone builds this

1. **The assumptions**: two computers, four ports, 4K at 60 Hz, a 12 V barrel jack, no EDID memory.
2. **Order impedance control** with stack JLC06161H-3313, or the pair widths mean nothing.
3. **Vias in pads.** Many ground and supply vias sit in capacitor and resistor pads, and the large pads of C101, C411, C421, C431, C441,
   D101, L101 and U103 could draw solder away. Order them filled and capped.
4. **Limits typed from memory**, marked UNVERIFIED in `limits/`: TPS2051C, TPD4E02B04, TPD4E05U06, AO4407A, AP7361C, STM32G030.
5. **Footprints to check against a real part**: TPS56637 (U101), drawn from TI's sheet, and the USB-C socket.
6. **5 V converter heat (U101).** At 40 C in the room and all four ports at 0.9 A the board reaches about 90 C at one corner of the
   chip. The 1.1 W behind it is an estimate. The kit's own thermal model reads higher (58.6 K) because it puts equal heat on
   every pad, a 0.25 mm sliver included; the figures above split the heat so that the chip's three power pads sit at one temperature.
7. **USB-C limits**: 5 Gbit/s and 900 mA at 5 V, no power delivery, no DisplayPort over USB-C, no laptop charging.
8. Check the part rotations listed in `fab/ORDER-NOTES.md` in JLCPCB's placement preview.
9. Firmware and an enclosure do not exist yet. 96 references are hidden because there was no room for readable text.
10. Certification (USB-IF, HDMI) was not considered.
