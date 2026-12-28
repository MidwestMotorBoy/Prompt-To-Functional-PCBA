# Datasheet limits: tables to draft rows, checked from more than one side

Research recommendation 8 (2026-12-26): turn a datasheet's rating tables into the `limits/*.json` rows that
`spikes/02-seeded-faults/intent_check.py` reads, with the page and a verbatim quote for every number, and promote a
row only when something independent agrees. The limits format is unchanged: the tools add `status`, `second`,
`read_twice` and a `_draft` block, which `intent_check.py` ignores.

| File | What it does |
|---|---|
| `ds_limits.py draft` | finds the Absolute Maximum Ratings and Recommended Operating Conditions tables, reads them from word boxes (`pdftotext -bbox`), writes abs_max / rec_max rows with `ref` and `follows`, junction temperature and transient rows as facts. No LLM. |
| `ds_limits.py check` | row-level check for any limits file, hand-read or drafted: the quote is on the page, its words sit on one table line, and the value sits under a MAX column. |
| `ds_limits.py packet` | the located table pages as text, with instructions any LLM (or person) can follow, for a blind second read. |
| `ds_limits.py promote` | sets each row's status from the row check, `second_source.py` (distributor parametrics, ST pin data), the second reader's answer, and a hand-read file if one exists. |
| `second_source.py` | the machine second source: pcbparts-mcp's committed JLC/LCSC data and ST's STM32_open_pin_data, both as local clones. Also `bom`: every `LCSC=` code against its `MPN=`. |
| `eval_hand.py` | scores the reader against a folder of hand-read limits files. |
| `tests/`, `tests_second_source/` | unit tests (no PDF needed); the table tests run when `DS_PDFS` points at the Monolith datasheets. |

## How to use it on a new part

```
python3 ds_limits.py draft part.pdf --part TPS62933 --symbol designs/x/symbols/x.kicad_sym:TPS62933 --out draft.json
python3 ds_limits.py packet part.pdf --part TPS62933 --symbol ... > packet.md     # give to a second reader
python3 ds_limits.py promote draft.json part.pdf --reader answer.json --mpn TPS62933DRLR --lcsc C3200405 \
        --pcbparts <pcbparts-mcp clone> --stpins <STM32_open_pin_data clone> --out limits/TPS62933.json
python3 ../../spikes/02-seeded-faults/intent_check.py verify limits/ <pdf dir>
```

Statuses after `promote`:
- `verified`: the quote passes and an independent source agrees, none disagrees.
- `draft`: the quote passes, nothing independent covers the row. Rows given to pins by a class ("any digital pin")
  stay `draft` even when a reader agrees, because the pin list came from elimination.
- `check`: the quote fails or a source disagrees; `why` says which. A person reads the page.

Everything the reader could not use is listed in `_draft.notes`: a value it could not parse, a token that is not a
symbol pin, a symbol pin no row covers, a class row and the pins it went to, a value that wraps onto another line.
`_draft.reader.second_limits` lists pins where the second reader found a second limit that the one-row-per-pin
format drops (TPS7A4101 EN: 60 V to GND and 0.3 V above IN).

## Results on the Monolith set (16 parts with a PDF, 2026-12-26)

Against the 18 hand-read files in `spikes/02-seeded-faults/limits` (pin names taken from the hand files):

| | rows |
|---|---|
| same value as the hand file | 164 |
| different value | 2 (BQ40Z50 VC2 and VC3: the datasheet gives "VC1 + 8.5, or VSS + 30"; the hand file, corrected 2026-12-26 after this check, now keeps the per-cell 8.5 V; the draft prefers the plain 30 V. Earlier the hand file had 30 V on VC1 to VC4, which this check found) |
| in the hand file only | 8 (SiZ240DT dual-FET pin names, WSFB1514 has no rating table, BSC007N04LS6 gives VDS only in its key-parameter box) |
| in the draft only | 74 (mostly rec_max rows the hand files never had). A blind audit of these and the 2 differences by another model: 70 right, 5 partly (relative-pin names, since fixed), 2 wrong (RF pins given a digital-pin limit, since fixed) |

Row check: 115 of 120 drafted quotes pass `intent_check.py verify`; the 5 that fail are rows `promote` already sends
to `check` (values that wrap onto a second line, one quote that lost its value).

Promote with a blind second reader (the `packet` text, nothing else):

| second reader | verified | draft | check | reader disagreements | reader quotes refused |
|---|---|---|---|---|---|
| none (distributor data only) | 10 | 92 | 5 | | |
| Haiku | 99 | 3 | 5 | 0 | 0 |
| Opus | 100 | 1 | 6 | 14 (all on class or two-limit pins, see notes) | 0 |

