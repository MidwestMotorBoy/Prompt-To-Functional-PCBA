# tools/schcheck: a wider seeded-fault test of the schematic gates

This covers research-report recommendation 7 (2026-12-26): a wider seeded-fault test across the test boards with one
board held out, voltage-domain checks, pin-type rules, and repeated blind LLM review per IC.

What is here:

| file | what it does |
|---|---|
| `faults.py` | Fault generator. It covers the six spike-2 classes plus `decl_vmax`, `decl_expect`, `part_choice`, `polarity`, `support` and `strap`. |
| `bench.py` | Runs every gate on every mutant of every design in `designs.json`, each design in its own process, and prints the tables below. |
| `designs.json` | hbridge, hvboost, pdtap, sensor and monolith are the dev boards. **usbdev is held out**. |
| `rules/domains.py` | Voltage propagation from real sources, without trusting `max_v`. Finds `vprop`, `vcap`, `vabs`, `vreg`, `vclamp`, `polarity`, `vsupply`, `domain` and `strap` faults. Notes are in `rules/domains_notes.md`. |
| `rules/pins.py` | Pin-function classes and typed rules: `decouple`, `strap`, `pinfn`, `bus`, `behav`, `derate`. Notes are in `rules/pins_notes.md`. |
| `llm/packet.py` | Builds a blind review packet: the requirement, the declarations, one group per IC/transistor/connector (pins, nets, mates, datasheet extract), then every other part. Order codes are left out (see the lesson below). |
| `llm/mkcases.py` | Builds the cases: each design's clean build plus every real mutant that no rule caught, shuffled, plus a key. |
| `llm/score.py` | Loose word-match scorer with a chance rate (the same match run on the clean packet of that board). |
| `llm/judged.py` | Tally of the strict judge verdicts. |
| `llm/runs/2026-12-26/` | The reviewer prompt, the key, all 183 reviews, the first run that leaked order codes, the judge prompt and both judges' verdicts. |

```
export SYMBOL_DIRS=<kicad-symbols clone>  MONOLITH_SYMBOLS=<dir holding MonolithDev.kicad_sym>
python3 tools/schcheck/bench.py run --n 5 --seed 1 --out /tmp/sb            # dev boards only
python3 tools/schcheck/bench.py run --n 5 --seed 1 --out /tmp/sb --with-held-out
python3 tools/schcheck/llm/mkcases.py /tmp/sb /tmp/packets /tmp/key.json
```

Only findings that are new relative to the good build count. A waived finding never counts. Benign mutants are left
out of the totals; examples are a 6.3 V capacitor on a net that never exceeds 5.5 V, or a reversed bidirectional TVS.

## Results

### Rules (seed 1, 5 mutants per class per design)

There are 0 false alarms on every good build in `designs.json`, for every gate. (Not true for the two newer designs that are
not in it: on 2026-12-27 kvm gave 28 and usbhub 6 that nobody has judged yet.) This still holds with the corrected limits from the
datasheet-limits branch (`claude/project-thread-l5pyfv`, LMR16006, BQ40Z50-R2, LP5907 and W25Q128JV rows).

Dev boards, real faults caught:

| class | n | old gates | + domains + pins |
|---|---|---|---|
| miswire | 25 | 14 | **20** |
| open | 25 | 25 | **25** |
| pin_swap | 25 | 11 | **18** |
| rating | 12 | 12 | **12** |
| remove | 25 | 12 | **19** |
| value | 25 | 7 | **10** |
| decl_expect | 17 | 0 | **14** |
| decl_vmax | 25 | 0 | **21** |
| part_choice | 9 | 0 | **9** |
| polarity | 23 | 1 | **23** |
| strap | 21 | 3 | **19** |
| support | 22 | 10 | **21** |
| **all** | **254** | **95 (37 %)** | **211 (83 %)** |

