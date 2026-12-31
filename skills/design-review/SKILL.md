---
name: design-review
description: Review a board as an outside engineer before money is spent on it - the circuit before layout, then layout, manufacture and use on the routed board - with fresh reviewers, a sceptic who tries to disprove every finding, and each confirmed fault turned into a rule. Use when a design passed its automatic gates, when asked "is this board any good", "review this design", "is it ready to build", and after any late change of a connector, power part or requirement.
---

# Design review

Every board here passed ERC, DRC, the intent gate and the layout grade, and then a review of seven of them
(2026-12-27) found two that could not work and one that could not be used at its rated current. **A gate checks what the design declares. A review
looks for what nobody declared**: the wrong gender of a connector, plugs that do not fit side by side, a
protection that dies with the thing it protects. Do it twice:

| When | Role | Needs |
|---|---|---|
| circuit built and its gates pass, **before layout** | circuit and system | `designs/<b>/`, datasheets |
| board routed and graded, before `skills/fab-package` | layout, manufacture, use | board file, pictures, fab folder |

The circuit review comes first because its worst findings move connectors, and a moved connector is a new layout.

## 1. Run the machine checks first, and read what did not run

```
export PYTHONDONTWRITEBYTECODE=1 LAYOUT_BOARD=<board>; B=$LAYOUT_BOARD; R=/tmp/review/$B; mkdir -p $R/look $R/fab
SRC=designs/$B/layout/$B                 # or <run>/clean: the board file without its extension
for e in kicad_pcb kicad_pro kicad_dru; do cp $SRC.$e $R/clean.$e; done; PCB=$R/clean.kicad_pcb   # a copy: the kit writes beside the board
python3 tools/review/usecheck.py $PCB --design designs/$B --json $R/use.json   # plugs, edges, labels, screws, probing
tools/layout/layout.sh look $PCB $R/look                        # the pictures (ignore its own findings.json form here)
tools/layout/grade/grade.sh $PCB $R/grade --hot                 # rules, heat, coupling, 1 to 2 min; compare with the committed grade
tools/fab/make_fab.sh $PCB designs/$B/out/netlist.json $R/fab $B                # DRC, DFM, sourcing, render
PYTHONPATH=spikes/01-blocks-as-code/design SYMBOL_DIRS=<KiCad symbols>:$PWD/designs/$B/symbols python3 tools/schcheck/llm/packet.py \
    designs/$B/out designs/$B/limits designs/$B/limitsmap.json $R/packet.md --brief designs/$B/README.md --with-mpn
```

- These need Docker with `kicad/kicad:10.0`; `pcbnew` is importable only inside it. For your own measurements read
  `$R/fab/work/board.e.json`. **Exit code 1 means "has findings", not "crashed"**: do not chain with `&&` or `set -e`.
  Without Docker say which checks did not run.
- `git status` must be clean afterwards. Remove what a tool wrote into the repo, and only that.
- A board file older than its netlist (parts changed since): list the parts that differ, review the rest.
- A gate that was **skipped** is a finding by itself. The hub's 25 MHz crystal stood behind the words "sourcing gate skipped".
- Hand `use.json` to the reviewers so that they spend their time on what a machine cannot see. Each of its true `FAIL` lines
  still goes in the report **with a severity** (field `machine`): the most visible faults of a board are often there.
