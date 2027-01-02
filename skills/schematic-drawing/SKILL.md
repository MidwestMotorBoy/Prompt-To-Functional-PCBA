---
name: schematic-drawing
description: Draw a KiCad schematic that a person can read, by placing every page by hand with tools/schematic, and check it before anyone sees it. Use for every new board, whenever a schematic, sheet or PDF of one is made, changed, delivered or shown to a person, and when someone says a schematic is hard to read.
---

# Schematic drawing

**The rule: no schematic reaches a person unless `tools/schematic/sheets.sh` passed and you looked at every page.** Do
this without being asked. The owner had to ask for a readable drawing on board after board; that is the fault
this skill exists to end.

Never deliver the output of `spikes/01-blocks-as-code/design/draw.py`. That program puts parts in rows and joins them by
repeated net names. Its wiring is right and nobody can follow it. It is a draft for the netlist check, no more.

Good pages to copy from: `designs/pdtap/sheets/` (power path in two rows, controller page, overview) and
`designs/ledring/sheets/` (a whole board on one page). Look at their pictures before you start:
`designs/pdtap/out/sheets/pages/`.

## Steps

The circuit is already in `designs/<b>/top.py` and `out/netlist.json` exists (`skills/circuit-as-code`).

1. **Plan the pages on paper first.** One page is one story a person would tell: "the power path", "the controller".
   Split by what the circuit does, not by the `block()` names in `top.py`. 20 to 50 parts a page. Under about 90 simple
   parts, one page may hold the whole board. Two pages or more get an overview: a block diagram with page numbers.
2. **Get the pin positions**: `python3 tools/schematic/pins.py designs/<b>` (refs after it for two-pin parts).
3. **Write the pages**: `designs/<b>/sheets/pages.py` and one file per page. The words you can use are at the top of
   `tools/schematic/board.py`, the overview's in `overview.py`. One unit is 2.54 mm, A3 is 165 x 117 units, y runs down.
4. **Run** `SHEETS_SHOW=1 tools/schematic/sheets.sh designs/<b>` and fix what it names. It takes about 10 seconds.
5. **Open every PNG** in `out/sheets/pages/` and go through the list below. Fix, run again, look again.
6. **Deliver** with `tools/schematic/sheets.sh designs/<b> <folder>`, without `SHEETS_SHOW`: it copies the PDF and the pages
   only when nothing failed. Attach the PDF, and for a phone reader the page pictures.

`designs/<b>/build.sh` ends with that `sheets.sh` line (copy the form from `designs/pdtap/build.sh`), so a board with no
hand-placed pages does not build.

## How to place a page

- **Power runs left to right.** Input connector at the left edge, output at the right edge, one straight supply rail across the
  top. Parts to ground hang from the rail and end in a ground symbol. High voltage up, ground down.
- **Draw the main path first**, with `bold=True`, then hang the rest on it. Where the path is too long for one row,
  start a second row with a supply arrow, and say so in the page's first sentence.
- **Wires, not names.** Two pins on the same page are joined by a wire. A name in place of a wire is right for: supplies (arrow),
  ground (symbol), a net that goes to another page (boxed label at the page's side), and a few long signals to a header
  that would cross everything else.
- **Draw each circuit in the shape people know**: a divider is a vertical pair with the tap to the side; a feedback divider hangs
  on the output it measures; a bootstrap capacitor sits over the switch node; a half bridge is one transistor over the
  other; a pull-up points up, a pull-down points down; a filter runs in line.
- **Repeated circuits look the same**: write a loop, with the same spacing in each row. Say a shared value once in the title.
- **Lead a bundle so that it does not cross**: on the right side of a chip, the lowest pin turns down first (smallest x), the
  next one a step further out. Signals that go up do the same from the top.
- **Leave room**: capacitors on a rail 6 units apart or more, 7 units between the ends of an upright part, 1 clear unit round
  every label. Put a chip's pins on the rows of what they join, so that the wire is straight.
- **Say what it does.** Every page has a title and one or two plain sentences (`s.head(purpose=...)`). Every group has a title that
  names its job and main number ("5 V, 3 A converter, 400 kHz", not "U201"). Add a short note where a value would make a
  reader ask why. Every number in a note comes from `top.py` or a datasheet, never from memory.
- **A3 or A4 only.** If it does not fit, it is two pages.

## What stops the drawing

`sheets.sh` stops on each of these. Do not loosen a limit to pass: move the parts.

| Message | Meaning |
|---|---|
| `NET JOINS [...]`, `net X is in 2 pieces` | a wire touches the wrong pin or is missing. A diode or LED the wrong way round shows up here: `flip=True` |
| `LOOK overlap`, `runs through` | text, parts or wires on top of each other. Move the part, or place its text: `text="l"` or `text=(x, y, "l")` |
| `not drawn: ...` | parts of `top.py` that are on no page |
| `scattered`, `cut nets` | pieces joined by names in place of wires |
| `boxed gnd`, `words`, `small`, `paper`, `empty` | see the top of `tools/schematic/readable.py` |
| differences in the netlist | KiCad reads the drawing differently from `top.py`. The drawing is wrong |

`readable.py <folder of sheets>` also judges a drawing made any other way. The numbers catch a scattered page; they cannot see an odd
one, so step 5 is not optional.

## Look at every page

Read it as the owner, who has never seen `top.py`:

1. Can you put a finger on the input and follow the main current to the output without jumping to a name?
2. Does every page say in its first sentences what it does? Would someone who is not an engineer get the idea?
3. Is each part's name clearly beside that part and not nearer its neighbour?
4. Any text on a wire, any wire along another wire, any crossing that a swap of two lanes would remove?
5. Any part stranded far from what it works with? Any large empty area beside a crowded one?
6. On the overview: does an arrow run through a title? Are the boxes in the order the power flows?

If you would have to explain the page, redraw it.

## Changing a drawn board

A new part in `top.py` must be placed on a page too, or the build stops with `not drawn`. Edits made in KiCad to the files in
`out/sheets` are lost at the next build: carry them into `sheets/*.py`.