By board, old gates → all gates: hbridge 17 → 43 of 52, hvboost 19 → 35 of 45, monolith 27 → 52 of 55,
pdtap 18 → 42 of 52, sensor 14 → 39 of 50. Domains alone catches 89 and pins alone 96. Both rule files held up on seeds
they were not tuned on: pins on seeds 2 to 5, and domains on seeds 1 to 3 with n = 8.

**Held out (usbdev, 40 real faults), first run with the rules frozen: 14 → 28 (35 % → 70 %), with 3 false alarms.**
That 70 % is the honest number, against 83 % on the dev boards. All three false alarms came from one cause. usbdev
draws its RC supply filter (R201) with a custom symbol `usbdev:R_Feed`, which the rules did not see as a resistor.
Passives are now also recognised by ref prefix, and a re-run gives 0 false alarms with the same 28 catches.
Disclosure: while it worked, the pins worker saw the usbdev limits *file names*, but not their contents, through a
glob. Three generic tweaks may have been shaped by those names: connector CC pin names, Power_Protection parts treated
as diodes, and MCU/RF_Module detection.

Held-out misses: connector pinout swaps (J301, J304), the QSPI SD1/SD2 swap, USB_DP moved, J304's mounting pin, the
R206 and R303 values, the C205/C302/R303 removals, and AP7361C-33E → 50E (domains reads `-3.3`, `3V3` and `HT75xx`
suffixes but not `-33E`).

Dev-board misses (43): mostly connector pinouts (SWD headers), resistor values ×10 with no recognisable role, one
capacitor of a bank removed, ADC-scaling `decl_expect` moved down, and `decl_vmax` on CC, PD_VDD, VBUS_DET and RFIO.

### Blind LLM review of what the rules miss

The 55 real faults no rule caught (43 dev, 12 held-out), plus the 6 clean boards, were shuffled into 61 packets.
Each packet was reviewed three times by independent Opus 5.5 agents that could read only that packet
(`PROMPT.md`), for 183 reviews in all. Two separate Opus judges then marked each review strictly: a review counts only
if one of its findings points at the seeded part, pin or net *and* describes the consequence of the edit
(`JUDGE.md`). The judges agreed on 164 of 165 verdicts. They also agreed with my own hand check of run 1 on all seven loose matches I had rejected, and they found two real catches that the word match had missed. Counts
below need both judges to agree.

| | found (of 55) |
|---|---|
| one run (r1 / r2 / r3) | 34 / 33 / 33 (about 61 %) |
| in at least 1 of 3 runs | 36 |
| in at least 2 of 3 runs | 34 |
| in all 3 runs | 30 |
| held-out usbdev, 2 of 3 | 10 of 12 |

By class (2 of 3): miswire 8/8, value 13/17, remove 5/9, pin_swap 5/10, strap 2/2, part_choice 1/1, support 0/1,
decl_vmax 0/4, decl_expect 0/3. So reviewers catch what the rules are weak at (values, miswires, deletions) and miss
what the rules are strong at (declarations). The two approaches complement each other. Rules plus a 2-of-3 review
together catch **211 + 24 = 235 of 254** on the dev boards (93 %) and **28 + 10 = 38 of 40** on the held-out board.

The loose word match is not a score: it gives 39 of 55, but the chance rate is 12 to 18 of 55, because a review
names the same ref for unrelated reasons. Use the judges.

**Repetition.** A second and third run add little recall: one run finds 34, any of three finds 36. What repetition
does give is a confidence filter. Faults found in all three runs (30) are the solid ones. On the clean boards, the
issues raised in all three runs are the ones worth a human look (next section), while one-off findings are mostly
notes.

