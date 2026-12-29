# Stage 5: design review

The intent gate proves what the design declares. The review stage looks for what nobody declared.

- `review_packet.py <build> <limits> <limitsmap.json> <design dir>` writes `review_packet.md` from the build: what the
  gate did not check (parts without limits, waivers, nets without a voltage, IC pins without a limit row), the
  thinnest margins, the declared set points, waived findings, and eight questions the reviewer must answer.
- The reviewer (an LLM that did not make the design) reads the packet and the datasheets and writes `findings.json`.
- `review_check.py <findings.json> <datasheet dir>` rejects any finding whose quote is not on the page it names, and
  fails while a serious finding is open. Outcomes: fixed, rule, waived, not a problem. A finding a machine could have
  caught should end as "rule", so the same miss cannot happen twice.

## First test (2026-11-11, Opus 5.5 reviewer, one run)

Design: the 24 V adapter change from spike 5 as the new-pipeline Opus agent left it, with the gate as it was before
the tested-tolerance rule. The reviewer was told the three problems the gate had flagged and asked for everything else.
Files are in `example/`.

Result: 7 findings, every quote verified on its page. 18 model calls, 19.3 k output tokens, 3.5 minutes.

| Finding | Severity | Gate could check it? |
|---|---|---|
| PD controller's own VBUS-to-PPHV overvoltage cut-off tops out at 24 V, so the port never charges from 25.2 V | blocks | yes, as a recommended-range style row on a configurable limit |
| CC protector TPD4S201 tested for a short to VBUS only to 21.5 V | blocks | yes; now the `tested_max` rule |
| The charger's 26.5 V cut-off only stops the charger, it disconnects nothing, and sits behind the PD switch | should fix | no; needs judgement about what a "cut-off" protects |
| VBIAS capacitor must be rated 63 V for the new protector | should fix | yes, as an application requirement row |
| 225 uF behind the PD controller's switch against a 100 uF recommended maximum, now charged from 25 V | should fix | yes, as a capacitance limit on a pin |
| No PPHV row in the PD controller's limits file | note | yes; the packet's "pins with no limit row" list shows it |
| TVS needs input edges slower than 2.5 V/us; a plain adapter plugs in at full voltage | note | no; bench check |

The reviewer found, without being told, the 21.5 V problem that had taken a separate benchmark run to stumble on, and
a larger one nobody had seen: the change cannot work at all because of the PD controller's 24 V ceiling.
Five of the seven can become limits rows or rules. One run, so this shows the stage is worth having, not how often it works.

## Findings turned into rules (2026-12-06)

Every finding a machine can check is now a gate rule; `example/findings_settled.json` records each outcome with
its note, and `review_check.py` accepts it except F2 (a "should fix" that needs judgement, still open).

| Finding | Outcome | Rule and limits rows |
|---|---|---|
| F1 PD controller OVP tops out at 24 V | rule | `ceiling`: TPS25751D VBUS row, VOVP4RCP 5 to 24 V (p.14), checked against the net's normal voltage |
| F2 charger cut-off disconnects nothing | open | judgement about what a cut-off protects; stays a review question |
| F3 TPD4S201 short-to-VBUS tested to 21.5 V | rule | `tested` (2026-11-11) |
| F4 VBIAS capacitor needs 63 V | rule | `capon`: TPD4S201 VBIAS 63 V minimum, 0.04 to 0.14 uF (p.6); TPD6S300 VBIAS 35 V minimum (p.6) |
| F5 225 uF behind PPHV against 100 uF | rule | `capon`: TPS25751D recommended capacitance table (p.9), six pins; the node includes nets joined through resistors under 1 ohm |
| F6 no PPHV row | rule | PPHV abs max 28 V and recommended 22 V rows, and `norow`: a connected pin on a net above 0 V with no limit row fails |
| F7 TVS input slew rate | open (note) | adapter and cable behaviour; bench check |

`example/replay_24v.sh` rebuilds the reviewed 24 V design (`example/usb_port_24v.py`: the spike 5 block with the
VBIAS capacitor at 50 V as reviewed and VBUS running at 25.2 V) and runs today's gate. It reports F1, F3, F4, F5 and
the recommended-range findings without a reviewer; F6 shows as `norow` if the PPHV rows are taken out again.

Limits of the new rules: `capon` sums nominal values, so a pass on a row whose datasheet range includes DC-bias
derating (TPD4S201 VBIAS) still needs a derating check by hand; switch SOA during inrush (the rest of F5) is not
checked.

## usecheck.py: can a person plug it in, read it, probe it and build it (2026-12-27)

`python3 tools/review/usecheck.py <board.kicad_pcb> [--design designs/<b>]` (10 s, Docker). Rules and waivers are in its head comment;
plug widths and board edges with their sources in `mating.json`. On the boards of the 2026-12-27 review it finds by itself the
four male USB-A plugs of usbhub, the 18 mm HDMI spacing of kvm, the pour under a screw head of hbridge, the unlabelled
connectors, and the single ground via under two controllers. The method round it is `skills/design-review`.
Test: `python3 tools/review/tests/test_usecheck.py`.