Distributor data alone covers few pin rows (supply maximum, a FET's VDS and VGS); the second reader is what lets most
rows be promoted. A cheap model is enough for it: the reader only has to find a number on a page, and the program
refuses any quote that is not on that page.

## Known limits

- PDF text only. A scanned datasheet gives no words and every row ends up in `notes` ("no rating table found").
- One row per pin, as `intent_check.py` reads limits. A second limit on the same pin (EN to IN as well as EN to GND,
  ACP with respect to ACN) is kept in `also` / `_draft.reader.second_limits`, not checked by the gate.
- Pin-class rows ("Input voltage on FT pins", "TT pins") need the pin table's I/O-structure column, not read yet
  (research R4). STM32 abs-max tables are of that kind; `second_source.py` checks their pin list against ST's XML.
- camelot, when installed, gives a second parse (`read_twice`). It is a hint only: its row matching gave false
  disagreements on merged TI cells.

## Test-board files corrected with the real datasheet (2026-12-26)

- `designs/hbridge` and `designs/sensor` `LMR16006.json`: the file was read from the LMR16006Y-Q1 sheet (rec max 40 V).
  The non-Q1 sheet (SNVSA24, page 4) gives rec max VIN, SW and SHDN 60 V, abs max SW 65 V (not 60), rec CB 66 V to
  GND and 6 V to SW. Pages and quotes now cite that PDF; sensor's FSW fact is the X version (700 kHz).
- `spikes/02-seeded-faults/limits/BQ40Z50-R2.json`: VC1 8.5 V, VC2 to VC4 "previous tap + 8.5" (follows rows).

## Held-out test: the five test boards (2026-12-26)

The reader was tuned on the Monolith sheets, then run on 19 new datasheets for the parts in `designs/*/limits` (21 PDFs
downloaded on Logan's PC; 23 limits files, pins taken from those files). The first run matched the hand files on 53
rows. The gaps were general, so they were fixed in the reader. The Monolith result stayed the same after every fix
(164 match, 2 differ, 8 hand only).

| | first run | after fixes |
|---|---|---|
| same value as the hand file | 53 | 156 |
| different value | 14 | 55 (43 RP2040 and 6 W25Q128JV I/O rows, where the sheet says "IOVDD + 0.5" / "VCC + 0.4" and the hand file has a fixed number) |
| hand file only | 179 | 37 |
| draft only | 42 | 14 (rec_max rows the hand files lack) |

Fixes: a pin name split into V and a subscript box ("V IN"); "VEN"/"VIN"/"VOUT" for symbol pins EN/IN/OUT and VI/VO;
"nSLEEP" for SLEEP; a label that runs into the first value column; a unit alone on its line is lent before a
neighbour row's own unit; "less than 30 ns transients" is a condition; a sentence that quotes the heading is not a
heading; a table that goes on to the next page under a repeated header; RANGE columns and "-0.6 to VCC+0.4";
"Operating Ranges"; logic-level, threshold and differential rows are not pin limits; class rows written relative to a
pin ("Voltage at IO: IOVDD + 0.5") and supplies left out of class rows; BJT symbols in an unnamed column, "Vdc";
AVSS/DVSS as grounds; for rec_max, several one-pin rows (operating modes) keep the highest, and `promote` sends any
row with several plain limits to `check`.

Blind Haiku second reader on the 19 packets: 0 quotes refused, 129 agreements, 11 disagreements, all sent to
`check`. In every one the draft is right and the reader took the transient or pulsed limit (W25Q128JV VCC + 2.0 for
under 20 ns, SN65HVD230 25 V through 100 ohm, DRV8701 SHx VM + 2 pulsed) or read MJD340 VCB as C to B. Statuses
over 225 pin rows: verified 88, draft 122 (mostly the RP2040 class row, which never goes past draft), check 15.

Not read yet (left to the second reader or by hand): dotted-leader lists (SP3485, the LT parts), TI FET sidebar
boxes (CSD18540Q5B, CSD25402Q3A), multi-part columns (ES1G "ES1F ES1G ES1H"), ST USBLC6 "Absolute ratings", AP2112's
VCC row on a symbol whose pin is VIN. Data: /mnt/project-files/datasheet-limits/testboards.

## The other 12 datasheets (2026-12-28)

The PDFs stay on Logan's PC. Their rating tables were read there with `pdftotext -table` and checked by eye against the page
images, so the values and page numbers are real but the quotes in these files are not verbatim lines, and
`intent_check.py verify` will not find them. (`pdftotext -layout` from Xpdf 4.06 put values on the wrong rows of the
SMBJ table; the Poppler build used in the cloud was not affected in the tests above.) The table reader was not run on them.

| part | result |
|---|---|
| SQJ409EP, 2N7002, BAV199DW, SMBJ16A, SMBJ28A, SMAJ180A, LT3757 (Rev. D) | the limits from memory were right |
| CH224K | CFG1 is 8 V, not 13.5; DP, DM are VDD + 0.5. No limit is given for PG |
| SHT4x | SDA, SCL are VDD + 0.3, not a fixed 4.0 V; no absolute VDD figure is given |
| IPD50R380CE | Co(er) 32 pF, not 45, so the hvboost loop budget goes from 8 to 5.8 nH (layout: 1.58). RDS(on) is given at a 13 V gate; the board drives 7.2 V |
| HT7533-1 | absolute VIN 33 V, 30 V working (working figure read from the 2.1 to 2.7 V versions) |
| SM712 | 26 V clamp is at 21 A, not 17 A |
| WS2812B-2020 | the sheet read (V1.5) is the older part: VDD 5.3 V absolute maximum. The board fits the V6 version, unread; its 5.5 V row stays unverified |

Still missing: PESD5V0S1BA, the WS2812B-2020-V6 sheet, a current LT3757 revision.
