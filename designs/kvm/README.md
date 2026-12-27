# KVM: two computers, one HDMI monitor, one set of USB 3.0 devices

Made 2026-12-27 at Logan's request: "do a usb 3.0 and hdmi KVM". This folder is the circuit as code and its checks; the
layout pack is `tools/layout/boards/kvm`. **Nothing has been ordered or built.** Everything beyond that one sentence is an
assumption, listed in `requirements.yaml` as open until Logan accepts or changes it.

What makes this board different from the others: **38 stretches of fast pairs**, 5 Gbit/s USB and 6 Gbit/s per lane HDMI,
through two switches and a hub, on six layers.

## What it does

- Two computers, each with one HDMI cable and one USB 3.0 Type-B cable, share a monitor and four USB 3.0 Type-A ports.
- One button moves the monitor and the USB devices together. Two blue LEDs show which computer is selected. A two-pin header
  takes a remote button.
- 12 V, 2.5 A adapter (5.5 x 2.1 mm, centre positive). Each USB port gives up to 0.9 A. Neither computer powers the board.
- HDMI is passed through by a passive switch rated for 4K at 60 Hz. There is no retimer, so cable length matters.
- With a blank controller the pull resistors select computer 1 with everything on, so it can be tested before any firmware
  exists. **The firmware is not written.**

It does not store the monitor's EDID. The computer that is not selected sees the monitor unplugged, so its windows may move.

## Circuit (162 parts, 146 nets, `top.py`)

| Block | Parts |
|---|---|
| Power (1xx) | jack, 3 A fuse, reverse-polarity FET, SMBJ15A, LMR33640 5 V 4 A buck, TLV62569 1.1 V buck for the hub core, AP7361C 3.3 V |
| Hub (2xx) | TUSB8041I (QFN-64), 24 MHz crystal, coupling capacitors on every transmit pair |
| USB computers (3xx) | two Type-B receptacles, HD3SS6126 switch, ESD arrays |
| USB devices (4xx) | two stacked Type-A receptacles, two TPS2561 dual port switches (about 1.1 A per port), ESD arrays |
| HDMI (5xx) | three receptacles, TS3DV642 switch, ESD arrays, TPS2051C for the monitor's 5 V |
| Control (6xx) | STM32G030F6, button, two LEDs, SWD header, remote button header |

### Pair order

The chips were turned, and channels assigned, so that the pairs run without crossing each other on one layer:

- HD3SS6126 port B is computer 1 and port C computer 2; channel 1 carries TX (hub to computer), channel 0 carries RX.
- Both upstream SuperSpeed pairs are swapped P/N at the hub **on purpose**. TI's TUSB8041 datasheet allows it: the link finds
  the polarity in training. The USB 2.0 pair may not be swapped and is not.
- TS3DV642 port A is computer 1, port B computer 2; its channels 0 to 3 carry TMDS D2, D1, D0 and clock.

## Layout

116 x 74 mm, 6 layers, all parts on top. In1 and In4 are unbroken ground, so every pair on F.Cu and B.Cu has ground beside it.
In2 is the 5 V layer, In3 the 3.3 V layer with a 1.1 V island under the hub; the port supplies are islands in both.

- USB pairs 0.15 mm wide, 0.16 mm apart: 90.0 ohm. HDMI pairs 0.13 / 0.22 mm: 100.6 ohm. Both from the field solver
  (`tools/layout/si`) for a JLC06161H-3313 stack **typed from memory**.
- `layout/routes.py` holds the centre lines, `layout/pairs.py` draws both lines of every pair, equalises them and places the
  ground vias; `layout/power.txt` is the hand power copper. The router only laid the slow signals.

To redraw the pairs after a move: `python3 designs/kvm/layout/pairs.py <run folder> > lines.txt`, then put `power.txt` and
those lines in the run's `copper.txt`.

## Results

| Check | Result |
|---|---|
| Schematic sheets against the code, ERC | 0 differences, 0 errors |
| Requirements gate (draft) | pass, 22 assumed answers still open |
| Sourcing gate | pass, 45 lines; about $378 for parts and assembly of five boards, without the bare boards |
| First power-up plan | 72 checks, gate pass |
| Routing | every net joined, 0 DRC errors |
| Layout rules | 99 of 99 hard, 182 of 196 soft |
| Pairs | 38 stretches; solver values 90.0 ohm (USB) and 100.6 ohm (HDMI) on the assumed stack-up |
| Copper loss | 0.056 W of 0.35 W |
| Input loop, 5 V converter | 0.54 nH, pass |
| Input loop, 1.1 V converter | **misses the kit's gate**, see open item 6 |
| Hottest spot | **60 K rise at U101 against a 45 K target**, see open item 7 |
| Fab file check (offline) | pass with warnings, see open item 4 |

The kit's overall grade is therefore FAIL, on the 1.1 V loop alone. The heat target is scored, not gated.

Soft rules missed: coupled-gap share on four short stretches at the hub or a connector (UM_TX, UH_TX, P3_D, P4_D), impedance share on
P4_D (67 % of 70 %), a ground via 1.57 and 2.02 mm from two USB 2.0 via pairs (1.5 mm asked), stubs to the slow-line ESD parts at
three HDMI connectors, crystal capacitors and crystal track length, and C303 and C103 a little far from their pins.

To rebuild the circuit: `SYMBOL_DIRS=<KiCad symbols folder> ./build.sh`, then `./make_start_board.sh`.

## Open items before anyone builds this

1. **The assumptions**: two computers, four ports, 4K at 60 Hz, a 12 V barrel jack, no EDID memory.
2. **The stack-up is unverified.** JLCPCB's page was not reachable. Check the 3313 table, correct the widths if it differs, and
   order impedance control.
3. **USB-B connector stock**: 36 at LCSC when checked (Wuerth 692221030100); five boards need ten.
4. **Vias in pads.** Many ground and supply vias sit in capacitor pads, and the large pads of C101, C411, C421, C431, C441, D101,
   L101 and U103 could draw solder away. Order them filled and capped, or have them moved.
5. **Limits typed from memory**, marked UNVERIFIED in `limits/`: TPS2051C, TPD4E02B04, TPD4E05U06, AO4407A, AP7361C, STM32G030.
6. **1.1 V converter (U102).** The loop is 0.95 nH, inside this design's 3.5 nH budget. The gate estimates an 8.8 V spike on the
   switch pin against the 6 V DC rating and fails it. TI also allows 9 V for under 10 ns, so the estimate fits, with 0.2 V to
   spare. Measure it on the first board. C111 returns 1.77 mm from the ground pin where the rule asks 1.5 mm; the SOT-23-5 pin
   order does not allow less with an 0603 part.
7. **5 V converter heat (U101).** The model gives a 60 K rise in still air with all four ports at 0.9 A, so about 85 C on the board
   at 25 C ambient and 100 C at 40 C. The 1.5 W loss behind it is an estimate. More copper, a slower converter version or less
   port current would lower it.
8. The Type-B footprint was drawn from the maker's sheet, not taken from a library. Check it against a real part.
9. Check the 36 part rotations listed in `fab/ORDER-NOTES.md` in JLCPCB's placement preview.
10. Firmware and an enclosure do not exist yet. 27 references are hidden because there was no room for readable text.
11. Certification (USB-IF, HDMI) was not considered.