- List what is already known (README open items, earlier reviews, owner's decisions) in `$R/known.md`. Reviewers report only
  whether each is still there. Without it half of the findings are old ones.
- Get the datasheets as files. Text: `pdftotext -layout x.pdf`. If a maker's site is blocked, a web fetch of the maker's PDF
  gives a paraphrase by a small model: ask twice in different words, and mark the number `web`.

## 2. Review

**If you can start agents:** one fresh agent per role and board, told nothing about scores or who made it, with
`references/reviewer-brief.md` and its role's list in `references/questions.md`. Split a board of over 100 parts by block. All
boards and roles in parallel. **If you cannot:** do the two roles in two sittings, questions list open, before you read
the design's own claims about itself. Then a third sitting as sceptic on your own list (section 3), and write in the report
that nobody else checked it. Dropped findings go in `dropped`, with the reason. Output: `$R/<role>.json`.

Per finding: severity, exact place, evidence a sceptic can redo, consequence at the bench, concrete fix, why the checks
missed it, the general rule. At most 14 per reviewer.

| Severity | Means |
|---|---|
| blocks | the board does not work, cannot be used as asked, or damages something in normal use |
| should_fix | wrong in a plausible case, a broken limit, a real chance of a respin |
| improve | margin, testability, cost, clarity |

## 3. Try to disprove every finding

A second engineer who wrote none of them redoes the evidence from the source: the pin **name and type**, not only its
net; the datasheet row for the exact variant; a mitigation elsewhere on the board; whether the fix breaks something.
Verdict: CONFIRMED, PARTLY, REFUTED, UNPROVEN. Prompt: the end of `references/reviewer-brief.md`.

What this round changed in 89 findings: one false alarm (a "supply pin with no capacitor" was a select input tied
high), severities lowered, and **several fixes that would have broken the board**: new via positions on top of two USB tracks, a gate-drain
capacitor that turns the switch on at power-up, a bigger fuse with no margin where it sits, a bridge driver swap that needs a second timer
channel. **Check the fix as hard as the finding.** It also found the worst fault of one board (bus
capacitors at 2 to 3.5 times their ripple rating), because the reviewer had written "could not check" and the sceptic
was told to settle it. Give every "not checked" item that could block to the sceptic.

Two reviewers who report the same fault independently are worth more than one with high confidence.

## 4. Settle

- Each finding ends as fixed, waived by the owner with a reason, or open. The designer does not waive their own.
- Send connector, outline and placement findings to whoever holds the layout **the same hour**, before parts move.
- Each confirmed finding that a program could have caught becomes a rule: `tools/review/usecheck.py` (use and build),
  `tools/schcheck/rules` (circuit), `tools/sourcing/partlib.py` (order codes), `budgets.json` rules (layout). Each that
  needs judgement becomes a line in `references/questions.md`. Add the board that paid for it.
- **Look for the same fault on the other boards.** One wrong connector offset stood on three, one mismatched capacitor on four.
- Correct what the review proved wrong in the design's own text: README claims, bring-up plan, limits files. A bring-up plan
  that names a protection which does not exist is worse than none.

## 5. Report

Per board: can it be built as it is, in one sentence. Then blocks, should_fix, improve, each with its fix; known items and
their status; what was checked and found right (so a clean result means something); what was not checked. Example:
`docs/design-reviews/2026-12-27/REPORT.md`.

## What seven boards had in common

- The core circuits and the copper were good: pin maps, decoupling, hot loops, fast pairs, ground planes. **The faults sat where
  a file meets the world**: connectors, plugs, order codes, labels, probes, screws, fuses, the first power-up.
- No board said on its silkscreen what a connector is for, including one at 171 V. No board had one test point,
  although each had a bring-up plan full of measurements.
- A value typed once from memory (inductor current in a value string, a pin's maximum) was later used by a gate as if it
  were a fact, and the gate passed.
- Protections were drawn but not walked through: fuse against a weak supply, two over-voltage paths sharing a pin and a via, a brake
  current that misses the shunt.

## Hard rules

- A review is read-only. The designer changes the design.
- No fact from memory alone carries a "blocks". Say where each number came from.
- Never upload a board, order, or call a fab or parts endpoint for a review.
- "Not checked" is a result. Write it down.

## How far the skill itself is proven

One trial (2026-12-27, one run each, same model, PD Tap layout). With the skill and working alone: 7 findings plus the
machine's. Without it: 14 findings. Both found the narrow gate gap, open vias in pads, the recessed USB-C, missing labels, CC1 under the
shell. Only the run with the skill found the converter's heat over budget and the feedback on two single vias; only the run without it wrote down
the inductor's rating and the missing feed-forward capacitor (circuit role, not asked for here). So a strong model finds much by itself; what the skill
adds for sure is the machine checks, the sceptic and the memory of past faults. Not tried yet with a cheaper model.
