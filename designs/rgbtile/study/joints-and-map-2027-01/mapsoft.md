# mapsoft: a map with no new parts
Nothing measured. R read, C calculated/simulated, G guessed.

**Software can make a full map (place and rotation) for $0, but only on request.** It misses parks rearranged with the plug out, which is how our README says to do it. A map that follows by itself needs an electrical method.

## Ranked (1 to 3: no parts, $0 at 10 and 19, no board or print work)
**1. Tap map (pick).** Parks light one at a time, only along their own side 1. On a phone grid the owner taps the edge that glows: one tap gives place and rotation.
- Exact if tapped right; under a minute for 19 (G).
- Added: page says "new, tap its place". Removed: greyed out.
- Fails: mis-tap (a closing sweep shows it); side 1 hidden by rock.
- Work: one page, small add-on.

**2. Phone video.** Each park blinks its number, then lights its left, top, right, bottom half. About 15 s (G). Yields the same; film again after a change.
- The lit half glows 4 to 8 times brighter on its side. Rotation right in 1,800 of 1,800 simulated cases, ice over 15 or 40 %, room light up to 30 times the park's (C, `halves.py`). Not modelled: shake, glare, auto-exposure, light guided inside plastic.
- A single color photo is weaker: rock hides corners.
- Others (R): xLights, color-coded video, warns of reflections [1]; MariMapper, one LED at a time, dim room, tripod [2]; Twinkly Squares, steady phone [3].
- Live camera needs https or localhost (R [4]), which a park does not offer. Filming through a file button should work (G; no https rule in [5]).
- Fails: shake, hidden ice. Much more code.

**3. Power-up order.** Sides open 20 to 65 ms apart, hinting at steps from the power board. At best "layout may have changed" (G).

**4. Light through the seam.** Our LEDs cannot sense; it needs 4 phototransistors (C5337512, type e, 4,864 in stock) plus pull-ups: about $6 / $7 for 10 / 19 (C). Live, with side and rotation. Fails: room light, the joint blocking the opening.

**Rejected**
- Signal strength: side versus diagonal is 3 dB (C); published position error is about 0.5 m (R [6]).
- Round trip: 4 cm is 0.27 ns, one processor cycle 12.5 ns (C).
- Load step: 1.2 mV per side switch (C); the only analog input is taken.

## Software
**Storage:** every park keeps the whole map: revision, then MAC tail, x, y, rotation (about 300 bytes for 38). Broadcast on change, highest revision wins. Home Assistant holds a copy.

**Staying right:** one park restarts alone: "check me". All restart: keep the map, ask "still right?" with a sweep. Moved unplugged: **undetected**.

**Showing:** any park's page, or a Home Assistant picture-elements card made from the map (G).

**Gives:** waves across the set, "light the north side", a drawing of offline parks. A dark *side* needs an electrical neighbor signal.

**WLED 16.0.1 (source read)**
- Stock WLED can show a window of one shared picture: in 2D setup, a 4 x 4 panel at the park's x, y, plus a 1 x 1 dummy panel at the far corner so all agree on size. Flags (C, `matrix.py`):

| LED grid turned clockwise | bottom | right | vertical |
|---|---|---|---|
| 0 | 0 | 0 | 0 |
| 90 | 0 | 1 | 1 |
| 180 | 1 | 1 | 0 |
| 270 | 1 | 0 | 1 |

- `/settings/2D` applies it without restart.
- Limit 1,536 pixels: a 9 x 9 park field fits, 10 x 10 does not. Buffers 6 KB for 6 x 6, 13 KB for 9 x 9 (C), tight. Our own x, y effect avoids that.
- UDP sync carries effect, colors and clock, only on a change: resend every few minutes. Random effects will not match.
- Hooks: `handleOverlayDraw`, `onUdpPacket`, `readFromJsonState`, `addToConfig`.
- The built-in park list holds 24 and drops a lost park after about 5 minutes; keep our own.

## Pick
Build 1, with a map file an electrical method can fill later.

**Test, no boards:** under a printed park, at board height, lay a phone showing half white, half black. Turn it four ways in room light: can the owner name the bright edge each time? Yes settles 1. If no, blink the whole park and tap rotation separately. Film it to judge 2.

[1] https://manual.xlights.org/xlights/chapters/chapter-five-menus/tools/generate-custom-model
[2] https://www.github.com/TheMariday/MariMapper
[3] https://help.twinkly.com/en/help/how-do-i-map-twinkly-squares
[4] https://developer.mozilla.org/docs/Web/API/MediaDevices/getUserMedia
[5] https://web.dev/articles/media-capturing-images.md
[6] https://www.tkn.tu-berlin.de/bib/awad2007adaptive/awad2007adaptive.pdf