**Lesson: order codes leak the answer.** In the first pass the packets showed MPNs. A value mutant changes the value
but not the MPN, so reviewers caught 17 of 17 value faults from the mismatch alone, and that pass scored 42 of 55.
Packets now leave order codes out. The mismatch is still a real check for real boards, though: a deterministic
value-vs-order-code rule (or the sourcing gate's BOM check, `tools/sourcing`) would catch those faults for free.

### Real issues the reviewers raised on the clean boards

**Checked against the datasheets afterwards: see `llm/runs/2026-12-26/verify/SUMMARY.md`.** Of 25 issues, 7 are real
(pdtap R101 and the D101 clamp vs TPS54302 30 V, hbridge LMR16006Y on-time, sensor R401/R402, the hvboost D202-short
fault into 3V3, monolith R101-R104 package vs note, and the monolith receptacle rated 20 V), and 1 more is real on main
but already fixed by PR 26 (usbdev WS2812B). The Q301 pinout "blocks" is a false alarm. The raw list as raised:

- **pdtap:** CH224K VDD is fed from 20 V VBUS through R101 (1k 0603), about 0.28 W in an 0603 (3/3; marked "blocks"
  once). D101 SMAJ20A has a 20 V standoff against about 21 V VBUS, and its clamp (about 32 V) is above the TPS54302's
  30 V abs max (3/3). Q301's CSD25402Q3A pinout may be reversed (1/3, "blocks", from the reviewer's memory of the
  package). The SMAJ5.0A standoff is under the 5.08 V output (2/3).
- **hbridge:** LMR16006Y at 2.1 MHz needs about 40 to 65 ns on-time from 24 to 39 V, below its minimum (3/3). The R201
  1M IDRIVE value is not a table setting (2/3). The SMBJ24CA standoff equals the top of the input range (3/3).
- **hvboost:** if D202 shorts, D203 dumps the HV charge into 3V3 (1/3). The 250 V X7R output caps keep only 30 to 50 %
  at 171 V (3/3). There are no I2C pull-ups (2/3).
- **usbdev:** WS2812B data at 3.3 V on about 4.7 to 4.9 V VDD is marginal against VIH = 0.7 × VDD (3/3).
- **monolith:** the TS bias network does not match the BQ25756 JEITA thresholds (3/3). R101 to R104 are 0402 while their
  note says 1206 (3/3). The J401/J501 receptacles are rated 20 V against 22 V VBUS (3/3).
- **sensor:** R401 (10R 0603) dissipates about 1 W into a shorted cable (3/3). The RS-485 bus has no fail-safe bias (3/3).

The SWD headers on several boards use a non-standard 1×5 order. Reviewers note this often, and it is also why
SWD-pinout mutants are hard for them to see.

## Limits of this test

- These are mutants of six boards, five per class per design at seed 1. They are not real design errors, and some
  classes have small n (part_choice 9, support 22, the LLM part has 1 to 17 per class).
- The rules were written while looking at the dev boards. The held-out number (70 %) is the one to quote for a new
  board.
- The LLM reviewers are Opus 5.5 with no web access and no full datasheets, only the extracts in the packet.
- No unpowered-state check (what each pin sees with a rail off) was built.

## Follow-ups

1. A value-vs-order-code rule (cheap, deterministic, caught 17/17 value faults by accident in the leaked pass).
2. Connector pinout declarations (`pinout="arm-swd-10"`, `qwiic`, ...) so pin swaps on connectors become rule catches.
3. Per-pin output facts in the limits files (which pin drives what voltage), so domains can propagate through ICs.
4. Read regulator voltages from more MPN suffix styles (`-33E`, `-5.0`) or, better, from the limits files.
5. Wire `bench.py`-style gating (rules + 2-of-3 blind review) into each design's build. No `build.sh` was changed here.
6. Open questions for the limits thread / Logan: RP2040 I/O IOVDD + 0.5 vs a fixed 3.63 V, RP2040 DVDD 1.21 V missing
   from the abs max table, TPS54302 BOOT 37 V vs 7 V BOOT-SW (`/mnt/project-files/datasheet-limits/testboards/compare_vs_hand.txt`).
