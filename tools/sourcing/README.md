# Sourcing gate

Checks a board's parts list against JLC's catalogue before anyone reviews or orders it. It runs offline from a public
daily snapshot, so it costs no JLCPCB API calls. It never orders, quotes, or talks to a cart.

```
bash tools/sourcing/fetch_data.sh               # once a day: sparse-clone the snapshot and build ~/.cache/pcb-sourcing/parts.db (about 1 min, 1 GB)
python3 tools/sourcing/gate.py designs/pdtap/out/netlist.json --boards 5 --out /tmp/pdtap
python3 tools/sourcing/gate.py some-bom.csv     # a JLC-style BOM (Comment, Designator, Footprint, LCSC Part #) works too
```

`make_fab.sh` runs it at the end of every fab package when `parts.db` exists, and writes `sourcing.md` and
`sourcing.json` next to the order notes. The exit code is 1 when any line fails.

## What it checks, per BOM line

| Result | When |
|---|---|
| FAIL | No LCSC code on a part that must be fitted. The code isn't in JLC's list (sold out, or not a JLC part). Stock is under the order's need (qty × boards + attrition). The code is a different part from what the design asks for: resistance, capacitance, voltage, dielectric, tolerance, package, LED colour, crystal frequency, or an MPN that doesn't match. |
| warn | Stock under 10× the need. Sold out at JLC in the last 120 days (from daily stock history). Extended part (it pays the Economic loading fee). The part left JLC's basic/preferred list. A through-hole part with no code (hand-fit or consign). The code's MPN isn't the design's MPN although the value fits: the assembler fits the code, so find out which one is right. A crystal code whose frequency isn't in the catalogue. |
| replacements | For failed lines, and for extended resistors, capacitors and LEDs, it lists in-stock parts that meet the same spec: basic first, then preferred, then extended, with more stock and a lower price ranked higher. For an extended line it only offers basic or preferred parts. |

Copper-only footprints (solder jumpers, wire pads, Tag-Connect, mounting holes, fiducials) and bare test pads with no
MPN are left out.

## Assembly estimate

The estimate covers both modes, because Economic vs Standard is still open. It uses JLC's published fee sheet
(<https://jlcpcb.com/help/article/pcb-assembly-price>, read 2026-12-26). The numbers are in `FEES` in `gate.py`.

- **Economic:** $8.18 setup, $1.53 stencil, and $3.07 loading for each extended SMT line. Basic and preferred lines load free.
- **Standard:** $25.56 setup (single side; every part is on top), $8.21 stencil, and $1.53 loading for every SMT line.
- **Both modes:**
  - $0.0016 per SMT joint (the joint count is the pin count from the netlist).
  - For through-hole parts, $3.58 hand-solder labour plus $0.0164 per joint.
  - Parts cost is the unit price × the need.

It leaves out PCB fab, shipping, lines with no code or price, and Standard's handling and fixture fees. It's an
estimate. Logan's JLC cart is the real number.

## Data

| Source | What it gives |
|---|---|
| [Averyy/pcbparts-mcp](https://github.com/Averyy/pcbparts-mcp) `data/` (MIT) | Every JLC part with stock ≥ 10, with type b/p/e, attributes, stock and price. Monthly sold-out lists. Daily stock-change history since Feb 2026. Scraped daily. |
| [CDFER/jlcpcb-parts-database](https://github.com/CDFER/jlcpcb-parts-database) `scraped/` (MIT) | Basic/preferred list membership with first/last-seen dates, plus attrition. |
| `assembly_class.json` | The "PCBA Type" line of a part's JLCPCB page, read by hand: `both`, or `standard` for parts that force the whole order into Standard assembly (most 5050 addressable LEDs). The catalogue has no such field. The gate warns "STANDARD ONLY" and names parts whose class was not read. Add a part when you choose it: one such LED made every cost table of rgbtile $76 too low. |
| `live_checks.json` | Read-only live lookups of flagged codes. These came from the KiCad MCP `get_jlcpcb_part` on Logan's PC, one call per code. An entry newer than the snapshot overrides it. Add only codes the snapshot flags. Never script a loop over the API. |

"Not in the list" means stock is under 10, **or** the code was never a JLC part. Confirm with one live lookup before
you change a design.

## Limits

- Replacements are searched for resistors, capacitors and indicator LEDs only. Chips, connectors, inductors and TVS
  diodes need the drop-in checklist in `.claude/skills/component-sourcing/SKILL.md` (§4).
- Capacitor matching doesn't check DC-bias derating. A matching 1 µF 250 V 1812 can hold much less at 200 V, so read the maker's curve.
- The spec comes from the value field (`"100n 50V X7R"`, `"10m 1%"`), plus a descriptive MPN field when there's no real
  MPN (`"0805 X7R 4.7 uF 16 V"`, `"1206 1 % 360k, 200 V working"`). A value it can't parse gets no value check.
- Economic also has package and process limits that the estimate doesn't model.
